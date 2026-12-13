"""Série `composante-carbone` : chronique annuelle des recettes fiscales nettes liées à la
composante carbone de l'accise sur les énergies (en milliards d'euros), d'un rapport sur
l'impact environnemental du budget de l'État (Budget vert) à l'autre.

Recalculée à partir des tableaux que le schéma `composante-carbone` a nommés (`famille` dans
`tableaux.jsonl`, `referentiels/schemas/composante-carbone.json`, collections
`plf/jaune-budget-vert` et `plf/divers`) et du référentiel
`referentiels/entites/correspondances-composante-carbone.json`.

Clé : `composante-carbone:recettes-nettes`.

Contrôles (`lpa38 series --anomalies`) :
- `aberrant` / `revision-forte` : écart d'un facteur ≥ 10 entre deux éditions pour une même année.
"""

import os
from collections import defaultdict

from .. import schemas, series
from ..parseur.texte import parse_nombre

SERIE = "composante-carbone"
COLLECTIONS = ("plf/jaune-budget-vert", "plf/divers")
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-composante-carbone.json")
LISTES = ("ecarts_reconnus",)

CLE = "composante-carbone:recettes-nettes"
INTITULE = "Recettes fiscales nettes liées à la composante carbone de l'accise sur les énergies"
ETATS = {None: "chiffre", "neant": "sans-objet", "nc": "non-chiffre", "nd": "non-disponible", "vide": "vide"}


def _valeur(t, i, j):
    """Lit la cellule (i, j) en Md€ via `schemas.cellule`."""
    v, est, brut = schemas.cellule(t, i, j)
    txt = " ".join(brut.split())
    if not txt:
        return None, "vide", ""
    if txt in ("-", "–", "—"):
        return None, "sans-objet", txt
    if v is None:
        v = parse_nombre(txt)
        if v is None:
            return None, ETATS.get(est, "autre"), txt
    r = round(v, 3)
    return (int(r) if r == int(r) else r), "chiffre", txt


def charger(cat, doc_dir):
    """Les éditions du Budget vert dont au moins un tableau porte le schéma `composante-carbone`."""
    def lire(entry, out):
        tabs = series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") == SERIE)
        return {"tableaux": tabs} if tabs else None

    eds = []
    for col in COLLECTIONS:
        eds.extend(series.editions_collection(cat, doc_dir, col, "tableaux.jsonl", lire))
    return sorted(eds, key=lambda x: (x["millesime"], x["id"]))


def construire(eds, ref):
    """Construit `(entites, points, etats, anomalies, meta)` de la série `composante-carbone`."""
    points, etats, anomalies = [], [], []
    editions_couvertes = []
    mils = []
    intitules = defaultdict(set)

    for ed in eds:
        ed_id, mil = ed["id"], ed["millesime"]
        editions_couvertes.append({"id": ed_id, "millesime": mil})
        for t in ed["tableaux"]:
            fam = t["famille"]
            src = f"{ed_id}#{t['id']}"
            for i, _rdims in fam["rangees"]:
                ligne_pts = []
                for j, cdims in fam["colonnes"]:
                    val, etat, txt = _valeur(t, i, j)
                    if etat == "vide":
                        continue
                    ligne_pts.append({
                        "cle": CLE,
                        "annee": cdims["exercice"],
                        "grandeur": cdims["grandeur"],
                        "nature": cdims["nature"],
                        "reference": cdims["reference"],
                        "valeur": val,
                        "etat": etat,
                        "brut": txt,
                        "unite": "Md€",
                        "edition": ed_id,
                        "millesime": mil,
                        "source": src,
                        "cellule": series.cellule(t, i, j),
                    })
                if not ligne_pts or all(p["etat"] != "chiffre" for p in ligne_pts):
                    continue
                points.extend(ligne_pts)
                etats.append({
                    "cle": CLE,
                    "edition": ed_id,
                    "millesime": mil,
                    "intitule": INTITULE,
                    "source": src,
                })
                mils.append(mil)
                intitules[INTITULE].add(mil)

    entites = []
    if mils:
        mils_tries = sorted(set(mils))
        entites.append({
            "cle": CLE,
            "intitule_courant": INTITULE,
            "editions": {"premiere": mils_tries[0], "derniere": mils_tries[-1], "millesimes": mils_tries},
            "intitules": [{"intitule": k, "millesimes": sorted(v)} for k, v in intitules.items()],
        })

    for cle, annee, ps, isoles, rapport in series.ecarts_facteur(points):
        typ = "aberrant" if isoles else "revision-forte"
        vals_txt = ", ".join(f"{p['edition']}={p['valeur']}" for p in ps)
        anomalies.append(series.anomalie(
            SERIE, typ,
            f"Valeurs en {annee} écartées d'un facteur {rapport} ({vals_txt}).",
            cle=cle, annee=annee, rapport=rapport,
        ))

    meta = {
        "serie": SERIE,
        "description": "Chronique annuelle des recettes fiscales nettes liées à la composante carbone "
                       "de l'accise sur les énergies (depuis 2014), lue dans les rapports sur l'impact "
                       "environnemental du budget de l'État (Budget vert, source CGDD modèle Elfe).",
        "collections": list(COLLECTIONS),
        "cle": CLE,
        "unite": "Md€",
        "grandeurs": {"recette": "Recettes fiscales nettes liées à la composante carbone de l'accise sur les énergies, en milliards d'euros"},
        "natures": {
            "realisation": "Montant constaté ou provisoire (selon la note de bas de tableau)",
        },
        "editions": editions_couvertes,
        "etats_points": series.etats_points(points),
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Reconnaît les écarts documentés dans `referentiels/entites/correspondances-composante-carbone.json`."""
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
