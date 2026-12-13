"""Série `exonerations-sociales` : coût annuel des allègements généraux de cotisations sociales et des
exonérations ciblées (en millions d'euros, en droits constatés), d'une édition de l'annexe exonérations
du PLFSS (annexe 5 jusqu'en 2022, annexe 4 depuis 2024) à l'autre.

Recalculée à partir des tableaux que le schéma `exonerations-sociales` a nommés (`famille` dans
`tableaux.jsonl`, `referentiels/schemas/exonerations-sociales.json`, collection
`plfss/annexe-exonerations`, éditions 2008 à 2027) et du référentiel
`referentiels/entites/correspondances-exonerations-sociales.json`.

Clés : `exoneration:<perimetre>:<slug>` où `<perimetre>` vaut `robss`, `hors-robss` ou `asso`.

Contrôles (`lpa38 series --anomalies`) :
- `coherence-perimetres` : lorsqu'une édition publie ROBSS, hors ROBSS et Total ASSO pour une même
  année et un même dispositif, vérifie que `ROBSS + hors ROBSS ≈ Total ASSO` (tolérance ±5 M€) ;
- `aberrant` / `revision-forte` : écart d'un facteur ≥ 10 entre deux éditions pour une même année
  (au-dessus de 5 M€) ;
- `rupture-intitule` : changement brusque d'intitulé sur une même clé entre deux éditions consécutives.
"""

import os
import re
from collections import defaultdict

from .. import schemas, series
from ..parseur.texte import deux_montants_lus, parse_nombre, slug

SERIE = "exonerations-sociales"
COLLECTION = "plfss/annexe-exonerations"
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-exonerations-sociales.json")
LISTES = ("renommages", "ecarts_reconnus")


def _cellule_recollee(row, cols, j):
    """Texte de la cellule `row[j]`, en recollant un millier coupé sur `j+1` d'en-tête vide (PLFSS 2012)."""
    txt = row[j] if j < len(row) else ""
    if (j + 1 < len(row) and j + 1 < len(cols) and not (cols[j + 1] or "").strip()
            and re.fullmatch(r"\d{1,3}", (txt or "").strip())
            and re.fullmatch(r"\d{3}", (row[j + 1] or "").strip())):
        return f"{txt.strip()} {row[j + 1].strip()}"
    return None


def _valeur(t, row, cols, i, j):
    """Lit la cellule (i, j) en M€ via `schemas.cellule` (ou recollée si PLFSS 2012)."""
    recolle = _cellule_recollee(row, cols, j)
    if recolle is not None:
        v = parse_nombre(recolle)
        if v is None:
            return None, "autre", recolle
        r = round(v, 3)
        return (int(r) if r == int(r) else r), "chiffre", recolle

    v, _, brut = schemas.cellule(t, i, j)
    txt = " ".join(brut.split())
    if not txt:
        return None, "vide", ""
    if txt in ("-", "–", "—"):
        return None, "sans-objet", txt
    if "%" in txt or "++" in txt or "--" in txt or deux_montants_lus(txt):
        return None, "ignore", txt
    if re.search(r"\d,\d+\s+\d|\d\s+\d{3}\s+\d{1,3}\s+\d{3}|\d\s+-\s+\d", txt):
        return None, "ignore", txt
    if v is None:
        v = parse_nombre(txt)
        if v is None:
            return None, "autre", txt
    r = round(v, 3)
    return (int(r) if r == int(r) else r), "chiffre", txt


def charger(cat, doc_dir):
    """Les éditions `plfss/annexe-exonerations` dont au moins un tableau porte le schéma `exonerations-sociales`."""
    def lire(entry, out):
        tabs = series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") == SERIE)
        return {"tableaux": tabs} if tabs else None
    return series.editions_collection(cat, doc_dir, COLLECTION, "tableaux.jsonl", lire)


def _lire_ligne_perimetre(t, row, cols, i, pcols, cle, ed_id, mil, src, vus_ed):
    """Lit les points d'une rangée pour un périmètre donné, sans doublon intra-édition."""
    out = []
    for j, cdims in pcols:
        val, etat, txt = _valeur(t, row, cols, i, j)
        if etat in ("vide", "ignore", "autre"):
            continue
        annee, nature, reference = cdims["exercice"], cdims["nature"], cdims["reference"]
        k_uniq = (cle, annee, nature, reference)
        if k_uniq in vus_ed:
            continue
        vus_ed.add(k_uniq)
        out.append({
            "cle": cle,
            "annee": annee,
            "grandeur": cdims["grandeur"],
            "nature": nature,
            "reference": reference,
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


def _enregistrer_entite(ent_map, etats, cle, lib_brut, perim, ed_id, mil, src):
    etats.append({
        "cle": cle,
        "edition": ed_id,
        "millesime": mil,
        "intitule": lib_brut,
        "perimetre": perim,
        "source": src,
    })
    ent = ent_map.setdefault(cle, {
        "cle": cle,
        "perimetre": perim,
        "editions": set(),
        "intitules": defaultdict(set),
        "dernier": (-1, ""),
    })
    ent["editions"].add(mil)
    ent["intitules"][lib_brut].add(mil)
    if mil >= ent["dernier"][0]:
        ent["dernier"] = (mil, lib_brut)


def _lire_tableau(t, ed_id, mil, resoudre, ent_map, points, etats, par_perim, vus_ed):
    """Lit un tableau nommé par le schéma `exonerations-sociales` dans `points`, `etats`, `ent_map` et `par_perim`."""
    fam = t["famille"]
    lignes = t.get("lignes") or []
    cols = t.get("colonnes") or []
    src = f"{ed_id}#{t['id']}"

    par_p = defaultdict(list)
    for j, cdims in fam["colonnes"]:
        par_p[cdims["perimetre"]].append((j, cdims))

    for i, rdims in fam["rangees"]:
        if i >= len(lignes):
            continue
        lib_brut = rdims["libelle"]
        base_slug = slug(lib_brut)
        if not base_slug:
            continue
        row = lignes[i]
        for perim, pcols in par_p.items():
            cle = resoudre(f"exoneration:{perim}:{base_slug}")
            base_canon = cle.split(":", 2)[2] if cle.count(":") >= 2 else base_slug
            ligne_pts = _lire_ligne_perimetre(t, row, cols, i, pcols, cle, ed_id, mil, src, vus_ed)
            if not ligne_pts:
                continue
            points.extend(ligne_pts)
            for p in ligne_pts:
                if p["etat"] == "chiffre" and p["valeur"] is not None \
                        and not (mil == 2027 and p["annee"] == 2027 and p["reference"] == "tendanciel"):
                    par_perim[(p["annee"], base_canon)][perim] = (p["valeur"], src)
            _enregistrer_entite(ent_map, etats, cle, lib_brut, perim, ed_id, mil, src)


def _controler_perimetres(par_perim, ed_id, mil, anomalies):
    """Vérifie ROBSS + hors-ROBSS ≈ Total ASSO au sein d'une édition."""
    for (annee, base_canon), vals in sorted(par_perim.items()):
        if not ({"robss", "hors-robss", "asso"} <= set(vals)):
            continue
        v_r, _ = vals["robss"]
        v_h, _ = vals["hors-robss"]
        v_a, src_a = vals["asso"]
        ecart = round((v_r + v_h) - v_a, 3)
        if abs(ecart) > 5:
            anomalies.append(series.anomalie(
                SERIE, "coherence-perimetres",
                f"ROBSS ({v_r:g}) + hors-ROBSS ({v_h:g}) = {v_r + v_h:g} M€ ≠ Total ASSO ({v_a:g} M€) "
                f"pour `{base_canon}` en {annee} (écart {ecart:+g} M€).",
                edition=ed_id, millesime=mil, annee=annee,
                cle=f"exoneration:asso:{base_canon}", source=src_a, ecart=ecart,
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
            "perimetre": e["perimetre"],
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
    """Construit `(entites, points, etats, anomalies, meta)` de la série `exonerations-sociales`."""
    resoudre = series.liens(ref.get("renommages") or ())
    ent_map, points, etats, anomalies = {}, [], [], []
    editions_couvertes = []

    for ed in eds:
        ed_id, mil = ed["id"], ed["millesime"]
        editions_couvertes.append({"id": ed_id, "millesime": mil})
        par_perim = defaultdict(dict)
        vus_ed = set()
        for t in ed["tableaux"]:
            _lire_tableau(t, ed_id, mil, resoudre, ent_map, points, etats, par_perim, vus_ed)
        _controler_perimetres(par_perim, ed_id, mil, anomalies)

    entites = _finaliser(ent_map, points, anomalies)
    meta = {
        "serie": SERIE,
        "description": "Coût annuel des allègements généraux de cotisations sociales et des exonérations "
                       "ciblées (en millions d'euros, en droits constatés), lu dans l'annexe exonérations "
                       "du projet de loi de financement de la sécurité sociale (annexe 5 jusqu'en 2022, "
                       "annexe 4 depuis 2024).",
        "collection": COLLECTION,
        "cle": "exoneration:<perimetre>:<slug>",
        "unite": "M€",
        "perimetres": {
            "robss": "Régimes obligatoires de base de sécurité sociale",
            "hors-robss": "FNAL, Unédic et retraites complémentaires Agirc-Arrco",
            "asso": "Ensemble des administrations de sécurité sociale (Total ASSO = ROBSS + hors ROBSS)",
        },
        "grandeurs": {"cout": "Coût des exonérations en millions d'euros en droits constatés"},
        "natures": {
            "realisation": "Montant constaté",
            "prevision": "Montant prévisionnel (tendanciel ou après mesures PLFSS)",
        },
        "editions": editions_couvertes,
        "etats_points": series.etats_points(points),
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Reconnaît les écarts documentés dans `referentiels/entites/correspondances-exonerations-sociales.json`."""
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
