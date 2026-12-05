"""Série `indicateurs-performance` : suivi des sous-indicateurs de performance (PAP et RAP).

Recalculée à partir des tableaux que le schéma `indicateurs-performance` a nommés (`famille`, dans
`tableaux.jsonl` de `corpus/`) : ses rangées (sous-indicateur, unité, atteinte de la cible) et ses colonnes
(année, nature, référence). Ce que le tableau ne dit pas se lit ici, dans les blocs de l'édition
(`indicateurs`) : l'indicateur (numéro, intitulé, point de vue) dans le titre au-dessus du tableau, le niveau
(mission ou programme), le programme et l'objectif dans les titres de la partie, les blocs de précisions
méthodologiques et d'analyse qui suivent ; la mission, sur le tableau (`famille.mission`, ajoutée par le
parseur `pap_rap`). Ce que vaut une cellule aussi (`_parse_valeur`) : un nombre, une durée, un état (« nd »,
« sans objet »…), une précision imprimée autour du nombre. Le même lecteur sert le contrôle
`couverture-indicateurs` de la construction (`couverture`).

Chaque sous-indicateur reçoit une clé stable (`ind:<programme|mission>:<slug>`) qui permet de
suivre ses prévisions/cibles (PAP) et ses réalisations (RAP) d'une édition à l'autre, sur les
mêmes clés de mission (`mission:<slug>`) et de programme (`programme:PNNN`) que les dépenses
fiscales (`referentiels/entites/nomenclature-budgetaire.json`).

Contrôles :
- `rapprochement-pap-rap` : pour un millésime N présent en PAP et en RAP, la prévision/cible N
  imprimée dans le PAP N est comparée à celle rappelée dans le RAP N.
- `migration-candidate` : même sous-indicateur repéré au niveau programme et au niveau mission
  sur des éditions adjacentes, sans entrée dans `correspondances-indicateurs-performance.json`.
- `valeurs-non-lues` : motifs récurrents (>= 5 points) de cellules en état `autre` contenant au
  moins un chiffre, signe d'une forme numérique ou d'un en-tête non reconnu par le parseur.
"""

import hashlib
import json
import os
import re
from collections import Counter, defaultdict

from .. import schemas, series
from ..collection import pap_rap

SERIE = "indicateurs-performance"
SCHEMA = "indicateurs-performance"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOM_COUVERTURE = "couverture-indicateurs"
HORS_TEXTE = pap_rap.HORS_TEXTE
PROG_RE = pap_rap.PROG_RE
REFERENTIEL = "referentiels/entites/correspondances-indicateurs-performance.json"
NOMENCLATURE = "referentiels/entites/nomenclature-budgetaire.json"
PARSEUR = "pap-rap@2006"
SEUIL_MOTIF_NON_LU = 5

_ANNEE_MOTIF_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_NUM_MOTIF_RE = re.compile(r"\d+(?:[\s\u00a0\u202f]\d+)*(?:[.,]\d+)?")

# Sections et hiérarchie
MISSION_PERF_RE = re.compile(
    r"(?:objectifs\s+et\s+)?indicateurs\s+(?:les\s+plus\s+repr[ée]sentatifs\s+)?de\s+la\s+mission",
    re.I,
)
PERF_DEBUT_RE = re.compile(r"^\s*objectifs\s+et\s+indicateurs(?:\s+de\s+performance)?\s*$", re.I)
PERF_FIN_RE = re.compile(
    r"^\s*(?:justification\s+au\s+premier\s+euro|pr[ée]sentation\s+des\s+cr[ée]dits|"
    r"op[ée]rateurs\b|analyse\s+des\s+co[ûu]ts|r[ée]capitulation\s+des\s+cr[ée]dits|"
    r"pr[ée]sentation\s+(?:du\s+programme|strat[ée]gique)|bilan\s+strat[ée]gique|"
    r"rappel\s+de\s+la\s+pr[ée]sentation|d[ée]penses\s+fiscales|emplois\s+r[ée]mun[ée]r[ée]s)",
    re.I,
)

# Objectifs et indicateurs
OBJ_SEUL_TXT_RE = re.compile(r"^\s*objectif\s*$", re.I)
OBJ_RE = re.compile(
    r"^\s*objectif\s*(?:n°\s*)?(?:([A-Z0-9._-]+(?:\s*\([^)]+\))?)\s*)?(?:[:–\-]\s*|\s+)(.*)$",
    re.I,
)
OBJ_SEUL_RE = re.compile(
    r"^\s*objectif\s+(?:n°\s*)?([A-Z0-9._-]+(?:\s*\([^)]+\))?)\s*[:–\-]?\s*$",
    re.I,
)
OBJ_FIN_PARA_RE = re.compile(
    r"\bOBJECTIF\s+(?:[Nn]°\s*)?(\d+(?:\.\d+)?)\s*(?:[:–\-]\s*|\s+)(.+)$"
)
IND_RE = re.compile(
    r"^\s*indicateur\s*(?:mission\s+)?(?:n°\s*)?(?:([A-Z0-9._-]+)\s*)?(?:[:–\-]\s*|\s+)(.*)$",
    re.I,
)
IND_SEUL_RE = re.compile(r"^\s*indicateur\s*$", re.I)
IND_NUM_SEUL_RE = re.compile(r"^\s*indicateur\s+(?:mission\s+)?(?:n°\s*)?([A-Z0-9._-]+)\s*[:–\-]?\s*$", re.I)
IND_SUITE_RE = re.compile(r"^\s*([A-Z0-9._-]+)\s*[–\-:]\s*(.+)$")
IND_FIN_PARA_RE = re.compile(
    r"\b(?:INDICATEUR\s+(?:mission\s+)?(?:n°\s*)?([A-Z0-9._-]+)\s*(?:[:–\-]\s*|\s+)|Indicateur\s+(?:mission\s+)?(?:([A-Z0-9._-]+)\s*)?:\s*)(.+)$"
)

PDV_RE = re.compile(
    r"\(\s*du\s+point\s+de\s+vue\s+(?:du|de\s+l['’])\s*(citoyen|usager|contribuable)\s*\)",
    re.I,
)
REPRIS_PROG_RE = re.compile(r"^(?:P)?(\d{3})[.\-](\d+(?:\.\d+)*)$", re.I)

METHODO_RE = re.compile(
    r"^\s*(?:pr[ée]cisions\s+m[ée]thodologiques|commentaires\s+techniques|source\s+des\s+donn[ée]es)\b",
    re.I,
)
ANALYSE_RE = re.compile(r"^\s*analyse\s+des\s+r[ée]sultats\b", re.I)

# Valeurs
NUM_RE = re.compile(r"^([+-]?)\s*(\d[\d\s\u00a0\u202f]*(?:,\s*\d+|\.\d+)?)\s*%?$")
NUM_MILLE_POINTS_RE = re.compile(r"^([+-]?)\s*(\d{1,3}(?:\.\d{3}){2,})\s*%?$")
DUREE_RE = re.compile(r"^(\d+)\s*[hH]\s*(\d{2})$")
SEUIL_RE = re.compile(
    r"^(?:>=|<=|≥|≤|⩾|⩽|>|<|>\s*ou\s*=|<\s*ou\s*=)\s*[+-]?\s*\d[\d\s\u00a0]*(?:[.,]\d+)?\s*%?$",
    re.I,
)
INTERVALLE_RE = re.compile(
    r"^(?:entre\s+)?\d[\d\s\u00a0]*(?:[.,]\d+)?\s*(?:-|–|—|à|et)\s*\d[\d\s\u00a0]*(?:[.,]\d+)?\s*%?$",
    re.I,
)
ANNOT_DEBUT_RE = re.compile(r"^\(([^)]+)\)\s+(.+)$")
ANNOT_PREFIXE_COLON_RE = re.compile(r"^([^:]{1,40}):\s*(.+)$")
ANNOT_FIN_PAREN_RE = re.compile(r"^(.*?)\s*(\([^)]*\)\)?|\([^)]+)$")
ANNOT_FIN_ETOILE_TXT_RE = re.compile(r"^(.*\d\s*%?)\s*(\*+\s*\S.*)$")
ANNOT_FIN_ETOILE_RE = re.compile(r"^(.*?)\s*(\*+)$")
ANNOT_FIN_PCRD_RE = re.compile(r"^(.*?)\s+((?:actualisation\s+)?\d+[èe]me\s+PCRD\b.*)$", re.I)
ANNOT_FIN_P_RE = re.compile(r"^(.*\d)\s*([pP])$")
RENVOI_ANNOT_RE = re.compile(r"^(?:[\s()*]+|\(\s*\d+\s*\))$")
SEMI_DEF_RE = re.compile(r"\b(?:semi|quasi)[\s-]+definiti")

ETATS_EXACTS = {
    "nd": "non-determine",
    "n.d": "non-determine",
    "n.d.": "non-determine",
    "non determine": "non-determine",
    "nc": "non-connu",
    "n.c": "non-connu",
    "n.c.": "non-connu",
    "non connu": "non-connu",
    "non su": "non-connu",
    "non disponible": "non-disponible",
    "sans objet": "sans-objet",
    "so": "sans-objet",
    "s.o": "sans-objet",
    "s.o.": "sans-objet",
    "-": "sans-objet",
    "–": "sans-objet",
    "—": "sans-objet",
    "valeur non attendue": "sans-objet",
    "ns": "non-significatif",
    "n.s": "non-significatif",
    "n.s.": "non-significatif",
    "non significatif": "non-significatif",
    "*": "renvoi",
    "(*)": "renvoi",
}

ATTEINTE_MAP = {
    "cible atteinte": "cible-atteinte",
    "amelioration": "amelioration",
    "absence amelioration": "absence-amelioration",
    "donnee non renseignee": "non-renseignee",
    "donnee non retenue": "non-retenue",
}


def _extraire_annotations(brut):
    """Sépare une cellule en (corps, liste d'annotations structurées)."""
    corps = brut
    annots = []
    m = ANNOT_DEBUT_RE.match(corps)
    if m:
        annots.append(f"({m.group(1).strip()})")
        corps = m.group(2).strip()
    m = ANNOT_PREFIXE_COLON_RE.match(corps)
    if m and any(ch.isalpha() for ch in m.group(1)):
        annots.append(m.group(1).strip())
        corps = m.group(2).strip()
    fin = []
    while corps:
        m = ANNOT_FIN_PAREN_RE.match(corps)
        if m and m.group(1).strip():
            fin.append(m.group(2).strip())
            corps = m.group(1).strip()
            continue
        m = ANNOT_FIN_ETOILE_TXT_RE.match(corps)
        if m and m.group(1).strip():
            fin.append(m.group(2).strip())
            corps = m.group(1).strip()
            continue
        m = ANNOT_FIN_ETOILE_RE.match(corps)
        if m and m.group(1).strip():
            fin.append(m.group(2).strip())
            corps = m.group(1).strip()
            continue
        m = ANNOT_FIN_PCRD_RE.match(corps)
        if m and m.group(1).strip():
            fin.append(m.group(2).strip())
            corps = m.group(1).strip()
            continue
        m = ANNOT_FIN_P_RE.match(corps)
        if m and m.group(1).strip():
            fin.append("p")
            corps = m.group(1).strip()
            continue
        break
    annots.extend(reversed(fin))
    return corps, annots


def _classifier_precision(annots):
    """Classe une ou plusieurs annotations de cellule dans le vocabulaire fermé `precision`."""
    if not annots:
        return None
    norm = " ".join(schemas.norm(a) for a in annots)
    if "simulation" in norm:
        return "simulation"
    if "projection" in norm or "prevision" in norm:
        return "prevision"
    if "estim" in norm:
        return "estime"
    if "provisoire" in norm or any(schemas.norm(a) in ("p", "(p)") for a in annots):
        return "provisoire"
    if SEMI_DEF_RE.search(norm):
        return "semi-definitif"
    if all(RENVOI_ANNOT_RE.match(a.strip()) for a in annots):
        return "renvoi"
    return "autre"


def _parse_corps_valeur(texte):
    """Interprète un corps de valeur sans annotation : (valeur numérique ou None, état ou None)."""
    m = NUM_RE.match(texte)
    if m:
        signe, corps = m.group(1), m.group(2)
        num_s = re.sub(r"[\s\u00a0\u202f]", "", corps).replace(",", ".")
        f = float(signe + num_s)
        val = int(f) if "." not in num_s and f.is_integer() else f
        return val, "chiffre"
    m = NUM_MILLE_POINTS_RE.match(texte)
    if m:
        signe, corps = m.group(1), m.group(2)
        return int(signe + corps.replace(".", "")), "chiffre"
    m = DUREE_RE.match(texte)
    if m:
        h, mn = int(m.group(1)), int(m.group(2))
        if mn < 60:
            return (h if mn == 0 else round(h + mn / 60, 4)), "chiffre"
    norm = schemas.norm(texte)
    if norm in ETATS_EXACTS:
        return None, ETATS_EXACTS[norm]
    if SEUIL_RE.match(texte):
        return None, "seuil"
    if INTERVALLE_RE.match(texte):
        return None, "intervalle"
    return None, None


def _parse_valeur(cell):
    """Interprète une cellule de valeur : (valeur numérique ou None, état, brut, precision)."""
    brut = " ".join(cell.split())
    if not brut:
        return None, "vide", "", None
    val, etat = _parse_corps_valeur(brut)
    if etat is not None:
        return val, etat, brut, None
    corps, annots = _extraire_annotations(brut)
    if annots:
        val, etat = _parse_corps_valeur(corps)
        if etat is not None:
            return val, etat, brut, _classifier_precision(annots)
    return None, "autre", brut, None


def _parse_atteinte(cell):
    brut = " ".join(cell.split())
    if not brut:
        return None
    statut = ATTEINTE_MAP.get(schemas.norm(brut), "autre")
    return {"brut": brut, "statut": statut}


def _extract_pdv(text):
    m = PDV_RE.search(text)
    if not m:
        return None, text
    pdv = m.group(1).lower()
    cleaned = " ".join((text[:m.start()] + " " + text[m.end():]).split())
    return pdv, cleaned


def _match_ind_fin_para(txt):
    m = IND_FIN_PARA_RE.search(txt)
    if not m:
        return None
    num = m.group(1) or m.group(2)
    pdv, intit = _extract_pdv(m.group(3).strip())
    return num, intit, pdv


def _table_text(tab):
    """Texte linéaire d'un petit tableau-cadre (titre encadré)."""
    parts = [c.strip() for c in tab.get("colonnes", []) if c.strip()]
    for r in tab.get("lignes", []):
        parts.extend(c.strip() for c in r if c.strip())
    return " ".join(" ".join(parts).split())


def _match_indicateur_bloc(blocks, idx):
    """Si blocks[idx] (ou idx-1 + idx) ouvre un titre d'indicateur, renvoie (num, intitule, pdv, bloc_id)."""
    b = blocks[idx]
    btype = b["type"]
    if btype in HORS_TEXTE:
        return None
    if btype == "tableau":
        tab = b["tableau"]
        if _lu(tab):
            return None
        txt = _table_text(tab)
        m = IND_RE.match(txt)
        if m:
            pdv, intit = _extract_pdv(m.group(2).strip())
            return m.group(1), intit, pdv, b["id"]
        fin = _match_ind_fin_para(txt)
        if fin:
            return (*fin, b["id"])
        return None
    txt = " ".join(b.get("texte", "").split())
    if not txt:
        return None
    # Forme scindée 2020+ : bloc précédent = « INDICATEUR », bloc courant = « 1.1 – Intitulé » ou intitulé seul
    j = idx - 1
    while j >= 0 and blocks[j]["type"] in HORS_TEXTE:
        j -= 1
    if j >= 0 and IND_SEUL_RE.match(blocks[j].get("texte", "").strip()):
        ms = IND_SUITE_RE.match(txt)
        if ms:
            pdv, intit = _extract_pdv(ms.group(2).strip())
            return ms.group(1), intit, pdv, blocks[j]["id"]
        pdv, intit = _extract_pdv(txt)
        return None, intit, pdv, blocks[j]["id"]
    m = IND_RE.match(txt)
    if m and (btype == "titre" or len(txt) < 300):
        # Évite une phrase courante qui commencerait par « Indicateur ... » sans numéro ni « : »
        num, reste = m.group(1), m.group(2).strip()
        if num is None and ":" not in txt[:30] and btype != "titre":
            return None
        pdv, intit = _extract_pdv(reste)
        return num, intit, pdv, b["id"]
    m_num = IND_NUM_SEUL_RE.match(txt)
    if m_num and btype == "titre":
        return m_num.group(1), "", None, b["id"]
    fin = _match_ind_fin_para(txt)
    if fin:
        return (*fin, b["id"])
    return None


def _lu(t):
    """Vrai si le schéma `indicateurs-performance` a lu le tableau `t`."""
    return (t.get("famille") or {}).get("nom") == SCHEMA


def _sous_indicateurs(t, titre):
    """Les sous-indicateurs d'un tableau que le schéma a lu : une rangée par sous-indicateur (son libellé, ou
    `titre`, celui de l'indicateur, quand le tableau n'en imprime pas), ses valeurs dans les colonnes nommées.
    Une rangée qui redit l'en-tête (unité « Unité », des libellés de colonnes pour valeurs) n'est pas lue, ni
    une rangée sans unité ni valeur ; une rangée sans unité qui complète les cellules de la précédente en est
    la suite. Rend (sous-indicateurs, point de vue imprimé en tête de la colonne des libellés)."""
    f, lignes = t["famille"], t.get("lignes") or []
    forme = next(x for x in schemas.charger(SCHEMA, ROOT)["formes"] if x["nom"] == f["forme"])
    specs = f["colonnes"]
    a_libelle = any("intitule" in d for _, d in f["rangees"])
    pdv_col = _extract_pdv(t["colonnes"][0])[0] if a_libelle and t.get("colonnes") else None
    sous = []
    for i, d in f["rangees"]:
        row = lignes[i]
        unite_brut = " ".join(d.get("unite", "").split())
        # Ignore une ligne d'en-tête répétée dans le corps du tableau (sans écarter l'unité « unité »)
        if unite_brut.lower() in ("unité", "unités"):
            cell_hdrs = [row[j] for j, _ in specs if j < len(row) and row[j].strip()]
            if cell_hdrs and all(schemas.colonne(forme, c) is not None and _parse_valeur(c)[1] == "autre"
                                 for c in cell_hdrs):
                continue
        intit = " ".join(d.get("intitule", "").split())
        # Ignore une ligne d'en-tête ou de regroupement sans unité ni valeur
        valeurs = []
        has_val = False
        for j, c in specs:
            val, etat, brut, precision = _parse_valeur(row[j] if j < len(row) else "")
            if etat != "vide":
                has_val = True
            valeurs.append({
                "annee": c.get("exercice"),
                "nature": c.get("nature"),
                "reference": c.get("reference"),
                "brut": brut,
                "valeur": val,
                "etat": etat,
                "precision": precision,
            })
        if not unite_brut and not has_val:
            continue
        # Recolle une ligne de suite sans unité sur le sous-indicateur précédent si elle complète ses cellules
        if not unite_brut and sous and all(
            v["etat"] == "vide" or pv["etat"] in ("vide", "autre")
            for v, pv in zip(valeurs, sous[-1]["valeurs"])
        ):
            prev = sous[-1]
            if intit:
                prev["intitule"] = f"{prev['intitule']} {intit}".strip()
            for v, pv in zip(valeurs, prev["valeurs"]):
                if v["etat"] != "vide":
                    joint = f"{pv['brut']} {v['brut']}".strip() if pv["brut"] else v["brut"]
                    val, etat, brut, precision = _parse_valeur(joint)
                    pv["brut"] = brut
                    pv["valeur"] = val
                    pv["etat"] = etat
                    pv["precision"] = precision
            continue
        sous.append({
            "intitule": intit or titre,
            "unite": unite_brut,
            "atteinte_cible": _parse_atteinte(d["atteinte_cible"]) if "atteinte_cible" in d else None,
            "valeurs": valeurs,
        })
    return sous, pdv_col


def _repris_de(niveau, num_imprime):
    if niveau != "mission" or not num_imprime:
        return None
    m = REPRIS_PROG_RE.match(num_imprime)
    if m:
        return f"P{m.group(1)}:{m.group(2)}"
    return None


def indicateurs(blocks, doc_id):
    """Les indicateurs d'une édition, lus dans ses blocs (`series.blocs`, ou ceux de la construction) : le titre
    au-dessus de chaque tableau que le schéma a lu, et ses titres de partie (niveau, programme, objectif) ; ses
    sous-indicateurs viennent du tableau (`_sous_indicateurs`). Un second tableau lu juste après le premier, sans
    titre, continue le même indicateur. Rend (indicateurs, tableaux) : `tableaux`, les tableaux lus en section
    performance, (id, page), rattachés ou non à un indicateur (contrôle `couverture-indicateurs`)."""
    records, tous = [], []
    vus = {}

    niveau = None          # "mission" ou "programme"
    en_perf = False        # dans la section Objectifs et indicateurs
    prog_code = None
    obj = None             # {"numero": ..., "intitule": ...}
    pending_ind = None     # (num, intitule, pdv, src_id, idx)
    current_rec = None     # dernier indicateur lu, pour attacher methodologie/analyse
    zone_texte = None      # "methodologie" | "analyse" | None

    for i, b in enumerate(blocks):
        btype = b["type"]
        if btype in HORS_TEXTE:
            continue
        txt = " ".join(b.get("texte", "").split()) if btype != "tableau" else ""

        # 1. Transitions de section (mission / programme / section performance)
        if btype == "titre":
            if MISSION_PERF_RE.search(txt):
                niveau = "mission"
                en_perf = True
                prog_code = None
                obj = None
                pending_ind = current_rec = None
                zone_texte = None
                continue
            mp = PROG_RE.match(txt)
            if mp and len(txt) < 200:
                niveau = "programme"
                prog_code = f"P{mp.group(1)}"
                en_perf = False
                obj = None
                pending_ind = current_rec = None
                zone_texte = None
                continue
            if niveau == "programme" and PERF_DEBUT_RE.match(txt):
                en_perf = True
                obj = None
                pending_ind = current_rec = None
                zone_texte = None
                continue
            if en_perf and PERF_FIN_RE.match(txt):
                en_perf = False
                obj = None
                pending_ind = current_rec = None
                zone_texte = None
                continue

        if not en_perf:
            continue

        # 2. Détection d'objectif (titre, fin de paragraphe ou petit tableau encadré)
        if btype == "titre":
            if OBJ_SEUL_TXT_RE.match(txt):
                # Forme scindée 2020+ : « OBJECTIF » seul, puis « 1 – Intitulé » ou intitulé seul
                j = i + 1
                while j < len(blocks) and blocks[j]["type"] in HORS_TEXTE:
                    j += 1
                num_o, intit_o = None, ""
                if j < len(blocks) and blocks[j]["type"] != "tableau":
                    ntxt = " ".join(blocks[j].get("texte", "").split())
                    ms = IND_SUITE_RE.match(ntxt)
                    if ms:
                        num_o, intit_o = ms.group(1).strip(), ms.group(2).strip()
                    else:
                        intit_o = ntxt
                obj = {"numero": num_o, "intitule": intit_o}
                pending_ind = current_rec = None
                zone_texte = None
                continue
            mo_seul = OBJ_SEUL_RE.match(txt)
            if mo_seul:
                # L'intitulé peut être dans le bloc titre suivant
                j = i + 1
                while j < len(blocks) and blocks[j]["type"] in HORS_TEXTE:
                    j += 1
                intit = ""
                if j < len(blocks) and blocks[j]["type"] == "titre" and not IND_RE.match(blocks[j]["texte"]):
                    intit = " ".join(blocks[j]["texte"].split())
                obj = {"numero": mo_seul.group(1).strip(), "intitule": intit}
                pending_ind = current_rec = None
                zone_texte = None
                continue
            mo = OBJ_RE.match(txt)
            if mo and not PERF_DEBUT_RE.match(txt) and not MISSION_PERF_RE.search(txt):
                intit_o = mo.group(2).strip()
                # Si « Indicateur : ... » est collé dans le même bloc titre que « OBJECTIF : ... »
                fin_ind = _match_ind_fin_para(intit_o)
                if fin_ind:
                    m_cut = IND_FIN_PARA_RE.search(intit_o)
                    intit_o = intit_o[:m_cut.start()].strip()
                    pending_ind = (*fin_ind, b["id"], i)
                else:
                    pending_ind = None
                obj = {"numero": mo.group(1).strip() if mo.group(1) else None, "intitule": intit_o}
                current_rec = None
                zone_texte = None
                continue
        elif btype in ("paragraphe", "liste"):
            mo_start = OBJ_RE.match(txt) if txt.lstrip().startswith("OBJECTIF") and len(txt) < 250 else None
            mo_end = OBJ_FIN_PARA_RE.search(txt) if not mo_start else None
            mo_p = mo_start or mo_end
            if mo_p:
                obj = {"numero": mo_p.group(1).strip() if mo_p.group(1) else None, "intitule": mo_p.group(2).strip()}
                pending_ind = current_rec = None
                zone_texte = None
                # Ne continue pas si un INDICATEUR est aussi dans le même paragraphe
        elif btype == "tableau" and not _lu(b["tableau"]):
            ttxt = _table_text(b["tableau"])
            mo_tab = OBJ_RE.match(ttxt) or OBJ_FIN_PARA_RE.search(ttxt)
            if mo_tab:
                # Coupe avant INDICATEUR s'il est dans le même cadre
                intit_part = mo_tab.group(2)
                m_cut = re.search(r"\bINDICATEUR\b", intit_part)
                if m_cut:
                    intit_part = intit_part[:m_cut.start()].strip()
                obj = {"numero": mo_tab.group(1).strip() if mo_tab.group(1) else None, "intitule": intit_part.strip()}
                current_rec = None
                zone_texte = None

        # 3. Détection d'un titre d'indicateur
        ind_hit = _match_indicateur_bloc(blocks, i)
        if ind_hit is not None:
            pending_ind = (*ind_hit, i)
            current_rec = None
            zone_texte = None
            continue

        # 4. Mention « (du point de vue du ...) » juste avant le tableau
        if pending_ind is not None and btype != "tableau":
            pdv_hit, _ = _extract_pdv(txt)
            if pdv_hit and len(txt) < 80:
                num, intit, _, src_id, idx = pending_ind
                pending_ind = (num, intit, pdv_hit, src_id, idx)
                continue

        # 5. Tableau d'indicateur -> création (ou suite) d'un indicateur
        if btype == "tableau":
            tab = b["tableau"]
            if _lu(tab):
                tous.append((b["id"], b["page"]))
                if pending_ind is None and tab.get("colonnes"):
                    # Fallback : titre INDICATEUR resté dans la première cellule d'en-tête
                    c0 = " ".join(tab["colonnes"][0].split())
                    m0 = IND_RE.match(c0)
                    if m0:
                        pdv0, intit0 = _extract_pdv(m0.group(2).strip())
                        pending_ind = (m0.group(1), intit0, pdv0, b["id"], i)
                if pending_ind is not None:
                    num_imp, intit, pdv, titre_src, _ = pending_ind
                    pending_ind = None
                    sous, pdv_col = _sous_indicateurs(tab, intit)
                    if not pdv:
                        pdv = pdv_col
                    prefix = prog_code if niveau == "programme" else "mission"
                    base_num = f"{prefix}:{num_imp}" if num_imp else f"{prefix}:p{b['page']}-{b['id']}"
                    numero = base_num
                    if numero in vus:
                        numero = f"{base_num}-p{b['page']}"
                    vus[numero] = b["page"]
                    rec = {
                        "numero": numero,
                        "numero_imprime": num_imp,
                        "niveau": niveau,
                        "programme": prog_code,
                        "objectif": obj,
                        "intitule": intit,
                        "point_de_vue": pdv,
                        "repris_de": _repris_de(niveau, num_imp),
                        "sous_indicateurs": sous,
                        "sources": {"tableau": f"{doc_id}#{b['id']}", "methodologie": [], "analyse": []},
                        "tableaux": [b["id"]],
                    }
                    records.append(rec)
                    current_rec = rec
                    zone_texte = None
                elif current_rec is not None:
                    # Second tableau consécutif du même indicateur (ex. bibliométrie multi-zones)
                    current_rec["sous_indicateurs"].extend(_sous_indicateurs(tab, current_rec["intitule"])[0])
                    current_rec["tableaux"].append(b["id"])
                continue

        # 6. Blocs méthodologie / analyse rattachés à l'indicateur courant
        if current_rec is not None:
            if METHODO_RE.match(txt):
                zone_texte = "methodologie"
            elif ANALYSE_RE.match(txt):
                zone_texte = "analyse"
            if zone_texte == "methodologie":
                current_rec["sources"]["methodologie"].append(f"{doc_id}#{b['id']}")
            elif zone_texte == "analyse":
                current_rec["sources"]["analyse"].append(f"{doc_id}#{b['id']}")
    return records, tous


def couverture(blocks, doc_id, known=()):
    """Contrôle `couverture-indicateurs` : chaque tableau que le schéma a lu en section performance est
    rattaché à un indicateur (un titre au-dessus, ou le tableau qui le précède)."""
    inds, tous = indicateurs(blocks, doc_id)
    lus_tabs = {x for r in inds for x in r["tableaux"]}
    ok = {k.get("tableau") for k in known if k.get("controle") == NOM_COUVERTURE}
    manquants = [{"tableau": tid, "page": p, "reconnu": tid in ok}
                 for tid, p in tous if tid not in lus_tabs]
    ouverts = [e for e in manquants if not e["reconnu"]]
    parts = [f"{len(inds)} indicateur(s) lu(s) ({len(lus_tabs)}/{len(tous)} tableaux)"]
    if ouverts:
        parts.append(f"non rattachés : {', '.join(e['tableau'] for e in ouverts[:10])}")
    if len(manquants) > len(ouverts):
        parts.append(f"{len(manquants) - len(ouverts)} écart(s) reconnu(s)")
    check = {
        "nom": NOM_COUVERTURE,
        "resultat": "ok" if not ouverts else "avertissement",
        "detail": " ; ".join(parts),
    }
    return check, {"manquants": manquants, "mesure": [len(ouverts), max(len(tous), 1)]}


def _motif_brut(brut):
    """Forme structurelle d'une cellule non lue : années -> <AAAA>, nombres -> <N>."""
    s = _ANNEE_MOTIF_RE.sub("<AAAA>", brut)
    s = _NUM_MOTIF_RE.sub("<N>", s)
    return " ".join(s.split())


def charger_referentiel(root):
    p = os.path.join(root, REFERENTIEL)
    if not os.path.exists(p):
        return {"renommages": [], "migrations": [], "ruptures": [], "ecarts_reconnus": []}
    with open(p) as f:
        return json.load(f)


def charger_nomenclature(root):
    p = os.path.join(root, NOMENCLATURE)
    if not os.path.exists(p):
        return {"programmes": []}
    with open(p) as f:
        return json.load(f)


def charger(cat, doc_dir):
    """Toutes les éditions construites avec le parseur PAP/RAP, triées par millésime et type : leurs indicateurs
    (`indicateurs`), lus dans leurs blocs et les tableaux que le schéma a nommés."""
    eds = []
    for entry in cat.values():
        if entry.get("parseur") != PARSEUR:
            continue
        out = doc_dir(entry)
        if not os.path.exists(os.path.join(out, "tableaux.jsonl")):
            continue
        with open(os.path.join(out, "document.json")) as f:
            meta = json.load(f)
        blocs = series.blocs(out)
        mission = next((b["tableau"]["famille"].get("mission") for b in blocs
                        if b["type"] == "tableau" and b["tableau"] and _lu(b["tableau"])), None)
        inds = indicateurs(blocs, entry["id"])[0]
        for r in inds:
            r["mission"] = mission
        coll = entry.get("collection", "")
        dtype = "pap" if ("/pap-" in coll or "-pap-" in entry["id"]) else "rap"
        eds.append({
            "id": entry["id"],
            "collection": coll,
            "millesime": meta["millesime"],
            "document_type": dtype,
            "indicateurs": inds,
        })
    eds.sort(key=lambda e: (e["millesime"], 0 if e["document_type"] == "pap" else 1, e["id"]))
    return eds


def _slug_court(texte, max_len=80):
    s = series.slug(texte)
    if len(s) <= max_len:
        return s
    h = hashlib.sha1(s.encode()).hexdigest()[:6]
    return f"{s[:max_len - 7].rstrip('-')}-{h}"


def _table_liens(ref):
    """Dictionnaire clé -> clé finale (renommages + migrations chaînés)."""
    liens = {}
    for k in ("renommages", "migrations"):
        for r in ref.get(k, []):
            liens[r["de"]] = r["vers"]

    def resoudre(cle):
        vus = set()
        while cle in liens and cle not in vus:
            vus.add(cle)
            cle = liens[cle]
        return cle

    return resoudre


def construire(eds, ref, nomenclature, cle_mission):
    """Construit (entites, points, etats, anomalies, meta) pour la série indicateurs-performance."""
    resoudre = _table_liens(ref)
    prog_info = {p["code"]: p for p in nomenclature.get("programmes", [])}

    entites_map = {}
    points = []
    etats = []
    meta_editions = []
    # Index pour contrôles : (cle, millesime) -> {"pap": [...], "rap": [...]}
    par_cle_mil = defaultdict(lambda: {"pap": [], "rap": []})
    # Index pour migrations candidates : slug_si -> {(niveau, scope, cle, millesime)}
    par_slug_si = defaultdict(list)

    for ed in eds:
        mil = ed["millesime"]
        dtype = ed["document_type"]
        ed_id = ed["id"]
        n_ind = 0
        n_pts = 0
        n_interp = 0

        for r in ed["indicateurs"]:
            n_ind += 1
            m_cle = cle_mission(r["mission"], mil) if r.get("mission") else None
            prog_code = r.get("programme")
            p_cle = f"programme:{prog_code}" if prog_code else None
            if not m_cle and prog_code and prog_code in prog_info:
                m_cle = prog_info[prog_code]["mission"]

            m_slug = m_cle.split(":", 1)[1] if m_cle else "inconnu"
            scope = prog_code.lower() if prog_code else m_slug

            occ_in_rec = defaultdict(int)
            for si in r.get("sous_indicateurs", []):
                intit_si = si["intitule"]
                slug_base = _slug_court(intit_si)
                occ_in_rec[slug_base] += 1
                slug_si = slug_base if occ_in_rec[slug_base] == 1 else f"{slug_base}-{occ_in_rec[slug_base]}"
                cle_brute = f"ind:{scope}:{slug_si}"
                cle = resoudre(cle_brute)

                par_slug_si[slug_si].append((r["niveau"], scope, cle, mil, ed_id))

                # État par édition
                meth = r.get("sources", {}).get("methodologie") or []
                ana = r.get("sources", {}).get("analyse") or []
                etats.append({
                    "cle": cle,
                    "millesime": mil,
                    "document_type": dtype,
                    "edition": ed_id,
                    "mission": m_cle,
                    "programme": p_cle,
                    "niveau": r["niveau"],
                    "numero": r["numero"],
                    "numero_imprime": r["numero_imprime"],
                    "repris_de": r.get("repris_de"),
                    "objectif": r.get("objectif"),
                    "indicateur": r["intitule"],
                    "intitule": intit_si,
                    "unite": si["unite"],
                    "point_de_vue": r.get("point_de_vue"),
                    "atteinte_cible": si.get("atteinte_cible"),
                    "source": r["sources"]["tableau"],
                    "methodologie": meth[0] if meth else None,
                    "analyse": ana[0] if ana else None,
                })

                # Entité
                ent = entites_map.get(cle)
                if ent is None:
                    ent = {
                        "serie": SERIE,
                        "cle": cle,
                        "mission": m_cle,
                        "programme": p_cle,
                        "niveau": r["niveau"],
                        "intitule_courant": intit_si,
                        "indicateur_courant": {"numero": r["numero_imprime"], "intitule": r["intitule"]},
                        "objectif_courant": r.get("objectif"),
                        "unite_courante": si["unite"],
                        "point_de_vue": r.get("point_de_vue"),
                        "repris_de": r.get("repris_de"),
                        "programmes": set(),
                        "pap": set(),
                        "rap": set(),
                        "intitules": defaultdict(set),
                    }
                    entites_map[cle] = ent
                ent["mission"] = m_cle or ent["mission"]
                ent["programme"] = p_cle
                ent["niveau"] = r["niveau"]
                ent["intitule_courant"] = intit_si
                ent["indicateur_courant"] = {"numero": r["numero_imprime"], "intitule": r["intitule"]}
                ent["objectif_courant"] = r.get("objectif")
                ent["unite_courante"] = si["unite"] or ent["unite_courante"]
                ent["point_de_vue"] = r.get("point_de_vue") or ent["point_de_vue"]
                ent["repris_de"] = r.get("repris_de")
                if p_cle:
                    ent["programmes"].add(p_cle)
                ent[dtype].add(mil)
                ent["intitules"][intit_si].add(mil)

                # Points
                for v in si.get("valeurs", []):
                    if v["etat"] == "vide":
                        continue
                    nature = v["nature"]
                    if nature is not None:
                        nature_lue = "imprimee"
                    elif v["annee"] is not None and v["annee"] < mil:
                        nature = "realisation"
                        nature_lue = "interpretee"
                        n_interp += 1
                    else:
                        nature_lue = "non-imprimee"
                    pt = {
                        "cle": cle,
                        "annee": v["annee"],
                        "nature": nature,
                        "nature_lue": nature_lue,
                        "reference": v["reference"],
                        "etat": v["etat"],
                        "valeur": v["valeur"],
                        "precision": v.get("precision"),
                        "brut": v["brut"],
                        "unite": si["unite"],
                        "atteinte_cible": si["atteinte_cible"]["statut"] if si.get("atteinte_cible") and v["annee"] == mil and nature == "realisation" else None,
                        "document_type": dtype,
                        "edition": ed_id,
                        "millesime": mil,
                        "mission": m_cle,
                        "programme": p_cle,
                        "niveau": r["niveau"],
                        "numero_imprime": r["numero_imprime"],
                        "source": r["sources"]["tableau"],
                    }
                    points.append(pt)
                    n_pts += 1
                    if v["annee"] == mil and nature in ("prevision", "cible"):
                        par_cle_mil[(cle, mil)][dtype].append(pt)

        meta_editions.append({
            "id": ed_id,
            "millesime": mil,
            "document_type": dtype,
            "indicateurs": n_ind,
            "points": n_pts,
            "points_nature_interpretee": n_interp,
        })

    # Finalisation des entités
    entites = []
    for cle in sorted(entites_map):
        e = entites_map[cle]
        tous_mil = sorted(e["pap"] | e["rap"])
        entites.append({
            "serie": SERIE,
            "cle": cle,
            "mission": e["mission"],
            "programme": e["programme"],
            "programmes": sorted(e["programmes"]),
            "niveau": e["niveau"],
            "intitule_courant": e["intitule_courant"],
            "indicateur_courant": e["indicateur_courant"],
            "objectif_courant": e["objectif_courant"],
            "unite_courante": e["unite_courante"],
            "point_de_vue": e["point_de_vue"],
            "repris_de": e["repris_de"],
            "editions": {
                "premiere": tous_mil[0],
                "derniere": tous_mil[-1],
                "pap": sorted(e["pap"]),
                "rap": sorted(e["rap"]),
            },
            "intitules": [{"intitule": k, "millesimes": sorted(v)} for k, v in e["intitules"].items()],
        })

    # Contrôles
    anomalies = []
    n_compares = 0
    for (cle, mil), pair in sorted(par_cle_mil.items()):
        if not pair["pap"] or not pair["rap"]:
            continue
        # Prévision/cible PAP N vs colonne Prévision PAP N / Cible N rappelée dans le RAP N
        p_pap = next((p for p in pair["pap"] if p["etat"] == "chiffre"), None)
        p_rap = next((p for p in pair["rap"] if p["etat"] == "chiffre" and p.get("reference") and "pap" in p["reference"].lower()), None)
        if p_rap is None:
            p_rap = next((p for p in pair["rap"] if p["etat"] == "chiffre"), None)
        if not p_pap or not p_rap:
            continue
        n_compares += 1
        vp, vr = p_pap["valeur"], p_rap["valeur"]
        tol = max(0.05, 0.01 * abs(vp))
        if abs(vp - vr) > tol:
            anomalies.append({
                "serie": SERIE,
                "type": "rapprochement-pap-rap",
                "cle": cle,
                "millesime": mil,
                "annee": mil,
                "pap": vp,
                "rap": vr,
                "constat": f"PAP {mil} imprime {p_pap['brut']} ({p_pap['source']}), RAP {mil} rappelle {p_rap['brut']} ({p_rap['source']}).",
            })

    # Migrations candidates : même slug de sous-indicateur vu au niveau programme et au niveau mission
    for slug_si, occs in sorted(par_slug_si.items()):
        cles_prog = {c for niv, _, c, _, _ in occs if niv == "programme"}
        cles_miss = {c for niv, _, c, _, _ in occs if niv == "mission"}
        if cles_prog and cles_miss and not (cles_prog & cles_miss):
            cp = sorted(cles_prog)[0]
            cm = sorted(cles_miss)[0]
            anomalies.append({
                "serie": SERIE,
                "type": "migration-candidate",
                "cle": cp,
                "vers": cm,
                "constat": f"Même libellé de sous-indicateur sous programme ({cp}) et sous mission ({cm}).",
            })

    # Valeurs non lues : motifs récurrents en état `autre` contenant au moins un chiffre
    par_motif = defaultdict(list)
    for pt in points:
        if pt["etat"] == "autre" and any(ch.isdigit() for ch in (pt.get("brut") or "")):
            par_motif[_motif_brut(pt["brut"])].append(pt)
    for motif, pts_m in sorted(par_motif.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if len(pts_m) < SEUIL_MOTIF_NON_LU:
            continue
        eds_m = {p["edition"] for p in pts_m}
        ex = ", ".join(f"« {k} »" for k, _ in Counter(p["brut"] for p in pts_m).most_common(3))
        anomalies.append({
            "serie": SERIE,
            "type": "valeurs-non-lues",
            "cle": motif,
            "occurrences": len(pts_m),
            "editions": len(eds_m),
            "constat": f"{len(pts_m)} point(s) dans {len(eds_m)} édition(s) en état « autre » avec chiffres ; ex. {ex}.",
        })

    etats_pts = dict(sorted(Counter(p["etat"] for p in points).items()))
    meta = {
        "editions": meta_editions,
        "etats_points": etats_pts,
        "rapprochement_pap_rap": {"compares": n_compares},
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Marque `reconnu: True` les anomalies listées dans `ecarts_reconnus` ; renvoie celles sans objet."""
    cles_ref = {}
    for r in ref.get("ecarts_reconnus", []):
        k = (r.get("type"), r.get("cle"), r.get("millesime"))
        cles_ref[k] = False
    for a in anomalies:
        k = (a.get("type"), a.get("cle"), a.get("millesime"))
        if k in cles_ref:
            a["reconnu"] = True
            cles_ref[k] = True
    return [k for k, vu in cles_ref.items() if not vu]


def ecrire(root, entites, points, etats, meta):
    d = os.path.join(root, "series", SERIE)
    doc = {
        "serie": SERIE,
        "description": "Indicateurs et sous-indicateurs de performance des PAP et RAP, suivis d'une édition à l'autre.",
        "cle": "ind:<programme|mission>:<slug>, un sous-indicateur suivi ; programme:PNNN et mission:<slug> partagés avec depenses-fiscales.",
        "nature_lue": {
            "imprimee": "La nature (Réalisation, Prévision, Cible…) est imprimée dans l'en-tête de colonne.",
            "interpretee": "L'en-tête n'imprime que l'année (PAP récents) : toute année antérieure au millésime vaut réalisation.",
            "non-imprimee": "L'en-tête n'imprime pas de nature et l'année ne permet pas de la déduire.",
        },
        "precision": {
            "provisoire": "Valeur provisoire (« (valeur provisoire) », « (p) », « 20p »…).",
            "semi-definitif": "Valeur semi-définitive ou quasi-définitive.",
            "estime": "Valeur estimée (« (estimation) », « (valeur estimée) »…).",
            "prevision": "Projection ou valeur prévisionnelle imprimée dans la cellule.",
            "simulation": "Simulation (ex. simulation d'impact d'une réforme).",
            "renvoi": "Appel de note ou astérisque (« * », « (*) », « (1) »…).",
            "autre": "Autre précision imprimée avec la valeur (périmètre, marge d'erreur, décomposition…).",
        },
        "referentiel": REFERENTIEL,
        "nomenclature": NOMENCLATURE,
        "etats_points": meta["etats_points"],
        "rapprochement_pap_rap": meta["rapprochement_pap_rap"],
        "editions": meta["editions"],
    }
    return series.ecrire(d, doc, entites, points, etats)
