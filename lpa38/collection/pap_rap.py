"""Projets et rapports annuels de performances (PAP / RAP) : un enregistrement par indicateur de performance.

Le document est lu par le parseur générique : aucune page n'est lue à part (`is_card_page`). Les
enregistrements sont tirés des blocs, après les corrections (`enregistrements`), jamais du PDF.
Un seul parseur couvre PAP et RAP, toutes missions et toutes époques (2006 à aujourd'hui), en
reconnaissant la structure par la forme des titres et des en-têtes de colonnes :
- niveau `mission` (section « Objectifs et indicateurs [les plus représentatifs] de la mission »)
  et niveau `programme` (« Programme NNN », section « Objectifs et indicateurs de performance ») ;
- un enregistrement par indicateur, portant sa liste de `sous_indicateurs` (lignes du tableau),
  ses `valeurs` (année, nature imprimée ou `null` si absente, référence d'édition, brut, valeur
  numérique, état), son `point_de_vue` et ses pointeurs `sources` (programme, objectif, titre,
  tableau, blocs méthodologiques et d'analyse des résultats).

Contrôle `couverture-indicateurs` : chaque tableau d'indicateur en section performance est rattaché
à un indicateur et chaque titre d'indicateur en section performance produit un enregistrement.
"""

import os
import re

from .. import schemas, signalements

TYPE = "indicateur-performance"
TYPE_CREDIT = "credit-budgetaire"
SCHEMA_CREDITS = "credits-par-action"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOM_COUVERTURE = "couverture-indicateurs"
HORS_TEXTE = ("entete-page", "pied-page")

# Sections et hiérarchie
MISSION_TITRE_RE = re.compile(r"^\s*mission\s*[:–\-]\s*(.+)$", re.I)
MISSION_PERF_RE = re.compile(
    r"(?:objectifs\s+et\s+)?indicateurs\s+(?:les\s+plus\s+repr[ée]sentatifs\s+)?de\s+la\s+mission",
    re.I,
)
PROG_RE = re.compile(r"^\s*programme\s+(?:n°\s*)?(\d{3})\b\s*(?:[:–\-]\s*)?(.*)$", re.I)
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

# Colonnes et valeurs
ANNEE_RE = re.compile(r"\b((?:19|20)\d{2})\b")
REF_PAP_RE = re.compile(r"\b(PAP\s+20\d{2}|PAP|mi\s+20\d{2}|LFI\s+20\d{2})\b", re.I)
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


def is_card_page(lines):
    """Aucune page n'est lue à part : les enregistrements viennent des blocs du parseur générique."""
    return False


def _norm_ascii(s):
    """Minuscules, espaces compactés et accents courants retirés pour comparer des libellés."""
    s = " ".join(s.split()).lower()
    for a, b in (("é", "e"), ("è", "e"), ("ê", "e"), ("ë", "e"), ("à", "a"), ("â", "a"),
                 ("î", "i"), ("ï", "i"), ("ô", "o"), ("ù", "u"), ("û", "u"), ("ç", "c"),
                 ("’", "'"), ("œ", "oe")):
        s = s.replace(a, b)
    return s


def _table_unite_idx(tab):
    """Index de la colonne Unité/Unités si `tab` est un tableau d'indicateur, sinon None."""
    cols = [" ".join(c.split()) for c in tab.get("colonnes", [])]
    uidx = next((i for i, c in enumerate(cols[:3]) if c.lower() in ("unité", "unités")), None)
    if uidx is None:
        return None
    rest = cols[uidx + 1:]
    if not any(ANNEE_RE.search(c) or "cible" in c.lower() for c in rest):
        return None
    return uidx


def _parse_col_spec(header):
    """Analyse l'en-tête d'une colonne de valeurs d'un tableau d'indicateur."""
    h = " ".join(header.split())
    hl = _norm_ascii(h)
    if not hl:
        return None
    if "atteinte" in hl and "cible" in hl:
        return {"kind": "atteinte"}
    # Correction légère des césures d'en-tête fréquentes (« Réalisatio n », « résultat s »)
    hl_clean = re.sub(r"\brealisatio\s+n\b", "realisation", hl)
    hl_clean = re.sub(r"\bresultat\s+s\b", "resultats", hl_clean)
    ref_m = REF_PAP_RE.search(h)
    ref = " ".join(ref_m.group(1).split()) if ref_m else None
    # L'année de la colonne est la première année hors mention de référence (« PAP YYYY », « mi YYYY »)
    sans_ref = REF_PAP_RE.sub("", h)
    m_an = ANNEE_RE.search(sans_ref)
    annee = int(m_an.group(1)) if m_an else None
    if "cible" in hl_clean:
        nature = "cible"
    elif "prevision" in hl_clean:
        if "actualis" in hl_clean or (ref and ref.lower().startswith("mi ")):
            nature = "prevision-actualisee"
        else:
            nature = "prevision"
    elif "realisation" in hl_clean or "realise" in hl_clean or "resultat" in hl_clean:
        nature = "realisation-provisoire" if "provisoire" in hl_clean else "realisation"
    else:
        nature = None
    if annee is None and nature is None:
        return None
    return {"kind": "valeur", "annee": annee, "nature": nature, "reference": ref}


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
    norm = " ".join(_norm_ascii(a) for a in annots)
    if "simulation" in norm:
        return "simulation"
    if "projection" in norm or "prevision" in norm:
        return "prevision"
    if "estim" in norm:
        return "estime"
    if "provisoire" in norm or any(_norm_ascii(a) in ("p", "(p)") for a in annots):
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
    norm = _norm_ascii(texte)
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
    statut = ATTEINTE_MAP.get(_norm_ascii(brut), "autre")
    return {"brut": brut, "statut": statut}


def _extract_pdv(text):
    m = PDV_RE.search(text)
    if not m:
        return None, text
    pdv = m.group(1).lower()
    cleaned = " ".join((text[:m.start()] + " " + text[m.end():]).split())
    return pdv, cleaned


def _detect_mission(blocks):
    """Lit le nom de la mission dans les premiers blocs ou en-têtes du document."""
    GENERIQUES = re.compile(
        r"^(?:sommaire|projets?\b|rapports?\b|loi\b|annexe|r[ée]capitulation|pr[ée]sentation|bilan|"
        r"budget\s+g[ée]n[ée]ral|mission\s+interminist[ée]rielle|performance|table\s+des|pour\s+\d{4})\b",
        re.I,
    )
    for b in blocks[:120]:
        if b["type"] in HORS_TEXTE:
            continue
        txt = " ".join(b.get("texte", "").split())
        m = MISSION_TITRE_RE.match(txt)
        if m and not GENERIQUES.match(m.group(1).strip()):
            return m.group(1).strip()
    # En-tête de page de mission : « ... <Mission> Mission ... »
    for b in blocks[:200]:
        if b["type"] == "entete-page":
            txt = " ".join(b.get("texte", "").split())
            m = re.search(r"^(?:\d+\s+)?([A-ZÉÈÊÀÂÎÔÙÇ][A-Za-zÀ-ÿ\s,'’-]{4,80}?)\s+Mission\b", txt)
            if m and not GENERIQUES.match(m.group(1).strip()):
                return m.group(1).strip()
    for b in blocks[:80]:
        if b["type"] == "titre":
            txt = " ".join(b.get("texte", "").split())
            if len(txt) > 5 and not GENERIQUES.match(txt) and not PROG_RE.match(txt):
                return txt
    return None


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
        if _table_unite_idx(tab) is not None:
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


def _parse_sous_indicateurs(tab, uidx, fallback_intitule):
    """Extrait les sous-indicateurs d'un tableau d'indicateur."""
    cols = tab.get("colonnes", [])
    specs = []
    att_idx = None
    for ci in range(uidx + 1, len(cols)):
        sp = _parse_col_spec(cols[ci])
        if sp is None:
            continue
        if sp["kind"] == "atteinte":
            att_idx = ci
        else:
            specs.append((ci, sp))

    pdv_col = None
    if uidx >= 1:
        pdv_col, _ = _extract_pdv(cols[0])

    sous = []
    for row in tab.get("lignes", []):
        if not any(c.strip() for c in row):
            continue
        unite_brut = " ".join(row[uidx].split()) if uidx < len(row) else ""
        # Ignore une ligne d'en-tête répétée dans le corps du tableau (sans écarter l'unité « unité »)
        if unite_brut.lower() in ("unité", "unités"):
            cell_hdrs = [row[ci] for ci, _ in specs if ci < len(row) and row[ci].strip()]
            if cell_hdrs and all(_parse_col_spec(c) is not None and _parse_valeur(c)[1] == "autre" for c in cell_hdrs):
                continue
        intit = " ".join(row[0].split()) if uidx >= 1 and row else fallback_intitule
        # Ignore une ligne d'en-tête ou de regroupement sans unité ni valeur
        valeurs = []
        has_val = False
        for ci, sp in specs:
            cell = row[ci] if ci < len(row) else ""
            val, etat, brut, precision = _parse_valeur(cell)
            if etat != "vide":
                has_val = True
            valeurs.append({
                "annee": sp["annee"],
                "nature": sp["nature"],
                "reference": sp["reference"],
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
            if uidx >= 1 and row and row[0].strip():
                prev["intitule"] = f"{prev['intitule']} {' '.join(row[0].split())}".strip()
            for v, pv in zip(valeurs, prev["valeurs"]):
                if v["etat"] != "vide":
                    joint = f"{pv['brut']} {v['brut']}".strip() if pv["brut"] else v["brut"]
                    val, etat, brut, precision = _parse_valeur(joint)
                    pv["brut"] = brut
                    pv["valeur"] = val
                    pv["etat"] = etat
                    pv["precision"] = precision
            continue
        att = _parse_atteinte(row[att_idx]) if att_idx is not None and att_idx < len(row) else None
        sous.append({
            "intitule": intit or fallback_intitule,
            "unite": unite_brut,
            "unite_brut": unite_brut,
            "atteinte_cible": att,
            "valeurs": valeurs,
        })
    return sous, pdv_col, len(specs)


def _repris_de(niveau, num_imprime):
    if niveau != "mission" or not num_imprime:
        return None
    m = REPRIS_PROG_RE.match(num_imprime)
    if m:
        return f"P{m.group(1)}:{m.group(2)}"
    return None


def enregistrements(blocks, doc_id, warnings):
    """Un enregistrement par indicateur de performance, tiré des blocs après corrections."""
    mission = _detect_mission(blocks)
    records = []
    vus = {}

    niveau = None          # "mission" ou "programme"
    en_perf = False        # dans la section Objectifs et indicateurs
    prog_code = None
    prog_intit = None
    prog_src = None
    obj = None             # {"numero": ..., "intitule": ...}
    obj_src = None
    pending_ind = None     # (num, intitule, pdv, src_id, idx)
    current_rec = None     # dernier enregistrement créé, pour attacher methodologie/analyse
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
                prog_code = prog_intit = prog_src = None
                obj = obj_src = None
                pending_ind = current_rec = None
                zone_texte = None
                continue
            mp = PROG_RE.match(txt)
            if mp and len(txt) < 200:
                niveau = "programme"
                prog_code = f"P{mp.group(1)}"
                prog_intit = mp.group(2).strip()
                prog_src = b["id"]
                en_perf = False
                obj = obj_src = None
                pending_ind = current_rec = None
                zone_texte = None
                continue
            if niveau == "programme" and PERF_DEBUT_RE.match(txt):
                en_perf = True
                obj = obj_src = None
                pending_ind = current_rec = None
                zone_texte = None
                continue
            if en_perf and PERF_FIN_RE.match(txt):
                en_perf = False
                obj = obj_src = None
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
                obj_src = b["id"]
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
                obj_src = b["id"]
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
                obj_src = b["id"]
                current_rec = None
                zone_texte = None
                continue
        elif btype in ("paragraphe", "liste"):
            mo_start = OBJ_RE.match(txt) if txt.lstrip().startswith("OBJECTIF") and len(txt) < 250 else None
            mo_end = OBJ_FIN_PARA_RE.search(txt) if not mo_start else None
            mo_p = mo_start or mo_end
            if mo_p:
                obj = {"numero": mo_p.group(1).strip() if mo_p.group(1) else None, "intitule": mo_p.group(2).strip()}
                obj_src = b["id"]
                pending_ind = current_rec = None
                zone_texte = None
                # Ne continue pas si un INDICATEUR est aussi dans le même paragraphe
        elif btype == "tableau" and _table_unite_idx(b["tableau"]) is None:
            ttxt = _table_text(b["tableau"])
            mo_tab = OBJ_RE.match(ttxt) or OBJ_FIN_PARA_RE.search(ttxt)
            if mo_tab:
                # Coupe avant INDICATEUR s'il est dans le même cadre
                intit_part = mo_tab.group(2)
                m_cut = re.search(r"\bINDICATEUR\b", intit_part)
                if m_cut:
                    intit_part = intit_part[:m_cut.start()].strip()
                obj = {"numero": mo_tab.group(1).strip() if mo_tab.group(1) else None, "intitule": intit_part.strip()}
                obj_src = b["id"]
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

        # 5. Tableau d'indicateur -> création (ou suite) d'un enregistrement
        if btype == "tableau":
            tab = b["tableau"]
            uidx = _table_unite_idx(tab)
            if uidx is not None:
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
                    sous, pdv_col, n_specs = _parse_sous_indicateurs(tab, uidx, intit)
                    if not pdv:
                        pdv = pdv_col
                    if n_specs == 0:
                        warnings.append(f"tableau {b['id']} sans colonne datée reconnue")
                    prefix = prog_code if niveau == "programme" else "mission"
                    base_num = f"{prefix}:{num_imp}" if num_imp else f"{prefix}:p{b['page']}-{b['id']}"
                    numero = base_num
                    if numero in vus:
                        numero = f"{base_num}-p{b['page']}"
                    vus[numero] = b["page"]
                    sources = {
                        "titre": f"{doc_id}#{titre_src}",
                        "tableau": f"{doc_id}#{b['id']}",
                        "methodologie": [],
                        "analyse": [],
                    }
                    if prog_src:
                        sources["programme"] = f"{doc_id}#{prog_src}"
                    if obj_src:
                        sources["objectif"] = f"{doc_id}#{obj_src}"
                    rec = {
                        "type": TYPE,
                        "numero": numero,
                        "numero_imprime": num_imp,
                        "niveau": niveau,
                        "mission": mission,
                        "programme": prog_code,
                        "intitule_programme": prog_intit,
                        "objectif": obj,
                        "intitule": intit,
                        "point_de_vue": pdv,
                        "repris_de": _repris_de(niveau, num_imp),
                        "sous_indicateurs": sous,
                        "sources": sources,
                        "page": b["page"],
                    }
                    if not obj:
                        warnings.append(f"indicateur {numero} ({b['id']}) sans objectif rattaché")
                    records.append(rec)
                    current_rec = rec
                    zone_texte = None
                elif current_rec is not None:
                    # Second tableau consécutif du même indicateur (ex. bibliométrie multi-zones)
                    sous, _, _ = _parse_sous_indicateurs(tab, uidx, current_rec["intitule"])
                    current_rec["sous_indicateurs"].extend(sous)
                    current_rec["sources"].setdefault("tableaux_suite", []).append(f"{doc_id}#{b['id']}")
                else:
                    warnings.append(f"tableau d'indicateur {b['id']} (p.{b['page']}) sans titre INDICATEUR")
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

    records.extend(extraire_credits(blocks, doc_id, mission, warnings))
    return records


# --- Extraction des crédits budgétaires (mission, programme, action ; AE / CP en €) ---------------

_CREDIT_INT_RE = re.compile(r"^([+-]?)\s*(\d{1,3}(?:[\s\u00a0\u202f]\d{3})*|\d+)$")
_CREDIT_DOT_RE = re.compile(r"^([+-]?)\s*(\d{1,3}(?:\.\d{3})+)$")
_CREDIT_TRAILING_NUM_RE = re.compile(r"^(.*\S)\s+(\d{1,3}(?:\.\d{3})+|\d{1,3}(?:[\s\u00a0\u202f]\d{3})+)$")
_CODE_ACT_LABEL_RE = re.compile(r"^(\d{2})\s*(?:[–\-:]\s*|\s+)(.+)$")
_TOTAL_MISSION_RE = re.compile(r"^(?:total|totaux)\b", re.I)
_DOC_YEAR_RE = re.compile(r"(?:19|20)\d{2}")


def _parse_credit_amount(cell):
    """Parse un montant de crédits en euros : (int | None, etat, brut)."""
    brut = " ".join(cell.split())
    if not brut:
        return None, "vide", ""
    if brut in ("-", "–", "—"):
        return None, "sans-objet", brut
    m = _CREDIT_INT_RE.match(brut)
    if m:
        signe, corps = m.group(1), re.sub(r"[\s\u00a0\u202f]", "", m.group(2))
        return int(signe + corps), "chiffre", brut
    m = _CREDIT_DOT_RE.match(brut)
    if m:
        signe, corps = m.group(1), m.group(2).replace(".", "")
        return int(signe + corps), "chiffre", brut
    return None, "autre", brut


def _doc_year(doc_id, blocks):
    m = _DOC_YEAR_RE.search(doc_id)
    if m:
        return int(m.group(0))
    for b in blocks[:40]:
        if b["type"] != "tableau":
            m = _DOC_YEAR_RE.search(b.get("texte", ""))
            if m:
                return int(m.group(0))
    return None


def _is_rap_doc(doc_id, blocks):
    if "-rap-" in doc_id.lower() or "/rap-" in doc_id.lower():
        return True
    for b in blocks[:40]:
        if b["type"] != "tableau":
            t = _norm_ascii(b.get("texte", ""))
            if "rapport annuel de performances" in t or "rapports annuels de performances" in t:
                return True
    return False


def _make_credit_record(niveau, mission, prog_code, prog_intit, act_code, intitule, valeurs, tab_ref, page):
    if niveau == "mission":
        numero = "credit:mission"
    elif niveau == "programme":
        numero = f"credit:{prog_code}"
    else:
        numero = f"credit:{prog_code}:A{act_code}"
    return {
        "type": TYPE_CREDIT,
        "numero": numero,
        "niveau": niveau,
        "mission": mission,
        "programme": prog_code,
        "intitule_programme": prog_intit,
        "action": act_code,
        "intitule": intitule,
        "unite": "€",
        "unite_brut": None,
        "valeurs": valeurs,
        "sources": {"tableau": tab_ref},
        "page": page,
    }


def _extract_mission_total_from_rap_prog_table(tabs, doc_id, mission, doc_year):
    """Extrait « Total Exécution » (et « Total Prévision ») du tableau Récapitulation des crédits et des emplois par programme (RAP)."""
    ae_col = cp_col = None
    for tab_id, tab_page, tab in tabs:
        cols = [_norm_ascii(c) for c in tab.get("colonnes", [])]
        a = next((i for i, h in enumerate(cols)
                  if "autorisations d'engagement" in h and "loi de reglement" not in h and "ecart" not in h), None)
        c = next((i for i, h in enumerate(cols) if "credits de paiement" in h), None)
        if a is not None and c is not None:
            ae_col, cp_col = a, c
        if ae_col is None or cp_col is None:
            continue
        valeurs = []
        src_info = None
        for row in tab.get("lignes", []):
            r0 = _norm_ascii(" ".join(row[:2]))
            is_exec = bool(re.match(r"^(?:total|totaux)\s+(?:d['’])?execution\b", r0))
            is_prev = bool(re.match(r"^(?:total|totaux)\s+(?:de\s+)?prevision\b", r0))
            if not (is_exec or is_prev):
                continue
            nat = "realisation" if is_exec else "prevision"
            ref = "execution" if is_exec else "prevision-rap"
            for ci, gr in ((ae_col, "ae"), (cp_col, "cp")):
                cell = row[ci] if ci < len(row) else ""
                val, etat, brut = _parse_credit_amount(cell)
                if etat != "vide":
                    valeurs.append({
                        "grandeur": gr, "annee": doc_year, "nature": nat, "reference": ref,
                        "brut": brut, "valeur": val, "etat": etat,
                    })
            src_info = (tab_id, tab_page)
        if valeurs and src_info is not None:
            return _make_credit_record(
                "mission", mission, None, None, None, mission or "Mission",
                valeurs, f"{doc_id}#{src_info[0]}", src_info[1],
            )
    return None


def _extract_per_prog_actions_fallback(blocks, doc_id, mission, doc_year, progs_sans_actions, prog_intits):
    """Secours (ex. PAP 2006) : lit « Présentation par action des crédits demandés » dans chaque programme."""
    records = []
    cur_prog = None
    last_title = ""
    vus_prog = set()
    for b in blocks:
        if b["type"] in HORS_TEXTE:
            continue
        if b["type"] == "titre":
            txt = " ".join(b.get("texte", "").split())
            mp = PROG_RE.match(txt)
            if mp and len(txt) < 200:
                cur_prog = f"P{mp.group(1)}"
            last_title = txt
            continue
        if b["type"] != "tableau" or cur_prog not in progs_sans_actions or cur_prog in vus_prog:
            continue
        lt = _norm_ascii(last_title)
        if "presentation par action des credits demandes" not in lt:
            continue
        tab = b["tableau"]
        cols = [_norm_ascii(c) for c in tab.get("colonnes", [])]
        ae_col = next((i for i, h in enumerate(cols) if "autorisations" in h), None)
        cp_col = next((i for i, h in enumerate(cols) if "credits" in h or "paiement" in h), None)
        lbl_col = next((i for i, h in enumerate(cols) if "action" in h), 0)
        if ae_col is None or cp_col is None:
            continue
        found_any = False
        for row in tab.get("lignes", []):
            lbl = " ".join(row[lbl_col].split()) if lbl_col < len(row) else ""
            if not lbl or _TOTAL_MISSION_RE.match(lbl):
                continue
            ma = _CODE_ACT_LABEL_RE.match(lbl)
            if not ma:
                continue
            act_code = ma.group(1)
            act_intit = ma.group(2).strip()
            ae_cell = row[ae_col] if ae_col < len(row) else ""
            cp_cell = row[cp_col] if cp_col < len(row) else ""
            if ae_col == lbl_col:
                m_tr = _CREDIT_TRAILING_NUM_RE.match(act_intit)
                if m_tr:
                    act_intit, ae_cell = m_tr.group(1).strip(), m_tr.group(2).strip()
                else:
                    ae_cell = ""
            valeurs = []
            for cell, gr in ((ae_cell, "ae"), (cp_cell, "cp")):
                val, etat, brut = _parse_credit_amount(cell)
                if etat != "vide":
                    valeurs.append({
                        "grandeur": gr, "annee": doc_year, "nature": "prevision", "reference": "plf",
                        "brut": brut, "valeur": val, "etat": etat,
                    })
            if valeurs:
                found_any = True
                records.append(_make_credit_record(
                    "action", mission, cur_prog, prog_intits.get(cur_prog), act_code, act_intit,
                    valeurs, f"{doc_id}#{b['id']}", b["page"],
                ))
        if found_any:
            vus_prog.add(cur_prog)
    return records


def _credit_records(b, doc_id, prog_intits):
    """Les crédits (mission, programme, action) d'un tableau lu par le schéma `credits-par-action` : une
    entité par rangée nommée, ses montants dans les cellules de la famille, ligne par ligne. Les
    sous-actions ne sont pas retenues (section 8). `prog_intits` garde l'intitulé de chaque programme, d'un
    tableau à l'autre."""
    t, f = b["tableau"], b["tableau"]["famille"]
    phases = schemas.charger(SCHEMA_CREDITS, ROOT)["phases"]
    colonnes, idx = [j for j, _ in f["colonnes"]], schemas.index(f)
    entites = {}
    for i, d in f["rangees"]:
        if d["niveau"] == "sous_action":
            continue
        cle = (d["niveau"], d.get("programme"), d.get("action"))
        e = entites.setdefault(cle, {"d": d, "valeurs": []})
        for j in colonnes:
            dims = schemas.dimensions(idx, i, j)
            if dims is None:
                continue
            val, etat, brut = _parse_credit_amount(t["lignes"][i][j] if j < len(t["lignes"][i]) else "")
            if etat != "vide":
                e["valeurs"].append({"grandeur": dims["grandeur"], "annee": dims.get("exercice"),
                                     "nature": phases[dims["phase"]]["nature"], "reference": dims["reference"],
                                     "brut": brut, "valeur": val, "etat": etat})
    records = []
    for (niveau, prog, action), e in entites.items():
        intitule = e["d"]["intitule"]
        if niveau == "programme":
            prog_intits[prog] = intitule
        records.append(_make_credit_record(
            niveau, f.get("mission"), prog, prog_intits.get(prog) if prog else None,
            action.split("-")[-1] if action else None,
            (f.get("mission") or intitule) if niveau == "mission" else intitule,
            e["valeurs"], f"{doc_id}#{b['id']}", b["page"]))
    return records


def extraire_credits(blocks, doc_id, mission, warnings):
    """Les crédits budgétaires (mission, programme, action ; AE/CP en €) des récapitulations de la mission,
    lues par le schéma `credits-par-action` (`referentiels/schemas/`, appliqué par `build`). Secours : les actions d'un programme
    absentes de la récapitulation (PAP 2006), le total de la mission absent de la récapitulation par action
    (récapitulation par programme et titre au PAP, par programme au RAP)."""
    is_rap = _is_rap_doc(doc_id, blocks)
    doc_year = _doc_year(doc_id, blocks)
    lus = [b for b in blocks if b["type"] == "tableau"
           and (b["tableau"].get("famille") or {}).get("nom") == SCHEMA_CREDITS]
    for b in lus:
        if mission:
            b["tableau"]["famille"]["mission"] = mission
    act_tabs = [b for b in lus if b["tableau"]["famille"]["forme"] == "programme-et-action"]
    if not act_tabs:
        return []
    rap_prog_tabs = []
    last_title = ""
    for b in blocks:
        if b["type"] == "titre":
            last_title = " ".join(b.get("texte", "").split())
        elif b["type"] == "tableau" and is_rap and "emplois par programme" in _norm_ascii(last_title):
            rap_prog_tabs.append((b["id"], b["page"], b["tableau"]))

    records, prog_intits = [], {}
    for b in act_tabs:
        records.extend(_credit_records(b, doc_id, prog_intits))
    progs_avec_actions = {r["programme"] for r in records if r["niveau"] == "action"}

    progs_sans_actions = set(prog_intits) - progs_avec_actions
    if progs_sans_actions and not is_rap:
        records.extend(_extract_per_prog_actions_fallback(
            blocks, doc_id, mission, doc_year, progs_sans_actions, prog_intits,
        ))

    if not any(r["niveau"] == "mission" for r in records):
        m_rec = None
        if is_rap and rap_prog_tabs:
            m_rec = _extract_mission_total_from_rap_prog_table(rap_prog_tabs, doc_id, mission, doc_year)
        elif not is_rap:
            for b in lus:
                if b["tableau"]["famille"]["forme"] == "programme-et-titre":
                    m_rec = next((r for r in _credit_records(b, doc_id, {}) if r["valeurs"]), None)
                    if m_rec is not None:
                        break
        if m_rec is not None:
            records.append(m_rec)

    return [r for r in records if r["valeurs"]]


# --- Contrôle : couverture des tableaux d'indicateurs en section performance ----------------------

def controles(entry, records, blocks, root):
    """Contrôles de la collection PAP/RAP."""
    check, details = couverture_indicateurs(records, blocks, signalements.reconnus(entry["id"], root))
    return [(check, "indicateurs", details)]


def couverture_indicateurs(records, blocks, known=()):
    """Chaque tableau d'indicateur en section performance est couvert par un enregistrement."""
    ind_records = [r for r in records if r.get("type") == TYPE]
    lus_tabs = set()
    for r in ind_records:
        t = r["sources"]["tableau"].split("#", 1)[1]
        lus_tabs.add(t)
        for ts in r["sources"].get("tableaux_suite", []):
            lus_tabs.add(ts.split("#", 1)[1])

    # Recense tous les tableaux d'indicateurs dans les sections performance / mission
    en_perf = False
    niveau = None
    tous_tabs = []
    for b in blocks:
        if b["type"] == "titre":
            txt = " ".join(b.get("texte", "").split())
            if MISSION_PERF_RE.search(txt):
                niveau, en_perf = "mission", True
            elif PROG_RE.match(txt) and len(txt) < 200:
                niveau, en_perf = "programme", False
            elif niveau == "programme" and PERF_DEBUT_RE.match(txt):
                en_perf = True
            elif en_perf and PERF_FIN_RE.match(txt):
                en_perf = False
        elif en_perf and b["type"] == "tableau" and _table_unite_idx(b["tableau"]) is not None:
            tous_tabs.append((b["id"], b["page"]))

    ok = {k.get("tableau") for k in known if k.get("controle") == NOM_COUVERTURE}
    manquants = [{"tableau": tid, "page": p, "reconnu": tid in ok}
                 for tid, p in tous_tabs if tid not in lus_tabs]
    ouverts = [e for e in manquants if not e["reconnu"]]
    parts = [f"{len(ind_records)} indicateur(s) lu(s) ({len(lus_tabs)}/{len(tous_tabs)} tableaux)"]
    if ouverts:
        parts.append(f"non rattachés : {', '.join(e['tableau'] for e in ouverts[:10])}")
    if len(manquants) > len(ouverts):
        parts.append(f"{len(manquants) - len(ouverts)} écart(s) reconnu(s)")
    check = {
        "nom": NOM_COUVERTURE,
        "resultat": "ok" if not ouverts else "avertissement",
        "detail": " ; ".join(parts),
    }
    return check, {"manquants": manquants, "mesure": [len(ouverts), max(len(tous_tabs), 1)]}
