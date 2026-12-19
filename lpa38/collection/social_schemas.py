"""Lecteurs Python des schémas de famille sociaux (`exonerations-sociales` et `recettes-sociales`).

Ces collections utilisent le parseur générique, mais leurs tableaux de synthèse ont des en-têtes
hétérogènes (en-têtes parfois dans la première ligne du corps, colonnes fusionnées « 2019 2020 % »,
colonnes de code avant le libellé). Ce module reconnaît les formes, nomme les rangées et colonnes
et pose `t["famille"]` au build (`schemas.appliquer`).
"""

import re
from collections import defaultdict

from ..parseur.texte import norm_libelle as _norm, parse_nombre

_ANNEE = re.compile(r"\b(20\d{2})\b")
_ANNEE_P = re.compile(r"(20\d{2})\s*(\(p\))?", re.I)
_JETON_COL = re.compile(r"\b(20\d{2})\b|\b(?:evol\w*)\b|%", re.I)

_BRANCHE = (
    "branche maladie", "branche at", "branche accident", "branche famille",
    "branche vieillesse", "branche autonomie", "synthese par branche",
    "crise covid", "crise sanitaire", "plan d'urgence", "compensation par mesures",
    "versements au titre de la compensation", "solde de la compensation",
    "numerotation des dispositifs",
)
_CODE_SEUL = re.compile(r"^\s*(?:[\d\s]+|\[?\d+\]?|codes?|n°\s*de\s*fiche)\s*$", re.I)
_IGNORE_EXO = re.compile(
    r"^\s*(?:source|champ|dispositifs|mesures\s+compensees\s+existantes|n°\s*de\s*fiche|"
    r"en\s+millions|code\b|codes\b|mission\s+|les\s+recettes\s+fiscales|"
    r"total\s+rendement|sous-total\b|dont\b|\(\d+\)\s*dont\b)",
    re.I,
)
_IGNORE_ITAF = re.compile(r"^\s*(?:source|s\s+dss|s\s+dsssdepf)", re.I)


def _millesime(doc_id):
    m = _ANNEE.search(doc_id or "")
    return int(m.group(1)) if m else None


# ── Exonérations sociales (PLFSS Annexe 4 / 5) ───────────────────────────────


def _classer_exo(t, millesime):
    """Forme d'un tableau d'exonérations (`robss`, `hors-robss`, `asso`), ou None."""
    lignes = t.get("lignes") or []
    if len(lignes) < 3:
        return None
    cols = t.get("colonnes") or []
    nom = _norm((t.get("nom") or "") + " " + (t.get("legende") or ""))
    cols_txt = _norm(" ".join(cols))
    if any(b in nom or b in cols_txt for b in _BRANCHE):
        return None
    if "assiette exemptee" in cols_txt or "exemption d'assiette" in cols_txt or "vecteur" in cols_txt:
        return None
    if "affectation de recettes fiscales" in nom or "neutralite financiere" in nom:
        return None
    if "total asso" in cols_txt and "total robss" in cols_txt:
        return "asso"

    debut = _norm(" ".join(" ".join(r[:3]) for r in lignes[:10]))
    if not any(k in debut for k in (
        "allegements generaux", "reduction generale des cotisations",
        "exonerations non compensees", "exonerations a vocation generale",
    )):
        return None
    if "hors robss" in nom or "hors-robss" in nom or "hors robss" in cols_txt or "hors-robss" in cols_txt:
        return "hors-robss"
    # En PLFSS 2022, le tableau hors-ROBSS (p014-t237) hérite du titre « champ ROBSS »
    if millesime and millesime >= 2020 and "allegements generaux" in debut and len(lignes) <= 25:
        r0_nums = [parse_nombre(c) for c in lignes[0] if parse_nombre(c) is not None]
        if r0_nums and max(r0_nums) < 25000:
            return "hors-robss"
    if any(k in nom for k in (
        "champs robss", "champ robss", "synthese par dispositif", "synthese : cout",
        "cout total des exonerations", "avant et apres mesures", "effet des mesures",
        "elements financiers globaux",
    )) or (millesime in (2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022) and "introduction" in nom):
        return "robss"
    return None


def _col_libelle_exo(lignes):
    """Indice de la colonne portant le libellé du dispositif (0 ou 1 si la colonne 0 est un code)."""
    scores = defaultdict(int)
    for r in lignes[:12]:
        for j, c in enumerate(r[:3]):
            txt = " ".join((c or "").split())
            if len(txt) >= 10 and not _CODE_SEUL.match(txt) and parse_nombre(txt) is None:
                scores[j] += len(txt)
    return max(scores, key=scores.get) if scores else 0


def _colonnes_fusionnees(cell_txt, lignes, ncols, forme, millesime):
    """Aligne une cellule d'en-tête regroupant plusieurs années et évolutions sur les colonnes de montants."""
    cn = _norm(cell_txt)
    jetons = []
    for m in _JETON_COL.finditer(cn):
        if m.group(1):
            yr = int(m.group(1))
            if 2005 <= yr <= 2030:
                jetons.append(yr)
        else:
            jetons.append(None)
    if sum(1 for x in jetons if x is not None) < 2:
        return []
    j0 = None
    for row in lignes[:6]:
        for j, c in enumerate(row):
            if j == 0:
                continue
            txt = " ".join((c or "").split())
            if not txt or "%" in txt:
                continue
            v = parse_nombre(txt)
            if v is not None and v > 100:
                j0 = j
                break
        if j0 is not None:
            break
    if j0 is None:
        return []
    out = []
    for k, yr in enumerate(jetons):
        if yr is not None and j0 + k < ncols:
            est_p = millesime is not None and yr >= millesime - 1
            out.append([j0 + k, {"grandeur": "cout", "perimetre": forme, "exercice": yr,
                                 "nature": "prevision" if est_p else "realisation",
                                 "reference": "tendanciel" if est_p else "constate"}])
    return out


def _colonnes_exo_pluriannuel(t, forme, millesime):
    """Colonnes de mesure `[[j, dims]…]` d'un tableau pluriannuel ROBSS ou hors-ROBSS."""
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    cols_norm = [_norm(c) for c in cols]

    if any("apres mesures" in c for c in cols_norm):
        out = []
        for j, c in enumerate(cols_norm):
            m = _ANNEE.search(c)
            if not m:
                continue
            yr = int(m.group(1))
            if "apres mesures" in c:
                out.append([j, {"grandeur": "cout", "perimetre": forme, "exercice": yr,
                                "nature": "prevision", "reference": "plfss"}])
            elif "avant mesures" in c:
                out.append([j, {"grandeur": "cout", "perimetre": forme, "exercice": yr,
                                "nature": "prevision", "reference": "tendanciel"}])
        if out:
            return out

    out = []
    for j, c in enumerate(cols):
        cn = _norm(c)
        if "tableau " in cn:
            continue
        if ("evolution" in cn or "%" in cn) and re.search(r"20\d{2}\s*[-/]\s*20\d{2}", cn):
            continue
        yrs = [int(y) for y in _ANNEE.findall(c or "") if 2005 <= int(y) <= 2030]
        if len(yrs) == 1:
            yr = yrs[0]
            est_p = "(p)" in cn or (millesime is not None and yr >= millesime - 1)
            out.append([j, {"grandeur": "cout", "perimetre": forme, "exercice": yr,
                            "nature": "prevision" if est_p else "realisation",
                            "reference": "tendanciel" if est_p else "constate"}])
        elif len(yrs) >= 2:
            out.extend(_colonnes_fusionnees(c, lignes, len(cols), forme, millesime))
    if out:
        return out

    for row in lignes[:3]:
        for c in row:
            yrs = [int(y) for y in _ANNEE.findall(c or "") if 2005 <= int(y) <= 2030]
            if len(yrs) >= 2 and "tableau " not in _norm(c):
                if out := _colonnes_fusionnees(c, lignes, len(cols), forme, millesime):
                    return out

    if lignes and millesime:
        num_cols = [
            j for j, cell in enumerate(lignes[0])
            if (txt := " ".join((cell or "").split())) and "%" not in txt
            and (v := parse_nombre(txt)) is not None and v > 100
        ]
        if len(num_cols) == 3:
            return [
                [num_cols[0], {"grandeur": "cout", "perimetre": forme, "exercice": millesime - 2,
                               "nature": "realisation", "reference": "constate"}],
                [num_cols[1], {"grandeur": "cout", "perimetre": forme, "exercice": millesime - 1,
                               "nature": "prevision", "reference": "tendanciel"}],
                [num_cols[2], {"grandeur": "cout", "perimetre": forme, "exercice": millesime,
                               "nature": "prevision", "reference": "tendanciel"}],
            ]
    return []


def _colonnes_exo_asso(t, millesime):
    """Colonnes de mesure `[[j, dims]…]` d'un tableau Total ASSO / Total ROBSS / Total Hors ROBSS."""
    cols = t.get("colonnes") or []
    nom = (t.get("nom") or "") + " " + " ".join(cols)
    yrs = [int(y) for y in _ANNEE.findall(nom) if 2018 <= int(y) <= 2030]
    annee = yrs[-1] if yrs else millesime
    if annee is None:
        return []
    est_p = millesime is not None and annee >= millesime - 1
    nature = "prevision" if est_p else "realisation"
    ref = "tendanciel" if est_p else "constate"
    out = []
    for j, c in enumerate(cols):
        cn = _norm(c)
        if "total asso" in cn:
            perim = "asso"
        elif "total robss" in cn:
            perim = "robss"
        elif "total hors robss" in cn or "total hors-robss" in cn:
            perim = "hors-robss"
        else:
            continue
        out.append([j, {"grandeur": "cout", "perimetre": perim, "exercice": annee,
                        "nature": nature, "reference": ref}])
    return out


def _nettoyer_libelle_exo(lib):
    lib = " ".join((lib or "").split())
    lib = re.sub(r"^\d{1,2}\s+(?=[A-ZÉÈÊÀÂÎÔÙÇ])", "", lib)
    lib = re.sub(r"\s*[\*†]+$", "", lib)
    lib = re.sub(r"\s*/\s*AG\s*$", "", lib, flags=re.I)
    return lib.strip()


def _rangees_exo(lignes):
    """Rangées nommées `[[i, {"libelle": …}]…]` d'un tableau d'exonérations."""
    j_lib = _col_libelle_exo(lignes)
    rangees = []
    for i, row in enumerate(lignes):
        if j_lib >= len(row):
            continue
        lib = _nettoyer_libelle_exo(row[j_lib])
        if not lib and j_lib > 0:
            lib = _nettoyer_libelle_exo(row[0])
        if not lib or len(lib) < 4 or len(lib) > 160 or _IGNORE_EXO.match(lib):
            continue
        if _CODE_SEUL.match(lib) or parse_nombre(lib) is not None:
            continue
        rangees.append([i, {"libelle": lib}])
    return rangees


def lire_exonerations(schema, blocks, doc_id):
    """Applique le schéma `exonerations-sociales` aux tableaux de `plfss/annexe-exonerations`."""
    mil = _millesime(doc_id)
    lus = []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = b["tableau"]
        forme = _classer_exo(t, mil)
        if forme is None:
            continue
        colonnes = _colonnes_exo_asso(t, mil) if forme == "asso" else _colonnes_exo_pluriannuel(t, forme, mil)
        if not colonnes:
            continue
        rangees = _rangees_exo(t.get("lignes") or [])
        if len(rangees) < 2:
            continue
        t["famille"] = {
            "nom": schema["famille"],
            "forme": forme,
            "rangees": rangees,
            "colonnes": colonnes,
            "ecarts": [],
        }
        lus.append(b)
    return lus


# ── Recettes sociales (CCSS, section 1.4 ITAF) ───────────────────────────────


def _est_tableau_itaf(t):
    lignes = t.get("lignes") or []
    if len(lignes) < 10:
        return False
    nom = _norm((t.get("nom") or "") + " " + (t.get("legende") or ""))
    if "affectataire" in nom or "bruts affectes aux organismes de securite sociale" not in nom:
        return False
    debut = _norm(" ".join(" ".join(r[:1]) for r in lignes[:6]))
    return "tabac" in debut and ("tva" in debut or "salaires" in debut)


def _colonnes_itaf(t, millesime):
    """Repère `(index_depart_donnees, [[j, dims]…])` pour un tableau ITAF CCSS."""
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    if any(_ANNEE_P.search(c or "") for c in cols):
        hdr, start = cols, 0
    elif lignes and any(_ANNEE_P.search(c or "") for c in lignes[0]):
        hdr, start = lignes[0], 1
    else:
        return None, []
    out = []
    for j, c in enumerate(hdr):
        matches = _ANNEE_P.findall(c or "")
        if len(matches) == 1:
            yr, pflag = int(matches[0][0]), bool(matches[0][1])
            est_p = pflag or (millesime is not None and yr >= millesime)
            out.append([j, {"grandeur": "recette", "exercice": yr,
                            "nature": "prevision" if est_p else "realisation",
                            "reference": "prevision" if est_p else "constate"}])
        elif len(matches) > 1:
            for k, (yr_s, pflag) in enumerate(matches):
                if j + k < len(hdr):
                    yr = int(yr_s)
                    est_p = bool(pflag) or (millesime is not None and yr >= millesime)
                    out.append([j + k, {"grandeur": "recette", "exercice": yr,
                                        "nature": "prevision" if est_p else "realisation",
                                        "reference": "prevision" if est_p else "constate"}])
    return start, out


def _nettoyer_libelle_itaf(lib):
    lib = " ".join((lib or "").split())
    return re.sub(r"\s*\*+$", "", lib).strip()


def lire_recettes(schema, blocks, doc_id):
    """Applique le schéma `recettes-sociales` aux tableaux ITAF de `ccss/comptes-securite-sociale`."""
    mil = _millesime(doc_id)
    lus = []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = b["tableau"]
        if not _est_tableau_itaf(t):
            continue
        start, colonnes = _colonnes_itaf(t, mil)
        if not colonnes:
            continue
        rangees = []
        for i, row in enumerate(t.get("lignes") or []):
            if i < start or not row:
                continue
            lib = _nettoyer_libelle_itaf(row[0])
            if not lib or _IGNORE_ITAF.match(lib):
                continue
            rangees.append([i, {"libelle": lib}])
        if not rangees:
            continue
        t["famille"] = {
            "nom": schema["famille"],
            "forme": "itaf",
            "rangees": rangees,
            "colonnes": colonnes,
            "ecarts": [],
        }
        lus.append(b)
    return lus
