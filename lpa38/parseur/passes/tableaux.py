"""Orchestration des passes d'extraction de tableaux sur une page.

Pour chaque tableau PyMuPDF, dans l'ordre :
1. `tableau-inclus-ignore` : tableau contenu dans un plus grand ;
2. `grille-filets-verticaux` : grille reconstruite sur les filets verticaux et horizontaux fins (`vertical_grid_rows`) ;
3. `grille-refaite-sur-filets` : rangées refaites sur les filets pleine largeur (`grid_rows`) ;
4. sinon, pipeline ordonné `PASSES_CELLULES` sur une `Grille`.
Puis `tableau-a-filets-horizontaux` hors des rectangles déjà pris (`ruled_tables`).
"""

import pymupdf

from ..geometrie import extended_right, mid_x, mid_y
from ..modele import Cellule, Grille
from ..pipeline import Passe, active, compte, executer
from ..source import page_tables, thin_segments
from ..tableaux import defauts_grille, make_table
from ..texte import clean_cell
from .tableaux_cellules import (
    passe_cellules_absentes,
    passe_cellules_fusionnees,
    passe_colonne_montants,
    passe_entete_hors_cellule,
    passe_groupes_pleine_largeur,
)
from .tableaux_filets import grid_rows, ruled_tables, vertical_grid_rows
from .tableaux_rangees import passe_rangees

PASSES_CELLULES = (
    Passe("cellule-fusionnee-relue", "tableaux_cellules", passe_cellules_fusionnees),
    Passe("colonne-des-montants-separee", "tableaux_cellules", passe_colonne_montants),
    Passe("cellules-absentes-remplies", "tableaux_cellules", passe_cellules_absentes),
    Passe("entete-hors-cellule-remis", "tableaux_cellules", passe_entete_hors_cellule),
    Passe("rangees-empilees-separees", "tableaux_rangees", passe_rangees),
    Passe("rangee-de-groupe-pleine-largeur", "tableaux_cellules", passe_groupes_pleine_largeur),
)


def cellules_pymupdf(t, body_lines):
    """La grille de PyMuPDF, chaque cellule avec les lignes du PDF dont le centre tombe dans son cadre
    (la plus petite cellule qui le contient). Le texte reste celui de PyMuPDF."""
    rows = [[clean_cell(c) for c in r] for r in t.extract()]
    cells = [c for c in t.cells if c]
    ys, xs = sorted({round(c[1], 1) for c in cells}), sorted({round(c[0], 1) for c in cells})
    if len(ys) != len(rows) or any(len(r) != len(xs) for r in rows):
        return rows
    cadres = {(ys.index(round(c[1], 1)), xs.index(round(c[0], 1))): tuple(c) for c in cells}
    lignes = {}
    for l in body_lines:
        xm, ym = mid_x(l), mid_y(l)
        inside = [c for c in cells if c[0] <= xm < c[2] and c[1] <= ym < c[3]]
        if inside:
            c = min(inside, key=lambda c: (c[2] - c[0]) * (c[3] - c[1]))
            lignes.setdefault((ys.index(round(c[1], 1)), xs.index(round(c[0], 1))), []).append(l)
    return [[Cellule(c, lignes.get((i, j), ()), cadres.get((i, j))) if c else c for j, c in enumerate(r)]
            for i, r in enumerate(rows)]


def table_item(t, grid=None, body_lines=(), segments=None, page=None, right=None):
    """Bloc tableau d'un tableau PyMuPDF (passé dans `PASSES_CELLULES`), ou d'une grille refaite.

    L'en-tête « externe » de PyMuPDF (lignes au-dessus du cadre) n'est jamais gardé : ces lignes
    sont hors du cadre, donc déjà lues dans le texte courant."""
    if grid:
        defauts_grille(grid["rows"], grid["rect"], body_lines)
        return {"type": "tableau", "bbox": [round(v, 1) for v in grid["rect"]], "tableau": make_table(grid["rows"])}
    g = Grille(
        page=page,
        table=t,
        body_lines=body_lines,
        segments=segments,
        rows=cellules_pymupdf(t, body_lines),
        rect=pymupdf.Rect(t.bbox),
        right=right,
    )
    executer(PASSES_CELLULES, g)
    bbox = [round(v, 1) for v in t.bbox]
    if right is not None and right > bbox[2]:
        bbox[2] = round(right, 1)
    defauts_grille(g.rows, bbox, body_lines)
    return {"type": "tableau", "bbox": bbox, "tableau": make_table(g.rows)}


def read_tables(page, body_lines):
    """Les tableaux de la page, chacun lu par la passe qui convient. Renvoie [(bloc tableau, rect)]."""
    tabs = page_tables(page)
    segments = thin_segments(page) if tabs else None
    found = []
    for t in tabs:
        if active("tableau-inclus-ignore") and any(
            o is not t and pymupdf.Rect(t.bbox) in pymupdf.Rect(o.bbox) + (-2, -2, 2, 2)
            and pymupdf.Rect(t.bbox).get_area() < pymupdf.Rect(o.bbox).get_area() for o in tabs
        ):
            compte("tableau-inclus-ignore")
            continue
        grid = None
        if active("grille-filets-verticaux"):
            grid = vertical_grid_rows(page, t, body_lines, segments)
            if grid:
                compte("grille-filets-verticaux")
        if grid is None and active("grille-refaite-sur-filets"):
            grid = grid_rows(page, t, body_lines, segments, [pymupdf.Rect(o.bbox) for o in tabs if o is not t])
            if grid:
                compte("grille-refaite-sur-filets")
        found.append((t, grid))
    hs = segments[0] if segments else ()
    rects = [g["rect"] if g else pymupdf.Rect(t.bbox[0], t.bbox[1], extended_right(t.bbox, hs), t.bbox[3])
             for t, g in found]
    out = [(table_item(t, g, body_lines, segments, page, None if g else rect.x1), rect)
           for (t, g), rect in zip(found, rects)]
    if active("tableau-a-filets-horizontaux"):
        ruled = ruled_tables(page, body_lines, [r for _, r in out])
        compte("tableau-a-filets-horizontaux", len(ruled))
        out += [(b, pymupdf.Rect(b["bbox"])) for b in ruled]
    return out
