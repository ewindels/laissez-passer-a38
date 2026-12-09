"""Projets et rapports annuels de performances (PAP / RAP) : le parseur générique, la mission et les schémas.

Le document est lu par le parseur générique : aucune page n'est lue à part (`is_card_page`). Un seul parseur
couvre PAP et RAP, toutes missions et toutes époques (2006 à aujourd'hui). Ses tableaux sont lus par les
schémas de famille qui le nomment (`referentiels/schemas/credits-par-action.json`,
`indicateurs-performance.json`), via `LECTEURS_SCHEMAS` (`credits.py`, `indicateurs.py`) ; ce module y ajoute
la mission, lue en tête du document (`famille.mission`). Aucun enregistrement : les séries lisent les tableaux
nommés.

Contrôle `couverture-indicateurs` : chaque tableau d'indicateur en section performance est rattaché à un
indicateur (`couverture`, sur le contexte que `indicateurs.contexte_indicateurs` lit autour du tableau).
Contrôle `coherence-credits` (non bloquant) : les identités des crédits lus par action et titre (`coherence.py`).
"""

import re

from ... import signalements
from .coherence import coherence_credits
from .credits import appliquer_credits_par_action
from .indicateurs import appliquer_indicateurs_performance
from .masse_salariale import calculs as calculs_tableau, raccorder as raccorder_tableaux  # noqa: F401

SCHEMAS = ("credits-par-action", "indicateurs-performance")
LECTEURS_SCHEMAS = {
    "credits-par-action": appliquer_credits_par_action,
    "indicateurs-performance": appliquer_indicateurs_performance,
}
HORS_TEXTE = ("entete-page", "pied-page")
COUVERTURE = "couverture-indicateurs"

MISSION_TITRE_RE = re.compile(r"^\s*mission\s*[:–\-]\s*(.+)$", re.I)
PROG_RE = re.compile(r"^\s*programme\s+(?:n°\s*)?(\d{3})\b\s*(?:[:–\-]\s*)?(.*)$", re.I)
_Y_C_FDC = re.compile(r"(?i)y\.?\s*c\.?\s*fdc")
_PREVU_LFI = re.compile(r"(?i)pr[ée]vue?s?\s+en\s+lfi")


def exclure_colonne_total(lbl_tot, titre_col, titre_prec):
    """Un total « prévu en LFI » hors fonds de concours ne se lit pas dans une colonne « y.c. FDC »."""
    fdc = titre_col or titre_prec
    return bool(_PREVU_LFI.search(lbl_tot) and not _Y_C_FDC.search(lbl_tot) and _Y_C_FDC.search(fdc))


def is_card_page(lines):
    """Aucune page n'est lue à part : les tableaux sont lus par les schémas de famille."""
    return False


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


def enrichir_tableaux(blocks, entry):
    """Ajoute la mission, lue en tête du document, sur les tableaux nommés par les schémas de famille."""
    mission = _detect_mission(blocks)
    if mission:
        for b in blocks:
            if b["type"] == "tableau" and (b["tableau"].get("famille") or {}).get("nom") in SCHEMAS:
                b["tableau"]["famille"]["mission"] = mission


def couverture(blocks, known=()):
    """Contrôle `couverture-indicateurs` : chaque tableau que le schéma `indicateurs-performance` a lu en section
    performance (il a un `contexte`) est rattaché à un indicateur : son contexte en nomme un, ou il continue le
    tableau qui le précède (`suite`)."""
    tous = [(b["id"], b["page"], b["tableau"]["famille"]["contexte"]) for b in blocks
            if b["type"] == "tableau" and "contexte" in (b["tableau"].get("famille") or {})]
    n_inds = sum("indicateur" in c for _, _, c in tous)
    lus = {tid for tid, _, c in tous if "indicateur" in c or c.get("suite")}
    ok = {k.get("tableau") for k in known if k.get("controle") == COUVERTURE}
    manquants = [{"tableau": tid, "page": p, "reconnu": tid in ok} for tid, p, _ in tous if tid not in lus]
    ouverts = [e for e in manquants if not e["reconnu"]]
    parts = [f"{n_inds} indicateur(s) lu(s) ({len(lus)}/{len(tous)} tableaux)"]
    if ouverts:
        parts.append(f"non rattachés : {', '.join(e['tableau'] for e in ouverts[:10])}")
    if len(manquants) > len(ouverts):
        parts.append(f"{len(manquants) - len(ouverts)} écart(s) reconnu(s)")
    check = {"nom": COUVERTURE, "resultat": "ok" if not ouverts else "avertissement", "detail": " ; ".join(parts)}
    return check, {"manquants": manquants, "mesure": [len(ouverts), max(len(tous), 1)]}


def controles(entry, records, blocks, root):
    """Contrôles de la collection PAP/RAP : liste de {controle, cle, details, mesure}."""
    known = signalements.reconnus(entry["id"], root)
    check, details = couverture(blocks, known)
    coh, cas, mesure = coherence_credits(blocks, known)
    return [{"controle": check, "cle": "indicateurs", "details": details, "mesure": tuple(details["mesure"])},
            {"controle": coh, "cle": coh["nom"], "details": cas, "mesure": mesure}]
