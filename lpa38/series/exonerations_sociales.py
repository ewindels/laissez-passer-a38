"""Série `exonerations-sociales` : coût annuel des allègements généraux de cotisations sociales et des
exonérations ciblées (en millions d'euros, en droits constatés), d'une édition de l'annexe exonérations
du PLFSS (annexe 5 jusqu'en 2022, annexe 4 depuis 2024) à l'autre.

Lue dans les tableaux de synthèse pluriannuelle et de répartition par champ de la collection
`plfss/annexe-exonerations` (éditions 2008 à 2027, couvrant les années 2006 à 2027) :
- périmètre `robss` : régimes obligatoires de base de sécurité sociale (2006–2027) ;
- périmètre `hors-robss` : FNAL, Unédic et retraites complémentaires Agirc-Arrco (depuis 2018) ;
- périmètre `asso` : ensemble des administrations de sécurité sociale (Total ASSO = ROBSS + hors ROBSS,
  depuis 2020).

Clés : `exoneration:<perimetre>:<slug>` (avec renommages suivis dans
`referentiels/entites/correspondances-exonerations-sociales.json`).

Contrôles (`lpa38 series --anomalies`) :
- `coherence-perimetres` : lorsqu'une édition publie ROBSS, hors ROBSS et Total ASSO pour une même
  année et un même dispositif, vérifie que `ROBSS + hors ROBSS ≈ Total ASSO` (tolérance ±5 M€) ;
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

SERIE = "exonerations-sociales"
COLLECTION = "plfss/annexe-exonerations"
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-exonerations-sociales.json")
LISTES = ("renommages", "ecarts_reconnus")

_ANNEE = re.compile(r"\b(20\d{2})\b")
_BRANCHE = (
    "branche maladie", "branche at", "branche accident", "branche famille",
    "branche vieillesse", "branche autonomie", "synthese par branche",
    "crise covid", "crise sanitaire", "plan d'urgence", "compensation par mesures",
    "versements au titre de la compensation", "solde de la compensation",
    "exemptions d'assiette", "numerotation des dispositifs",
)
_CODE_SEUL = re.compile(r"^\s*(?:[\d\s]+|\[?\d+\]?|codes?|n°\s*de\s*fiche)\s*$", re.I)
_IGNORE_LIBELLE = re.compile(
    r"^\s*(?:source|champ|dispositifs|mesures\s+compensees\s+existantes|n°\s*de\s*fiche|"
    r"en\s+millions|code\b|codes\b|mission\s+|les\s+recettes\s+fiscales|"
    r"total\s+rendement|sous-total\b|dont\b|\(\d+\)\s*dont\b)",
    re.I,
)


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c))


def _classer_tableau(t, millesime):
    """Classe un tableau de `plfss/annexe-exonerations` dans l'une des formes suivies, ou None.
    Rend `(forme, perimetre)` parmi :
    - `('asso', 'asso')` : tableau Total ASSO / Total ROBSS / Total Hors ROBSS pour une année N ;
    - `('hors-robss', 'hors-robss')` : tableau pluriannuel champ hors-ROBSS ;
    - `('robss', 'robss')` : tableau pluriannuel champ ROBSS (allègements généraux et/ou exonérations ciblées).
    """
    lignes = t.get("lignes") or []
    if len(lignes) < 5:
        return None
    cols = t.get("colonnes") or []
    nom = _norm((t.get("nom") or "") + " " + (t.get("legende") or ""))
    cols_txt = _norm(" ".join(cols))
    if any(b in nom or b in cols_txt for b in _BRANCHE):
        return None
    # Exclure les tableaux de compensation par affectation de recettes fiscales (2008-2009)
    if "affectation de recettes fiscales" in nom or "neutralite financiere" in nom:
        return None

    # 1. Tableau Total ASSO (colonnes « Total ASSO » et « Total ROBSS »)
    if "total asso" in cols_txt and "total robss" in cols_txt:
        return ("asso", "asso")

    debut = _norm(" ".join(" ".join(r[:3]) for r in lignes[:10]))
    a_dispositif = any(k in debut for k in (
        "allegements generaux", "reduction generale des cotisations",
        "exonerations non compensees", "exonerations a vocation generale",
    ))
    if not a_dispositif:
        return None

    # 2. Tableau champ hors-ROBSS
    if "hors robss" in nom or "hors-robss" in nom or "hors robss" in cols_txt or "hors-robss" in cols_txt:
        return ("hors-robss", "hors-robss")
    # En PLFSS 2022, le tableau hors-ROBSS (p014-t237) est rattaché par erreur au titre précédent « champ ROBSS »
    # mais son premier montant d'allègements généraux est ~8 Md€ (< 25 Md€) au lieu de ~47 Md€ en ROBSS.
    if millesime >= 2020 and "allegements generaux" in debut and len(lignes) <= 25:
        r0_nums = [parse_nombre(c) for c in lignes[0] if parse_nombre(c) is not None]
        if r0_nums and max(r0_nums) < 25000:
            return ("hors-robss", "hors-robss")

    # 3. Tableau champ ROBSS (synthèse pluriannuelle ou avant/après mesures PLFSS 2027)
    if any(k in nom for k in (
        "champs robss", "champ robss", "synthese par dispositif", "synthese : cout",
        "cout total des exonerations", "avant et apres mesures", "effet des mesures",
    )) or (millesime in (2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022) and "introduction" in nom):
        return ("robss", "robss")

    return None


def _col_libelle(lignes, cols):
    """Indice de la colonne contenant le libellé du dispositif (0 ou 1 si la colonne 0 est un code)."""
    # Compter sur les 10 premières lignes quelle colonne contient le texte le plus long non numérique
    scores = defaultdict(int)
    for r in lignes[:12]:
        for j, c in enumerate(r[:3]):
            txt = " ".join((c or "").split())
            if len(txt) >= 10 and not _CODE_SEUL.match(txt) and parse_nombre(txt) is None:
                scores[j] += len(txt)
    if not scores:
        return 0
    return max(scores, key=scores.get)


def _colonnes_pluriannuel(t, millesime):
    """Pour un tableau pluriannuel (ROBSS ou hors-ROBSS), repère les colonnes d'années :
    `[(col_j, annee, nature, reference)]`."""
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    # Cas 1 : en-têtes dans `cols` avec années
    # Cas spécial PLFSS 2027 : « 2027 avant mesures » / « 2027 après mesures »
    cols_norm = [_norm(c) for c in cols]
    if any("apres mesures" in c for c in cols_norm):
        out = []
        for j, c in enumerate(cols_norm):
            m = _ANNEE.search(c)
            if not m:
                continue
            yr = int(m.group(1))
            if "apres mesures" in c:
                out.append((j, yr, "prevision", "plfss"))
            elif "avant mesures" in c:
                out.append((j, yr, "prevision", "tendanciel"))
        if out:
            return out

    # En-têtes standards dans `cols`
    out = []
    for j, c in enumerate(cols):
        cn = _norm(c)
        if "evolution" in cn or "%" in cn or "tableau " in cn:
            # Sauf si « Evolution » n'est pas seul et qu'il y a un libellé d'année collé comme « 2026 Evolution »
            if "tableau " in cn:
                continue
            if re.search(r"20\d{2}\s*[-/]\s*20\d{2}", cn):
                continue
        yrs = _ANNEE.findall(c or "")
        if len(yrs) == 1:
            yr = int(yrs[0])
            if 2005 <= yr <= 2030:
                est_p = "(p)" in cn or yr >= millesime - 1
                nature = "prevision" if est_p else "realisation"
                ref = "tendanciel" if nature == "prevision" else "constate"
                out.append((j, yr, nature, ref))
        elif len(yrs) >= 2 and all(2005 <= int(y) <= 2030 for y in yrs) and "tableau " not in cn:
            # Ex. « 2022 2023 (P) 2024 (P) » fusionnés dans une seule cellule d'en-tête
            # Mapper aux colonnes numériques successives
            for k, y in enumerate(yrs):
                if j + k < len(cols):
                    yr = int(y)
                    nature = "prevision" if yr >= millesime - 1 else "realisation"
                    ref = "tendanciel" if nature == "prevision" else "constate"
                    out.append((j + k, yr, nature, ref))
    if out:
        return out

    # Cas 2 : `cols` vide (ex. PLFSS 2018, 2020, 2021, 2022) -> inférer les 3 années (N-2, N-1, N)
    # à partir de la première ligne de montants (« ALLEGEMENTS GENERAUX »)
    if lignes:
        r0 = lignes[0]
        num_cols = []
        for j, cell in enumerate(r0):
            txt = " ".join((cell or "").split())
            if "%" in txt or not txt:
                continue
            v = parse_nombre(txt)
            if v is not None and v > 100:
                num_cols.append(j)
        if len(num_cols) == 3:
            annees = [millesime - 2, millesime - 1, millesime]
            return [
                (num_cols[0], annees[0], "realisation", "constate"),
                (num_cols[1], annees[1], "prevision", "tendanciel"),
                (num_cols[2], annees[2], "prevision", "tendanciel"),
            ]
    return []


def _colonnes_asso(t, millesime):
    """Pour un tableau Total ASSO, repère l'année du tableau et les colonnes Total ASSO / Total ROBSS /
    Total Hors ROBSS : `[(col_j, perimetre, annee)]`."""
    cols = t.get("colonnes") or []
    nom = (t.get("nom") or "") + " " + " ".join(cols)
    yrs = [int(y) for y in _ANNEE.findall(nom) if 2018 <= int(y) <= 2030]
    annee = yrs[-1] if yrs else millesime
    out = []
    for j, c in enumerate(cols):
        cn = _norm(c)
        if "total asso" in cn:
            out.append((j, "asso", annee))
        elif "total robss" in cn:
            out.append((j, "robss", annee))
        elif "total hors robss" in cn or "total hors-robss" in cn:
            out.append((j, "hors-robss", annee))
    return out


def _valeur(brut):
    """Lit une cellule numérique en M€ ; rejette les cellules à plusieurs montants ou évolutions."""
    txt = " ".join((brut or "").split())
    if not txt:
        return None, "vide"
    if txt in ("-", "–", "—"):
        return None, "sans-objet"
    if "%" in txt or "++" in txt or "--" in txt or deux_montants_lus(txt):
        return None, "ignore"
    # Rejette plusieurs montants collés (ex. « 21 173 3 589 », « 9 441 7 162 »)
    if re.search(r"\d,\d+\s+\d|\d\s+\d{3}\s+\d{1,3}\s+\d{3}|\d\s+-\s+\d", txt):
        return None, "ignore"
    v = parse_nombre(txt)
    if v is None:
        return None, "autre"
    r = round(v, 3)
    return (int(r) if r == int(r) else r), "chiffre"


def _nettoyer_libelle(lib):
    """Nettoie un libellé de dispositif (espaces, renvois * / **, code en tête)."""
    lib = " ".join((lib or "").split())
    lib = re.sub(r"^\d{1,2}\s+(?=[A-ZÉÈÊÀÂÎÔÙÇ])", "", lib)
    lib = re.sub(r"\s*[\*†]+$", "", lib)
    lib = re.sub(r"\s*/\s*AG\s*$", "", lib, flags=re.I)
    return lib.strip()


def charger(cat, doc_dir):
    """Les éditions `plfss/annexe-exonerations` contenant au moins un tableau d'exonérations suivi."""
    def lire(entry, out):
        mil = entry["millesime"]
        tabs = series.tableaux(out, lambda t: _classer_tableau(t, mil) is not None)
        return {"tableaux": tabs} if tabs else None
    return series.editions_collection(cat, doc_dir, COLLECTION, "tableaux.jsonl", lire)


def _cellule_recollee(row, cols, j):
    """Texte de la cellule `row[j]`, en recollant un millier coupé sur `j+1` d'en-tête vide (PLFSS 2012)."""
    txt = row[j]
    if (j + 1 < len(row) and j + 1 < len(cols) and not (cols[j + 1] or "").strip()
            and re.fullmatch(r"\d{1,3}", (txt or "").strip())
            and re.fullmatch(r"\d{3}", (row[j + 1] or "").strip())):
        return f"{txt.strip()} {row[j + 1].strip()}"
    return txt


def _lire_ligne_perimetre(t, row, cols, i, pspecs, cle, ed_id, mil, src, vus_ed):
    """Lit les points d'une rangée pour un périmètre donné, sans doublon intra-édition."""
    out = []
    for j, _, annee, nature, reference in pspecs:
        if j >= len(row):
            continue
        cell_txt = _cellule_recollee(row, cols, j)
        val, etat = _valeur(cell_txt)
        if etat in ("vide", "ignore", "autre"):
            continue
        k_uniq = (cle, annee, nature, reference)
        if k_uniq in vus_ed:
            continue
        vus_ed.add(k_uniq)
        out.append({
            "cle": cle,
            "annee": annee,
            "grandeur": "cout",
            "nature": nature,
            "reference": reference,
            "valeur": val,
            "etat": etat,
            "brut": " ".join((cell_txt or "").split()),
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
    """Lit un tableau d'exonérations dans `points`, `etats`, `ent_map` et `par_perim`."""
    classe = _classer_tableau(t, mil)
    if not classe:
        return
    forme, _ = classe
    lignes = t.get("lignes") or []
    cols = t.get("colonnes") or []
    src = f"{ed_id}#{t['id']}"
    j_lib = _col_libelle(lignes, cols)

    if forme == "asso":
        specs = [(j, perim, annee, "prevision" if annee >= mil - 1 else "realisation",
                  "tendanciel" if annee >= mil - 1 else "constate")
                 for j, perim, annee in _colonnes_asso(t, mil)]
    else:
        specs = [(j, forme, annee, nature, reference)
                 for j, annee, nature, reference in _colonnes_pluriannuel(t, mil)]
    if not specs:
        return

    par_p = defaultdict(list)
    for spec in specs:
        par_p[spec[1]].append(spec)

    for i, row in enumerate(lignes):
        if j_lib >= len(row):
            continue
        lib_brut = _nettoyer_libelle(row[j_lib])
        if not lib_brut or len(lib_brut) < 4 or len(lib_brut) > 160 or _IGNORE_LIBELLE.match(lib_brut):
            continue
        if _CODE_SEUL.match(lib_brut) or parse_nombre(lib_brut) is not None:
            continue
        base_slug = slug(lib_brut)
        if not base_slug:
            continue

        for perim, pspecs in par_p.items():
            cle = resoudre(f"exoneration:{perim}:{base_slug}")
            base_canon = cle.split(":", 2)[2] if cle.count(":") >= 2 else base_slug
            ligne_pts = _lire_ligne_perimetre(t, row, cols, i, pspecs, cle, ed_id, mil, src, vus_ed)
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
                cle=f"exoneration:asso:{base_canon}", edition=ed_id, millesime=mil,
                annee=annee, source=src_a, ecart=ecart,
            ))


def _finaliser(ent_map, points, anomalies):
    """Construit les entités triées et ajoute les anomalies de rupture et d'écarts de facteur."""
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
        par_perim, vus_ed = defaultdict(dict), set()
        for t in ed["tableaux"]:
            _lire_tableau(t, ed_id, mil, resoudre, ent_map, points, etats, par_perim, vus_ed)
        _controler_perimetres(par_perim, ed_id, mil, anomalies)

    entites = _finaliser(ent_map, points, anomalies)
    meta = {
        "serie": SERIE,
        "description": "Coût annuel des allègements généraux de cotisations sociales et des exonérations "
                       "ciblées (compensées et non compensées), en millions d'euros en droits constatés, "
                       "par périmètre (ROBSS, hors ROBSS, Total ASSO), lus dans les annexes exonérations "
                       "du PLFSS (annexe 5 jusqu'en 2022, annexe 4 depuis 2024).",
        "collection": COLLECTION,
        "cle": "exoneration:<perimetre>:<slug> (perimetre : robss, hors-robss, asso)",
        "unite": "M€",
        "grandeurs": {"cout": "Coût en droits constatés, en millions d'euros"},
        "natures": {
            "realisation": "Coût constaté (N-2)",
            "prevision": "Coût prévisionnel (N-1 et N, tendanciel ou après mesures PLFSS)",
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
