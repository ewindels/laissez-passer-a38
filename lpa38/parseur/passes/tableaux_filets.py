"""Passes d'extraction de tableaux par les filets dessinés :
- recalage des séparations de colonnes (`snap_separators`),
- reconstruction d'une grille sur ses filets pleine largeur (`grid_rows`),
- tableaux à filets horizontaux sans filets verticaux (`ruled_tables`)."""

import collections

import pymupdf

from ..gabarits import actif
from ..geometrie import VERTICAL_TOL, column_separators, extended_right, mid_y, on_x, vertical_at
from ..pipeline import compte
from ..source import horizontal_rules, thin_segments
from ..tableaux import TABLE_NOTE, is_value, make_table
from ..texte import clean_cell, join_lines
from .tableaux_cellules import nested_cells
from .tableaux_rangees import _band_row, band_lines, band_rows

GRID_MAX_GAP = 120.0         # au-delà, deux filets ne bornent pas une même rangée
GROUP_ROW_MAX_HEIGHT = 30.0
GRID_MAX_MERGE = 2.0         # au plus, en moyenne, rangées PyMuPDF fondues en une rangée refaite
SNAP_MAX = 4.0               # au plus, écart entre une séparation PyMuPDF et le filet vertical recalé
BAR_ROW_MAX = 60.0           # hauteur maximale d'une rangée entre un bandeau d'en-tête et le premier filet
RULE_MAX_GAP = 120.0         # au-delà, deux filets n'appartiennent pas au même tableau


def on_x_value(a, b):
    return abs(a - b) <= VERTICAL_TOL


def snap_separators(seps, vs, y0, y1, lines=(), bx0=None, bx1=None):
    """Recale les séparations de colonnes PyMuPDF sur le filet vertical imprimé (ou sur une
    gouttière libre si la séparation coupe des montants). Renvoie `(seps, moved_far)`."""
    inside = [v for v in vs if v.y1 > y0 and v.y0 < y1]
    out = []
    for x in seps:
        near = sorted({round((v.x0 + v.x1) / 2, 1) for v in inside if abs((v.x0 + v.x1) / 2 - x) <= SNAP_MAX},
                      key=lambda m: abs(m - x))
        if near and not vertical_at(inside, x) and not any(vertical_at(inside, o) and on_x_value(near[0], o)
                                                           for o in seps if o != x) and near[0] not in out:
            compte("separation-recalee-sur-filet")
            x = near[0]
        out.append(x)
    out = sorted(out)
    moved_far = False
    if lines and bx0 is not None and bx1 is not None:
        full_v = sorted({round((v.x0 + v.x1) / 2, 1) for v in inside
                         if bx0 + 5 < (v.x0 + v.x1) / 2 < bx1 - 5 and v.y0 <= y0 + 5 and v.y1 >= y1 - 5})
        unused = [fv for fv in full_v if all(abs(fv - o) > SNAP_MAX for o in out)]
        tlines = [l for l in lines if y0 - 2 <= mid_y(l) <= y1 + 2 and l["bbox"][2] > bx0 and l["bbox"][0] < bx1]
        for idx, x in enumerate(list(out)):
            if any(abs(fv - x) <= SNAP_MAX for fv in full_v):
                continue
            crossed = [l for l in tlines if l["bbox"][0] + 1 < x < l["bbox"][2] - 1]
            if not crossed:
                continue
            lo = out[idx - 1] + SNAP_MAX if idx > 0 else bx0 + 5
            hi = out[idx + 1] - SNAP_MAX if idx + 1 < len(out) else bx1 - 5
            cands = [fv for fv in unused if lo < fv < hi
                     and not any(l["bbox"][0] + 1 < fv < l["bbox"][2] - 1 for l in tlines)]
            if len(cands) == 1:
                compte("separation-recalee-sur-filet")
                out[idx] = cands[0]
                unused.remove(cands[0])
                moved_far = True
            elif not vertical_at(inside, x):
                vals = [l for l in crossed if is_value(clean_cell(l["text"]))]
                if len(vals) >= 2:
                    mx = max(l["bbox"][2] for l in vals)
                    after = [l for l in tlines if l["bbox"][0] > mx]
                    if after:
                        mn = min(l["bbox"][0] for l in after)
                        mid = round((mx + mn) / 2, 1)
                        if mn - mx >= 4 and lo < mid < hi \
                                and not any(l["bbox"][0] + 1 < mid < l["bbox"][2] - 1 for l in tlines):
                            compte("separation-recalee-sur-filet")
                            out[idx] = mid
                            moved_far = True
        out = sorted(out)
    return out, moved_far


def _is_group_band(lines, pr, height):
    return not pr and height <= GROUP_ROW_MAX_HEIGHT \
        and max(l["bbox"][3] for l in lines) - min(l["bbox"][1] for l in lines) <= 12


def _extend_above(page, body_lines, full, inside, bx0, by0, bx1, cols, seps, present, others):
    """Remonte au-dessus du haut du tableau tant que les bandes prolongent la grille."""
    above, low = [], inside[0]
    for up in reversed([y for y in full if y < inside[0] - 3] if inside[0] <= by0 + 3 else []):
        if low - up > GRID_MAX_GAP or any(o.intersects(pymupdf.Rect(bx0 + 1, up + 1, bx1 - 1, low - 1)) for o in others):
            break
        lines = band_lines(body_lines, up, low, bx0, bx1)
        pr = present(up, low)
        if not lines or (len(pr) != len(seps) and not _is_group_band(lines, pr, low - up)):
            break
        above.insert(0, _band_row(page, lines, cols, pr))
        low = up
    return above, low


def _extend_below(page, body_lines, full, inside, bx0, by1, bx1, cols, seps, vs, present, others):
    """Descend sous le bas du tableau quand une rangée de groupe a coupé la grille."""
    start = [y for y in full if abs(y - by1) <= 3]
    below, high = [], (start[-1] if start else inside[-1])
    for down in ([y for y in full if y > high + 3] if start else []):
        if down - high > GRID_MAX_GAP or any(o.intersects(pymupdf.Rect(bx0 + 1, high + 1, bx1 - 1, down - 1)) for o in others):
            break
        lines = band_lines(body_lines, high, down, bx0, bx1)
        pr = present(high, down)
        if not lines and len(pr) == len(seps):
            high = down
            continue
        if not lines or not (_is_group_band(lines, pr, down - high) or (pr and pr == seps[len(seps) - len(pr):])):
            break
        below.append(_band_row(page, lines, cols, pr))
        high = down
    descended = len(below)
    if start and (below or high == start[-1]) and not [y for y in full if y > high + 3]:
        tops = [v for v in vs if v.y0 <= high + 2 and v.y1 > high + 5 and any(on_x(v, x) for x in seps)]
        if len({round((v.x0 + v.x1) / 2) for v in tops}) == len(seps):
            end = min(v.y1 for v in tops)
            lines = band_lines(body_lines, high, end, bx0, bx1)
            if lines and end - high <= GRID_MAX_GAP:
                below.append(_band_row(page, lines, cols, present(high, end)))
                high = end
        lines = band_lines(body_lines, high, high + GROUP_ROW_MAX_HEIGHT, bx0, bx1)
        if lines and not tops and not present(high, high + GROUP_ROW_MAX_HEIGHT) \
                and not any(TABLE_NOTE.match(l["text"].strip()) for l in lines) \
                and max(l["bbox"][3] for l in lines) - min(l["bbox"][1] for l in lines) <= 12 \
                and not any(mid_y(l) > high for l in body_lines if l not in lines):
            below.append(_band_row(page, lines, cols, []))
            high = max(l["bbox"][3] for l in lines)
    if descended and not any(len(r) == len(seps) + 1 and all(r) for r in below):
        below = []
    return below, high


def _grid_loses_values(t, native, rows, ncols):
    """Vrai si la grille refaite perd au moins la moitié des montants lus par PyMuPDF."""
    n_nat = sum(1 for r in native if any(is_value(c) for c in r[1:]))
    n_grd = sum(1 for r in rows if any(is_value(c) for c in r[1:]))
    if n_nat >= 3 and 2 * n_grd <= n_nat:
        return True
    clean_nat = nested_cells(t, [[clean_cell(c) for c in r] for r in native])
    return any((n_c := sum(1 for r in clean_nat if c < len(r) and is_value(r[c]))) >= 3
               and 2 * sum(1 for r in rows if c < len(r) and is_value(r[c])) < n_c
               for c in range(1, ncols))


def grid_rows(page, t, body_lines, segments=None, others=()):
    """Les rangées d'un tableau à filets, refaites sur ses filets horizontaux pleine largeur."""
    bx0, by0, bx1, by1 = t.bbox
    hs, vs = segments or thin_segments(page)
    bx1 = extended_right((bx0, by0, bx1, by1), hs)
    width = bx1 - bx0
    seps = column_separators(t)
    if not seps:
        return None
    seps, moved_far = snap_separators(seps, vs, by0, by1, body_lines, bx0, bx1)
    spans = collections.defaultdict(list)
    for r in hs:
        if r.x1 > bx0 - 2 and r.x0 < bx1 + 2:
            spans[round((r.y0 + r.y1) / 2)].append((max(r.x0, bx0), min(r.x1, bx1)))

    def covered(iv):
        total, end = 0.0, bx0
        for a, b in sorted(iv):
            if b > end:
                total += b - max(a, end)
                end = b
        return total

    full = sorted(y for y, iv in spans.items() if covered(iv) >= 0.95 * width)
    inside = [y for y in full if by0 - 2 <= y <= by1 + 2]
    if not inside:
        return None
    cols = [bx0] + seps + [bx1]

    def present(a, b):
        ym = (a + b) / 2
        return [x for x in seps if vertical_at(vs, x, ym)
                or (vertical_at(vs, x, (a + ym) / 2) and vertical_at(vs, x, (ym + b) / 2))]

    above, top = _extend_above(page, body_lines, full, inside, bx0, by0, bx1, cols, seps, present, others)
    below, high = _extend_below(page, body_lines, full, inside, bx0, by1, bx1, cols, seps, vs, present, others)
    edges = ([by0] if inside[0] > by0 + 3 else []) + inside + ([by1] if by1 > inside[-1] + 3 else [])
    rows = band_rows(page, body_lines, edges, cols, present, min_height=3, labelled=False)
    if below:
        rows = band_rows(page, body_lines, edges, cols, present, min_height=3)
        return {"rows": above + rows + below,
                "rect": pymupdf.Rect(bx0, min(top, by0), bx1, max(high, by1))}
    if not above and not moved_far:
        if any(r.width >= 30 and r.x0 >= bx0 - 2 and r.x1 <= bx1 + 2 and a + 2 < (r.y0 + r.y1) / 2 < b - 2
               for r in hs for a, b in zip(edges, edges[1:])):
            return None
        native = [r for r in t.extract() if any(r)]
        if not (len(native) <= GRID_MAX_MERGE * len(rows) and len(rows) < len(native)):
            return None
    rows = band_rows(page, body_lines, edges, cols, present, min_height=3)
    if not above and not moved_far and _grid_loses_values(t, native, rows, len(cols) - 1):
        return None
    return {"rows": above + rows, "rect": pymupdf.Rect(bx0, min(top, by0), bx1, by1)}


def _columns(lines, x0, x1):
    """Bornes des colonnes : les bandes verticales où aucune ligne de texte n'est imprimée."""
    covered = sorted((ln["bbox"][0], ln["bbox"][2]) for ln in lines)
    cols, start, end = [], None, None
    for a, b in covered:
        if start is None:
            start, end = a, b
        elif a - end >= actif().column_gap:
            cols.append((start, end))
            start, end = a, b
        else:
            end = max(end, b)
    if start is not None:
        cols.append((start, end))
    return cols or [(x0, x1)]


def ruled_tables(page, body_lines, taken):
    """Tableaux sans filets verticaux : des filets horizontaux de même largeur, empilés."""
    rules, bars = horizontal_rules(page)
    spans = collections.defaultdict(list)
    for r in rules:
        spans[(round(r.x0 / 3), round(r.x1 / 3))].append(r)
    out = []
    for group in spans.values():
        ys = sorted({round((r.y0 + r.y1) / 2, 1) for r in group})
        runs, cur = [], [ys[0]] if ys else []
        for y in ys[1:]:
            if y - cur[-1] <= RULE_MAX_GAP:
                cur.append(y)
            else:
                runs.append(cur)
                cur = [y]
        if cur:
            runs.append(cur)
        x0, x1 = min(r.x0 for r in group), max(r.x1 for r in group)
        for ys_run in runs:
            if len(ys_run) < 3 or ys_run[0] < actif().header_margin:
                continue
            inside = lambda ln: ln["bbox"][0] >= x0 - 3 and ln["bbox"][2] <= x1 + 3
            bands = []
            bar = next((b for b in bars if abs(b.y1 - ys_run[0]) <= 3 and abs(b.x0 - x0) <= 4), None)
            if bar is not None:
                bands.append((bar.y0, ys_run[0], True))
            else:
                bar = next((b for b in bars if 0 < ys_run[0] - b.y1 <= BAR_ROW_MAX
                            and abs(b.x0 - x0) <= 4 and abs(b.x1 - x1) <= 4), None)
                between = [l for l in body_lines if bar is not None
                           and bar.y1 - 1 <= l["bbox"][1] and l["bbox"][3] <= ys_run[0] + 1]
                if between and all(inside(l) for l in between):
                    bands += [(bar.y0, bar.y1, True), (bar.y1, ys_run[0], False)]
            bands += [(a, b, False) for a, b in zip(ys_run, ys_run[1:])]
            after = sorted((l for l in body_lines if inside(l) and l["bbox"][1] >= ys_run[-1] - 1),
                           key=lambda l: l["bbox"][1])
            bottom, last = ys_run[-1], ys_run[-1]
            for l in after:
                if l["bbox"][1] - last > 6:
                    break
                last = bottom = l["bbox"][3]
            if bottom > ys_run[-1]:
                bands.append((ys_run[-1], bottom + 0.5, False))
            top = bands[0][0]
            region = pymupdf.Rect(x0, top, x1, bands[-1][1])
            if any(region.intersects(t) for t in taken):
                continue
            lines = [l for l in body_lines if inside(l) and top <= mid_y(l) <= region.y1]
            if not lines:
                continue
            if any(top <= mid_y(l) <= region.y1 and not inside(l) and l["bbox"][2] > x0 and l["bbox"][0] < x1
                   for l in body_lines):
                compte("filets-deborde-pas-un-tableau")
                continue
            cols = _columns(lines, x0, x1)
            rows, n_head = [], 0
            for a, b, is_head in bands:
                band = [l for l in lines if a <= mid_y(l) < b]
                if not band:
                    continue
                row = []
                for c0, c1 in cols:
                    cell = sorted((l for l in band if l["bbox"][0] >= c0 - 1 and l["bbox"][2] <= c1 + 1),
                                  key=lambda l: (l["bbox"][1], l["bbox"][0]))
                    row.append(join_lines(l["text"] for l in cell))
                rows.append(row)
                n_head += is_head
            out.append({"type": "tableau", "bbox": [round(v, 1) for v in region],
                        "tableau": make_table(rows, header_rows=n_head)})
    return out
