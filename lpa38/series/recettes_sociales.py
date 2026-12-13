"""Série `recettes-sociales` : contributions sociales (hors CSG), impôts et taxes bruts affectés
aux organismes de sécurité sociale (en millions d'euros), d'un rapport de la Commission des comptes
de la sécurité sociale (CCSS) à l'autre.

Lue dans le tableau de synthèse des contributions sociales (hors CSG), impôts et taxes bruts affectés
aux organismes de sécurité sociale (`ccss/comptes-securite-sociale`, section 1.4 « Les autres
contributions, impôts et taxes », éditions 2020 à 2026, couvrant les années 2018 à 2027).

Clés : `recette-sociale:<slug>` (avec renommages suivis dans
`referentiels/entites/correspondances-recettes-sociales.json`).

Contrôles (`lpa38 series --anomalies`) :
- `somme-recettes-sociales` : dans chaque édition et chaque année, la somme des lignes de détail
  correspond au total « Contributions sociales et recettes fiscales brutes » (tolérance : 1 M€ par ligne) ;
- `aberrant` / `revision-forte` : écart d'un facteur ≥ 10 entre deux éditions pour une même année
  (au-dessus de 5 M€) ;
- `rupture-intitule` : changement brusque d'intitulé sur une même clé entre deux éditions consécutives.
"""

import os
import re
import unicodedata
from collections import defaultdict

from .. import series
from ..parseur.texte import deux_montants_lus, parse_nombre, slug

SERIE = "recettes-sociales"
COLLECTION = "ccss/comptes-securite-sociale"
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-recettes-sociales.json")
LISTES = ("renommages", "ecarts_reconnus")

CLE_TOTAL = "recette-sociale:contributions-sociales-et-recettes-fiscales-brutes"
_ANNEE = re.compile(r"(20\d{2})\s*(\(p\))?", re.I)
_IGNORE_LIGNE = re.compile(r"^\s*(?:source|s\s+dss|s\s+dsssdepf)", re.I)


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c))


def _est_tableau_itaf(t):
    """Vrai si `t` est le tableau de synthèse des contributions sociales (hors CSG), impôts et taxes
    bruts affectés aux organismes de sécurité sociale (section 1.4, éditions 2020+)."""
    lignes = t.get("lignes") or []
    if len(lignes) < 10:
        return False
    nom = _norm((t.get("nom") or "") + " " + (t.get("legende") or ""))
    if "affectataire" in nom:
        return False
    if "bruts affectes aux organismes de securite sociale" not in nom:
        return False
    debut = _norm(" ".join(" ".join(r[:1]) for r in lignes[:6]))
    return "tabac" in debut and ("tva" in debut or "salaires" in debut)


def _colonnes_annees(t):
    """Repère la ligne d'en-tête et les colonnes d'années : `(index_depart_donnees, [(col_j, annee, est_prev)])`."""
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    if any(_ANNEE.search(c or "") for c in cols):
        hdr, start = cols, 0
    elif lignes and any(_ANNEE.search(c or "") for c in lignes[0]):
        hdr, start = lignes[0], 1
    else:
        return None, []
    out = []
    for j, c in enumerate(hdr):
        matches = _ANNEE.findall(c or "")
        if len(matches) == 1:
            yr, pflag = matches[0]
            out.append((j, int(yr), bool(pflag)))
        elif len(matches) > 1:
            # Ex. CCSS 2022 : « 2019 2020 % » en colonne 1 couvre les colonnes 1 (2019) et 2 (2020)
            for k, (yr, pflag) in enumerate(matches):
                if j + k < len(hdr):
                    out.append((j + k, int(yr), bool(pflag)))
    return start, out


def _valeur(brut):
    """Lit une cellule numérique en M€ ; rejette les cellules à plusieurs montants ou évolutions."""
    txt = " ".join((brut or "").split())
    if not txt:
        return None, "vide"
    if txt in ("-", "–", "—"):
        return None, "sans-objet"
    if "%" in txt or "++" in txt or "--" in txt or deux_montants_lus(txt):
        return None, "ignore"
    # Rejette les cellules fusionnées du type « 18 - 0 » ou « 132 15 »
    if re.search(r"\d\s+-\s*\d|\d\s*,\s*\d\s+\d", txt):
        return None, "ignore"
    # Nettoie un signe moins séparé par un espace (« - 23 » → « -23 »)
    net = re.sub(r"^-\s+(\d)", r"-\1", txt)
    v = parse_nombre(net)
    if v is None:
        return None, "autre"
    r = round(v, 3)
    return (int(r) if r == int(r) else r), "chiffre"


def _nettoyer_libelle(lib):
    """Nettoie un libellé imprimé (espaces, astérisque final)."""
    lib = " ".join((lib or "").split())
    return re.sub(r"\s*\*+$", "", lib).strip()


def charger(cat, doc_dir):
    """Les éditions CCSS qui contiennent le tableau de synthèse des impôts et taxes affectés."""
    def lire(entry, out):
        tabs = series.tableaux(out, _est_tableau_itaf)
        return {"tableaux": tabs} if tabs else None
    return series.editions_collection(cat, doc_dir, COLLECTION, "tableaux.jsonl", lire)


def _lire_tableau(t, ed_id, mil, resoudre, ent_map, points, etats, anomalies):
    """Lit les lignes d'un tableau ITAF dans `points`, `etats`, `ent_map` et vérifie la somme."""
    start, ycols = _colonnes_annees(t)
    if not ycols:
        return
    lignes = t.get("lignes") or []
    src = f"{ed_id}#{t['id']}"
    totaux_col = {}
    sommes_col = defaultdict(lambda: [0.0, 0])

    for i in range(start, len(lignes)):
        row = lignes[i]
        if not row:
            continue
        lib_brut = _nettoyer_libelle(row[0])
        if not lib_brut or _IGNORE_LIGNE.match(lib_brut):
            continue
        cle_brute = f"recette-sociale:{slug(lib_brut)}"
        cle = CLE_TOTAL if "recettes-fiscales-brutes-tous-affectataires" in cle_brute else resoudre(cle_brute)
        est_total = (cle == CLE_TOTAL)

        ligne_pts = _lire_ligne(t, row, i, ycols, cle, ed_id, mil, src)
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


def _lire_ligne(t, row, i, ycols, cle, ed_id, mil, src):
    """Lit les cellules d'année d'une rangée `row` en liste de points."""
    out = []
    for j, annee, est_prev in ycols:
        if j >= len(row):
            continue
        val, etat = _valeur(row[j])
        if etat in ("vide", "ignore"):
            continue
        nature = "prevision" if (est_prev or annee >= mil) else "realisation"
        out.append({
            "cle": cle,
            "annee": annee,
            "grandeur": "recette",
            "nature": nature,
            "reference": "prevision" if nature == "prevision" else "realise",
            "valeur": val,
            "etat": etat,
            "brut": " ".join((row[j] or "").split()),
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
