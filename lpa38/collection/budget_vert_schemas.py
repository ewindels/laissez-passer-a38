"""Lecteur Python du schéma de famille `composante-carbone` (Budget vert).

Le tableau de chronique annuelle des recettes fiscales nettes liées à la composante carbone
de l'accise sur les énergies comporte parfois des colonnes vides d'espacement (PLF 2026) et
une note adjacente précisant les années provisoires. Ce module reconnaît la forme, nomme la
rangée et les colonnes annuelles et pose `t["famille"]` au build (`schemas.appliquer`).
"""

import re
import unicodedata

_ANNEE_COL = re.compile(r"^\s*(20\d{2})\s*$")
_ANNEE = re.compile(r"\b(20\d{2})\b")


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c))


def _est_chronique_carbone(t):
    """Vrai si `t` est le tableau de chronique des recettes nettes de la composante carbone."""
    nom = _norm((t.get("nom") or "") + " " + (t.get("legende") or ""))
    if "composante" not in nom or not ("recettes fiscales nettes" in nom or "chronique" in nom):
        return False
    cols = t.get("colonnes") or []
    annees = [int(m.group(1)) for c in cols if (m := _ANNEE_COL.match(c or ""))]
    if len(annees) < 5 or 2014 not in annees:
        return False
    return any(_norm(c).strip().startswith("recettes") for r in (t.get("lignes") or []) for c in r[:3])


def _annees_provisoires(blocks, idx):
    """Années marquées comme provisoires dans la note immédiatement adjacente au tableau `blocks[idx]`."""
    page = blocks[idx].get("page")
    provisoires = set()
    for k in range(max(0, idx - 2), min(len(blocks), idx + 3)):
        if k == idx or blocks[k].get("page") != page:
            continue
        txt = blocks[k].get("texte") or ""
        for m in re.finditer(r"note\s*:([^.!?]+)", txt, flags=re.I):
            clause = m.group(1)
            if "provisoire" in _norm(clause):
                provisoires.update(int(y) for y in _ANNEE.findall(clause))
    return provisoires


def lire_composante_carbone(schema, blocks, doc_id):
    """Applique le schéma `composante-carbone` aux tableaux du Budget vert."""
    lus = []
    for idx, b in enumerate(blocks):
        if b.get("type") != "tableau":
            continue
        t = b["tableau"]
        if not _est_chronique_carbone(t):
            continue
        provisoires = _annees_provisoires(blocks, idx)
        colonnes = []
        for j, c in enumerate(t.get("colonnes") or []):
            m = _ANNEE_COL.match(c or "")
            if not m:
                continue
            yr = int(m.group(1))
            colonnes.append([j, {
                "grandeur": "recette",
                "exercice": yr,
                "nature": "realisation",
                "reference": "provisoire" if yr in provisoires else "constate",
            }])
        if not colonnes:
            continue
        rangees = []
        for i, row in enumerate(t.get("lignes") or []):
            lib = next((" ".join((c or "").split()) for c in row[:3] if (c or "").strip()), "")
            if _norm(lib).startswith("recettes"):
                rangees.append([i, {"libelle": lib}])
        if not rangees:
            continue
        t["famille"] = {
            "nom": schema["famille"],
            "forme": "chronique-recettes",
            "rangees": rangees,
            "colonnes": colonnes,
            "ecarts": [],
        }
        lus.append(b)
    return lus
