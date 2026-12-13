"""Série `recettes-sociales` : contributions sociales (hors CSG), impôts et taxes bruts affectés
aux organismes de sécurité sociale (en millions d'euros), d'un rapport de la Commission des comptes
de la sécurité sociale (CCSS) à l'autre.

Recalculée à partir des tableaux que le schéma `recettes-sociales` a nommés (`famille` dans
`tableaux.jsonl`, `referentiels/schemas/recettes-sociales.json`, collection
`ccss/comptes-securite-sociale`, éditions 2020 à 2026) et du référentiel
`referentiels/entites/correspondances-recettes-sociales.json`.

Clés : `recette-sociale:<slug>`.

Contrôles (`lpa38 series --anomalies`) :
- `somme-recettes-sociales` : dans chaque édition et chaque année, la somme des lignes de détail
  correspond au total « Contributions sociales et recettes fiscales brutes » (tolérance : 1 M€ par ligne) ;
- `aberrant` / `revision-forte` : écart d'un facteur ≥ 10 entre deux éditions pour une même année
  (au-dessus de 5 M€) ;
- `rupture-intitule` : changement brusque d'intitulé sur une même clé entre deux éditions consécutives.
"""

import os
import re
from collections import defaultdict

from .. import schemas, series
from ..parseur.texte import deux_montants_lus, parse_nombre, slug

SERIE = "recettes-sociales"
COLLECTION = "ccss/comptes-securite-sociale"
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-recettes-sociales.json")
LISTES = ("renommages", "ecarts_reconnus")

CLE_TOTAL = "recette-sociale:contributions-sociales-et-recettes-fiscales-brutes"
ETATS = {None: "chiffre", "neant": "sans-objet", "nc": "non-chiffre", "nd": "non-disponible", "vide": "vide"}


def _valeur(t, i, j):
    """Lit la cellule (i, j) en M€ via `schemas.cellule`, en écartant les évolutions ou montants collés."""
    v, est, brut = schemas.cellule(t, i, j)
    txt = " ".join(brut.split())
    if not txt:
        return None, "vide", ""
    if txt in ("-", "–", "—"):
        return None, "sans-objet", txt
    if "%" in txt or "++" in txt or "--" in txt or deux_montants_lus(txt):
        return None, "ignore", txt
    if re.search(r"\d\s+-\s*\d|\d\s*,\s*\d\s+\d", txt):
        return None, "ignore", txt
    if v is None:
        net = re.sub(r"^-\s+(\d)", r"-\1", txt)
        v = parse_nombre(net)
        if v is None:
            return None, ETATS.get(est, "autre"), txt
    r = round(v, 3)
    return (int(r) if r == int(r) else r), "chiffre", txt


def charger(cat, doc_dir):
    """Les éditions CCSS dont au moins un tableau porte le schéma `recettes-sociales`."""
    def lire(entry, out):
        tabs = series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") == SERIE)
        return {"tableaux": tabs} if tabs else None
    return series.editions_collection(cat, doc_dir, COLLECTION, "tableaux.jsonl", lire)


def _lire_ligne(t, i, colonnes, cle, ed_id, mil, src):
    """Lit les cellules nommées de la rangée `i` en liste de points."""
    out = []
    for j, cdims in colonnes:
        val, etat, txt = _valeur(t, i, j)
        if etat in ("vide", "ignore"):
            continue
        out.append({
            "cle": cle,
            "annee": cdims["exercice"],
            "grandeur": cdims["grandeur"],
            "nature": cdims["nature"],
            "reference": cdims["reference"],
            "valeur": val,
            "etat": etat,
            "brut": txt,
            "unite": "M€",
            "edition": ed_id,
            "millesime": mil,
            "source": src,
            "cellule": series.cellule(t, i, j),
        })
    return out


def _enregistrer_entite(ent_map, etats, cle, lib_brut, niveau, ed_id, mil, src):
    etats.append({
        "cle": cle,
        "edition": ed_id,
        "millesime": mil,
        "intitule": lib_brut,
        "niveau": niveau,
        "source": src,
    })
    ent = ent_map.setdefault(cle, {
        "cle": cle,
        "niveau": niveau,
        "editions": set(),
        "intitules": defaultdict(set),
        "dernier": (-1, ""),
    })
    ent["editions"].add(mil)
    ent["intitules"][lib_brut].add(mil)
    if mil >= ent["dernier"][0]:
        ent["dernier"] = (mil, lib_brut)


def _lire_tableau(t, ed_id, mil, resoudre, ent_map, points, etats, anomalies):
    """Lit les rangées nommées par le schéma `recettes-sociales` dans `t` et vérifie la somme."""
    fam = t["famille"]
    colonnes = fam["colonnes"]
    src = f"{ed_id}#{t['id']}"
    totaux_col = {}
    sommes_col = defaultdict(lambda: [0.0, 0])

    for i, rdims in fam["rangees"]:
        lib_brut = rdims["libelle"]
        cle_brute = f"recette-sociale:{slug(lib_brut)}"
        cle = CLE_TOTAL if "recettes-fiscales-brutes-tous-affectataires" in cle_brute else resoudre(cle_brute)
        est_total = (cle == CLE_TOTAL)

        ligne_pts = _lire_ligne(t, i, colonnes, cle, ed_id, mil, src)
        if not ligne_pts or all(p["etat"] != "chiffre" for p in ligne_pts):
            continue
        points.extend(ligne_pts)
        for p in ligne_pts:
            if p["etat"] == "chiffre" and p["valeur"] is not None:
                if est_total:
                    totaux_col[p["annee"]] = p["valeur"]
                else:
                    sommes_col[p["annee"]][0] += p["valeur"]
                    sommes_col[p["annee"]][1] += 1
        _enregistrer_entite(ent_map, etats, cle, lib_brut, "total" if est_total else "impot", ed_id, mil, src)

    for annee, tot in sorted(totaux_col.items()):
        somme, n_lignes = sommes_col.get(annee, (0.0, 0))
        ecart = round(somme - tot, 3)
        if abs(ecart) > max(2, n_lignes):
            anomalies.append(series.anomalie(
                SERIE, "somme-recettes-sociales",
                f"Somme des {n_lignes} lignes ({somme:g} M€) ≠ total imprimé ({tot:g} M€) "
                f"en {annee} (écart {ecart:+g} M€).",
                edition=ed_id, millesime=mil, annee=annee, source=src, ecart=ecart,
            ))


def _finaliser(ent_map, points, anomalies):
    """Construit la liste triée des entités et ajoute les anomalies de rupture et d'écarts de facteur."""
    entites = []
    for cle, e in sorted(ent_map.items()):
        mils = sorted(e["editions"])
        occs = sorted((m, lib) for lib, ms in e["intitules"].items() for m in ms)
        for a, b, sim in series.ruptures_intitule(occs):
            anomalies.append(series.anomalie(
                SERIE, "rupture-intitule",
                f"Intitulé changé entre {a[0]} (« {a[1]} ») et {b[0]} (« {b[1]} ») (similarité {sim:.2f}).",
                cle=cle, de=a[0], a=b[0], similarite=round(sim, 2),
            ))
        entites.append({
            "cle": cle,
            "intitule_courant": e["dernier"][1],
            "niveau": e["niveau"],
            "editions": {"premiere": mils[0], "derniere": mils[-1], "millesimes": mils},
            "intitules": [{"intitule": k, "millesimes": sorted(v)}
                          for k, v in sorted(e["intitules"].items(), key=lambda kv: min(kv[1]))],
        })
    for cle, annee, ps, isoles, rapport in series.ecarts_facteur(points):
        typ = "aberrant" if isoles else "revision-forte"
        vals_txt = ", ".join(f"{p['edition']}={p['valeur']}" for p in ps)
        anomalies.append(series.anomalie(
            SERIE, typ,
            f"Valeurs en {annee} écartées d'un facteur {rapport} ({vals_txt}).",
            cle=cle, annee=annee, rapport=rapport,
        ))
    return entites


def construire(eds, ref):
    """Construit `(entites, points, etats, anomalies, meta)` de la série `recettes-sociales`."""
    resoudre = series.liens(ref.get("renommages") or ())
    ent_map, points, etats, anomalies = {}, [], [], []
    editions_couvertes = []

    for ed in eds:
        ed_id, mil = ed["id"], ed["millesime"]
        editions_couvertes.append({"id": ed_id, "millesime": mil})
        for t in ed["tableaux"]:
            _lire_tableau(t, ed_id, mil, resoudre, ent_map, points, etats, anomalies)

    entites = _finaliser(ent_map, points, anomalies)
    meta = {
        "serie": SERIE,
        "description": "Contributions sociales (hors CSG), impôts et taxes bruts affectés aux organismes de "
                       "sécurité sociale (TVA nette, taxe sur les salaires, taxes sur les tabacs, taxes sur les "
                       "alcools et boissons, TSA, forfait social, C3S…), lus dans les rapports annuels de la "
                       "Commission des comptes de la sécurité sociale (CCSS).",
        "collection": COLLECTION,
        "cle": "recette-sociale:<slug>",
        "unite": "M€",
        "grandeurs": {"recette": "Rendement brut affecté aux organismes de sécurité sociale, en millions d'euros"},
        "natures": {
            "realisation": "Montant constaté (colonnes sans mention « (p) »)",
            "prevision": "Montant prévisionnel (colonnes marquées « (p) »)",
        },
        "editions": editions_couvertes,
        "etats_points": series.etats_points(points),
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Reconnaît les écarts documentés dans `referentiels/entites/correspondances-recettes-sociales.json`."""
    return series.reconnaitre(
        anomalies,
        ref.get("ecarts_reconnus") or (),
        cles=lambda e: [(e.get("type"), e.get("edition"), e.get("annee"), e.get("cle"))],
        candidates=lambda a: [
            (a.get("type"), a.get("edition"), a.get("annee"), a.get("cle")),
            (a.get("type"), a.get("edition"), a.get("annee"), None),
        ],
    )


def ecrire(root, entites, points, etats, meta):
    return series.ecrire(os.path.join(root, "series", SERIE), meta, entites, points, etats=etats)
