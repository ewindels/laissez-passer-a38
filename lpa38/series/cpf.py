"""Série `cpf` : chronique annuelle des dépenses et des entrées en formation du compte personnel de
formation (CPF), d'un document officiel à l'autre.

Recalculée à partir des tableaux que le schéma `cpf` a nommés (`famille` dans `tableaux.jsonl`,
`referentiels/schemas/cpf.json`) dans :
- `plf/jaune-formation-professionnelle` (budget et comptes de France compétences, entrées CPF) ;
- `caisse-des-depots/rapport-cpf` (dépenses annuelles CPF constatées par la CDC, formations souscrites) ;
- `senat/divers` (`senat-2026-r887-regulation-cpf`, emplois CPF de France compétences) ;
- `cour-des-comptes/divers` (`cour-des-comptes-2023-formation-salaries`, budget et exécution CPF) ;
- `france-competences/divers` (`france-competences-2025-usage-fonds-2024`, entrées CPF).

Clés :
- `cpf:depenses-france-competences` : emplois de France compétences consacrés au CPF (en M€) ;
- `cpf:depenses-cdc` : dépenses annuelles du CPF constatées par la Caisse des dépôts (en M€) ;
- `cpf:entrees` : nombre annuel d'entrées en formation financées par le CPF (ensemble) ;
- `cpf:entrees-demandeurs-emploi` : entrées en formation CPF des demandeurs d'emploi ;
- `cpf:entrees-actifs-occupes` : entrées en formation CPF des actifs occupés (salariés et autres).

Contrôles (`lpa38 series --anomalies`) :
- `somme-publics` : vérifie que `demandeurs-emploi + actifs-occupes == ensemble` (à 100 près) ;
- `aberrant` / `revision-forte` : écart d'un facteur ≥ 10 entre deux éditions pour une même année.
"""

import os
from collections import defaultdict

from .. import schemas, series
from ..parseur.texte import parse_nombre

SERIE = "cpf"
COLLECTIONS = (
    "plf/jaune-formation-professionnelle",
    "caisse-des-depots/rapport-cpf",
    "senat/divers",
    "cour-des-comptes/divers",
    "france-competences/divers",
)
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-cpf.json")
LISTES = ("ecarts_reconnus",)

ENTITES_META = {
    "cpf:depenses-france-competences": ("Dépenses du CPF financées par France compétences", "depense", "M€"),
    "cpf:depenses-cdc": ("Dépenses annuelles du CPF constatées par la Caisse des dépôts", "depense", "M€"),
    "cpf:entrees": ("Entrées en formation financées par le CPF (ensemble)", "entrees", "entrées"),
    "cpf:entrees-demandeurs-emploi": ("Entrées en formation financées par le CPF (demandeurs d'emploi)", "entrees", "entrées"),
    "cpf:entrees-actifs-occupes": ("Entrées en formation financées par le CPF (actifs occupés)", "entrees", "entrées"),
}

PERIM_CLE = {
    ("depense", "france-competences"): "cpf:depenses-france-competences",
    ("depense", "cdc"): "cpf:depenses-cdc",
    ("entrees", "ensemble"): "cpf:entrees",
    ("entrees", "demandeurs-emploi"): "cpf:entrees-demandeurs-emploi",
    ("entrees", "actifs-occupes"): "cpf:entrees-actifs-occupes",
}

ETATS = {None: "chiffre", "neant": "sans-objet", "nc": "non-chiffre", "nd": "non-disponible", "vide": "vide"}


def _valeur(t, i, j, unite_src):
    """Lit la cellule (i, j) ; convertit Md€ en M€ et gère les appels de note (`*`)."""
    v, est, brut = schemas.cellule(t, i, j)
    txt = " ".join(brut.split())
    if not txt:
        return None, "vide", "", False
    if txt in ("-", "–", "—"):
        return None, "sans-objet", txt, False
    provisoire = txt.endswith("*")
    propre = txt.rstrip("*").strip()
    if v is None:
        v = parse_nombre(propre)
        if v is None:
            return None, ETATS.get(est, "autre"), txt, provisoire
    if unite_src == "Md€":
        v = v * 1000.0
    r = round(v, 3)
    return (int(r) if r == int(r) else r), "chiffre", txt, provisoire


def charger(cat, doc_dir):
    """Les éditions dont au moins un tableau porte le schéma `cpf`."""
    def lire(entry, out):
        tabs = series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") == SERIE)
        return {"tableaux": tabs} if tabs else None

    eds = []
    for col in COLLECTIONS:
        eds.extend(series.editions_collection(cat, doc_dir, col, "tableaux.jsonl", lire))
    return sorted(eds, key=lambda x: (x["millesime"], x["id"]))


def construire(eds, ref):
    """Construit `(entites, points, etats, anomalies, meta)` de la série `cpf`."""
    points, etats, anomalies = [], [], []
    editions_couvertes = []
    mils_par_cle = defaultdict(set)
    etats_vus = set()

    for ed in eds:
        ed_id, mil = ed["id"], ed["millesime"]
        editions_couvertes.append({"id": ed_id, "millesime": mil})
        for t in ed["tableaux"]:
            fam = t["famille"]
            src = f"{ed_id}#{t['id']}"
            for i, rdims in fam["rangees"]:
                for j, cdims in fam["colonnes"]:
                    dims = {**rdims, **cdims}
                    grandeur = dims["grandeur"]
                    perim = dims.get("perimetre")
                    cle = PERIM_CLE.get((grandeur, perim))
                    if not cle:
                        continue
                    unite_src = dims.get("unite") or ("M€" if grandeur == "depense" else "entrées")
                    val, etat, txt, prov = _valeur(t, i, j, unite_src)
                    if etat == "vide":
                        continue
                    ref_pt = "provisoire" if prov else dims.get("reference", "constate")
                    unite_out = "M€" if grandeur == "depense" else "entrées"
                    points.append({
                        "cle": cle,
                        "annee": dims["exercice"],
                        "grandeur": grandeur,
                        "nature": dims["nature"],
                        "reference": ref_pt,
                        "valeur": val,
                        "etat": etat,
                        "brut": txt,
                        "unite": unite_out,
                        "edition": ed_id,
                        "millesime": mil,
                        "source": src,
                        "cellule": series.cellule(t, i, j),
                    })
                    if etat == "chiffre":
                        mils_par_cle[cle].add(mil)
                        k_etat = (cle, ed_id, src)
                        if k_etat not in etats_vus:
                            etats_vus.add(k_etat)
                            etats.append({
                                "cle": cle,
                                "edition": ed_id,
                                "millesime": mil,
                                "intitule": ENTITES_META[cle][0],
                                "source": src,
                            })

    entites = []
    for cle, (intitule, _gr, _u) in ENTITES_META.items():
        if not mils_par_cle[cle]:
            continue
        mils_tries = sorted(mils_par_cle[cle])
        entites.append({
            "cle": cle,
            "intitule_courant": intitule,
            "editions": {"premiere": mils_tries[0], "derniere": mils_tries[-1], "millesimes": mils_tries},
            "intitules": [{"intitule": intitule, "millesimes": mils_tries}],
        })

    # Contrôle somme des publics (demandeurs d'emploi + actifs occupés ≈ ensemble)
    par_ed_an = defaultdict(dict)
    for p in points:
        if p["grandeur"] == "entrees" and p["etat"] == "chiffre":
            par_ed_an[(p["edition"], p["annee"])][p["cle"]] = p["valeur"]
    for (ed_id, annee), vals in sorted(par_ed_an.items()):
        if {"cpf:entrees", "cpf:entrees-demandeurs-emploi", "cpf:entrees-actifs-occupes"} <= set(vals):
            somme = vals["cpf:entrees-demandeurs-emploi"] + vals["cpf:entrees-actifs-occupes"]
            ecart = somme - vals["cpf:entrees"]
            if abs(ecart) > 100:
                anomalies.append(series.anomalie(
                    SERIE, "somme-publics",
                    f"En {annee} ({ed_id}), demandeurs d'emploi + actifs occupés = {somme} ≠ ensemble {vals['cpf:entrees']} (écart {ecart:+d}).",
                    edition=ed_id, annee=annee, cle="cpf:entrees", ecart=ecart,
                ))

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
        "description": "Chronique annuelle des dépenses du compte personnel de formation (emplois France "
                       "compétences et dépenses constatées par la Caisse des dépôts, en M€) et du nombre "
                       "d'entrées en formation (ensemble et par public), lue dans les Jaunes budgétaires "
                       "Formation professionnelle, les rapports annuels CDC, France compétences, Sénat et Cour des comptes.",
        "collections": list(COLLECTIONS),
        "grandeurs": {
            "depense": "Dépenses annuelles du CPF en millions d'euros (M€)",
            "entrees": "Nombre annuel d'entrées en formation ou de formations souscrites financées par le CPF",
        },
        "natures": {
            "realisation": "Montant ou volume constaté (comptes clos, constaté ou provisoire)",
            "prevision": "Budget initial, budget rectificatif ou prévision (hypotheses CDC)",
        },
        "editions": editions_couvertes,
        "etats_points": series.etats_points(points),
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Reconnaît les écarts documentés dans `referentiels/entites/correspondances-cpf.json`."""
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
