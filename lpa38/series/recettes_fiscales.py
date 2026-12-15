"""Série `recettes-fiscales` : recettes fiscales de l'État par grand impôt et par ligne budgétaire,
d'une édition des *Voies et moyens* tome I à l'autre (PLF 2006–2027).

Recalculée à partir des tableaux que le schéma `recettes-fiscales` a nommés (`famille` dans `tableaux.jsonl`,
`series.tableaux`), des enregistrements tirés des sous-sections en texte (`enregistrements.jsonl`, PLF 2023 et
suivants) et du référentiel `referentiels/entites/correspondances-recettes-fiscales.json`. Le schéma dit ce que
vaut chaque cellule (libellé, code, catégorie de la rangée ; référence, exercice, unité de la colonne ; son
montant, `schemas.cellule`) ; la série dit quels tableaux nourrissent quelles clés (`lignes_tableaux`) et ramène
le montant en millions d'euros (`facteur`, par l'unité imprimée). Écrite par `series.ecrire` :
`serie.json` (métadonnées, unités, natures, éditions couvertes, synthèse des contrôles), et une ligne par impôt
ou ligne budgétaire suivi (clé, intitulés, éditions, changements de périmètre), avec ses `etats` (un par
édition : intitulé, niveau, catégorie, unité imprimée, source) et ses `points` (année, nature, référence,
valeur en M€, brut, édition, source).

Clés :
- `recette:<slug>` pour un agrégat de synthèse (`niveau: "synthese"`), renommages suivis ;
- `recette:ligne-<NNNN>` pour une ligne budgétaire à 4 chiffres (`niveau: "ligne"`) ; depuis le PLF 2023, les
  tableurs du tome I (`plf/voies-et-moyens-t1-tableur`, forme `ligne-tableur`) ajoutent les lignes des recettes
  non fiscales (`recette:ligne-2110`) et des remboursements et dégrèvements (`recette:ligne-200-11-05`).

Contrôles (`lpa38 series --anomalies`) :
- `somme-recettes-fiscales` : cohérence de la somme des grands impôts nets (IR + IS + [TICPE/Accises] + TVA + Autres)
  avec « Recettes fiscales nettes », et de « Recettes fiscales brutes − Remboursements et dégrèvements » avec
  « Recettes fiscales nettes » ;
- `coherence-ligne-synthese` : cohérence entre les lignes détaillées uniques (`1101`, `1501`, `1601`) et la synthèse brute ;
- `aberrant` / `revision-forte` : écart d'un facteur ≥ 10 entre deux éditions pour une même année (au-dessus de 5 M€) ;
- `rupture-intitule` : changement brusque d'intitulé (similarité < 0,5) sur une même ligne budgétaire entre deux éditions
  consécutives, hors `changements_perimetre` déclarés ;
- `etat-autre` : valeur imprimée non reconnue ;
- `ecart-tableur` : le tableur et le PDF de la même édition ne s'accordent pas sur une ligne, à la précision
  imprimée par le PDF près (`ecarts_tableur`).
"""

import json
import os
import re
from collections import defaultdict

from .. import schemas, series

SERIE = "recettes-fiscales"
COLLECTION = "plf/voies-et-moyens-t1"
TABLEUR = "plf/voies-et-moyens-t1-tableur"  # les classeurs du tome I (PLF 2023 et suivants)
# La catégorie d'une ligne d'un tableur, par son code : recette fiscale brute, non fiscale, remboursement.
CATEGORIES_CODE = ((r"^1\d{3}$", "brut"), (r"^2\d{1,3}$", "non-fiscal"), (r"^200(?:-|$)", "remboursements-degrevements"))
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-recettes-fiscales.json")
LISTES = ("renommages", "changements_perimetre", "ecarts_reconnus")  # du référentiel (`series.referentiel`)
# l'état d'une cellule sans nombre (`schemas.cellule`, celui des observations), dans le vocabulaire de la série
ETATS = {None: "chiffre", "neant": "sans-objet", "nc": "non-chiffre", "nd": "non-disponible"}


def facteur(unite):
    """Le facteur qui ramène un montant de l'unité imprimée (« milliers d'euros », « En Md€ ») en M€."""
    u = (unite or "").lower()
    return 0.001 if "millier" in u or "k€" in u else 1000.0 if "milliard" in u or "md€" in u else 1.0


# Les lignes des tableaux de détail d'un impôt (forme `sous-tableau`) que suit la série, par libellé : leur clé.
SOUS_TABLEAUX = [
    (r"^imp[ôo]t brut sur le revenu$", "synthese:impot-brut-sur-le-revenu"),
    (r"^r&d ir$", "synthese:rd-impot-sur-le-revenu"),
    (r"^(?:ticpe brute [ée]tat|accise brute sur les carburants\s*[-–]\s*part [ée]tat|accise sur les produits "
     r"[ée]nerg[ée]tiques \(ex-ticpe\) brute [ée]tat)$", "synthese:ticpe-brute-etat"),
    (r"^remboursements et d[ée]gr[èe]vements (?:de ticpe|de l['’]ex-ticpe|d['’]accise sur les carburants)$",
     "synthese:rd-ticpe"),
    (r"^tva brute totale", "synthese:tva-brute-totale"),
    (r"^tva nette totale", "synthese:tva-nette-totale"),
]
# Les impôts dont la synthèse en M€ imprime le brut sous le nom de l'impôt (section A) : leur clé dit `-brut`.
BRUTS = ("impot-sur-le-revenu", "impot-sur-les-societes", "impot-sur-les-societes-et-csb", "taxe-sur-la-valeur-ajoutee",
         "taxe-interieure-sur-les-produits-petroliers", "taxe-interieure-de-consommation-sur-les-produits-energetiques")


def _rangees(t):
    """Les rangées que le schéma a nommées dans `t`, [(dimensions, [(ligne, dimensions de la ligne)…])] : une
    rangée commence à sa première ligne (`ligne` 1)."""
    out = []
    for k, d in t["famille"]["rangees"]:
        if d.get("ligne", 1) == 1 or not out:
            out.append((d, []))
        out[-1][1].append((k, d))
    return out


def _unite(t):
    """L'unité imprimée des montants de `t` : celle de ses colonnes (l'en-tête de la première, « En Md€ »), sinon
    celle du tableau."""
    return next((d["unite"] for _, d in t["famille"]["colonnes"] if d.get("unite")), None) \
        or t.get("unite_brut") or t.get("unite")


def _m(valeur, unite):
    """Un montant imprimé dans l'unité `unite`, en M€, arrondi au millier d'euros."""
    r = round(valeur * facteur(unite), 3)
    return int(r) if r == int(r) else r


def _valeurs(t, lignes):
    """Les montants d'une rangée : une cellule non vide par ligne et par colonne nommées, en M€."""
    out = []
    for k, dl in lignes:
        for j, dc in t["famille"]["colonnes"]:
            val, etat, brut = schemas.cellule(t, k, j)
            d = {**dc, **dl}
            if etat != "vide":
                out.append({"annee": d["exercice"], "nature": d["nature"], "reference": d["reference"], "brut": brut,
                            "valeur": None if val is None else _m(val, d.get("unite") or t.get("unite")),
                            "etat": ETATS.get(etat, etat), "cellule": series.cellule(t, k, j)})
    return out


def _cle_synthese(d, _):
    """La clé d'un agrégat du tableau récapitulatif en M€ : son intitulé, avec ce qu'il ne dit pas (`rd-` pour un
    remboursement, `-brut` pour un impôt de la section A ; au PLF 2021, la section A imprime « Impôt net » pour
    le brut)."""
    if not d.get("libelle") or not d.get("intitule"):
        return None
    base, cat = series.slug(d["intitule"]), d.get("categorie")
    if cat == "remboursements-degrevements" and not base.startswith(("remboursements", "restitutions",
                                                                       "autres-remboursements")):
        return f"synthese:rd-{base}"
    if cat == "brut" and base in ("impot-net-sur-le-revenu", "impot-net-sur-les-societes"):
        return "synthese:" + base.replace("-net-", "-brut-")
    if cat == "brut" and not any(k in base for k in ("brut", "recettes-fiscales")) and base in BRUTS:
        return f"synthese:{base}-brut"
    return f"synthese:{base}"


def _cle_synthese_md(d, _):
    """La clé d'un agrégat de la synthèse en Md€ : son libellé."""
    return f"synthese:{series.slug(d['libelle'])}" if d.get("libelle") else None


def _cle_sous_tableau(d, rangees):
    """La clé d'une ligne d'un tableau de détail d'un impôt que la synthèse n'imprime pas (`SOUS_TABLEAUX` ;
    « Remboursements et dégrèvements » seul, dans le tableau de la TVA), ou None."""
    lab = (d.get("libelle") or "").lower()
    num = next((n for motif, n in SOUS_TABLEAUX if re.search(motif, lab)), None)
    if num is None and lab == "remboursements et dégrèvements" and \
            any("tva brute totale" in (x.get("libelle") or "").lower() for x, _ in rangees):
        num = "synthese:rd-taxe-sur-la-valeur-ajoutee"
    return num


def _cle_ligne(d, _):
    return f"ligne:{d['code']}" if d.get("code") else None


def _lues(t, vus, cle, niveau="synthese", redite=False):
    """Les rangées de `t` que `cle` nomme, sous la forme des enregistrements tirés du texte : une clé par
    rangée chiffrée, la première imprimée dans l'édition (`vus`) ; avec `redite`, une rangée qui redit une clé
    prend `-2`, `-3`…"""
    out, rangees = [], _rangees(t)
    for d, lignes in rangees:
        num = cle(d, rangees)
        valeurs = _valeurs(t, lignes) if num and (redite or num not in vus) else None
        if not valeurs:
            continue
        numero, n = num, 2
        while numero in vus:
            numero, n = f"{num}-{n}", n + 1
        vus.add(numero)
        categorie = d.get("categorie") or next((c for m, c in CATEGORIES_CODE if re.search(m, d.get("code") or "")), None)
        out.append({"type": "recette-fiscale", "numero": numero, "niveau": niveau, "categorie": categorie,
                    "code_ligne": d.get("code"), "groupe": d.get("groupe"), "intitule": d["intitule"],
                    "libelle_brut": d["libelle"], "unite": "M€", "unite_brut": _unite(t), "extraction": "tableau",
                    "valeurs": valeurs, "sources": {"tableau": f"{t['doc']}#{t['id']}"}})
    return out


def lignes_tableaux(tableaux):
    """Les agrégats et lignes budgétaires d'une édition tirés des tableaux que le schéma a nommés, dans l'ordre :
    le premier tableau récapitulatif en M€, sinon la synthèse en Md€ et les tableaux de détail d'un impôt ; puis
    les tableaux par ligne budgétaire. Sous la forme des enregistrements tirés du texte, que lit `construire`."""
    par = defaultdict(list)
    for t in tableaux:
        par[t["famille"]["forme"]].append(t)
    vus, out = set(), []
    if par["synthese"]:
        out = _lues(par["synthese"][0], vus, _cle_synthese, redite=True)
    elif par["synthese-md"]:
        out = _lues(par["synthese-md"][0], vus, _cle_synthese_md)
        for t in par["sous-tableau"]:
            out += _lues(t, vus, _cle_sous_tableau)
    for t in par["ligne"] + par["ligne-tableur"]:
        out += _lues(t, vus, _cle_ligne, "ligne")
    return out


def charger(cat, doc_dir):
    """Les éditions construites de `plf/voies-et-moyens-t1`, triées par millésime : les lignes tirées de leurs
    tableaux (`lignes_tableaux`), puis leurs enregistrements tirés du texte."""
    eds = []
    for e in cat.values():
        if e.get("collection") not in (COLLECTION, TABLEUR) or not e.get("millesime"):
            continue
        d = doc_dir(e)
        if not os.path.exists(os.path.join(d, "tableaux.jsonl")):
            continue
        tabs = series.tableaux(d, lambda t: (t.get("famille") or {}).get("nom") == SERIE)
        records = lignes_tableaux(tabs)
        rp = os.path.join(d, "enregistrements.jsonl")
        if os.path.exists(rp):
            with open(rp) as f:
                records += [json.loads(l) for l in f if l.strip()]
        if records:
            eds.append({"id": e["id"], "millesime": e["millesime"], "records": records,
                        "tableur": e["collection"] == TABLEUR})
    return sorted(eds, key=lambda x: (x["millesime"], x["tableur"]))


def _cle_brute(record):
    num = record.get("numero") or ""
    if num.startswith("synthese:"):
        return "recette:" + num.split(":", 1)[1]
    if num.startswith("ligne:"):
        return "recette:ligne-" + num.split(":", 1)[1]
    return "recette:" + num


def _source_record(record):
    src = record.get("sources") or {}
    return src.get("tableau") or src.get("titre")


def _aberrants(points):
    """`aberrant` / `revision-forte` : les écarts d'un facteur 10 ou plus entre deux points d'une même année
    (`series.ecarts_facteur`)."""
    return [{"serie": SERIE, "type": "aberrant" if isoles else "revision-forte", "cle": cle, "annee": a,
             "rapport": rapport,
             "constat": " ; ".join(f"{p['millesime']} {p['reference']} {p['valeur']} M€ ({p['brut']})"
                                   + (" (isolé)" if p in isoles else "") for p in ps)}
            for cle, a, ps, isoles, rapport in series.ecarts_facteur(points)]


def _verifier_sommes(eds, points):
    """Vérifie par édition, année et référence :
    1) Somme des grands impôts nets == Recettes fiscales nettes (2009–2027) ;
    2) Recettes fiscales brutes - Remboursements et dégrèvements == Recettes fiscales nettes (2006–2022) ;
    3) Cohérence lignes détaillées 1101/1501/1601 vs synthèse brute (2006–2022).
    """
    anomalies = []
    # Index (edition, annee, reference, cle) -> point
    idx = {}
    ed_refs = defaultdict(set)
    for p in points:
        if p["etat"] == "chiffre" and isinstance(p["valeur"], (int, float)):
            k = (p["edition"], p["annee"], p["reference"], p["cle"])
            idx.setdefault(k, p)
            ed_refs[p["edition"]].add((p["annee"], p["reference"]))

    mil_by_ed = {e["id"]: e["millesime"] for e in eds}
    n_sommes_net, n_sommes_brut, n_lignes = 0, 0, 0

    for ed_id, mil in sorted(mil_by_ed.items(), key=lambda x: x[1]):
        tol_net = 250.0 if mil >= 2023 else 3.0  # Md€ (arrondi au 0,1 Md€ par terme) vs M€
        for annee, ref in sorted(ed_refs.get(ed_id, ())):
            # 1. Somme des grands impôts nets == Recettes fiscales nettes (depuis 2009)
            rfn = idx.get((ed_id, annee, ref, "recette:recettes-fiscales-nettes"))
            if rfn and mil >= 2009:
                composantes = [
                    "recette:impot-net-sur-le-revenu",
                    "recette:impot-net-sur-les-societes",
                    "recette:accises-sur-les-energies-nettes",
                    "recette:taxe-sur-la-valeur-ajoutee-nette",
                    "recette:autres-recettes-fiscales-nettes",
                ]
                presents = [idx[(ed_id, annee, ref, c)] for c in composantes if (ed_id, annee, ref, c) in idx]
                # En 2009, 4 composantes (TICPE incluse dans Autres) ; depuis 2010, 5 composantes
                attendu_min = 4 if mil == 2009 else 5
                if len(presents) >= attendu_min:
                    n_sommes_net += 1
                    s = sum(p["valeur"] for p in presents)
                    ecart = round(s - rfn["valeur"], 3)
                    if abs(ecart) > tol_net:
                        anomalies.append({
                            "serie": SERIE,
                            "type": "somme-recettes-fiscales",
                            "cle": "recette:recettes-fiscales-nettes",
                            "edition": ed_id,
                            "millesime": mil,
                            "annee": annee,
                            "reference": ref,
                            "imprime": rfn["valeur"],
                            "calcule": round(s, 3),
                            "constat": (
                                f"Somme des grands impôts nets ({ref} {annee}) = {round(s, 1)} M€ "
                                f"vs Recettes fiscales nettes = {rfn['valeur']} M€ (écart {ecart:+.1f} M€ ; {rfn['source']})."
                            ),
                        })

            # 2. Brut - R&D == Net (2006–2022)
            rfb = idx.get((ed_id, annee, ref, "recette:recettes-fiscales"))
            rd = (idx.get((ed_id, annee, ref, "recette:remboursements-et-degrevements"))
                  or idx.get((ed_id, annee, ref, "recette:a-deduire-remboursements-et-degrevements-dont")))
            if rfn and rfb and rd and mil <= 2022:
                n_sommes_brut += 1
                calc = round(rfb["valeur"] - abs(rd["valeur"]), 3)
                ecart = round(calc - rfn["valeur"], 3)
                if abs(ecart) > 3.0:
                    anomalies.append({
                        "serie": SERIE,
                        "type": "somme-recettes-fiscales",
                        "cle": "recette:recettes-fiscales",
                        "edition": ed_id,
                        "millesime": mil,
                        "annee": annee,
                        "reference": ref,
                        "imprime": rfn["valeur"],
                        "calcule": calc,
                        "constat": (
                            f"Brut ({rfb['valeur']}) − R&D ({abs(rd['valeur'])}) = {calc} M€ "
                            f"vs Recettes fiscales nettes = {rfn['valeur']} M€ ({ref} {annee} ; {rfn['source']})."
                        ),
                    })

            # 3. Cohérence ligne détaillée unique vs synthèse brute (2006–2022)
            if mil <= 2022:
                paires = [
                    ("recette:ligne-1101", "recette:impot-brut-sur-le-revenu"),
                    ("recette:ligne-1501", "recette:ticpe-brute-etat"),
                    ("recette:ligne-1601", "recette:taxe-sur-la-valeur-ajoutee-brut"),
                ]
                for c_lig, c_syn in paires:
                    pl = idx.get((ed_id, annee, ref, c_lig))
                    ps = idx.get((ed_id, annee, ref, c_syn))
                    if pl and ps:
                        n_lignes += 1
                        ecart = round(pl["valeur"] - ps["valeur"], 3)
                        if abs(ecart) > 3.0:
                            anomalies.append({
                                "serie": SERIE,
                                "type": "coherence-ligne-synthese",
                                "cle": c_lig,
                                "edition": ed_id,
                                "millesime": mil,
                                "annee": annee,
                                "reference": ref,
                                "constat": (
                                    f"{c_lig} = {pl['valeur']} M€ ({pl['source']}) vs "
                                    f"{c_syn} = {ps['valeur']} M€ ({ps['source']}) pour {ref} {annee}."
                                ),
                            })
    return anomalies, {
        "sommes_nettes_verifiees": n_sommes_net,
        "sommes_brut_rd_verifiees": n_sommes_brut,
        "lignes_synthese_verifiees": n_lignes,
    }


def _precision(brut, unite):
    """Le dernier chiffre imprimé par `brut`, en M€ (« 4 900 M€ » : 1 ; « 4,9 Md€ » : 100) : l'arrondi d'un montant
    imprimé (un PDF arrondit, tronque parfois : « 1 214 » pour 1 214,5)."""
    dec = re.search(r",(\d+)", brut or "")
    pas = 10 ** -len(dec.group(1)) if dec else 1
    return pas * facteur(brut if re.search(r"€|euro", brut or "") else unite) + 1e-6


def ecarts_tableur(points, tableurs):
    """Contrôle `ecart-tableur` : un montant du tableur du tome I (`tableurs`, ses éditions) et celui que le PDF
    de la même année imprime pour la même ligne, la même année et la même référence, à l'arrondi des deux près
    (`_precision` : le tableur est à l'euro, sauf au PLF 2024, en Md€ à une décimale). Rend (montants comparés,
    anomalies)."""
    pdf = {}
    for p in points:
        if p["edition"] not in tableurs and p["etat"] == "chiffre" and isinstance(p["valeur"], (int, float)):
            pdf.setdefault((p["millesime"], p["cle"], p["annee"], p["reference"]), p)
    n, out = 0, []
    for p in points:
        q = pdf.get((p["millesime"], p["cle"], p["annee"], p["reference"]))
        if p["edition"] not in tableurs or q is None or p["etat"] != "chiffre" or p["valeur"] is None:
            continue
        n += 1
        ecart = round(p["valeur"] - q["valeur"], 3)
        tol = _precision(q["brut"], q.get("unite_brut")) + (0 if "," not in (p["brut"] or "") and
                                                             facteur(p.get("unite_brut")) == 1 else _precision(p["brut"], p.get("unite_brut")))
        if abs(ecart) > tol:
            out.append({"serie": SERIE, "type": "ecart-tableur", "cle": p["cle"], "edition": q["edition"],
                        "millesime": p["millesime"], "annee": p["annee"], "reference": p["reference"],
                        "imprime": q["valeur"], "tableur": p["valeur"], "ecart": ecart,
                        "constat": f"{p['reference']} {p['annee']} : {q['valeur']} M€ au PDF ({q['brut']}, {q['source']}) "
                                   f"vs {p['valeur']} M€ au tableur ({p['source']}), écart {ecart:+} M€."})
    return n, out


def construire(eds, ref):
    """Construit (entites, points, etats, anomalies, meta) pour `series/recettes-fiscales/`."""
    resoudre = series.liens(ref["renommages"])
    perimetres_decl = defaultdict(list)
    perimetres_set = set()
    for ch in ref.get("changements_perimetre", []):
        perimetres_decl[ch["cle"]].append(ch)
        perimetres_set.add((ch["cle"], ch["millesime"]))

    entites_map = {}
    points = []
    etats = []
    anomalies = []
    meta_editions = []
    lignes_intitules = defaultdict(list)  # cle -> [(millesime, intitule, edition, source)]

    for ed in eds:
        mil = ed["millesime"]
        ed_id = ed["id"]
        n_syn, n_lig, n_pts = 0, 0, 0

        for r in ed["records"]:
            if r.get("type") != "recette-fiscale":
                continue
            cle = resoudre(_cle_brute(r))
            src_rec = _source_record(r)
            niv = r.get("niveau")
            if niv == "synthese":
                n_syn += 1
            else:
                n_lig += 1

            etats.append({
                "cle": cle,
                "millesime": mil,
                "edition": ed_id,
                "numero": r["numero"],
                "niveau": niv,
                "categorie": r.get("categorie"),
                "code_ligne": r.get("code_ligne"),
                "groupe": r.get("groupe"),
                "intitule": r.get("intitule"),
                "unite_brut": r.get("unite_brut"),
                "extraction": r.get("extraction"),
                "source": src_rec,
            })

            ent = entites_map.get(cle)
            if ent is None:
                ent = {
                    "serie": SERIE,
                    "cle": cle,
                    "niveau": niv,
                    "categorie": r.get("categorie"),
                    "code_ligne": r.get("code_ligne"),
                    "intitule_courant": r.get("intitule"),
                    "editions": set(),
                    "intitules": defaultdict(set),
                }
                entites_map[cle] = ent
            ent["intitule_courant"] = r.get("intitule") or ent["intitule_courant"]
            ent["categorie"] = r.get("categorie") or ent["categorie"]
            ent["editions"].add(mil)
            if r.get("intitule"):
                ent["intitules"][r["intitule"]].add(mil)

            if niv == "ligne" and r.get("intitule"):
                lignes_intitules[cle].append((mil, r["intitule"], ed_id, src_rec, ed.get("tableur", False)))

            for v in r.get("valeurs") or []:
                pt_src = v.get("source") or src_rec
                pt = {
                    "cle": cle,
                    "annee": v.get("annee"),
                    "grandeur": "recette",
                    "nature": v.get("nature"),
                    "reference": v.get("reference"),
                    "etat": v.get("etat"),
                    "valeur": v.get("valeur"),
                    "brut": v.get("brut"),
                    "unite": r.get("unite") or "M€",
                    "unite_brut": r.get("unite_brut"),
                    "extraction": r.get("extraction"),
                    "edition": ed_id,
                    "millesime": mil,
                    "numero": r["numero"],
                    "source": pt_src,
                }
                if v.get("cellule"):
                    pt["cellule"] = v["cellule"]
                points.append(pt)
                n_pts += 1
                if v.get("etat") == "autre":
                    anomalies.append({
                        "serie": SERIE,
                        "type": "etat-autre",
                        "cle": cle,
                        "edition": ed_id,
                        "millesime": mil,
                        "annee": v.get("annee"),
                        "constat": f"valeur imprimée « {v.get('brut')} » non reconnue ({pt_src})",
                    })

        meta_editions.append({
            "id": ed_id,
            "millesime": mil,
            "synthese": n_syn,
            "lignes": n_lig,
            "points": n_pts,
        })

    # Détection des ruptures d'intitulé sur les lignes budgétaires (même code 4 chiffres)
    for cle, toutes in sorted(lignes_intitules.items()):
        # une année : l'intitulé du PDF, celui du tableur à défaut (les deux nomment autrement : « Taxe GAFA »)
        par_mil = {}
        for o in sorted(toutes, key=lambda x: (x[0], not x[4])):
            par_mil[o[0]] = o[:4]
        occs = [par_mil[m] for m in sorted(par_mil)]
        for (ma, ta, _, _), (mb, tb, edb, _), sim in series.ruptures_intitule(occs):
            if (cle, mb) not in perimetres_set:
                anomalies.append({
                    "serie": SERIE,
                    "type": "rupture-intitule",
                    "cle": cle,
                    "avant": ma,
                    "apres": mb,
                    "edition": edb,
                    "similarite": round(sim, 2),
                    "constat": f"« {ta[:65]} » ({ma}) puis « {tb[:65]} » ({mb}) ; sim={sim:.2f}",
                })

    # Finalisation des entités
    entites = []
    for cle in sorted(entites_map):
        e = entites_map[cle]
        pres = sorted(e["editions"])
        item = {
            "serie": SERIE,
            "cle": cle,
            "niveau": e["niveau"],
            "categorie": e["categorie"],
            "code_ligne": e["code_ligne"],
            "intitule_courant": e["intitule_courant"],
            "editions": {"premiere": pres[0], "derniere": pres[-1], "presentes": pres},
            "intitules": [
                {"intitule": k, "editions": sorted(v)}
                for k, v in sorted(e["intitules"].items(), key=lambda kv: min(kv[1]))
            ],
        }
        if cle in perimetres_decl:
            item["changements_perimetre"] = [
                {k: x[k] for k in ("millesime", "source", "pourquoi") if k in x}
                for x in perimetres_decl[cle]
            ]
        entites.append(item)

    points.sort(key=lambda p: (
        p["cle"],
        p["annee"] if isinstance(p["annee"], int) else 0,
        p["millesime"],
        p["reference"] or "",
    ))
    etats.sort(key=lambda e: (e["cle"], e["millesime"]))

    tableurs = {e["id"] for e in eds if e.get("tableur")}
    an_sommes, stats_sommes = _verifier_sommes([e for e in eds if not e.get("tableur")], points)
    n_tab, an_tab = ecarts_tableur(points, tableurs)
    stats_sommes["montants_tableur_compares"] = n_tab
    anomalies.extend(an_tab)
    anomalies.extend(an_sommes)
    anomalies.extend(_aberrants(points))

    meta = {
        "editions": meta_editions,
        "etats_points": series.etats_points(points),
        "controles": stats_sommes,
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Marque `reconnu` les anomalies listées dans `ecarts_reconnus` (type, clé, année ou millésime, édition ; une
    rupture d'intitulé par son millésime `apres`) ; renvoie celles sans objet."""
    def candidates(a):
        t, c = a.get("type"), a.get("cle")
        return [(t, c, y, ed) for y in (a.get("annee", a.get("millesime")), a.get("apres")) for ed in (a.get("edition"), None)]
    return series.reconnaitre(
        anomalies, ref["ecarts_reconnus"],
        lambda e: [(e.get("type"), e.get("cle"), e.get("annee", e.get("millesime")), e.get("edition"))],
        candidates, lambda e: e.get("pourquoi", True))


def ecrire(root, entites, points, etats, meta):
    out = os.path.join(root, "series", SERIE)
    doc = {
        "serie": SERIE,
        "description": (
            "Recettes fiscales de l'État par grand impôt (synthèse) et par ligne budgétaire (4 chiffres), "
            "d'une édition des Voies et moyens tome I à l'autre (PLF 2006–2027). "
            "Recalculée par lpa38 series, à partir des tableaux lus par le schéma recettes-fiscales et des "
            "sous-sections en texte ; ne pas modifier à la main."
        ),
        "cle": (
            "recette:<slug> pour un agrégat de synthèse (renommages suivis) ; "
            "recette:ligne-<NNNN> pour une ligne budgétaire à 4 chiffres."
        ),
        "unite": "M€ (toutes les valeurs sont converties en millions d'euros ; `brut` et `unite_brut` conservent la forme imprimée).",
        "natures": {
            "realisation": "Exécution constatée de l'année N-2 (colonnes « Exécution » ou sous-sections « RETOUR SUR N-2 »).",
            "prevision": "Évaluations prévisionnelles : LFI N-1, LFR N-1, révisée N-1 et PLF N (distinguées par `reference`).",
        },
        "references": {
            "execution": "Exécution constatée (année N-2).",
            "lfi": "Évaluation initiale en loi de finances initiale (année N-1).",
            "lfi-lfr": "Évaluation LFI + LFR (année N-1, PLF 2021–2022).",
            "lfr": "Évaluation en loi de finances rectificative (année N-1).",
            "revise": "Évaluation révisée pour l'année N-1.",
            "plf": "Évaluation proposée au projet de loi de finances pour l'année N.",
        },
        "referentiel": REFERENTIEL,
        "etats_points": meta["etats_points"],
        "controles": meta["controles"],
        "editions": meta["editions"],
    }
    return series.ecrire(out, doc, entites, points, etats)
