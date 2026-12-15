"""Nœud vérification d'un document : contrôles, signalements et statut, calculés sur sa sortie de `corpus/`.

Il ne lit que ce que la production a publié (`blocs.jsonl`, les tableaux, `enregistrements.jsonl`,
`document.json`, et ce qu'elle a mesuré dans `controles.json`), les signalements et, pour `frontieres`, les
lignes du PDF. Il écrit le verdict : `controles.json`, `verification` dans `document.json`, l'en-tête de
`texte.md` (et les octets de `plan.json` qui en dépendent). Un changement des contrôles ou des signalements
ne rejoue que lui.
"""

import json
import os

import pymupdf

from . import admission, cache, collection, controles, depot, signalements, sortie, tableur
from .markdown import reecrire_entete
from .parseur import source


def lire(out):
    """Blocs (avec leurs tableaux) et enregistrements tels que publiés dans `out`."""
    with open(os.path.join(out, "blocs.jsonl")) as f:
        blocks = [json.loads(l) for l in f]
    tables = sortie.load_tables(out)
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"] = tables[b["id"]]
    rp = os.path.join(out, "enregistrements.jsonl")
    records = []
    if os.path.exists(rp):
        with open(rp) as f:
            records = [json.loads(l) for l in f]
    return blocks, records


def calculs_internes(tables):
    """Les calculs de chaque bloc tableau sous la forme de `totaux.calculs`, depuis leur forme publiée
    (`totaux.calculs_publies`). Seules les colonnes vérifiables (`verifiees`) y restent : `min` n'est pas
    publié, et `totaux.retombe` n'en a plus besoin quand la colonne est vérifiable."""
    rang = {b["id"]: k for k, b in enumerate(tables)}

    def terme(k, t):
        if isinstance(t, int):
            return (k, t)
        if "tableau" in t:
            return (rang[t["tableau"]], t["rangee"])
        if t.get("signe") == -1:
            return (k, t["rangee"], "-")
        return (k, t["rangee"], "etendue-large" if t["etendue"] == "large" else "etendue")

    for k, b in enumerate(tables):
        b["calculs"] = [{"table": k, "rangee": c["rangee"], "termes": [terme(k, t) for t in c["termes"]],
                         "colonnes": c["verifiees"], "lecture": c["lecture"], "min": 0,
                         **({"diviseur": c["diviseur"]} if c.get("diviseur") else {})}
                        for c in b["tableau"].get("calculs", ())]


def lignes_pdf(entry, root):
    """Les lignes du PDF par page (contrôle `frontieres`) : celles du cache d'extraction, sinon relues."""
    src = depot.source_path(root, entry["fichier_local"])
    if tableur.est_tableur(src):
        return {}  # un tableur n'a pas de lignes : une cellule n'est jamais coupée entre deux blocs
    parser = collection.get(entry.get("parseur"))
    if not os.environ.get("LPA38_SANS_CACHE"):
        cached = cache.charger_extraction(cache.chemin_extraction(root, depot.sha256(src), entry, parser))
        if cached is not None and "lignes" in cached[0]:
            return cached[0]["lignes"]
    with pymupdf.open(src) as doc:
        source.redresser(doc)
        return {i + 1: [(*l["bbox"], l["text"]) for l in source.page_lines(p) if not l["vertical"]]
                for i, p in enumerate(doc)}


def avertissements_localises(blocks, coverage, tot_ecarts, entetes_defauts):
    """Construit `(par_tableau, par_page)` des bandeaux `⚠` localisés pour `texte/<bloc-id>.md`.

    - `totaux-tableaux` (écarts non reconnus) et `en-tete-tableaux` : rattachés au `tableau_id` ;
    - `couverture-texte` (< 98 % sur une page) : rattaché au numéro de `page`.
    """
    pages_tab = {b["id"]: b["page"] for b in blocks if b["type"] == "tableau"}
    par_tableau = {}
    par_tot = {}
    for e in tot_ecarts:
        if not e.get("reconnu"):
            par_tot.setdefault(e["tableau"], []).append(e)
    for tid, es in par_tot.items():
        e = es[0]
        p = pages_tab.get(tid, "?")
        somme_s = f"{e['somme']:g}"
        detail = (f"ligne {e['ligne']} col. {e['colonne']} : {e['total']} imprimé, {somme_s} calculé"
                  if len(es) == 1 else
                  f"{len(es)} écarts, dont ligne {e['ligne']} col. {e['colonne']} : {e['total']} imprimé, {somme_s} calculé")
        par_tableau.setdefault(tid, []).append(
            f"⚠ Tableau {tid} : écart de total détecté ({detail}) — vérifier sur le PDF source (p. {p})."
        )
    for tid in entetes_defauts:
        p = pages_tab.get(tid, "?")
        par_tableau.setdefault(tid, []).append(
            f"⚠ Tableau {tid} : en-tête probablement lu dans une rangée de données — vérifier sur le PDF source (p. {p})."
        )
    par_page = {}
    for c in coverage:
        if c.get("caracteres") and c["manquants"] / c["caracteres"] > 0.02:
            par_page[c["page"]] = (
                f"⚠ Page {c['page']} : {c['manquants']} caractère(s) manquant(s) par rapport au PDF source."
            )
    return par_tableau, par_page


def verifier(entry, root, lignes=None):
    """Contrôle un document déjà produit dans `corpus/`. Rend (`document.json`, blocs, enregistrements,
    avertissements : ceux de la lecture, puis les corrections non appliquées et les signalements sans cible)."""
    out = os.path.join(root, "corpus", entry["collection"], entry["id"])
    with open(os.path.join(out, "document.json")) as f:
        meta = json.load(f)
    with open(os.path.join(out, "controles.json")) as f:
        prod = json.load(f)
    blocks, records = lire(out)
    tables = [b for b in blocks if b["type"] == "tableau"]
    calculs_internes(tables)
    if lignes is None:
        lignes = lignes_pdf(entry, root)
    parser = collection.get(entry.get("parseur"))

    coverage, warnings, corr_res, coq = prod["couverture_par_page"], prod["avertissements"], \
        prod["corrections"], prod["coquilles"]
    final_missing, final_extra = prod["couverture_finale"]["manquants"], prod["couverture_finale"]["en_trop"]
    page_count = meta["provenance"]["pages"]
    total = sum(c["caracteres"] for c in coverage)
    missing = sum(c["manquants"] for c in coverage)
    extra = sum(c["en_trop"] for c in coverage)
    ratio = 1 - missing / total if total else 1
    bad_pages = [c["page"] for c in coverage if c["caracteres"] and c["manquants"] / c["caracteres"] > 0.01]
    pages_with_body = {b["page"] for b in blocks if b["type"] not in ("entete-page", "pied-page")}
    pages_with_body |= {s["page"] for b in blocks for s in b.get("suite", [])}
    blank_pages = [c["page"] for c in coverage if c["caracteres"] == 0 or c.get("seulement_entete")]
    empty_pages = [p for p in range(1, page_count + 1) if p not in pages_with_body and p not in blank_pages]
    # Page dont le seul texte est le gabarit, mais qui porte une image (tableau ou graphique sans couche
    # texte, l'extraction ne l'a pas dite blanche) : rien n'est perdu à la lecture, le détail la cite.
    gabarit_seul = {c["page"] for c in coverage if c["caracteres"] and not c["manquants"]}
    image_pages = [p for p in empty_pages if p in gabarit_seul]
    empty_pages = [p for p in empty_pages if p not in gabarit_seul]
    sigs = signalements.load(entry["id"], root)
    reconnus = [s for s in sigs if s.get("controle")]
    stale = [r for r in corr_res if r["etat"] != "appliquee"]
    checks = [
        {"nom": "couverture-texte", "resultat": "ok" if ratio >= 0.99 and not bad_pages else "avertissement",
         "detail": f"{ratio:.2%} des caractères du PDF retrouvés ({missing} manquants, {extra} en trop) ; "
                   f"pages sous 99 % : {bad_pages[:20] if bad_pages else 'aucune'}"},
        {"nom": "couverture-finale", "resultat": "ok" if final_missing == 0 and final_extra == 0 else "avertissement",
         "detail": f"après recollements : {final_missing} caractère(s) manquant(s), {final_extra} en trop"},
        controles.pagination(empty_pages, blank_pages, reconnus, image_pages),
        {"nom": "ordre-lecture", "resultat": "ok" if not warnings else "avertissement",
         "detail": f"{len(records)} fiches lues ; {len(warnings)} avertissement(s)"},
        {"nom": "corrections", "resultat": "ok" if not stale else "avertissement",
         "detail": f"{len(corr_res) - len(stale)} "
                   f"appliquée(s) sur {len(corr_res)} ; coquilles de la source : {len(coq)} corrigée(s)"
                   + (f" ; à revoir : {[(r['id'], r['etat']) for r in stale]}" if stale else "")},
    ]
    tot_check, tot_ecarts = controles.totaux_tableaux(blocks, reconnus)
    checks.append(tot_check)
    titres_check, titres_mesure = controles.intertitres_numerotes(blocks)
    checks.append(titres_check)
    entetes_check, entetes_mesure, entetes_defauts = controles.en_tete_tableaux(blocks)
    checks.append(entetes_check)
    details_parseur, mesures_parseur = {}, {}
    # contrôles de forme non bloquants (`admission.NON_BLOQUANTS`) : leurs cas vont dans `controles.json`
    for nom, (ch, mes, cas) in (("frontieres", controles.frontieres(blocks, lignes)),
                                ("forme-titres", controles.forme_titres(blocks)),
                                ("gabarit", controles.gabarit(blocks))):
        checks.append(ch)
        details_parseur[nom] = cas
        mesures_parseur[nom] = mes
    for res in (parser.controles(entry, records, blocks, root) if hasattr(parser, "controles") else []):
        checks.append(res["controle"])
        details_parseur[res["cle"]] = res["details"]
        mesures_parseur[res["controle"]["nom"]] = tuple(res["mesure"])
    sig_check, sig_res, sig_lost = signalements.check(sigs, blocks, records)
    checks.append(sig_check)
    known_pages = {p for k in reconnus if k["controle"] == "pagination" for p in k.get("pages", [])}
    mesures = {
        "couverture-texte": (missing, total),
        "couverture-finale": (final_missing + final_extra, total),
        "pagination": (len([p for p in empty_pages if p not in known_pages]), page_count),
        "ordre-lecture": (len(warnings), len(records)),
        "totaux-tableaux": (len({e["tableau"] for e in tot_ecarts if not e.get("reconnu")}), len(tables)),
        "intertitres-numerotes": titres_mesure,
        "en-tete-tableaux": entetes_mesure,
        **mesures_parseur,
    }
    statut, acc_check = admission.statut(checks, mesures)
    if acc_check:
        checks.append(acc_check)

    meta["verification"] = {"statut": statut, "controles": checks}
    with open(os.path.join(out, "document.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "controles.json"), "w") as f:
        json.dump({"couverture_par_page": coverage, "couverture_finale": prod["couverture_finale"],
                   "avertissements": warnings, "corrections": corr_res, "coquilles": coq, "totaux": tot_ecarts,
                   "en_tete_tableaux": entetes_defauts,
                   "continuite": {}, "rapprochements": {},  # passe de collection
                   **details_parseur, "signalements": sig_res, "regles": prod["regles"]},
                  f, ensure_ascii=False, indent=1)
    par_tableau, par_page = avertissements_localises(blocks, coverage, tot_ecarts, entetes_defauts)
    reecrire_entete(out, meta, avertissements=(blocks, par_tableau, par_page))
    return meta, blocks, records, warnings + [
        f"correction {r['id']} ({r['cible']} {r['champ']}) : {r['etat']}" for r in stale] + [
        f"signalement {r['id']} ({r.get('etiquette')}) : cible introuvable" for r in sig_lost]
