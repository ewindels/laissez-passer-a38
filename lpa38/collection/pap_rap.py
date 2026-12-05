"""Projets et rapports annuels de performances (PAP / RAP) : le parseur générique, et la mission.

Le document est lu par le parseur générique : aucune page n'est lue à part (`is_card_page`). Un seul parseur
couvre PAP et RAP, toutes missions et toutes époques (2006 à aujourd'hui). Ses tableaux sont lus par les
schémas de famille qui le nomment (`referentiels/schemas/credits-par-action.json`,
`indicateurs-performance.json`) ; ce parseur n'y ajoute que la mission, lue en tête du document
(`famille.mission`). Aucun enregistrement : les séries lisent les tableaux nommés.

Contrôle `couverture-indicateurs` : chaque tableau d'indicateur en section performance est rattaché
à un indicateur (lu par la série, `series/indicateurs_performance.py`, `couverture`).
"""

import re

from .. import signalements

SCHEMAS = ("credits-par-action", "indicateurs-performance")
HORS_TEXTE = ("entete-page", "pied-page")

MISSION_TITRE_RE = re.compile(r"^\s*mission\s*[:–\-]\s*(.+)$", re.I)
PROG_RE = re.compile(r"^\s*programme\s+(?:n°\s*)?(\d{3})\b\s*(?:[:–\-]\s*)?(.*)$", re.I)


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


def enregistrements(blocks, doc_id, warnings):
    """Aucun enregistrement : la mission, que les schémas ne lisent pas, sur les tableaux qu'ils ont lus."""
    mission = _detect_mission(blocks)
    if mission:
        for b in blocks:
            if b["type"] == "tableau" and (b["tableau"].get("famille") or {}).get("nom") in SCHEMAS:
                b["tableau"]["famille"]["mission"] = mission
    return []


def controles(entry, records, blocks, root):
    """Contrôles de la collection PAP/RAP."""
    from ..series import indicateurs_performance
    known = signalements.reconnus(entry["id"], root)
    check, details = indicateurs_performance.couverture(blocks, entry["id"], known)
    return [(check, "indicateurs", details)]
