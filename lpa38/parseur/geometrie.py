"""Géométrie de la page : positions des lignes, rangées visuelles, filets verticaux, séparations de colonnes.

Des outils sans règle de lecture : ils servent aux blocs, aux tableaux et aux parseurs de collection.
"""

import pymupdf

VERTICAL_TOL = 1.5  # écart maximal entre un filet vertical et la séparation de colonnes qu'il trace


def mid_y(line):
    """Milieu vertical d'une ligne."""
    return (line["bbox"][1] + line["bbox"][3]) / 2


def centre_in(line, rects):
    """Vrai si le centre de la ligne tombe dans l'un des rectangles."""
    b = line["bbox"]
    centre = pymupdf.Point((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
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
