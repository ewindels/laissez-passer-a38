"""Endpoint HTTP `/recherche` unifié, adossé à SQLite FTS5 (BM25) en local et Cloudflare D1 FTS5 en prod.

L'indexation vit dans `lpa38/recherche_index.py` (`SCHEMA_SQL`, `indexer`, `exporter_d1`).
- Catalogue, clés de séries et recherche inter-documents sur les titres de sections/tableaux : FTS5 BM25.
- Plein texte intégral intra-document (`&doc=<doc-id>&q=...`) : lu à la volée sur `texte.md` / `blocs.jsonl`.
"""

import json
import os
import re
import sqlite3
import urllib.parse

from .recherche_index import (  # noqa: F401
    INDEX_REL, MOT_RE, SCHEMA_SQL, exporter_d1, extraire_termes, fts_query, indexer,
    lire_json, normaliser, radicaux, resoudre, termes_significatifs, variantes_terme,
)

LIMITE_DEFAUT, LIMITE_MAX = 10, 50
MAX_DOCS_COLLECTION_TEXTE, EXTRAITS_PAR_DOC = 50, 3
SEUIL_PETITE_SERIE, SEUIL_PEU_RESULTATS = 500, 3
PERIMETRES_VALIDES = frozenset({"catalogue", "series", "texte", "tout"})
FORMATS_VALIDES = frozenset({"md", "json"})

_PAGE_ID_RE = re.compile(r"^p(\d{3})-")
_AIDE_PARAMETRES = (
    "Paramètre `q` requis (sauf recherche catalogue avec filtre `collection` ou `annee`).\n"
    "Exemples : `/recherche?q=allegements+generaux`, `/recherche?serie=indicateurs-performance&q=P157`, "
    "`/recherche?doc=<doc-id>&q=...`, `/recherche?collection=<col>&type=texte&q=...`, `/recherche?type=texte&q=...`, "
    "`&type=catalogue|series|texte|tout`, `&limite=10`, `&format=json`.\n"
)


def _lire_tranches_texte(doc_dir):
    """Liste de `(bloc_id, titre, page, corps)` d'un document construit, plus son titre."""
    md_path = os.path.join(doc_dir, "texte.md")
    vues_path = os.path.join(doc_dir, "texte.vues.json")
    oct_path = os.path.join(doc_dir, "texte.octets.json")
    plan_path = os.path.join(doc_dir, "plan.json")

    if os.path.isfile(md_path) and os.path.isfile(vues_path):
        with open(md_path, "rb") as f:
            md_bytes = f.read()
        vues = lire_json(vues_path)
        tranches = [
            (bid, info.get("titre") or bid, info.get("page") or 1,
             md_bytes[slice(*(info.get("chapeau") or info["octets"]))].decode("utf-8", errors="replace"))
            for bid, info in (vues.get("blocs") or {}).items()
        ]
        return tranches, vues.get("titre")

    if os.path.isfile(md_path) and os.path.isfile(oct_path):
        with open(md_path, "rb") as f:
            md_bytes = f.read()
        octets = lire_json(oct_path)
        plan = lire_json(plan_path) if os.path.isfile(plan_path) else {}
        sections = plan.get("sections") or []
        tabs_meta = {t["id"]: t for t in (plan.get("tableaux") or [])}
        tranches, vus = [], set()
        for i, s in enumerate(sections):
            debut, fin = s["octets"]
            if i + 1 < len(sections) and sections[i + 1]["octets"][0] < fin:
                fin = sections[i + 1]["octets"][0]
            tranches.append((s["id"], s.get("titre") or s["id"], s.get("page") or 1,
                             md_bytes[debut:fin].decode("utf-8", errors="replace")))
            vus.add(s["id"])
        for bid, (debut, fin) in octets.items():
            if bid in vus:
                continue
            corps = md_bytes[debut:fin].decode("utf-8", errors="replace")
            if (tm := tabs_meta.get(bid)):
                dernier = (tm.get("nom") or "").split(" › ")[-1]
                titre, page = (" ".join(dernier.split()) if dernier else f"Tableau {bid}"), (tm.get("pages") or [1])[0]
            else:
                m = _PAGE_ID_RE.match(bid)
                page = int(m.group(1)) if m else 1
                titre = next((l.lstrip("# ").strip() for l in corps.splitlines() if l.strip()), bid)[:120] or bid
            tranches.append((bid, titre, page, corps))
        return tranches, plan.get("titre")

    blocs_path = os.path.join(doc_dir, "blocs.jsonl")
    if not os.path.isfile(blocs_path):
        return [], None
    groupes, ordre = {}, []
    sec_id, sec_titre, sec_page = None, None, 1
    with open(blocs_path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            b = json.loads(line)
            if b.get("type") in ("entete-page", "pied-page", "sommaire"):
                continue
            if b.get("type") == "titre":
                sec_id, sec_titre, sec_page = b["id"], b.get("texte") or b["id"], b.get("page") or 1
            cle = sec_id or b["id"]
            if cle not in groupes:
                groupes[cle] = [sec_titre or b.get("texte") or cle, sec_page if sec_id else (b.get("page") or 1), []]
                ordre.append(cle)
            txt = b.get("texte") or ("\n".join(str(x) for x in b["items"]) if isinstance(b.get("items"), list) else "")
            if txt:
                groupes[cle][2].append(txt)
    return [(bid, groupes[bid][0], groupes[bid][1], "\n".join(groupes[bid][2])) for bid in ordre], None


def _construire_extrait(corps, termes):
    """Extrait court (~2 lignes) autour de la première ligne contenant un terme."""
    lignes = [l.strip() for l in corps.splitlines() if l.strip() and not l.strip().startswith("<!--")]
    if not lignes:
        return ""
    idx = next((i for i, l in enumerate(lignes) if any(t in normaliser(l) for t in termes)), 0)
    return "\n".join(l[:180] for l in lignes[idx:idx + 2])


def _chercher_texte_doc(root, ref, doc_id, doc_meta, termes, limite):
    """Plein texte intégral intra-document à la volée sur `texte.md` / `blocs.jsonl` (0 octet dans l'index)."""
    col = doc_meta["collection"]
    doc_dir = resoudre(root, ref, os.path.join("corpus", col, doc_id))
    if not doc_dir:
        return None, (404, f"Document introuvable : `{doc_id}`.\n")
    tranches, titre_vues = _lire_tranches_texte(doc_dir)
    cands = []
    for bid, sec_titre, page, corps in tranches:
        nt, nc = normaliser(sec_titre), normaliser(corps)
        if not any(t in nt or t in nc for t in termes):
            continue
        mots_t, mots_c = set(MOT_RE.findall(nt)), set(MOT_RE.findall(nc))
        trouves, score = set(), 0.0
        for t in termes:
            if t in mots_t or any(m.startswith(t) for m in mots_t):
                trouves.add(t)
                score += 6.0
            elif t in nt:
                trouves.add(t)
                score += 3.0
            if t in mots_c or any(m.startswith(t) for m in mots_c):
                trouves.add(t)
                score += 2.0
            elif t in nc:
                trouves.add(t)
                score += 1.0
        if trouves:
            cands.append({
                "doc": doc_id, "collection": col, "bloc_id": bid, "titre": sec_titre, "page": page,
                "extrait": _construire_extrait(corps, termes), "score": round(score, 2),
                "termes_trouves": len(trouves), "lien": f"/corpus/{col}/{doc_id}/texte/{bid}.md",
            })
    et = [c for c in cands if c["termes_trouves"] == len(termes)]
    repli_or = not et and len(termes) > 1 and bool(cands)
    retenus = et if et else (cands if repli_or else [])
    retenus.sort(key=lambda r: (-r["termes_trouves"], -r["score"], r["page"], r["bloc_id"]))
    for r in retenus:
        r.pop("termes_trouves", None)
    return {
        "doc": doc_id, "collection": col, "titre": titre_vues or doc_meta["titre"],
        "total": len(retenus), "repli_or": repli_or, "resultats": retenus[:limite],
    }, None


def _ouvrir_index(root, ref=None):
    p = os.path.join(root, INDEX_REL)
    if not os.path.isfile(p):
        indexer(root, ref=ref, dest=p)
    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _exec_fts(conn, sql, params, termes, limite):
    sig = termes_significatifs(termes)
    rows = conn.execute(sql, (fts_query(sig, "AND"), *params, limite)).fetchall()
    if rows or len(sig) <= 1:
        return rows, False
    rows_or = conn.execute(sql, (fts_query(sig, "OR"), *params, limite)).fetchall()
    return rows_or, bool(rows_or)


def _match_ancien(anciens_str, termes, rads=()):
    if not anciens_str:
        return None
    sondes = [v for t in termes_significatifs(termes) for v in variantes_terme(t)] + list(rads)
    for a in anciens_str.split(" | "):
        an = normaliser(a)
        if any(s in an for s in sondes):
            return a
    return None


def chercher_catalogue(conn, termes, collection="", annee=None, limite=LIMITE_DEFAUT):
    conds, params = [], []
    if collection:
        conds.append("(collection = ? OR collection LIKE ?)")
        params += [collection, f"{collection}%"]
    if annee is not None:
        conds.append("millesime = ?")
        params.append(annee)
    where_extra = (" AND " + " AND ".join(conds)) if conds else ""

    if not termes:
        where = ("WHERE " + " AND ".join(conds)) if conds else ""
        total = conn.execute(f"SELECT COUNT(*) FROM catalogue_fts {where}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT id, collection, titre, emetteur, millesime, type, lien "
            f"FROM catalogue_fts {where} ORDER BY COALESCE(millesime, 0) DESC, id ASC LIMIT ?",
            (*params, limite),
        ).fetchall()
        res = [{k: r[k] for k in ("id", "collection", "titre", "emetteur", "millesime", "type", "lien")} for r in rows]
        return {"total": total, "repli_or": False, "resultats": res}

    sql = (f"SELECT id, collection, titre, emetteur, millesime, type, lien, "
           f"bm25(catalogue_fts, 4.0, 2.0, 6.0, 3.0, 1.0) AS rank "
           f"FROM catalogue_fts WHERE catalogue_fts MATCH ?{where_extra} "
           f"ORDER BY rank ASC, COALESCE(millesime, 0) DESC LIMIT ?")
    rows, repli_or = _exec_fts(conn, sql, params, termes, limite)
    q_used = fts_query(termes, "OR" if repli_or else "AND")
    total = conn.execute(f"SELECT COUNT(*) FROM catalogue_fts WHERE catalogue_fts MATCH ?{where_extra}",
                         (q_used, *params)).fetchone()[0]
    res = [
        {**{k: r[k] for k in ("id", "collection", "titre", "emetteur", "millesime", "type", "lien")},
         "score": round(-r["rank"], 4)}
        for r in rows
    ]
    return {"total": total, "repli_or": repli_or, "resultats": res}


def chercher_series(conn, termes, serie=None, limite=LIMITE_DEFAUT):
    nb_cles = None
    if serie:
        meta = conn.execute("SELECT serie, nb_cles FROM series_meta ORDER BY serie").fetchall()
        meta_map = {r["serie"]: r["nb_cles"] for r in meta}
        if serie not in meta_map:
            return None, (404, f"Série inconnue : `{serie}` (connues : {', '.join(meta_map) or 'aucune'}).\n")
        nb_cles = meta_map[serie]
    where_extra = " AND serie = ?" if serie else ""
    params = [serie] if serie else []
    sql = (f"SELECT cle, intitule, anciens, serie, editions, lien, "
           f"bm25(series_fts, 5.0, 4.0, 2.5, 1.0) AS rank "
           f"FROM series_fts WHERE series_fts MATCH ?{where_extra} "
           f"ORDER BY rank ASC, cle ASC LIMIT ?")
    rows, repli_or = _exec_fts(conn, sql, params, termes, limite)
    q_used = fts_query(termes, "OR" if repli_or else "AND")
    repli_radical, rads = False, []
    if not rows:
        rads = radicaux(termes)
        if rads:
            q_rad = " OR ".join(f"{r}*" for r in rads)
            rows_rad = conn.execute(sql, (q_rad, *params, limite)).fetchall()
            if rows_rad:
                rows, q_used, repli_radical = rows_rad, q_rad, True
    total = conn.execute(f"SELECT COUNT(*) FROM series_fts WHERE series_fts MATCH ?{where_extra}",
                         (q_used, *params)).fetchone()[0]
    res = []
    for r in rows:
        item = {k: r[k] for k in ("serie", "cle", "intitule", "editions", "lien")}
        item["score"] = round(-r["rank"], 4)
        if (anc := _match_ancien(r["anciens"], termes, rads if repli_radical else ())) and normaliser(anc) != normaliser(r["intitule"]):
            item["ancien_intitule"] = anc
        res.append(item)
    out = {"total": total, "repli_or": repli_or, "resultats": res}
    if repli_radical:
        out["repli_radical"] = True
    if serie and (total == 0 or (total <= SEUIL_PEU_RESULTATS and nb_cles is not None and nb_cles <= SEUIL_PETITE_SERIE)):
        out["index_cles"] = f"/series/{serie}/cles/racine.md"
        if nb_cles is not None:
            out["nb_cles"] = nb_cles
    return out, None


def _chercher_texte_collection(conn, root, ref, collection, annee, termes, limite):
    """Plein texte intégral sur les documents d'une collection (ou préfixe), groupé par `doc-id`."""
    conds, params = ["(collection = ? OR collection LIKE ?)"], [collection, f"{collection}%"]
    if annee is not None:
        conds.append("millesime = ?")
        params.append(annee)
    where = "WHERE " + " AND ".join(conds)
    docs_total = conn.execute(f"SELECT COUNT(*) FROM docs_meta {where}", params).fetchone()[0]
    docs = conn.execute(
        f"SELECT id, collection, titre, millesime FROM docs_meta {where} "
        f"ORDER BY COALESCE(millesime, 0) DESC, id ASC LIMIT ?",
        (*params, MAX_DOCS_COLLECTION_TEXTE),
    ).fetchall()

    bruts = []
    for d in docs:
        res_doc, err = _chercher_texte_doc(root, ref, d["id"], d, termes, limite)
        if err or not res_doc or not res_doc["resultats"]:
            continue
        res_doc["millesime"] = d["millesime"]
        bruts.append(res_doc)

    et_docs = [d for d in bruts if not d["repli_or"]]
    repli_or = not et_docs and bool(bruts)
    trouves = et_docs if et_docs else bruts
    trouves.sort(key=lambda d: (-(d["millesime"] or 0), -d["resultats"][0]["score"], d["doc"]))

    total = sum(d["total"] for d in trouves)
    retenus = trouves[:limite]
    par_doc = min(limite, max(EXTRAITS_PAR_DOC, limite // len(retenus))) if retenus else 0
    documents, resultats = [], []
    for d in retenus:
        extraits = [{**r, "ancre": f"{d['doc']}#{r['bloc_id']}"} for r in d["resultats"][:par_doc]]
        documents.append({
            "doc": d["doc"], "collection": d["collection"], "titre": d["titre"],
            "millesime": d["millesime"], "total": d["total"], "repli_or": d["repli_or"],
            "resultats": extraits,
        })
        resultats.extend(extraits)
    return {
        "collection": collection, "docs_parcourus": len(docs), "docs_total": docs_total,
        "docs_trouves": len(trouves), "total": total, "repli_or": repli_or,
        "documents": documents, "resultats": resultats,
    }, None


def chercher_texte(conn, termes, doc_id="", collection="", annee=None, limite=LIMITE_DEFAUT, root=None, ref=None):
    if doc_id:
        doc_meta = conn.execute("SELECT id, collection, titre FROM docs_meta WHERE id = ?", (doc_id,)).fetchone()
        if not doc_meta:
            return None, (404, f"Document introuvable : `{doc_id}`.\n")
        return _chercher_texte_doc(root, ref, doc_id, doc_meta, termes, limite)

    if collection:
        return _chercher_texte_collection(conn, root, ref, collection, annee, termes, limite)

    conds, params = [], []
    if annee is not None:
        conds.append("d.millesime = ?")
        params.append(annee)
    where_extra = (" AND " + " AND ".join(conds)) if conds else ""

    sql = (f"SELECT d.id AS doc_id, t.bloc_id, t.titre, d.collection, d.titre AS doc_titre, t.page, "
           f"bm25(texte_fts) AS rank "
           f"FROM texte_fts t JOIN docs_meta d ON d.doc_num = t.doc_num "
           f"WHERE texte_fts MATCH ?{where_extra} "
           f"ORDER BY rank ASC, t.page ASC, t.bloc_id ASC LIMIT ?")
    rows, repli_or = _exec_fts(conn, sql, params, termes, limite)
    q_used = fts_query(termes, "OR" if repli_or else "AND")
    total = conn.execute(
        f"SELECT COUNT(*) FROM texte_fts t JOIN docs_meta d ON d.doc_num = t.doc_num "
        f"WHERE texte_fts MATCH ?{where_extra}", (q_used, *params),
    ).fetchone()[0]
    res = [
        {"doc": r["doc_id"], "collection": r["collection"], "doc_titre": r["doc_titre"],
         "bloc_id": r["bloc_id"], "titre": r["titre"], "page": r["page"],
         "score": round(-r["rank"], 4), "lien": f"/corpus/{r['collection']}/{r['doc_id']}/texte/{r['bloc_id']}.md"}
        for r in rows
    ]
    return {"total": total, "repli_or": repli_or, "resultats": res}, None


def rendre_markdown(res):
    """Formate le résultat de recherche en Markdown court et exploitable par un agent."""
    q, lignes = res["requete"], []
    if res["perimetre"] == "texte":
        tx = res["texte"]
        mode = "repli OR (aucun résultat avec tous les termes)" if tx["repli_or"] else "ET strict"
        if tx.get("doc"):
            meta = [f"Document : {tx['titre']}", f"Collection : `{tx['collection']}`", f"Mode : {mode}", f"{tx['total']} résultat(s)"]
            lignes += [f"# Recherche dans `{tx['doc']}` : `{q}`", "", " · ".join(meta), ""]
        elif "documents" in tx:
            meta = [f"Collection : `{tx['collection']}`"]
            if res.get("filtres", {}).get("annee") is not None:
                meta.append(f"Année : {res['filtres']['annee']}")
            meta += [f"Mode : {mode}", f"{tx['docs_trouves']} document(s) ({tx['docs_parcourus']} parcourus)", f"{tx['total']} résultat(s)"]
            lignes += [f"# Recherche plein texte dans `{tx['collection']}` : `{q}`", "", " · ".join(meta), ""]
            if tx["docs_parcourus"] < tx["docs_total"]:
                lignes += [f"_Seuls les {tx['docs_parcourus']} documents les plus récents sur {tx['docs_total']} ont été parcourus ; préciser `collection` ou ajouter `annee`._", ""]
            if not tx["documents"]:
                lignes.append("_Aucun passage trouvé._")
            for doc in tx["documents"]:
                infos = [str(doc["millesime"])] if doc.get("millesime") else []
                infos.append(f"{doc['total']} résultat(s)")
                lignes += [f"## `{doc['doc']}` — {doc['titre']} ({' · '.join(infos)})", ""]
                for r in doc["resultats"]:
                    lignes.append(f"- **{r['titre']}** · `{r['ancre']}` · p. {r['page']} · `{r['lien']}`")
                    if r.get("extrait"):
                        lignes.extend(f"  > {el}" for el in r["extrait"].splitlines() if el)
                lignes.append("")
            return "\n".join(lignes).rstrip() + "\n"
        else:
            lignes += [f"# Recherche plein texte : `{q}`", "", f"Mode : {mode} · {tx['total']} résultat(s)", ""]
        if not tx["resultats"]:
            lignes.append("_Aucun passage trouvé._")
        for r in tx["resultats"]:
            prefix = "" if tx.get("doc") else f"`{r['doc']}` · "
            lignes.append(f"- {prefix}**{r['titre']}** · `{r['bloc_id']}` · p. {r['page']} · `{r['lien']}`")
            if r.get("extrait"):
                lignes.extend(f"  > {el}" for el in r["extrait"].splitlines() if el)
        return "\n".join(lignes) + "\n"

    lignes += [f"# Recherche : `{q}`" if q else "# Recherche catalogue", ""]
    if res.get("repli_or"):
        lignes += ["_Repli OR utilisé (aucun résultat ne contient tous les termes)._", ""]
    if "catalogue" in res:
        cat = res["catalogue"]
        note = " (repli OR)" if cat["repli_or"] else ""
        lignes += [f"## Catalogue ({len(cat['resultats'])} / {cat['total']}{note})", ""]
        if not cat["resultats"]:
            lignes.append("_Aucun document trouvé._")
        for r in cat["resultats"]:
            infos = [f"`{r['id']}`", f"`{r['collection']}`"]
            if r.get("millesime"):
                infos.append(str(r["millesime"]))
            lignes.append(f"- **{r['titre']}** · " + " · ".join(infos + [f"`{r['lien']}`"]))
        lignes.append("")
    if "series" in res:
        ser = res["series"]
        note = " (repli OR)" if ser["repli_or"] else (" (correspondance élargie)" if ser.get("repli_radical") else "")
        lignes += [f"## Clés de séries ({len(ser['resultats'])} / {ser['total']}{note})", ""]
        if not ser["resultats"]:
            lignes.append("_Aucune clé de série trouvée._")
        for r in ser["resultats"]:
            infos = [f"`{r['serie']}`", f"`{r['cle']}`"]
            if r.get("editions"):
                infos.append(str(r["editions"]))
            lignes.append(f"- **{r['intitule']}** · " + " · ".join(infos + [f"`{r['lien']}`"]))
            if r.get("ancien_intitule"):
                lignes.append(f"  _ancien intitulé : {r['ancien_intitule']}_")
        if ser.get("index_cles"):
            nb = f" ({ser['nb_cles']} clés)" if ser.get("nb_cles") is not None else ""
            if ser["total"] == 0:
                q_enc = urllib.parse.quote_plus(q)
                lignes += [
                    "",
                    f"_Parcourir toutes les clés{nb} : `{ser['index_cles']}` · "
                    f"ou chercher dans toutes les séries : `/recherche?type=series&q={q_enc}`._",
                ]
            else:
                lignes += ["", f"_Index complet de la série{nb} : `{ser['index_cles']}`._"]
        lignes.append("")
    return "\n".join(lignes).rstrip() + "\n"


def _err(status, msg):
    return status, "text/plain; charset=utf-8", msg.encode("utf-8")


def executer_recherche(root, query_string, ref=None):
    """Point d'entrée HTTP pour `/recherche?...` -> `(status_code, content_type, body_bytes)`."""
    params = urllib.parse.parse_qs(query_string, keep_blank_values=False)
    p = lambda nom, defaut="": (params.get(nom) or [defaut])[0].strip()

    q, fmt = p("q"), p("format", "md").lower()
    if fmt not in FORMATS_VALIDES:
        return _err(400, f"Format invalide : `{fmt}` (attendu : `md` ou `json`).\n")
    limite = LIMITE_DEFAUT
    if (lim_s := p("limite")):
        try:
            limite = max(1, min(LIMITE_MAX, int(lim_s)))
        except ValueError:
            return _err(400, f"Paramètre `limite` invalide : `{lim_s}`.\n")
    doc_id, serie, collection = p("doc"), p("serie"), p("collection")
    annee = None
    if (annee_s := p("annee")):
        try:
            annee = int(annee_s)
        except ValueError:
            return _err(400, f"Paramètre `annee` invalide : `{annee_s}`.\n")
    type_param = p("type").lower()
    if type_param and type_param not in PERIMETRES_VALIDES:
        return _err(400, f"Paramètre `type` invalide : `{type_param}` (attendu : `catalogue`, `series`, `texte` ou `tout`).\n")

    if not type_param:
        perimetre = "texte" if doc_id else "series" if serie else "catalogue" if (collection or annee is not None) else "unifie"
    else:
        perimetre = "unifie" if type_param == "tout" else type_param

    termes = extraire_termes(q)
    if not termes and not (perimetre == "catalogue" and (collection or annee is not None)):
        return _err(400, _AIDE_PARAMETRES)

    filtres = {k: v for k, v in (("doc", doc_id), ("serie", serie), ("collection", collection),
                                 ("annee", annee)) if v is not None and v != ""}
    payload = {"requete": q, "termes": termes, "perimetre": perimetre, "limite": limite, "repli_or": False, "filtres": filtres}

    conn = _ouvrir_index(root, ref=ref)
    try:
        if perimetre == "texte":
            res_tx, err = chercher_texte(conn, termes, doc_id=doc_id, collection=collection, annee=annee,
                                         limite=limite, root=root, ref=ref)
            if err:
                return _err(*err)
            payload["texte"], payload["repli_or"] = res_tx, res_tx["repli_or"]
        else:
            if perimetre in ("catalogue", "unifie"):
                res_cat = chercher_catalogue(conn, termes, collection=collection, annee=annee, limite=limite)
                payload["catalogue"] = res_cat
                payload["repli_or"] = payload["repli_or"] or res_cat["repli_or"]
            if perimetre in ("series", "unifie"):
                res_ser, err = chercher_series(conn, termes, serie=serie or None, limite=limite)
                if err:
                    return _err(*err)
                payload["series"] = res_ser
                payload["repli_or"] = payload["repli_or"] or res_ser["repli_or"]
    finally:
        conn.close()

    if fmt == "json":
        return 200, "application/json; charset=utf-8", (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return 200, "text/plain; charset=utf-8", rendre_markdown(payload).encode("utf-8")
