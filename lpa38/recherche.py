"""Endpoint HTTP `/recherche` unifié (catalogue, clés de séries et plein texte intra-document).

Insensible à la casse et aux accents (`NFKD`), tolérant aux requêtes multi-mots (ET strict d'abord,
puis repli OR pondéré). Partage le même contrat que `worker/index.js`.
"""

import json
import os
import re
import unicodedata
import urllib.parse

LIMITE_DEFAUT, LIMITE_MAX = 10, 50
PERIMETRES_VALIDES = frozenset({"catalogue", "series", "texte", "tout"})
FORMATS_VALIDES = frozenset({"md", "json"})

_MOT_RE = re.compile(r"[a-z0-9]+")
_PAGE_HTML_RE = re.compile(r"<!--\s*page\s+\d+\s*-->")
_PAGE_ID_RE = re.compile(r"^p(\d{3})-")
_AVERTISSEMENT_BRUT = (
    "> **Avertissement :** ce document est en statut `brut` (au moins un contrôle dépasse son seuil ; "
    "voir `document.json`). Vérifier les valeurs critiques sur le PDF source."
)
_AIDE_PARAMETRES = (
    "Paramètre `q` requis (sauf recherche catalogue avec filtre `collection`, `statut` ou `annee`).\n"
    "Exemples : `/recherche?q=allegements+generaux`, `/recherche?serie=indicateurs-performance&q=P157`, "
    "`/recherche?doc=<doc-id>&q=...`, `&type=catalogue|series|texte`, `&statut=conforme,admis`, "
    "`&limite=10`, `&format=json`.\n"
)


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


def _score_champs(termes, champs, exact_val=None, requete_norm=""):
    """Calcule `(nb_termes_trouves, score)` sur une liste de `(texte_norm, poids)`."""
    if not termes:
        return 0, 0.0
    trouves, score = set(), 0.0
    for texte_norm, poids in champs:
        if not texte_norm:
            continue
        mots = set(_MOT_RE.findall(texte_norm))
        for t in termes:
            if t in mots:
                trouves.add(t)
                score += poids * 2.0
            elif t in texte_norm:
                trouves.add(t)
                score += poids
    if exact_val and requete_norm:
        if exact_val == requete_norm:
            score += 20.0
        elif requete_norm in exact_val:
            score += 6.0
    return len(trouves), score


def _filtrer_et_ou_or(candidats, n_termes):
    """Priorité aux correspondances ET strict ; repli OR pondéré si 0 résultat en ET strict."""
    if n_termes == 0:
        return candidats, False
    et = [c for c in candidats if c["termes_trouves"] == n_termes]
    if et:
        return et, False
    if n_termes > 1:
        ou = [c for c in candidats if c["termes_trouves"] > 0]
        if ou:
            return ou, True
    return [], False


def _resoudre_chemin(root, ref, rel):
    for base in (root, ref):
        if base and os.path.exists(p := os.path.join(base, rel)):
            return p
    return None


def _lire_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _charger_catalogue(root):
    p = os.path.join(root, "catalogue.json")
    return (_lire_json(p).get("documents") or []) if os.path.isfile(p) else []


def _lister_series(root, ref=None):
    noms = set()
    for base in (root, ref):
        sroot = base and os.path.join(base, "series")
        if sroot and os.path.isdir(sroot):
            noms.update(n for n in os.listdir(sroot) if os.path.isfile(os.path.join(sroot, n, "serie.json")))
    return sorted(noms)


def _plage_editions_serie(serie_data):
    eds = serie_data.get("editions")
    if not isinstance(eds, list) or not eds:
        return None
    millesimes = [e["millesime"] for e in eds if isinstance(e, dict) and isinstance(e.get("millesime"), int)]
    if not millesimes:
        return f"{len(eds)} édition{'s' if len(eds) > 1 else ''}"
    lo, hi = min(millesimes), max(millesimes)
    return f"{lo}–{hi}" if lo != hi else str(lo)


def chercher_catalogue(root, termes, requete_norm="", statuts=None, collection=None, annee=None, limite=LIMITE_DEFAUT):
    """Recherche dans `catalogue.json` avec filtres optionnels `statut`, `collection`, `annee`."""
    statuts_set = {s.lower() for s in statuts} if statuts else None
    col_norm = collection.strip("/").lower() if collection else None
    candidats = []
    for d in _charger_catalogue(root):
        if statuts_set and (d.get("statut") or "").lower() not in statuts_set:
            continue
        col = d.get("collection") or ""
        if col_norm and col.lower() != col_norm and not col.lower().startswith(col_norm + "/"):
            continue
        if annee is not None and d.get("millesime") != annee:
            continue
        doc_id = d.get("id") or ""
        id_norm = normaliser(doc_id)
        if termes:
            champs = [
                (id_norm, 5.0), (normaliser(d.get("titre")), 4.0), (normaliser(d.get("sous_titre")), 2.0),
                (normaliser(col), 2.0), (normaliser(d.get("emetteur")), 1.0), (str(d.get("millesime") or ""), 1.0),
            ]
            n_trouves, score = _score_champs(termes, champs, exact_val=id_norm, requete_norm=requete_norm)
            if n_trouves == 0:
                continue
        else:
            n_trouves, score = 0, 0.0
        candidats.append({
            "id": doc_id, "collection": col, "titre": d.get("titre") or doc_id,
            "sous_titre": d.get("sous_titre") or None, "emetteur": d.get("emetteur") or None,
            "millesime": d.get("millesime"), "statut": d.get("statut") or None,
            "score": round(score, 2), "termes_trouves": n_trouves,
            "lien": f"/corpus/{col}/{doc_id}/sommaire/racine.md",
        })
    retenus, repli_or = _filtrer_et_ou_or(candidats, len(termes))
    retenus.sort(key=lambda r: (-r["termes_trouves"], -r["score"], -(r["millesime"] or 0), r["id"]))
    return {"total": len(retenus), "repli_or": repli_or, "resultats": retenus[:limite]}


def chercher_series(root, termes, requete_norm="", serie=None, limite=LIMITE_DEFAUT, ref=None):
    """Recherche dans les clés de séries (`series/*/serie.json`)."""
    dispos = _lister_series(root, ref)
    if serie and serie not in dispos:
        liste = ", ".join(dispos) if dispos else "aucune"
        return None, (404, f"Série introuvable : `{serie}`. Séries disponibles : {liste}.\n")
    cibles = [serie] if serie else dispos
    candidats = []
    for nom in cibles:
        p = _resoudre_chemin(root, ref, os.path.join("series", nom, "serie.json"))
        if not p:
            continue
        data = _lire_json(p)
        editions_serie = _plage_editions_serie(data)
        for ent in data.get("cles") or ():
            cle = ent.get("cle") or ""
            intitule = ent.get("intitule") or cle
            anciens = ent.get("anciens") or ent.get("anciens_intitules") or []
            cle_norm, int_norm = normaliser(cle), normaliser(intitule)
            champs = [(cle_norm, 5.0), (int_norm, 4.0)]
            meilleur_ancien, score_anc_max = None, 0.0
            for anc in anciens:
                anc_norm = normaliser(anc)
                champs.append((anc_norm, 2.0))
                nt_a, sc_a = _score_champs(termes, [(anc_norm, 2.0)])
                if nt_a > 0 and sc_a > score_anc_max:
                    meilleur_ancien, score_anc_max = anc, sc_a
            n_trouves, score = _score_champs(termes, champs, exact_val=cle_norm, requete_norm=requete_norm)
            if n_trouves == 0:
                continue
            nt_base, _ = _score_champs(termes, [(cle_norm, 5.0), (int_norm, 4.0)])
            cle_enc = urllib.parse.quote(cle, safe="-_.~")
            candidats.append({
                "serie": nom, "cle": cle, "intitule": intitule,
                "ancien_intitule": meilleur_ancien if (meilleur_ancien and nt_base < n_trouves) else None,
                "editions": ent.get("editions") or editions_serie,
                "score": round(score, 2), "termes_trouves": n_trouves,
                "lien": f"/series/{nom}/resume/{cle_enc}.md",
            })
    retenus, repli_or = _filtrer_et_ou_or(candidats, len(termes))
    retenus.sort(key=lambda r: (-r["termes_trouves"], -r["score"], r["serie"], r["cle"]))
    return {"total": len(retenus), "repli_or": repli_or, "resultats": retenus[:limite]}, None


def _construire_extrait(texte, termes, max_chars=240):
    """Extrait court (~2 lignes) centré sur la ligne la plus pertinente."""
    lignes = [" ".join(l.split()) for l in _PAGE_HTML_RE.sub("", texte).splitlines()]
    lignes = [l for l in lignes if l and l != "---"]
    if not lignes:
        return ""
    meilleur_i = max(range(len(lignes)), key=lambda i: sum(1 for t in termes if t in normaliser(lignes[i])))
    choisies = lignes[meilleur_i : meilleur_i + 2]
    if len(choisies) == 1 and meilleur_i > 0:
        choisies = [lignes[meilleur_i - 1], choisies[0]]
    extrait = "\n".join(choisies)
    return (extrait[: max_chars - 1].rstrip() + "…") if len(extrait) > max_chars else extrait


def _trouver_doc(root, ref, doc_id):
    """Retourne `(doc_dir, collection, titre, statut)` ou `None`."""
    for d in _charger_catalogue(root):
        if d.get("id") == doc_id:
            col = d.get("collection") or ""
            doc_dir = _resoudre_chemin(root, ref, os.path.join("corpus", col, doc_id))
            if doc_dir and os.path.isdir(doc_dir):
                return doc_dir, col, d.get("titre") or doc_id, d.get("statut")
    for base in (root, ref):
        croot = base and os.path.join(base, "corpus")
        if not (croot and os.path.isdir(croot)):
            continue
        for cur, dirs, _ in os.walk(croot):
            if doc_id in dirs:
                cand = os.path.join(cur, doc_id)
                if any(os.path.isfile(os.path.join(cand, fn)) for fn in ("document.json", "texte.md", "blocs.jsonl")):
                    return cand, os.path.relpath(cur, croot).replace(os.sep, "/"), doc_id, None
    return None


def _lire_tranches_texte(doc_dir):
    """Retourne `(tranches, statut_vues, titre_vues)` avec `tranches = [(bloc_id, titre, page, texte)]`."""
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
        return tranches, vues.get("statut"), vues.get("titre")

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
        return tranches, None, plan.get("titre")

    blocs_path = os.path.join(doc_dir, "blocs.jsonl")
    if not os.path.isfile(blocs_path):
        return [], None, None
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
    return [(bid, groupes[bid][0], groupes[bid][1], "\n".join(groupes[bid][2])) for bid in ordre], None, None


def chercher_texte(root, doc_id, termes, requete_norm="", limite=LIMITE_DEFAUT, ref=None):
    """Recherche plein texte intra-document (`&doc=<doc-id>&q=...`)."""
    trouve = _trouver_doc(root, ref, doc_id)
    if not trouve:
        return None, (404, f"Document introuvable : `{doc_id}`.\n")
    doc_dir, col, titre, statut = trouve
    tranches, statut_vues, titre_vues = _lire_tranches_texte(doc_dir)
    if not statut and os.path.isfile(dj := os.path.join(doc_dir, "document.json")):
        meta = _lire_json(dj)
        statut = (meta.get("verification") or {}).get("statut")
        titre = meta.get("titre") or titre
    statut, titre = statut or statut_vues, titre_vues or titre

    candidats = []
    for bid, sec_titre, page, corps in tranches:
        n_trouves, score = _score_champs(
            termes, [(normaliser(sec_titre), 4.0), (normaliser(corps), 1.0)],
            exact_val=normaliser(bid), requete_norm=requete_norm,
        )
        if n_trouves == 0:
            continue
        candidats.append({
            "bloc_id": bid, "titre": sec_titre, "page": page,
            "extrait": _construire_extrait(corps, termes),
            "score": round(score, 2), "termes_trouves": n_trouves,
            "lien": f"/corpus/{col}/{doc_id}/texte/{bid}.md",
        })
    retenus, repli_or = _filtrer_et_ou_or(candidats, len(termes))
    retenus.sort(key=lambda r: (-r["termes_trouves"], -r["score"], r["page"], r["bloc_id"]))
    return {
        "doc": doc_id, "collection": col, "titre": titre, "statut": statut,
        "avertissement_brut": statut == "brut", "total": len(retenus),
        "repli_or": repli_or, "resultats": retenus[:limite],
    }, None


def rendre_markdown(res):
    """Formate le résultat de recherche en Markdown court et exploitable par un agent."""
    q, lignes = res["requete"], []
    if res["perimetre"] == "texte":
        tx = res["texte"]
        mode = "repli OR (aucun résultat avec tous les termes)" if tx["repli_or"] else "ET strict"
        meta = [f"Document : {tx['titre']}", f"Collection : `{tx['collection']}`"]
        if tx.get("statut"):
            meta.append(f"Statut : `{tx['statut']}`")
        meta += [f"Mode : {mode}", f"{tx['total']} résultat(s)"]
        lignes += [f"# Recherche dans `{tx['doc']}` : `{q}`", "", " · ".join(meta), ""]
        if tx.get("avertissement_brut"):
            lignes += [_AVERTISSEMENT_BRUT, ""]
        if not tx["resultats"]:
            lignes.append("_Aucun passage trouvé._")
        for r in tx["resultats"]:
            lignes.append(f"- **{r['titre']}** · `{r['bloc_id']}` · p. {r['page']} · `{r['lien']}`")
            lignes.extend(f"  > {el}" for el in (r.get("extrait") or "").splitlines() if el)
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
            if r.get("statut"):
                infos.append(f"statut : `{r['statut']}`")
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
    statuts = [s.strip() for s in p("statut").split(",") if s.strip()] or None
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
        perimetre = "texte" if doc_id else "series" if serie else "catalogue" if (collection or statuts or annee is not None) else "unifie"
    else:
        perimetre = "unifie" if type_param == "tout" else type_param

    termes, requete_norm = extraire_termes(q), normaliser(q).strip()
    if perimetre == "texte" and not doc_id:
        return _err(400, "Paramètre `doc` requis pour `type=texte`.\n")
    if not termes and not (perimetre == "catalogue" and (collection or statuts or annee is not None)):
        return _err(400, _AIDE_PARAMETRES)

    filtres = {k: v for k, v in (("doc", doc_id), ("serie", serie), ("collection", collection),
                                 ("statut", statuts), ("annee", annee)) if v is not None and v != ""}
    payload = {"requete": q, "termes": termes, "perimetre": perimetre, "limite": limite, "repli_or": False, "filtres": filtres}

    if perimetre == "texte":
        res_tx, err = chercher_texte(root, doc_id, termes, requete_norm, limite=limite, ref=ref)
        if err:
            return _err(*err)
        payload["texte"], payload["repli_or"] = res_tx, res_tx["repli_or"]
    else:
        if perimetre in ("catalogue", "unifie"):
            res_cat = chercher_catalogue(root, termes, requete_norm, statuts=statuts, collection=collection, annee=annee, limite=limite)
            payload["catalogue"] = res_cat
            payload["repli_or"] = payload["repli_or"] or res_cat["repli_or"]
        if perimetre in ("series", "unifie"):
            res_ser, err = chercher_series(root, termes, requete_norm, serie=serie or None, limite=limite, ref=ref)
            if err:
                return _err(*err)
            payload["series"] = res_ser
            payload["repli_or"] = payload["repli_or"] or res_ser["repli_or"]

    if fmt == "json":
        return 200, "application/json; charset=utf-8", (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return 200, "text/plain; charset=utf-8", rendre_markdown(payload).encode("utf-8")
