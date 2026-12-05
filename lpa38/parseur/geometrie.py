"""Géométrie de la page : positions des lignes, rangées visuelles, filets verticaux, séparations de colonnes.

Des outils sans règle de lecture : ils servent aux blocs, aux tableaux et aux parseurs de collection.
"""

import pymupdf

VERTICAL_TOL = 1.5  # écart maximal entre un filet vertical et la séparation de colonnes qu'il trace


def mid_x(line):
    """Milieu horizontal d'une ligne."""
    return (line["bbox"][0] + line["bbox"][2]) / 2


def mid_y(line):
    """Milieu vertical d'une ligne."""
    return (line["bbox"][1] + line["bbox"][3]) / 2


def centre_in(line, rects):
    """Vrai si le centre de la ligne tombe dans l'un des rectangles."""
    centre = pymupdf.Point(mid_x(line), mid_y(line))
    return any(r.contains(centre) for r in rects)


def rows_by_y(lines, tol=3.0):
    """Lignes regroupées en rangées visuelles (haut à `tol` près), de haut en bas puis de gauche à droite."""
    rows = []
    for ln in sorted(lines, key=lambda l: (l["bbox"][1], l["bbox"][0])):
        if rows and abs(ln["bbox"][1] - rows[-1][0]["bbox"][1]) <= tol:
            rows[-1].append(ln)
        else:
            rows.append([ln])
    for r in rows:
        r.sort(key=lambda l: l["bbox"][0])
    return rows


def on_x(v, x):
    """Vrai si le filet vertical `v` passe à l'abscisse `x`."""
    return abs((v.x0 + v.x1) / 2 - x) <= VERTICAL_TOL


def vertical_at(vs, x, y=None):
    """Vrai si un filet vertical passe à l'abscisse `x` (et, si `y` est donné, à cette hauteur)."""
    return any(on_x(v, x) and (y is None or v.y0 <= y <= v.y1) for v in vs)


def column_separators(t):
    """Abscisses des séparations de colonnes d'un tableau PyMuPDF (bord gauche de chaque cellule, sauf la première colonne)."""
    bx0 = t.bbox[0]
    return sorted({round(c[0], 1) for c in t.cells if c and c[0] > bx0 + 2})


def cell_columns(t, rows):
    """Cellules non vides et bords gauches des colonnes d'un tableau PyMuPDF, ou None si la grille ne concorde pas."""
    cells = [c for c in t.cells if c]
    xs = sorted({round(c[0], 1) for c in cells})
    if len(xs) != t.col_count or any(len(r) != t.col_count for r in rows):
        return None
    return cells, xs


def extended_right(bbox, hs):
    """Bord droit d'un tableau, étendu si au moins deux filets horizontaux dépassent le cadre PyMuPDF."""
    bx0, by0, bx1, by1 = bbox
    ext = [h.x1 for h in hs if by0 - 2 <= (h.y0 + h.y1) / 2 <= by1 + 2
           and h.x0 >= bx0 - 3 and h.x0 <= bx1 and 2 < h.x1 - bx1 <= 40]
    return max(ext) if len(ext) >= 2 else bx1


def split_line_by_cols(page, line, cols, tol=1.0):
    """Coupe une ligne qui franchit une séparation de colonnes en morceaux par colonne (via les mots PyMuPDF)."""
    b = line["bbox"]
    words = [w for w in page.get_text("words", clip=pymupdf.Rect(b)) if b[1] <= (w[1] + w[3]) / 2 <= b[3]]
    pieces = []
    for c0, c1 in zip(cols, cols[1:]):
        ws = [w for w in words if c0 - tol <= (w[0] + w[2]) / 2 < c1 + tol]
        if ws:
            pieces.append({**line, "bbox": [min(w[0] for w in ws), b[1], max(w[2] for w in ws), b[3]],
                           "text": " ".join(w[4] for w in ws), "ligne": line.get("ligne", line)})
    return pieces
