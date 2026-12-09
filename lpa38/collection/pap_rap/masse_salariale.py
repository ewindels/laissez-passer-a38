"""Le tableau « Principaux facteurs d'évolution de la masse salariale » des PAP et RAP (éléments salariaux).

Il est presque toujours coupé par la page : son haut (le socle de l'année précédente et son détail) reste
sur la page d'avant, en paragraphes et listes ou en tableau à part. Son « Total » vaut le socle plus les
facteurs (en gras dans la source), jamais la somme de toutes les lignes.
"""

import re

from ...parseur.pipeline import compte
from ...structure import row_label, value

TITRE = re.compile(r"facteurs d.[ée]volution de la masse salariale", re.I)
HORS_TEXTE = ("entete-page", "pied-page")
_PAIRE = re.compile(r"\s*(.*?\S)\s+(-?\s?\d{1,3}(?:[\s\u00a0\u202f]\d{3})*,\d+)(?=\s|$)")
SOCLE = re.compile(r"^Socle\b", re.I)
TOTAL = re.compile(r"^Total\b", re.I)
_COLLE = r"^(?:(?:[–-]\s*)?Autres\s+|Mesures bas salaires\s+)?"  # libellé d'un détail recollé devant le facteur suivant
FACTEUR = re.compile(_COLLE + r"(Impact du sch[ée]ma d.emplois?|Mesures cat[ée]gorielles|Mesures g[ée]n[ée]rales|GVT solde"
                     r"|Rebasage de d[ée]penses|Autres variations des d)", re.I)
DANS_AUTRES = re.compile(_COLLE + r"(D[ée]basage|Rebasage de d[ée]penses|Autres variations)", re.I)  # « Autres » y est un détail


def _titre(t):
    return any(TITRE.search(" ".join(h)) for h in t.get("en_tetes") or [t.get("colonnes") or []])


def _lignes(texte, n):
    """Les lignes du tableau lues dans un paragraphe : « libellé montant », une ou plusieurs à la suite
    (lignes de la source réunies en un paragraphe), ou un libellé seul ; None si un reste ne se lit pas."""
    texte, out, fin = texte.strip(), [], 0
    for m in _PAIRE.finditer(texte):
        out.append([m.group(1)] + [""] * (n - 2) + [m.group(2)])
        fin = m.end()
    if not out:
        return None if re.search(r"\d,\d", texte) else [[texte] + [""] * (n - 1)]
    return out if not texte[fin:].strip() else None


def raccorder(blocks):
    """Rend au tableau le haut resté sur la page d'avant : les paragraphes et listes qui suivent le titre
    « Principaux facteurs d'évolution… » (règle `masse-salariale-paragraphes`), ou le tableau de même titre
    qui le précède (règle `masse-salariale-tableau`)."""
    for k, b in enumerate(blocks):
        t = b.get("tableau") if b["type"] == "tableau" else None
        if not t or not _titre(t) or any(SOCLE.match(row_label(r)) for r in t["lignes"]):
            continue
        n = max(len(r) for r in t["lignes"])
        avant = [q for q in range(k) if blocks[q]["type"] not in HORS_TEXTE]
        if not avant:
            continue
        p = blocks[avant[-1]]
        if p["type"] == "tableau" and _titre(p["tableau"]) and p["page"] < b["page"] and p["tableau"]["lignes"] \
                and SOCLE.match(row_label(p["tableau"]["lignes"][0])) and value(p["tableau"]["lignes"][0][-1]) is not None:
            haut = [[row_label(r)] + [""] * (n - 2) + [r[-1]] if len(r) != n else list(r) for r in p["tableau"]["lignes"]]
            pris, nom = [avant[-1]], "masse-salariale-tableau"
        else:
            tete = next((q for q in reversed(avant) if blocks[q]["type"] == "paragraphe"
                         and TITRE.search(blocks[q].get("texte") or "")), None)
            pris = [q for q in avant if tete is not None and q > tete]
            lus = [_lignes(blocks[q].get("texte") or "", n) if blocks[q]["type"] in ("paragraphe", "liste") else None
                   for q in pris]
            if not pris or None in lus \
                    or not SOCLE.match(blocks[pris[0]].get("texte") or ""):
                continue
            haut, nom, pris = [r for x in lus for r in x], "masse-salariale-paragraphes", [tete] + pris
        t["lignes"][:0] = haut
        t["pages"] = sorted({blocks[q]["page"] for q in pris} | set(t.get("pages") or [b["page"]]))
        for q in reversed(pris):
            del blocks[q]
        compte(nom)
        return raccorder(blocks)  # les indices ont bougé


def calculs(tables, k):
    """Le total du tableau des facteurs : le socle plus les facteurs (règle `masse-salariale-total`) ;
    None pour un autre tableau, ou sans socle lisible."""
    t = tables[k]["tableau"]
    rows = t["lignes"]
    if not _titre(t):
        return None
    lbl = [row_label(r) for r in rows]
    s = next((i for i, x in enumerate(lbl) if SOCLE.match(x)), None)
    tot = next((i for i, x in enumerate(lbl) if TOTAL.match(x)), None)
    if s is None or tot is None or tot < s:
        return None
    termes, dernier = [s], ""  # le socle sans montant : rien à vérifier
    for i in range(s + 1, tot):
        if FACTEUR.match(lbl[i]) or (lbl[i].lower() == "autres" and dernier and not DANS_AUTRES.match(dernier)):
            termes.append(i)
        if FACTEUR.match(lbl[i]) or DANS_AUTRES.match(lbl[i]):
            dernier = lbl[i]
    cols = [j for j in range(1, len(rows[tot])) if value(rows[tot][j]) is not None and value(rows[s][j]) is not None]
    if not cols:
        return None
    compte("masse-salariale-total")
    return [{"table": k, "rangee": tot, "termes": [(k, x) for x in termes], "colonnes": cols,
             "lecture": "facteurs-masse-salariale", "min": 2}]
