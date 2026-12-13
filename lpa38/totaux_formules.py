"""Totaux dont le libellé dit le calcul : formule à repères (« (e) = (c) – (d) », « TOTAL (A + B - C) »),
rangée « A déduire », exclusion « hors X ». Lu par `calculs` (`totaux.py`)."""

import re

from .structure import row_label, value
from .totaux_motifs import FORMULE, TERME, REPERE, REPERE_TETE, A_DEDUIRE, HORS


def _tag(t):
    return re.sub(r"[\s()\[\]]", "", t)


def formula_rows(rows, i, points=False):
    """Les termes signés d'un total à formule (« Total : CP [4] = [1]+[3] », « TOTAL (A + B - C) »,
    « (e) = (c) – (d) ») : chaque repère est la dernière rangée remplie qui le porte avant le total (sinon la
    première après) ; None si la formule ne se lit pas."""
    label = row_label(rows[i])
    if len(FORMULE.findall(label)) != 1:
        return None
    tags = {}
    for x, r in enumerate(rows):
        own = FORMULE.sub("", row_label(r)) if x != i else ""
        for t in {_tag(m) for m in REPERE.findall(own)} | {m.group(1) for m in [REPERE_TETE.match(own.strip())] if m}:
            tags.setdefault(t, []).append(x)
    out = []
    for sign, t in TERME.findall(FORMULE.search(label).group()):
        xs = tags.get(_tag(t), [])
        pleins = [x for x in xs if any(value(c, points) is not None for c in rows[x][1:])] or xs
        x = max((x for x in pleins if x < i), default=next(iter(pleins), None))
        if x is None:
            return None
        out.append((x, "-") if sign and sign != "+" else (x,))
    return out


def _deduit(rows, x, label, points=False):
    """La rangée x est-elle retranchée : « A déduire : remboursements… », ou première rangée sous un « A déduire : » vide ?"""
    return bool(A_DEDUIRE.match(label(x))) or x > 0 and bool(A_DEDUIRE.match(label(x - 1))) \
        and all(value(c, points) is None for c in rows[x - 1][1:])


def lectures_signees(rows, seg, label, lbl_tot, points=False):
    """Les lectures d'une portée `seg` que dicte son libellé : (nom, termes, min), un terme (x,) ou (x, "-")."""
    out = []
    if ded := [x for x in seg if _deduit(rows, x, label, points)]:
        out.append(("a-deduire", [(x, "-") if x in ded else (x,) for x in seg], 2))
        if apres := seg[seg.index(ded[-1]) + 1:]:
            out.append(("apres-deduction", [(x,) for x in apres], 1))
    if (mh := HORS.search(lbl_tot)) and len(sans := [x for x in seg if mh.group(1).lower() not in {label(x).lower(), row_label(rows[x]).lower()}]) < len(seg):
        out.append(("hors", [(x,) for x in sans], 1))
    return out
