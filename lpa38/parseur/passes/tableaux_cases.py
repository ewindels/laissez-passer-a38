"""Formulaires en cases séparées par des blancs (échéancier et suivi des crédits de paiement des PAP
et RAP), que PyMuPDF ne lit pas comme un tableau : `cases_tables`."""

import bisect

import pymupdf

from ..geometrie import mid_x, mid_y
from ..modele import Cellule
from ..pipeline import compte
from ..source import shapes, thin_segments
from ..tableaux import defauts_grille, is_value, make_table
from ..texte import clean_cell, join_lines
from .tableaux_rangees import band_lines, band_row


CASE_WIDTH = (30.0, 260.0)   # largeur d'une case de formulaire : plus large, c'est un encadré de texte


class Cases(pymupdf.Rect):
    """Le cadre d'un tableau de cases : ne contient que ce qui tombe dans une case (opérateurs, flèches
    et notes posés entre les cases restent du texte courant)."""

    def __init__(self, cases):
        super().__init__(min(c.x0 for c in cases), min(c.y0 for c in cases), max(c.x1 for c in cases), max(c.y1 for c in cases))
        self.cases = cases

    def contains(self, p):
        return any(c.contains(p) for c in self.cases)


def _bord_droit(l, sides, par_x, xs, within):
    """Le bord droit de la case dont `l` est le bord gauche : le premier bord par `x0` (à égalité, dans l'ordre
    de `sides`) à une largeur de case, qui couvre `l` ou que `l` couvre. Trouvé par dichotomie, sans parcourir
    tous les bords pour chacun : une page de graphiques en a des milliers."""
    for k in par_x[bisect.bisect_left(xs, l.x0 + CASE_WIDTH[0] - 1e-6):]:
        c = sides[k]
        if c.x0 - l.x0 > CASE_WIDTH[1]:
            return None
        if c.x0 - l.x0 >= CASE_WIDTH[0] and (within(c, l) or within(l, c)):
            return c
    return None


def _cases(page, taken):
    """Les cases de la page : cadres fermés de filets (deux bords verticaux, dont l'un couvre l'autre, et un
    filet en haut), coupés par leurs filets intérieurs ; et bandeaux de fond foncé de même largeur."""
    hs, vs = thin_segments(page)
    sides = []
    for v in sorted(vs, key=lambda r: (round(r.x0), r.y0)):
        if sides and abs(sides[-1].x0 - v.x0) <= 0.5 and v.y0 <= sides[-1].y1 + 0.6:
            sides[-1].y1 = max(sides[-1].y1, v.y1)  # pas `|=` : un trait sans épaisseur est un rectangle vide
        else:
            sides.append(pymupdf.Rect(v))
    # les filets à 2 points de `y`, trouvés par ordonnée, puis repris dans l'ordre de `hs` (même somme)
    ordre = sorted(range(len(hs)), key=lambda k: hs[k].y0)
    ys = [hs[k].y0 for k in ordre]
    pres = lambda y: (hs[k] for k in sorted(ordre[bisect.bisect_left(ys, y - 2.01):bisect.bisect_right(ys, y + 2.01)]))
    covers = lambda y, a, b: sum(min(h.x1, b) - max(h.x0, a) for h in pres(y)
                                 if abs(h.y0 - y) <= 2 and h.x1 > a and h.x0 < b) >= 0.9 * (b - a)
    within = lambda a, b: a.y0 <= b.y0 + 2 and a.y1 >= b.y1 - 2
    par_x = sorted(range(len(sides)), key=lambda k: (sides[k].x0, k))
    xs = [sides[k].x0 for k in par_x]
    out = []
    for l in sides:
        r = _bord_droit(l, sides, par_x, xs, within)
        if r is None:
            continue
        y0, y1 = max(l.y0, r.y0), min(l.y1, r.y1)
        if y1 - y0 < 12 or not covers(y0, l.x1, r.x0) or any(l.x1 < c.x0 < r.x0 and c.y1 > y0 + 3 and c.y0 < y1 - 3 for c in sides):
            continue
        cuts = sorted({round(h.y0, 1) for h in hs if y0 + 3 < h.y0 < y1 - 3 and covers(h.y0, l.x1, r.x0)})
        out += [(l.x0, a, r.x1, b, True) for a, b in zip([y0] + cuts, cuts + [y1])]
    # des cases qui se touchent font une grille ordinaire, pas un formulaire en cases séparées
    out = [c for c in out if not any(abs(d[0] - c[2]) <= 1 or abs(d[2] - c[0]) <= 1 for d in out
                                     if d[1] < c[3] - 3 and d[3] > c[1] + 3)]
    bars = [r for r, _, fill in shapes(page) if fill and min(fill) < 0.9 and 6 <= r.height <= 40]
    # un bandeau peint par morceaux (titre « Restes à payer » sur toute la largeur) n'est pas une case
    out += [(*r, False) for r in bars if CASE_WIDTH[0] <= r.width <= CASE_WIDTH[1]
            and not any(r in pymupdf.Rect(c[:4]) + (-1, -1, 1, 1) for c in out)
            and not any(abs(b.y0 - r.y0) <= 1 and 0 < max(b.x0 - r.x1, r.x0 - b.x1) + 3 <= 6 for b in bars)]
    return sorted({c for c in out if not any(pymupdf.Rect(c[:4]).intersects(t) for t in taken)}, key=lambda c: c[1])


def cases_tables(page, body_lines, taken):
    """Formulaire en cases (échéancier, suivi des crédits de paiement) : des cases séparées par des blancs,
    alignées en colonnes, chacune un libellé et ses montants. Chaque colonne de cases donne deux colonnes
    (libellé, montants ; le bandeau au-dessus titre les montants), rangées à la hauteur des montants."""
    cases, out, groups = _cases(page, taken), [], []
    inside = lambda l, rs: any(r.contains(pymupdf.Point(mid_x(l), mid_y(l))) for r in rs)
    loose = [l for l in body_lines if not inside(l, [pymupdf.Rect(c[:4]) for c in cases])]
    for c in cases:
        if groups and not any(max(g[3] for g in groups[-1]) < mid_y(l) < c[1] for l in loose):
            groups[-1].append(c)
        else:
            groups.append([c])
    for g in groups:
        colx = []
        for c in sorted(g):
            if not colx or c[0] >= colx[-1][1] - 0.5 * (c[2] - c[0]):
                colx.append([c[0], c[2], []])
            colx[-1][1] = max(colx[-1][1], c[2])
            colx[-1][2].append(c)
        cells = []  # (y, colonne, lignes)
        for j, (_, _, col) in enumerate(colx):
            pending = []
            for c in sorted(col, key=lambda c: c[1]):
                lines = sorted((l for l in body_lines if inside(l, [pymupdf.Rect(c[:4])])), key=lambda l: l["bbox"][1])
                vals = [l for l in lines if c[4] and is_value(l["text"])]
                pending += [l for l in lines if l not in vals]
                if vals or not c[4]:
                    cells += [((vals or pending)[0]["bbox"][1], 2 * j + (not vals), pending)] if pending else []
                    cells += [(v["bbox"][1], 2 * j + 1, [v]) for v in vals]
                    pending = []
                elif not lines and pending:
                    cells += [(c[1] + 2, 2 * j, pending)]
                    pending = []
            cells += [(pending[0]["bbox"][1], 2 * j, pending)] if pending else []
        val_cols = {j for _, j, ls in cells if j % 2 and is_value(ls[0]["text"])}
        if (len(colx) < 2 or sum(c[4] for c in g) < 3 or len(g) - sum(c[4] for c in g) > len(colx)
                or len(val_cols) < 2 or 2 * len(val_cols) < len(colx)
                or {j for _, j, _ in cells if not j % 2} != set(range(0, 2 * len(colx), 2))):
            continue
        rows = []
        for y, j, ls in sorted(cells, key=lambda c: c[0]):
            if not rows or y > rows[-1][0] + 3:
                rows.append([y, [[] for _ in range(2 * len(colx))]])
            rows[-1][1][j] += ls
        grid = [[Cellule(join_lines(l["text"] for l in ls), ls) for ls in r] for _, r in rows]
        region = Cases([pymupdf.Rect(c[:4]) for c in g])
        defauts_grille(grid, region, [l for l in body_lines if inside(l, region.cases)])
        head = int(not any(is_value(c) for c in grid[0]) and all(not c[4] for c in g if c[1] <= rows[0][0] <= c[3]))
        out.append(({"type": "tableau", "bbox": [round(v, 1) for v in region], "tableau": make_table(grid, header_rows=head)}, region))
    compte("tableau-en-cases", len(out))
    return out


def cross_tables(page, body_lines, taken, segments=None):
    """Petits tableaux ouverts sans cadre extérieur (un filet horizontal traversé par ≥ 2 filets
    verticaux alignés : en-tête au-dessus, une rangée de montants au-dessous)."""
    hs, vs = segments or thin_segments(page)
    sides = []
    for v in sorted(vs, key=lambda r: (round(r.x0), r.y0)):
        if sides and abs(sides[-1].x0 - v.x0) <= 1.0 and v.y0 <= sides[-1].y1 + 2.0:
            sides[-1].y1 = max(sides[-1].y1, v.y1)
        else:
            sides.append(pymupdf.Rect(v))
    out, taken = [], list(taken)
    for h in sorted((r for r in hs if r.width >= 100), key=lambda r: r.y0):
        hy = (h.y0 + h.y1) / 2
        cross = [v for v in sides if h.x0 + 5 < (v.x0 + v.x1) / 2 < h.x1 - 5
                 and v.y0 < hy - 5 and v.y1 > hy + 5]
        if len(cross) < 2:
            continue
        y0, y1 = min(v.y0 for v in cross), max(v.y1 for v in cross)
        if y1 - y0 > 120 or any(abs(v.y0 - y0) > 3 or abs(v.y1 - y1) > 3 for v in cross):
            continue
        region = pymupdf.Rect(h.x0, y0, h.x1, y1)
        if any(region.intersects(t) for t in taken):
            continue
        lines = band_lines(body_lines, y0, y1, h.x0, h.x1)
        if not lines or any(y0 <= mid_y(l) <= y1 and l not in lines
                            and l["bbox"][2] > h.x0 and l["bbox"][0] < h.x1 for l in body_lines):
            continue
        seps = sorted(round((v.x0 + v.x1) / 2, 1) for v in cross)
        cols = [h.x0] + seps + [h.x1]
        head_l = [l for l in lines if mid_y(l) < hy]
        body_l = [l for l in lines if mid_y(l) >= hy]
        if not head_l or not body_l or any(is_value(clean_cell(l["text"])) for l in head_l) \
                or not any(is_value(clean_cell(l["text"])) and mid_x(l) >= seps[0] - 1 for l in body_l):
            continue
        rows = [band_row(page, head_l, cols, seps), band_row(page, body_l, cols, seps)]
        taken.append(region)
        defauts_grille(rows, region, body_lines)
        out.append(({"type": "tableau", "bbox": [round(v, 1) for v in region],
                     "tableau": make_table(rows, header_rows=1)}, region))
    if out:
        compte("tableau-croix-sans-bordure", len(out))
    return out
