"""Passes de réparation des cellules d'un tableau PyMuPDF.

Chaque passe prend une `Grille` et modifie `g.rows` en place (ou met `g.stop = True` si elle
remplace la suite du pipeline).
"""

from ..geometrie import column_separators, mid_y, vertical_at
from ..pipeline import compte
from ..tableaux import is_value
from ..texte import clean_cell, join_lines

AMOUNT_MIN_GAP = 30.0  # au moins, entre le bord gauche de la cellule et un montant aligné à droite


def nested_cells(t, rows):
    """Cellule fusionnée relue : PyMuPDF voit parfois, dans une cellule fusionnée sur deux colonnes
    ou deux rangées, une seconde cellule plus petite, et y recopie des lignes du texte. Une cellule
    contenue dans une autre, dont les lignes sont des lignes entières de l'autre, est vidée (une
    partie de ligne, comme les millésimes d'un intitulé trop haut, reste en place)."""
    cells = [c for c in t.cells if c]
    xs = sorted({round(c[0], 1) for c in cells})
    ys = sorted({round(c[1], 1) for c in cells})
    raw = t.extract()
    if len(xs) != t.col_count or len(ys) != len(rows) or any(len(r) != t.col_count for r in rows):
        return rows
    at = {(ys.index(round(c[1], 1)), xs.index(round(c[0], 1))): c for c in cells}
    lines = lambda i, j: [" ".join(l.split()) for l in (raw[i][j] or "").split("\n") if l.strip()]
    emptied = 0
    for (i, j), c in at.items():
        inner = lines(i, j)
        if not rows[i][j] or not inner:
            continue
        for (h, k), o in at.items():
            outer = lines(h, k)
            if (h, k) != (i, j) and o != c and rows[h][k] \
                    and any(outer[n:n + len(inner)] == inner for n in range(len(outer))) \
                    and o[0] <= c[0] + 1 and o[2] >= c[2] - 1 and o[1] <= c[1] + 1 and o[3] >= c[3] - 1:
                rows[i][j] = ""
                emptied += 1
                break
    if emptied:
        compte("cellule-fusionnee-relue", emptied)
    return rows


def split_amount_column(t, rows, body_lines):
    """Colonne des montants que PyMuPDF n'a pas séparée (pas de filet vertical) : le montant,
    imprimé à droite du libellé, aligné sur le bord droit du tableau, est lu dans la cellule du
    libellé (« Effet de l'évolution spontanée -132 000 », ou au milieu d'un libellé sur deux
    lignes, « à la -1 272 000 suite »). Les lignes qui ne sont qu'un montant, alignées sur le bord
    droit, à droite d'un libellé (de la même cellule dans au moins la moitié des rangées), en au moins
    deux rangées, passent dans une colonne ajoutée à droite ; la légende alignée à droite
    (« En milliers d'euros ») aussi. On ne sépare pas si une autre ligne traverse la séparation."""
    cells = [c for c in t.cells if c]
    xs = sorted({round(c[0], 1) for c in cells})
    if not rows or len(xs) != t.col_count or any(len(r) != t.col_count for r in rows):
        return rows
    bands = sorted({(round(c[1], 1), round(c[3], 1)) for c in cells})
    if len(bands) != len(rows) or any(b[0] < a[1] - 1 for a, b in zip(bands, bands[1:])):
        return rows
    right = t.bbox[2]
    per_row = []  # (colonne de la cellule de droite, cellule, lignes de la cellule)
    for y0, y1 in bands:
        cell = next((c for c in cells if abs(c[2] - right) <= 1 and min(c[3], y1) - max(c[1], y0) > 1), None)
        if cell is None:
            return rows
        lines = [l for l in body_lines if cell[1] <= mid_y(l) < cell[3] and cell[0] <= (l["bbox"][0] + l["bbox"][2]) / 2 < cell[2]]
        per_row.append((xs.index(round(cell[0], 1)) if round(cell[0], 1) in xs else None, cell, lines))

    def amount(l, cell):
        s = l["text"].strip()
        return (is_value(s) and any(ch.isdigit() for ch in s) and abs(l["bbox"][2] - right) <= 3
                and l["bbox"][0] - cell[0] >= AMOUNT_MIN_GAP)

    found = [[l for l in lines if amount(l, cell)] for _, cell, lines in per_row]
    if sum(1 for a in found if a) < 2 or any(j is None for j, _, _ in per_row):
        return rows
    split = min(l["bbox"][0] for a in found for l in a) - 1
    same = [any(l not in a and l["bbox"][2] <= split and l["text"].strip() and not is_value(l["text"].strip())
                for l in lines) for (_, _, lines), a in zip(per_row, found) if a]
    beside = [any(y0 <= mid_y(l) < y1 and l["bbox"][2] <= split and l not in a for l in body_lines)
              for (y0, y1), a in zip(bands, found) if a]
    if not all(beside) or 2 * sum(same) < len(same):
        return rows
    moved = []
    for (j, cell, lines), a in zip(per_row, found):
        out = list(a)
        for l in lines:
            if l in a or l["bbox"][2] <= split:
                continue
            if l["bbox"][0] >= split or abs(l["bbox"][2] - right) <= 3:
                out.append(l)  # légende alignée à droite
            else:
                return rows
        moved.append(out)
    new = []
    for r, (j, cell, lines), out in zip(rows, per_row, moved):
        r = list(r)
        text = r[j]
        for l in out:
            s = clean_cell(l["text"])
            if text.count(s) == 1:
                text = text.replace(s, " ", 1)
            else:
                keep = sorted((l2 for l2 in lines if l2 not in out), key=lambda l2: (round(l2["bbox"][1]), l2["bbox"][0]))
                text = join_lines(l2["text"] for l2 in keep)
                break
        r[j] = clean_cell(text)
        new.append(r + [clean_cell(" ".join(l["text"] for l in sorted(out, key=lambda l: l["bbox"][1])))])
    compte("colonne-des-montants-separee")
    return new


def fill_missing_cells(t, rows, body_lines):
    """Cellules que PyMuPDF n'a pas vues : il borne les rangées par la colonne de gauche et laisse
    la colonne voisine sans cellule (pas de filet vertical, filet du haut seul). Le texte imprimé
    dans la colonne (le milieu de la ligne), à la hauteur de la rangée, y est remis. On ne remplit
    que si la colonne de gauche a une cellule par rangée, si les cellules donnent un bord par
    colonne, et si aucune cellule de la rangée ne couvre déjà la colonne."""
    cells = [c for c in t.cells if c]
    xs = sorted({round(c[0], 1) for c in cells})
    if len(xs) != t.col_count or any(len(r) != t.col_count for r in rows):
        return rows
    bands = sorted((c[1], c[3]) for c in cells if round(c[0], 1) == xs[0])
    if len(bands) != len(rows) or any(b[0] < a[1] - 1 for a, b in zip(bands, bands[1:])):
        return rows
    edges = xs + [round(t.bbox[2], 1)]
    filled = 0
    for i, (y0, y1) in enumerate(bands):
        own = [c for c in cells if min(c[3], y1) - max(c[1], y0) > 1]
        for j, (x0, x1) in enumerate(zip(edges, edges[1:])):
            if rows[i][j] or any(c[0] < x1 - 1 and c[2] > x0 + 1 for c in own):
                continue
            lines = sorted((l for l in body_lines if y0 <= mid_y(l) < y1 and x0 <= (l["bbox"][0] + l["bbox"][2]) / 2 < x1
                            and l["bbox"][0] >= x0 - 3), key=lambda l: (round(l["bbox"][1]), l["bbox"][0]))
            if lines:
                rows[i][j] = clean_cell(join_lines(l["text"] for l in lines))
                filled += 1
    if filled:
        compte("cellules-absentes-remplies")
    return [list(r) for r in rows]


def fill_header_cells(t, rows, body_lines):
    """Libellé d'en-tête imprimé dans le cadre, mais dans aucune cellule de PyMuPDF (« Mission »
    centré au-dessus de la première colonne, sans cellule d'en-tête à cet endroit) : il est perdu.
    Le texte dont le milieu tombe dans la bande de la première rangée, dans une colonne vide de
    cette rangée et hors de toute cellule, y est remis."""
    cells = [c for c in t.cells if c]
    xs = sorted({round(c[0], 1) for c in cells})
    if not rows or len(xs) != t.col_count or len(rows[0]) != t.col_count:
        return rows
    tops = sorted({round(c[1], 1) for c in cells})
    if len(tops) < 2:
        return rows
    y0, y1 = t.bbox[1], tops[1]
    edges = xs + [t.bbox[2]]
    head = list(rows[0])
    for l in body_lines:
        xm, ym = (l["bbox"][0] + l["bbox"][2]) / 2, mid_y(l)
        if not (y0 <= ym < y1) or any(c[0] <= xm <= c[2] and c[1] <= ym <= c[3] for c in cells):
            continue
        j = next((j for j, (a, b) in enumerate(zip(edges, edges[1:])) if a <= xm < b), None)
        if j is not None and not head[j] and l["bbox"][0] >= edges[j] - 3 and l["bbox"][2] <= edges[j + 1] + 3:
            head[j] = clean_cell(l["text"])
    if head != rows[0]:
        compte("entete-hors-cellule-remis")
        return [head] + rows[1:]
    return rows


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
                    compte("rangee-de-groupe-pleine-largeur")
        out.append(r)
    return out


# Adaptateurs de passes sur `Grille`

def passe_cellules_fusionnees(g):
    g.rows = nested_cells(g.table, g.rows)


def passe_colonne_montants(g):
    avant = g.rows
    g.rows = split_amount_column(g.table, g.rows, g.body_lines)
    if g.rows is not avant:
        g.stop = True


def passe_cellules_absentes(g):
    g.rows = fill_missing_cells(g.table, g.rows, g.body_lines)


def passe_entete_hors_cellule(g):
    g.rows = fill_header_cells(g.table, g.rows, g.body_lines)


def passe_groupes_pleine_largeur(g):
    g.rows = spanning_group_rows(g.table, g.rows, g.body_lines, g.segments)
