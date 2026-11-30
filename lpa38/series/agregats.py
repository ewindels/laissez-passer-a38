"""Tableaux agrégés des *Voies et moyens* tome II : les reconnaître et les lire, sans nommer de document.

Chaque édition imprime, dans sa présentation générale, des tableaux récapitulatifs dont l'intitulé et les
colonnes changent d'une édition à l'autre. On les reconnaît à leurs colonnes (`famille`) :
- `par-impot` : une colonne « Impôt », des colonnes « Coût <année> », aucune colonne « Numéro » ;
- `par-mission` : une colonne « Mission(s) », une colonne de coût (« Coût en millions d'euros »,
  « Coût <année> » ou « <année> ») et une colonne « Nombre » ;
- `ecart-mission` : une colonne « Mission(s) », « Prévision … » et « Exécut… » (depuis le PLF 2023) ;
- `plus-couteuses` : « Ordre », « Numéro de la mesure », « Mesure », « Chiffrage pour <année> » ;
- `par-fiabilite` : « Fiabilité », « PLF <année> ».
Seules les pages avant la première fiche sont lues : la présentation générale.

Les montants se lisent dans `valeurs` (le reflet numérique des cellules, docs/format.md section 7) ;
le texte imprimé est gardé dans `brut`. Les colonnes vides (un découpage de PyMuPDF) sont ignorées.
"""

import json
import os
import re
import unicodedata

from ..collection.vm_t2 import parse_amount

ANNEE = re.compile(r"\b((?:19|20)\d{2})\b")


def slug(s):
    """Forme de clé d'un libellé : sans accents, ni casse, ni ponctuation, ni marque d'appel (« * »)."""
    s = (s or "").replace("œ", "oe").replace("Œ", "Oe").replace("’", "'")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def libelle(s):
    """Le libellé d'une rangée, sans marque d'appel de note en fin (« Total* », « Outre-mer (1) »)."""
    return re.sub(r"\s*(\*+|\(\d\))\s*$", "", (s or "").strip())


def _cols(t):
    """Indices des colonnes non vides (en-tête ou cellules) et leurs libellés."""
    n = len(t.get("colonnes") or [])
    keep = [j for j in range(n)
            if (t["colonnes"][j] or "").strip() or any(j < len(r) and (r[j] or "").strip() for r in t["lignes"])]
    return keep, [t["colonnes"][j] or "" for j in keep]


def famille(t):
    """La famille d'un tableau agrégé, ou None."""
    keep, cols = _cols(t)
    low = [c.lower() for c in cols]
    if not cols:
        return None
    if low[:3] == ["ordre", "numéro de la mesure", "mesure"] and low[3:4] and low[3].startswith("chiffrage pour"):
        return "plus-couteuses"
    if low[0].startswith("num") or (len(low) > 1 and low[1].startswith("num")):
        return None  # une liste de mesures (« Impôt · Numéro · … »)
    if low[0] == "impôt" and sum(1 for c in low[1:] if re.fullmatch(r"coût (19|20)\d{2}", c)) >= 2:
        return "par-impot"
    if low[0].startswith("mission"):
        if any(c.startswith("prévision") for c in low) and any(c.startswith("exécut") for c in low):
            return "ecart-mission"
        if any(c.startswith("nombre") for c in low):
            return "par-mission"
    if low[0] == "fiabilité" and len(low) == 2 and ANNEE.search(low[1]):
        return "par-fiabilite"
    return None


def rangees(t):
    """Les rangées du tableau, colonnes vides ôtées : [(libellé, [(colonne, brut, valeur, état)…])]."""
    keep, cols = _cols(t)
    vals = t.get("valeurs") or [[None] * len(r) for r in t["lignes"]]
    out = []
    for i, r in enumerate(t["lignes"]):
        cells = []
        for j, c in zip(keep[1:], cols[1:]):
            brut = (r[j] if j < len(r) else "") or ""
            v = vals[i][j] if i < len(vals) and j < len(vals[i]) else None
            a = parse_amount(brut)
            etat = "vide" if not brut.strip() else ("chiffre" if v is not None else a.get("etat"))
            cells.append((c, brut.strip(), v, etat))
        out.append((r[keep[0]] if keep else "", cells))
    return out


def tableaux(doc_path):
    """Les tableaux agrégés d'une édition, dans l'ordre : [(famille, tableau, blocs qui le précèdent)].
    `blocs qui le précèdent` : les titres et paragraphes imprimés avant lui, le plus proche en dernier
    (la preuve de ce que valent ses colonnes)."""
    with open(os.path.join(doc_path, "enregistrements.jsonl")) as f:
        pages = [json.loads(l)["page"] for l in f if l.strip()]
    first = min(pages) if pages else 10 ** 6
    with open(os.path.join(doc_path, "tableaux.jsonl")) as f:
        tabs = {t["id"]: t for t in (json.loads(l) for l in f if l.strip())}
    out, before = [], []
    with open(os.path.join(doc_path, "blocs.jsonl")) as f:
        for line in f:
            b = json.loads(line)
            if b["page"] >= first:
                break
            if b["type"] == "tableau":
                t = tabs.get(b.get("tableau") or b["id"])
                fam = famille(t) if t else None
                if fam:
                    out.append((fam, t, list(before)))
            elif b["type"] in ("titre", "paragraphe"):
                before.append(b)
    return out


def annee_colonne(c, millesime=None):
    """L'année d'une colonne (« Coût 2024 », « 2026 », « Chiffrage pour 2021* ») ; sans année imprimée,
    `millesime` (le coût d'une colonne « Coût en millions d'euros » est celui de l'année du PLF)."""
    m = ANNEE.search(c or "")
    return int(m.group(1)) if m else millesime
