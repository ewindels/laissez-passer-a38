"""Repérer un tableau et lire ses rangées : tableaux PyMuPDF, grilles refaites sur leurs filets, tableaux à filets horizontaux."""

import collections

import pymupdf

from .geometrie import column_separators, mid_y, on_x, vertical_at
from .source import horizontal_rules, thin_segments
from .tableaux import TABLE_NOTE, make_table
from .texte import clean_cell, join_lines
from .zones import HEADER_MARGIN


def external_header_is_title(t, body_lines):
    """L'en-tête « externe » que PyMuPDF lit au-dessus du cadre est un morceau du titre qui précède
    le tableau quand la ligne d'où il vient déborde le cadre à gauche ou à droite (« Dépenses
    fi|scales par impôt », coupé au bord du tableau)."""
    bx0, by0, bx1, _ = t.bbox
    above = [l for l in body_lines if by0 - 30 <= l["bbox"][3] <= by0 + 2
             and l["bbox"][2] > bx0 and l["bbox"][0] < bx1]
    return bool(above) and all(l["bbox"][0] < bx0 - 3 or l["bbox"][2] > bx1 + 3 for l in above)


def spanning_group_rows(t, rows, body_lines, segments):
    """Une rangée de regroupement pleine largeur (« Suppressions proposées en PLF 2021 ») que PyMuPDF
    a rangée dans la colonne de son centre : une seule cellule remplie, pas la première, et aucun
    filet vertical ne traverse sa ligne. On la remet dans la première cellule, comme les autres
    rangées de groupe ; sinon elle reste dans l'en-tête ou passe pour une ligne vide."""
    if not segments:
        return rows
    bx0, by0, bx1, by1 = t.bbox
    seps = column_separators(t)
    vs = segments[1]
    if not seps or not any(vertical_at(vs, x) for x in seps):
        return rows
    inside = [l for l in body_lines if bx0 - 3 <= l["bbox"][0] and l["bbox"][2] <= bx1 + 3
              and by0 - 2 <= (l["bbox"][1] + l["bbox"][3]) / 2 <= by1 + 2]
    out = []
    for r in rows:
        filled = [i for i, c in enumerate(r) if c]
        if len(r) > 1 and len(filled) == 1 and filled[0] > 0:
            same = [l for l in inside if clean_cell(l["text"]) == r[filled[0]]]
            if len(same) == 1:
                ym = (same[0]["bbox"][1] + same[0]["bbox"][3]) / 2
                if not any(vertical_at(vs, x, ym) for x in seps):
                    r = [r[filled[0]]] + [""] * (len(r) - 1)
        out.append(r)
    return out


RULE_BREAK_MIN = 15.0  # un blanc d'au moins cette hauteur dans les filets verticaux sépare deux tableaux


def split_at_rule_break(page, t, body_lines, segments):
    """Deux tableaux superposés, de mêmes colonnes, que PyMuPDF a lus comme un seul (« Bulletin
    Officiel des Finances Publiques », puis « Lois ») : chaque filet vertical de séparation
    s'interrompt sur un même blanc, et un bandeau de fond ouvre le second tableau juste en dessous.
    On refait alors chaque tableau sur ses filets : bandes entre le haut des filets verticaux, les
    filets horizontaux pleine largeur et leur bas. Renvoie la liste des tableaux refaits, ou None."""
    if not segments:
        return None
    hs, vs = segments
    bx0, by0, bx1, by1 = t.bbox
    seps = column_separators(t)
    if not seps:
        return None
    runs = []
    for x in seps:
        segs = sorted((v.y0, v.y1) for v in vs if on_x(v, x)
                      and v.y1 > by0 + 5 and v.y0 < by1 - 5)
        if len(segs) != 2 or segs[1][0] - segs[0][1] < RULE_BREAK_MIN:
            return None
        runs.append(segs)
    if any(abs(r[0][1] - runs[0][0][1]) > 1 or abs(r[1][0] - runs[0][1][0]) > 1 for r in runs):
        return None
    _, bars = horizontal_rules(page)
    gap_end = runs[0][1][0]
    if not any(abs(b.y0 - gap_end) <= 2 and b.x1 > bx0 and b.x0 < bx1 for b in bars):
        return None
    xs0 = min(r.x0 for r in hs if r.width > (bx1 - bx0) * 0.8 and by0 - 30 < r.y0 < by1 + 30)
    xs1 = max(r.x1 for r in hs if r.width > (bx1 - bx0) * 0.8 and by0 - 30 < r.y0 < by1 + 30)
    cols = [xs0] + seps + [xs1]
    out = []
    for top, bottom in runs[0]:
        ys = sorted({round((r.y0 + r.y1) / 2, 1) for r in hs
                     if r.width >= 0.95 * (xs1 - xs0) and top + 2 < (r.y0 + r.y1) / 2 < bottom - 2})
        edges = [top] + ys + [bottom]
        rows = []
        for a, b in zip(edges, edges[1:]):
            lines = [l for l in body_lines if a <= mid_y(l) < b and xs0 - 3 <= l["bbox"][0] and l["bbox"][2] <= xs1 + 3]
            if lines:
                rows.append(_band_row(page, lines, cols, seps))
        if len(rows) < 2:
            return None
        out.append({"rows": rows, "rect": pymupdf.Rect(xs0, top, xs1, bottom)})
    return out


def table_item(t, grid=None, body_lines=(), segments=None):
    """Bloc tableau d'un tableau PyMuPDF, ou des rangées refaites sur ses filets (`grid_rows`)."""
    if grid:
        return {"type": "tableau", "bbox": [round(v, 1) for v in grid["rect"]], "tableau": make_table(grid["rows"])}
    rows = spanning_group_rows(t, [[clean_cell(c) for c in r] for r in t.extract()], body_lines, segments)
    if t.header.external and not external_header_is_title(t, body_lines):
        rows = [[clean_cell(n) for n in t.header.names]] + rows
    return {"type": "tableau", "bbox": [round(v, 1) for v in t.bbox], "tableau": make_table(rows)}


GRID_MAX_GAP = 120.0         # au-delà, deux filets ne bornent pas une même rangée


GROUP_ROW_MAX_HEIGHT = 30.0


GRID_MAX_MERGE = 2.0         # au plus, en moyenne, rangées PyMuPDF fondues en une rangée refaite


def _band_row(page, lines, cols, present):
    """Une rangée : le texte de chaque cellule. `present` : les séparations de colonnes qui ont un
    filet vertical dans cette bande. Une cellule qui en couvre plusieurs va dans la première."""
    bounds = [cols[0]] + present + [cols[-1]]
    pieces = []
    for l in lines:
        b = l["bbox"]
        if any(b[0] + 1 < x < b[2] - 1 for x in present):
            # une ligne qui franchit un filet vertical (« 2024 2025 ») se coupe par mots
            words = [w for w in page.get_text("words", clip=pymupdf.Rect(b)) if b[1] <= (w[1] + w[3]) / 2 <= b[3]]
            for c0, c1 in zip(bounds, bounds[1:]):
                ws = [w for w in words if c0 <= (w[0] + w[2]) / 2 < c1]
                if ws:
                    pieces.append(([min(w[0] for w in ws), b[1], max(w[2] for w in ws), b[3]],
                                   " ".join(w[4] for w in ws)))
        else:
            pieces.append((b, l["text"]))
    row = [""] * (len(cols) - 1)
    for c0, c1 in zip(bounds, bounds[1:]):
        cell = sorted((pc for pc in pieces if c0 - 1 <= (pc[0][0] + pc[0][2]) / 2 < c1 + 1),
                      key=lambda pc: (round(pc[0][1]), pc[0][0]))
        row[cols.index(c0)] = clean_cell(join_lines(pc[1] for pc in cell))
    return row


def grid_rows(page, t, body_lines, segments=None, others=()):
    """Les rangées d'un tableau à filets, refaites sur ses filets horizontaux pleine largeur.

    PyMuPDF se trompe sur deux mises en page de grille :
    - une rangée de groupe pleine largeur (« Suppressions votées »), sans filets verticaux, coupe
      la grille : PyMuPDF ne garde que le morceau du bas, et prend parfois la rangée de groupe pour
      un en-tête « externe » ;
    - dans une cellule à plusieurs paragraphes (intitulé, puis fondement juridique), il voit
      plusieurs rangées. S'ils sont séparés par un filet partiel, ce sont de vraies sous-rangées :
      on garde alors la lecture de PyMuPDF.
    On découpe alors le tableau en bandes, d'un filet pleine largeur au suivant. Au-dessus du
    tableau, on remonte tant que chaque bande est une rangée de la grille (un filet vertical à
    chaque séparation de colonnes) ou une rangée de groupe (aucun filet vertical, une ligne,
    peu haute), sans jamais entrer dans un autre tableau (`others`). Renvoie None si PyMuPDF
    avait déjà raison, ou si les filets ne bornent pas les rangées (filets d'en-tête seulement).
    """
    bx0, by0, bx1, by1 = t.bbox
    width = bx1 - bx0
    seps = column_separators(t)
    if not seps:
        return None
    hs, vs = segments or thin_segments(page)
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

    def band_lines(a, b):
        return [l for l in body_lines if a <= mid_y(l) < b and bx0 - 3 <= l["bbox"][0] and l["bbox"][2] <= bx1 + 3]

    def present(a, b):
        ym = (a + b) / 2
        return [x for x in seps if vertical_at(vs, x, ym)]

    above, low = [], inside[0]
    # on ne remonte que depuis un filet au ras du haut du tableau
    for up in reversed([y for y in full if y < inside[0] - 3] if inside[0] <= by0 + 3 else []):
        if low - up > GRID_MAX_GAP:
            break
        if any(o.intersects(pymupdf.Rect(bx0 + 1, up + 1, bx1 - 1, low - 1)) for o in others):
            break
        lines = band_lines(up, low)
        pr = present(up, low)
        if not lines:
            break
        group = not pr and low - up <= GROUP_ROW_MAX_HEIGHT \
            and max(l["bbox"][3] for l in lines) - min(l["bbox"][1] for l in lines) <= 12
        if len(pr) != len(seps) and not group:
            break
        above.insert(0, _band_row(page, lines, cols, pr))
        low = up
    top = low

    # Symétrique : une rangée de groupe a pu couper la grille et laisser le morceau du bas hors du
    # tableau. On descend depuis un filet au ras du bas, par rangées de la grille, rangées de groupe,
    # ou rangées de total (filets verticaux sur les dernières séparations seulement).
    start = [y for y in full if abs(y - by1) <= 3]
    below, high = [], (start[-1] if start else inside[-1])
    for down in ([y for y in full if y > high + 3] if start else []):
        if down - high > GRID_MAX_GAP:
            break
        if any(o.intersects(pymupdf.Rect(bx0 + 1, high + 1, bx1 - 1, down - 1)) for o in others):
            break
        lines = band_lines(high, down)
        pr = present(high, down)
        if not lines and len(pr) == len(seps):
            high = down  # rangée vide de la grille
            continue
        if not lines:
            break
        group = not pr and down - high <= GROUP_ROW_MAX_HEIGHT \
            and max(l["bbox"][3] for l in lines) - min(l["bbox"][1] for l in lines) <= 12
        if not (group or (pr and pr == seps[len(seps) - len(pr):])):
            break
        below.append(_band_row(page, lines, cols, pr))
        high = down
    descended = len(below)
    if start and (below or high == start[-1]) and not [y for y in full if y > high + 3]:
        # En bas de page, la dernière rangée n'a pas de filet dessous (le tableau continue page
        # suivante) : une rangée de la grille bornée par ses filets verticaux, ou une rangée de
        # groupe qui est la dernière ligne de la page.
        tops = [v for v in vs if v.y0 <= high + 2 and v.y1 > high + 5 and any(on_x(v, x) for x in seps)]
        if len({round((v.x0 + v.x1) / 2) for v in tops}) == len(seps):
            end = min(v.y1 for v in tops)
            lines = band_lines(high, end)
            if lines and end - high <= GRID_MAX_GAP:
                below.append(_band_row(page, lines, cols, present(high, end)))
                high = end
        lines = band_lines(high, high + GROUP_ROW_MAX_HEIGHT)
        if lines and not tops and not present(high, high + GROUP_ROW_MAX_HEIGHT) \
                and not any(TABLE_NOTE.match(l["text"].strip()) for l in lines) \
                and max(l["bbox"][3] for l in lines) - min(l["bbox"][1] for l in lines) <= 12 \
                and not any(mid_y(l) > high for l in body_lines if l not in lines):
            below.append(_band_row(page, lines, cols, []))
            high = max(l["bbox"][3] for l in lines)

    # Vérifié après le bas de page : une rangée de groupe en bas de page peut précéder la dernière
    # rangée de la grille, qui n'a pas de filet dessous.
    if descended and not any(len(r) == len(seps) + 1 and all(r) for r in below):
        below = []  # aucune vraie rangée de la grille : ce n'est pas la suite du tableau
    edges = ([by0] if inside[0] > by0 + 3 else []) + inside + ([by1] if by1 > inside[-1] + 3 else [])
    rows = []
    for a, b in zip(edges, edges[1:]):
        lines = band_lines(a, b) if b - a >= 3 else []
        if lines:
            rows.append(_band_row(page, lines, cols, present(a, b)))
    if below:
        return {"rows": above + rows + below,
                "rect": pymupdf.Rect(bx0, min(top, by0), bx1, max(high, by1))}
    if not above:
        # Un filet partiel dans une bande sépare des sous-rangées voulues : PyMuPDF a raison.
        if any(r.width >= 30 and r.x0 >= bx0 - 2 and r.x1 <= bx1 + 2 and a + 2 < (r.y0 + r.y1) / 2 < b - 2
               for r in hs for a, b in zip(edges, edges[1:])):
            return None
        native = [r for r in t.extract() if any(r)]
        if not (len(native) <= GRID_MAX_MERGE * len(rows) and len(rows) < len(native)):
            return None
    return {"rows": above + rows, "rect": pymupdf.Rect(bx0, min(top, by0), bx1, by1)}


BAR_ROW_MAX = 60.0     # hauteur maximale d'une rangée entre un bandeau d'en-tête et le premier filet


RULE_MAX_GAP = 120.0    # au-delà, deux filets n'appartiennent pas au même tableau


COLUMN_GAP = 10.0       # largeur minimale d'une colonne vide entre deux colonnes de texte


def _columns(lines, x0, x1):
    """Bornes des colonnes : les bandes verticales où aucune ligne de texte n'est imprimée."""
    covered = []
    for ln in lines:
        covered.append((ln["bbox"][0], ln["bbox"][2]))
    covered.sort()
    cols, start, end = [], None, None
    for a, b in covered:
        if start is None:
            start, end = a, b
        elif a - end >= COLUMN_GAP:
            cols.append((start, end))
            start, end = a, b
        else:
            end = max(end, b)
    if start is not None:
        cols.append((start, end))
    return cols or [(x0, x1)]


def ruled_tables(page, body_lines, taken):
    """Tableaux sans filets verticaux : des filets horizontaux de même largeur, empilés.

    Chaque bande entre deux filets est une rangée. Un bandeau de fond juste au-dessus du premier
    filet est l'en-tête. La dernière rangée, sans filet en dessous, s'étend tant que le texte suit
    dans la largeur du tableau. Les colonnes se déduisent des blancs verticaux du texte.
    """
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
            if len(ys_run) < 3 or ys_run[0] < HEADER_MARGIN:
                continue
            inside = lambda ln: ln["bbox"][0] >= x0 - 3 and ln["bbox"][2] <= x1 + 3
            bands = []
            bar = next((b for b in bars if abs(b.y1 - ys_run[0]) <= 3 and abs(b.x0 - x0) <= 4), None)
            if bar is not None:
                bands.append((bar.y0, ys_run[0], True))
            else:
                # bandeau d'en-tête sans filet dessous : la première rangée va du bandeau au premier filet
                bar = next((b for b in bars if 0 < ys_run[0] - b.y1 <= BAR_ROW_MAX
                            and abs(b.x0 - x0) <= 4 and abs(b.x1 - x1) <= 4), None)
                between = [l for l in body_lines if bar is not None
                           and bar.y1 - 1 <= l["bbox"][1] and l["bbox"][3] <= ys_run[0] + 1]
                if between and all(inside(l) for l in between):
                    bands += [(bar.y0, bar.y1, True), (bar.y1, ys_run[0], False)]
            bands += [(a, b, False) for a, b in zip(ys_run, ys_run[1:])]
            # rangée finale sans filet en dessous : le texte qui suit sans blanc, dans la largeur du tableau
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
