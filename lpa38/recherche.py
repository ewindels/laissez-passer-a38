"""Endpoint HTTP `/recherche` unifié, adossé à SQLite FTS5 (BM25) en local et Cloudflare D1 FTS5 en prod.

Un seul schéma FTS5 (`SCHEMA_SQL`, `unicode61 remove_diacritics 2`) indexe trois périmètres :
- `catalogue_fts` : documents publiés du catalogue ;
- `series_fts` (+ `series_meta`) : clés, intitulés courants et anciens intitulés de toutes les séries ;
- `texte_fts` : sections et tableaux de tous les documents (plein texte intra-document et inter-documents).

En local (`lpa38 servir`), l'index vit dans `.cache/recherche.sqlite` (construit par `indexer()`, ou à la
demande au premier appel). Pour Cloudflare D1, `exporter_d1()` écrit le fichier SQL à importer.
"""

import json
import os
import re
import sqlite3
import time
import unicodedata
import urllib.parse

LIMITE_DEFAUT, LIMITE_MAX = 10, 50
PERIMETRES_VALIDES = frozenset({"catalogue", "series", "texte", "tout"})
FORMATS_VALIDES = frozenset({"md", "json"})
INDEX_REL = os.path.join(".cache", "recherche.sqlite")

_MOT_RE = re.compile(r"[a-z0-9]+")
_PAGE_ID_RE = re.compile(r"^p(\d{3})-")
_CLES_ED_RE = re.compile(r"`([^`]+)`\s*·\s*(\d{4}(?:–\d{4})?)")
_AIDE_PARAMETRES = (
    "Paramètre `q` requis (sauf recherche catalogue avec filtre `collection` ou `annee`).\n"
    "Exemples : `/recherche?q=allegements+generaux`, `/recherche?serie=indicateurs-performance&q=P157`, "
    "`/recherche?doc=<doc-id>&q=...`, `/recherche?type=texte&q=...`, "
    "`&type=catalogue|series|texte|tout`, `&limite=10`, `&format=json`.\n"
)

SCHEMA_SQL = """
DROP TABLE IF EXISTS catalogue_fts;
DROP TABLE IF EXISTS series_fts;
DROP TABLE IF EXISTS series_meta;
DROP TABLE IF EXISTS texte_fts;

CREATE VIRTUAL TABLE catalogue_fts USING fts5(
  id, collection, titre, sous_titre, emetteur,
  millesime UNINDEXED, type UNINDEXED, lien UNINDEXED,
  tokenize='unicode61 remove_diacritics 2'
);

CREATE TABLE series_meta (
  serie TEXT PRIMARY KEY,
  domaine TEXT,
  nb_cles INTEGER
);

CREATE VIRTUAL TABLE series_fts USING fts5(
  cle, intitule, anciens, serie,
  editions UNINDEXED, lien UNINDEXED,
  tokenize='unicode61 remove_diacritics 2'
);

CREATE VIRTUAL TABLE texte_fts USING fts5(
  titre, corps, doc_id, bloc_id,
  collection UNINDEXED, doc_titre UNINDEXED, millesime UNINDEXED, page UNINDEXED, lien UNINDEXED,
  tokenize='unicode61 remove_diacritics 2'
);
"""


def normaliser(texte):
    """Normalise en minuscules sans accents ni ligatures œ/æ (`NFKD`)."""
    if not texte:
        return ""
    s = "".join(c for c in unicodedata.normalize("NFKD", str(texte)) if unicodedata.category(c) != "Mn")
    return s.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae").replace("Æ", "ae").lower()


def extraire_termes(requete):
    """Découpe une requête en termes alphanumériques normalisés, dédupliqués dans l'ordre."""
    vus, out = set(), []
    for m in _MOT_RE.finditer(normaliser(requete)):
        t = m.group(0)
        if t not in vus:
            vus.add(t)
            out.append(t)
    return out


def _fts_query(termes, operateur="AND"):
    """Requête FTS5 sécurisée à partir de termes `[a-z0-9]+` (préfixe `*`, ET strict ou repli OR)."""
    if not termes:
        return ""
    sep = " OR " if operateur == "OR" else " "
    return sep.join(f"{t}*" for t in termes)


def _lire_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _resoudre(root, ref, rel):
    for base in (root, ref):
        if base and os.path.exists(p := os.path.join(base, rel)):
            return p
    return None


def _charger_catalogue(root, ref=None):
    p = os.path.join(root, "catalogue.json")
    if not os.path.isfile(p):
        return []
    raw = _lire_json(p)
    docs = raw.get("documents", raw) if isinstance(raw, dict) else raw
    out = []
    for d in docs:
        col, did = d.get("collection"), d.get("id")
        if not (col and did):
            continue
        if _resoudre(root, ref, os.path.join("corpus", col, did, "document.json")):
            out.append(d)
    return out


def _editions_cles(root, ref, serie):
    """Période d'éditions (`2020–2026`) par clé, lue dans `series/<serie>/cles.md` si présent."""
    p = _resoudre(root, ref, os.path.join("series", serie, "cles.md"))
    if not p:
        return {}
    out = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            if (m := _CLES_ED_RE.search(line)):
                out[m.group(1)] = m.group(2)
    return out


def _lire_tranches_texte(doc_dir):
    """Liste de `(bloc_id, titre, page, corps)` d'un document construit, plus son titre."""
    md_path = os.path.join(doc_dir, "texte.md")
    vues_path = os.path.join(doc_dir, "texte.vues.json")
    oct_path = os.path.join(doc_dir, "texte.octets.json")
    plan_path = os.path.join(doc_dir, "plan.json")

    if os.path.isfile(md_path) and os.path.isfile(vues_path):
        with open(md_path, "rb") as f:
            md_bytes = f.read()
        vues = _lire_json(vues_path)
        tranches = [
            (bid, info.get("titre") or bid, info.get("page") or 1,
             md_bytes[slice(*(info.get("chapeau") or info["octets"]))].decode("utf-8", errors="replace"))
            for bid, info in (vues.get("blocs") or {}).items()
        ]
        return tranches, vues.get("titre")

    if os.path.isfile(md_path) and os.path.isfile(oct_path):
        with open(md_path, "rb") as f:
            md_bytes = f.read()
        octets = _lire_json(oct_path)
        plan = _lire_json(plan_path) if os.path.isfile(plan_path) else {}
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


def indexer(root, ref=None, dest=None, avec_texte=True):
    """Construit l'index SQLite FTS5 (`catalogue_fts`, `series_fts`, `texte_fts`) dans `dest` (défaut :
    `<root>/.cache/recherche.sqlite`), de façon atomique. Rend `(dest, stats)`."""
    t0 = time.time()
    dest = dest or os.path.join(root, INDEX_REL)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = f"{dest}.{os.getpid()}.tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    conn = sqlite3.connect(tmp)
    try:
        conn.executescript(SCHEMA_SQL)
        docs = _charger_catalogue(root, ref)
        cat_rows = [
            (d["id"], d["collection"], d.get("titre") or d["id"], d.get("sous_titre") or "",
             d.get("emetteur") or "", d.get("millesime"), d.get("type") or "",
             f"/corpus/{d['collection']}/{d['id']}/sommaire/racine.md")
            for d in docs
        ]
        conn.executemany("INSERT INTO catalogue_fts VALUES (?,?,?,?,?,?,?,?)", cat_rows)

        n_ser = 0
        sdirs = set()
        for base in (root, ref):
            sd = os.path.join(base, "series") if base else ""
            if sd and os.path.isdir(sd):
                sdirs.update(d for d in os.listdir(sd) if os.path.isfile(os.path.join(sd, d, "serie.json")))
        for serie in sorted(sdirs):
            sp = _resoudre(root, ref, os.path.join("series", serie, "serie.json"))
            if not sp:
                continue
            s = _lire_json(sp)
            eds = _editions_cles(root, ref, serie)
            mils = sorted({e["millesime"] for e in (s.get("editions") or ()) if isinstance(e, dict) and e.get("millesime")})
            ed_defaut = f"{mils[0]}–{mils[-1]}" if len(mils) >= 2 else (str(mils[0]) if mils else "")
            cles = s.get("cles") or []
            conn.execute("INSERT INTO series_meta VALUES (?,?,?)", (serie, s.get("domaine"), len(cles)))
            rows = [
                (c["cle"], c.get("intitule") or c["cle"], " | ".join(c.get("anciens") or ()), serie,
                 eds.get(c["cle"], ed_defaut), f"/series/{serie}/resume/{urllib.parse.quote(c['cle'], safe='')}.md")
                for c in cles if c.get("cle")
            ]
            conn.executemany("INSERT INTO series_fts VALUES (?,?,?,?,?,?)", rows)
            n_ser += len(rows)

        n_tx = 0
        if avec_texte:
            tx_batch = []
            for d in docs:
                col, did = d["collection"], d["id"]
                doc_dir = _resoudre(root, ref, os.path.join("corpus", col, did))
                if not doc_dir:
                    continue
                tranches, titre_vues = _lire_tranches_texte(doc_dir)
                doc_titre = titre_vues or d.get("titre") or did
                mil = d.get("millesime")
                for bid, sec_titre, page, corps in tranches:
                    if not (sec_titre or corps):
                        continue
                    tx_batch.append((sec_titre, corps, did, bid, col, doc_titre, mil, page,
                                     f"/corpus/{col}/{did}/texte/{bid}.md"))
                if len(tx_batch) >= 2000:
                    conn.executemany("INSERT INTO texte_fts VALUES (?,?,?,?,?,?,?,?,?)", tx_batch)
                    n_tx += len(tx_batch)
                    tx_batch.clear()
            if tx_batch:
                conn.executemany("INSERT INTO texte_fts VALUES (?,?,?,?,?,?,?,?,?)", tx_batch)
                n_tx += len(tx_batch)

        conn.commit()
    finally:
        conn.close()
    os.replace(tmp, dest)
    return dest, {"catalogue": len(cat_rows), "series": n_ser, "texte": n_tx, "duree": round(time.time() - t0, 2)}


def exporter_d1(sqlite_path, sql_path):
    """Exporte `sqlite_path` en script SQL (schéma + `INSERT`) importable dans Cloudflare D1."""
    conn = sqlite3.connect(sqlite_path)
    try:
        with open(sql_path, "w", encoding="utf-8") as f:
            f.write(SCHEMA_SQL.strip() + "\n")
            for table in ("catalogue_fts", "series_meta", "series_fts", "texte_fts"):
                for row in conn.execute(f"SELECT * FROM {table}"):
                    vals = ",".join("NULL" if v is None else str(v) if isinstance(v, (int, float))
                                    else "'" + str(v).replace("'", "''") + "'" for v in row)
                    f.write(f"INSERT INTO {table} VALUES ({vals});\n")
    finally:
        conn.close()
    return sql_path


def _ouvrir_index(root, ref=None):
    p = os.path.join(root, INDEX_REL)
    if not os.path.isfile(p):
        indexer(root, ref=ref, dest=p)
    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _exec_fts(conn, sql, params, termes, limite):
    """Exécute `sql` avec `MATCH ?` en ET strict, puis repli OR si 0 résultat et > 1 terme."""
    q_and = _fts_query(termes, "AND")
    rows = conn.execute(sql, (q_and, *params, limite)).fetchall()
    if rows or len(termes) <= 1:
        return rows, False
    q_or = _fts_query(termes, "OR")
    rows_or = conn.execute(sql, (q_or, *params, limite)).fetchall()
    return rows_or, bool(rows_or)


def _match_ancien(anciens_str, termes):
    if not anciens_str:
        return None
    for a in anciens_str.split(" | "):
        an = normaliser(a)
        if any(t in an for t in termes):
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
    q_used = _fts_query(termes, "OR" if repli_or else "AND")
    total = conn.execute(f"SELECT COUNT(*) FROM catalogue_fts WHERE catalogue_fts MATCH ?{where_extra}",
                         (q_used, *params)).fetchone()[0]
    res = [
        {**{k: r[k] for k in ("id", "collection", "titre", "emetteur", "millesime", "type", "lien")},
         "score": round(-r["rank"], 4)}
        for r in rows
    ]
    return {"total": total, "repli_or": repli_or, "resultats": res}


def chercher_series(conn, termes, serie=None, limite=LIMITE_DEFAUT):
    if serie:
        connues = [r[0] for r in conn.execute("SELECT serie FROM series_meta ORDER BY serie").fetchall()]
        if serie not in connues:
            return None, (404, f"Série inconnue : `{serie}` (connues : {', '.join(connues) or 'aucune'}).\n")
    where_extra = " AND serie = ?" if serie else ""
    params = [serie] if serie else []
    sql = (f"SELECT cle, intitule, anciens, serie, editions, lien, "
           f"bm25(series_fts, 5.0, 4.0, 2.5, 1.0) AS rank "
           f"FROM series_fts WHERE series_fts MATCH ?{where_extra} "
           f"ORDER BY rank ASC, cle ASC LIMIT ?")
    rows, repli_or = _exec_fts(conn, sql, params, termes, limite)
    q_used = _fts_query(termes, "OR" if repli_or else "AND")
    total = conn.execute(f"SELECT COUNT(*) FROM series_fts WHERE series_fts MATCH ?{where_extra}",
                         (q_used, *params)).fetchone()[0]
    res = []
    for r in rows:
        item = {k: r[k] for k in ("serie", "cle", "intitule", "editions", "lien")}
        item["score"] = round(-r["rank"], 4)
        if (anc := _match_ancien(r["anciens"], termes)) and normaliser(anc) != normaliser(r["intitule"]):
            item["ancien_intitule"] = anc
        res.append(item)
    return {"total": total, "repli_or": repli_or, "resultats": res}, None


def chercher_texte(conn, termes, doc_id="", collection="", annee=None, limite=LIMITE_DEFAUT):
    doc_meta = None
    conds, params = [], []
    if doc_id:
        doc_meta = conn.execute("SELECT id, collection, titre FROM catalogue_fts WHERE id = ?", (doc_id,)).fetchone()
        if not doc_meta:
            return None, (404, f"Document introuvable : `{doc_id}`.\n")
        conds.append("doc_id = ?")
        params.append(doc_id)
    if collection:
        conds.append("(collection = ? OR collection LIKE ?)")
        params += [collection, f"{collection}%"]
    if annee is not None:
        conds.append("millesime = ?")
        params.append(annee)
    where_extra = (" AND " + " AND ".join(conds)) if conds else ""

    sql = (f"SELECT doc_id, bloc_id, titre, collection, doc_titre, page, lien, "
           f"snippet(texte_fts, 1, '', '', '…', 32) AS extrait, "
           f"bm25(texte_fts, 4.0, 1.0, 0.5, 0.5) AS rank "
           f"FROM texte_fts WHERE texte_fts MATCH ?{where_extra} "
           f"ORDER BY rank ASC, page ASC, bloc_id ASC LIMIT ?")
    rows, repli_or = _exec_fts(conn, sql, params, termes, limite)
    q_used = _fts_query(termes, "OR" if repli_or else "AND")
    total = conn.execute(f"SELECT COUNT(*) FROM texte_fts WHERE texte_fts MATCH ?{where_extra}",
                         (q_used, *params)).fetchone()[0]
    res = [
        {"doc": r["doc_id"], "collection": r["collection"], "bloc_id": r["bloc_id"], "titre": r["titre"],
         "page": r["page"], "extrait": " ".join((r["extrait"] or "").split())[:260],
         "score": round(-r["rank"], 4), "lien": r["lien"]}
        for r in rows
    ]
    out = {"total": total, "repli_or": repli_or, "resultats": res}
    if doc_meta:
        out.update({"doc": doc_meta["id"], "collection": doc_meta["collection"], "titre": doc_meta["titre"]})
    return out, None


def rendre_markdown(res):
    """Formate le résultat de recherche en Markdown court et exploitable par un agent."""
    q, lignes = res["requete"], []
    if res["perimetre"] == "texte":
        tx = res["texte"]
        mode = "repli OR (aucun résultat avec tous les termes)" if tx["repli_or"] else "ET strict"
        if tx.get("doc"):
            meta = [f"Document : {tx['titre']}", f"Collection : `{tx['collection']}`", f"Mode : {mode}", f"{tx['total']} résultat(s)"]
            lignes += [f"# Recherche dans `{tx['doc']}` : `{q}`", "", " · ".join(meta), ""]
        else:
            lignes += [f"# Recherche plein texte : `{q}`", "", f"Mode : {mode} · {tx['total']} résultat(s)", ""]
        if not tx["resultats"]:
            lignes.append("_Aucun passage trouvé._")
        for r in tx["resultats"]:
            prefix = "" if tx.get("doc") else f"`{r['doc']}` · "
            lignes.append(f"- {prefix}**{r['titre']}** · `{r['bloc_id']}` · p. {r['page']} · `{r['lien']}`")
            if r.get("extrait"):
                lignes.append(f"  > {r['extrait']}")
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
        note = " (repli OR)" if ser["repli_or"] else ""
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
            res_tx, err = chercher_texte(conn, termes, doc_id=doc_id, collection=collection, annee=annee, limite=limite)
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
