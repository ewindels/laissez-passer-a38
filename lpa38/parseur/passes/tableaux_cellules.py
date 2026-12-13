"""Passes de réparation des cellules d'un tableau PyMuPDF.

Chaque passe prend une `Grille` et modifie `g.rows` en place (ou met `g.stop = True` si elle
remplace la suite du pipeline).
"""

from ..geometrie import cell_columns, column_separators, mid_x, mid_y, split_line_by_cols, vertical_at
from ..modele import Cellule
from ..pipeline import compte
from ..tableaux import is_value
from ..texte import clean_cell, deux_montants_lus, join_lines

AMOUNT_MIN_GAP = 30.0  # au moins, entre le bord gauche de la cellule et un montant aligné à droite


def _contains(o, c):
    return o != c and o[0] <= c[0] + 1 and o[2] >= c[2] - 1 and o[1] <= c[1] + 1 and o[3] >= c[3] - 1


def _in_box(box, x, y):
    return box[0] - 1 <= x <= box[2] + 1 and box[1] - 1 <= y <= box[3] + 1


def nested_cells(t, rows, body_lines=()):
    """Cellule fusionnée relue : quand une cellule englobe plusieurs sous-cellules remplies, ne garde
    dans l'englobante que le texte hors des sous-cellules ; sinon, vide une cellule contenue dans une
    cellule plus grande dont elle recopie des lignes entières."""
    grid = cell_columns(t, rows)
    if grid is None:
        return rows
    cells, xs = grid
    ys = sorted({round(c[1], 1) for c in cells})
    if len(ys) != len(rows):
        return rows
    raw = t.extract()
    at = {(ys.index(round(c[1], 1)), xs.index(round(c[0], 1))): c for c in cells}
    cell_lines = lambda i, j: [" ".join(l.split()) for l in (raw[i][j] or "").split("\n") if l.strip()]
    emptied = 0
    trimmed = set()
    if body_lines:
        for (h, k), o in at.items():
            if not rows[h][k]:
                continue
            inners = [(i, j, c) for (i, j), c in at.items() if (i, j) != (h, k) and rows[i][j] and _contains(o, c)]
            if len({j for _, j, _ in inners}) >= 2:
                kept = [l for l in body_lines
                        if _in_box(o, mid_x(l), mid_y(l))
                        and not any(_in_box(c, mid_x(l), mid_y(l)) for _, _, c in inners)]
                text = clean_cell(join_lines([l["text"] for l in kept]))
                if text != rows[h][k]:
                    rows[h][k] = Cellule(text, kept)
                    trimmed.add((h, k))
                    emptied += 1
    for (i, j), c in at.items():
        inner = cell_lines(i, j)
        if not rows[i][j] or not inner:
            continue
        for (h, k), o in at.items():
            if (h, k) in trimmed:
                continue
            outer = cell_lines(h, k)
            if (h, k) != (i, j) and rows[h][k] and _contains(o, c) \
                    and any(outer[n:n + len(inner)] == inner for n in range(len(outer))):
                rows[i][j] = ""
                emptied += 1
                break
    if emptied:
        compte("cellule-fusionnee-relue", emptied)
    return rows


def split_amount_column(t, rows, body_lines):
    """Colonne des montants sans filet vertical que PyMuPDF a lue dans la cellule du libellé :
    les montants alignés sur le bord droit passent dans une colonne ajoutée à droite."""
    grid = cell_columns(t, rows)
    if not rows or grid is None:
        return rows
    cells, xs = grid
    bands = sorted({(round(c[1], 1), round(c[3], 1)) for c in cells})
    if len(bands) != len(rows) or any(b[0] < a[1] - 1 for a, b in zip(bands, bands[1:])):
        return rows
    right = t.bbox[2]
    per_row = []
    for y0, y1 in bands:
        cell = next((c for c in cells if abs(c[2] - right) <= 1 and min(c[3], y1) - max(c[1], y0) > 1), None)
        if cell is None:
            return rows
        lines = [l for l in body_lines if cell[1] <= mid_y(l) < cell[3] and cell[0] <= mid_x(l) < cell[2]]
        col = xs.index(round(cell[0], 1)) if round(cell[0], 1) in xs else None
        per_row.append((col, cell, lines))

    def is_amount(l, cell):
        s = l["text"].strip()
        return (is_value(s) and any(ch.isdigit() for ch in s) and abs(l["bbox"][2] - right) <= 3
                and l["bbox"][0] - cell[0] >= AMOUNT_MIN_GAP)

    found = [[l for l in lines if is_amount(l, cell)] for _, cell, lines in per_row]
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
    for (_, _, lines), a in zip(per_row, found):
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
    for r, (j, _, lines), out in zip(rows, per_row, moved):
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
        r[j] = Cellule(clean_cell(text), [l for l in lines if l not in out])
        out = sorted(out, key=lambda l: l["bbox"][1])
        new.append(r + [Cellule(clean_cell(" ".join(l["text"] for l in out)), out)])
    compte("colonne-des-montants-separee")
    return new


def fill_missing_cells(t, rows, body_lines):
    """Cellules que PyMuPDF n'a pas vues (colonne voisine sans filet vertical) : remet le texte
    imprimé dans la colonne, à la hauteur de la rangée."""
    grid = cell_columns(t, rows)
    if grid is None:
        return rows
    cells, xs = grid
    bands = sorted((c[1], c[3]) for c in cells if round(c[0], 1) == xs[0])
    if len(bands) != len(rows):
        # Première colonne sans filets entre ses cellules (pas de filet vertical à gauche) : les
        # rangées que dessinent les bords des autres cellules.
        ys = sorted({round(v, 1) for c in cells for v in (c[1], c[3])})
        bands = list(zip(ys, ys[1:]))
    if len(bands) != len(rows) or any(b[0] < a[1] - 1 for a, b in zip(bands, bands[1:])):
        return rows
    edges = xs + [round(t.bbox[2], 1)]
    filled = 0
    for i, (y0, y1) in enumerate(bands):
        own = [c for c in cells if min(c[3], y1) - max(c[1], y0) > 1]
        for j, (x0, x1) in enumerate(zip(edges, edges[1:])):
            if rows[i][j] or any(c[0] < x1 - 1 and c[2] > x0 + 1 for c in own):
                continue
            lines = sorted((l for l in body_lines if y0 <= mid_y(l) < y1 and x0 <= mid_x(l) < x1
                            and l["bbox"][0] >= x0 - 3), key=lambda l: (round(l["bbox"][1]), l["bbox"][0]))
            if lines:
                rows[i][j] = Cellule(clean_cell(join_lines(l["text"] for l in lines)), lines)
                filled += 1
    if filled:
        compte("cellules-absentes-remplies")
    return [list(r) for r in rows]


def fill_header_cells(t, rows, body_lines):
    """Libellé d'en-tête imprimé dans le cadre mais hors de toute cellule PyMuPDF : remis dans
    la colonne vide correspondante de la première rangée."""
    if not rows:
        return rows
    grid = cell_columns(t, [rows[0]])
    if grid is None:
        return rows
    cells, xs = grid
    tops = sorted({round(c[1], 1) for c in cells})
    if len(tops) < 2:
        return rows
    y0, y1 = t.bbox[1], tops[1]
    edges = xs + [t.bbox[2]]
    head = list(rows[0])
    for l in body_lines:
        xm, ym = mid_x(l), mid_y(l)
        if not (y0 <= ym < y1) or any(c[0] <= xm <= c[2] and c[1] <= ym <= c[3] for c in cells):
            continue
        j = next((j for j, (a, b) in enumerate(zip(edges, edges[1:])) if a <= xm < b), None)
        if j is not None and not head[j] and l["bbox"][0] >= edges[j] - 3 and l["bbox"][2] <= edges[j + 1] + 3:
            head[j] = Cellule(clean_cell(l["text"]), [l])
    if head != rows[0]:
        compte("entete-hors-cellule-remis")
        return [head] + rows[1:]
    return rows


def spanning_group_rows(t, rows, body_lines, segments):
    """Rangée de regroupement pleine largeur rangée par PyMuPDF dans la colonne de son centre :
    remise dans la première cellule quand aucun filet vertical ne la traverse."""
    if not segments:
        return rows
    bx0, by0, bx1, by1 = t.bbox
    seps = column_separators(t)
    vs = segments[1]
    if not seps or not any(vertical_at(vs, x) for x in seps):
        return rows
    inside = [l for l in body_lines if bx0 - 3 <= l["bbox"][0] and l["bbox"][2] <= bx1 + 3
              and by0 - 2 <= mid_y(l) <= by1 + 2]
    out = []
    for r in rows:
        filled = [i for i, c in enumerate(r) if c]
        if len(r) > 1 and len(filled) == 1 and filled[0] > 0:
            same = [l for l in inside if clean_cell(l["text"]) == r[filled[0]]]
            if len(same) == 1 and not any(vertical_at(vs, x, mid_y(same[0])) for x in seps):
                r = [r[filled[0]]] + [""] * (len(r) - 1)
                compte("rangee-de-groupe-pleine-largeur")
        out.append(r)
    return out


def merge_ghost_columns(t, rows, segments):
    """Colonne fantôme créée par PyMuPDF sans filet vertical quand les montants alignés à droite
    dépassent le libellé d'en-tête : deux colonnes voisines sans filet entre elles, jamais remplies
    sur la même rangée, l'une portant l'en-tête et l'autre les montants, sont réunies."""
    grid = cell_columns(t, rows)
    if grid is None or len(rows) < 2:
        return rows
    cells, xs = grid
    vs = [v for v in (segments[1] if segments else ()) if v.y1 > t.bbox[1] and v.y0 < t.bbox[3]]
    n_head = 0
    for r in rows:
        if any(is_value(c) for c in r):
            break
        n_head += 1
    if n_head == 0 or n_head >= len(rows):
        return rows
    head, body = rows[:n_head], rows[n_head:]
    merged = set()
    j = 1
    while j + 1 < len(xs):
        sep = xs[j + 1]
        if (not vertical_at(vs, sep)
                and not any(c[0] < sep - 1 and c[2] > sep + 1 for c in cells)
                and all(not (r[j] and r[j + 1]) for r in rows)
                and any(r[j] for r in head) and not any(r[j + 1] for r in head)
                and any(is_value(r[j + 1]) for r in body)
                and all(not r[j + 1] or is_value(r[j + 1]) for r in body)):
            merged.add(j)
            j += 2
        else:
            j += 1
    if not merged:
        return rows
    compte("colonne-fantome-fusionnee", len(merged))
    out = []
    for r in rows:
        nr, k = [], 0
        while k < len(r):
            if k in merged:
                nr.append(r[k] or r[k + 1])
                k += 2
            else:
                nr.append(r[k])
                k += 1
        out.append(nr)
    return out


def may_split_line(l):
    # pas un montant seul : texte, double espace, ou montants lus comme un seul nombre (`deux_montants_lus`)
    return not is_value(t := clean_cell(l["text"])) or "  " in l["text"].strip() or deux_montants_lus(t)


def montants_colles(page, lines, cols, pres):
    """Coupe une ligne qui franchit une séparation avant le découpage en rangées : aux colonnes si elle n'est faite
    que de montants (lus comme un seul nombre, `deux_montants_lus`, ou à la suite) ; aux filets verticaux de la
    bande (`pres`) si elle porte un montant (pas un taux) et un libellé de part et d'autre d'un filet."""
    out = []
    for l in lines:
        b = l["bbox"]
        txt = clean_cell(l["text"])
        if page is not None and any(b[0] + 1 < x < b[2] - 1 for x in cols[1:-1]) \
                and (deux_montants_lus(txt) or not is_value(txt)):
            pieces = split_line_by_cols(page, l, cols)
            if len(pieces) >= 2 and all(is_value(clean_cell(p["text"])) for p in pieces):
                compte("montants-colles-coupes")
                out += pieces
                continue
            if pres and any(b[0] + 1 < x < b[2] - 1 for x in pres):
                pieces = split_line_by_cols(page, l, [cols[0]] + list(pres) + [cols[-1]], tol=0.0)
                if len(pieces) >= 2 and any(is_value(t := clean_cell(p["text"])) and "%" not in t for p in pieces):
                    compte("montant-et-libelle-coupes")
                    out += pieces
                    continue
        out.append(l)
    return out


def ghost_seps(bands, cols):
    """Séparations de `cols` sans filet vertical qui traversent du texte sans jamais séparer deux
    textes à même hauteur dans aucune bande (colonnes fantômes issues d'un fond coloré)."""
    ghosts = set()
    for x in cols[1:-1]:
        crossed, separates = False, False
        for lines, pres in bands:
            if x in pres:
                separates = True
                break
            c0 = max((p for p in pres if p < x), default=cols[0])
            c1 = min((p for p in pres if p > x), default=cols[-1])
            sub = [l for l in lines if c0 - 1 <= mid_x(l) < c1 + 1]
            crossing = [l for l in sub if l["bbox"][0] + 1 < x < l["bbox"][2] - 1]
            if crossing:
                crossed = True
            non_cross = [l for l in sub if l not in crossing]
            left = [l for l in non_cross if mid_x(l) < x]
            right = [l for l in non_cross if mid_x(l) >= x]
            if left and right and any(abs(a["bbox"][1] - b["bbox"][1]) <= 2 for a in left for b in right):
                separates = True
                break
        if crossed and not separates:
            ghosts.add(x)
    return ghosts


def split_header_subcols(lines, cols, present):
    """Bande d'en-tête sans filet horizontal entre un sur-titre couvrant plusieurs sous-colonnes
    (« Autorisations d'engagement », « Fonctionnement ») et les sous-titres dessous (« Titre 2 » |
    « Autres titres », « AE » | « CP ») : coupe la bande au-dessus des sous-titres."""
    if not present or any(is_value(clean_cell(l["text"])) for l in lines):
        return None
    cuts = []
    for c0, c1 in zip([cols[0]] + present, present + [cols[-1]]):
        sub = [l for l in lines if c0 - 1 <= mid_x(l) < c1 + 1]
        for x in cols[1:-1]:
            if not (c0 < x < c1):
                continue
            crossing = [l for l in sub if l["bbox"][0] + 1 < x < l["bbox"][2] - 1]
            if not crossing:
                continue
            top_y = max(l["bbox"][1] for l in crossing)
            non_cross = [l for l in sub if l not in crossing and l["bbox"][1] > top_y + 2]
            left = [l for l in non_cross if mid_x(l) < x]
            right = [l for l in non_cross if mid_x(l) >= x]
            ys = [min(a["bbox"][1], b["bbox"][1]) for a in left for b in right if abs(a["bbox"][1] - b["bbox"][1]) <= 2]
            if ys:
                cuts.append(min(ys))
    if not cuts:
        return None
    cut = min(cuts) - 1.5
    top = [l for l in lines if l["bbox"][1] < cut]
    bot = [l for l in lines if l["bbox"][1] >= cut]
    return (top, bot) if top and bot else None


def comment_col_levels(col_lines, levels, leading=1.4):
    """Regroupe les lignes d'une colonne de commentaires (aucun montant) par interligne et associe
    chaque bloc à la hauteur de montant correspondante. Renvoie `{idx_niveau: Cellule}` ou `None`."""
    clusters = []
    for l in sorted(col_lines, key=lambda l: l["bbox"][1]):
        if clusters and l["bbox"][1] - clusters[-1][-1]["bbox"][1] <= leading * l["size"]:
            clusters[-1].append(l)
        else:
            clusters.append([l])
    out = {}
    for cl in clusters:
        y = cl[0]["bbox"][1]
        k = min(range(len(levels)), key=lambda i: abs(levels[i][0] - y))
        if abs(levels[k][0] - y) > max(2.5, 0.75 * cl[0]["size"]) or k in out:
            return None
        out[k] = Cellule(join_lines(clean_cell(l["text"]) for l in cl), cl)
    return out


# Adaptateurs de passes sur `Grille`

def passe_cellules_fusionnees(g):
    g.rows = nested_cells(g.table, g.rows, g.body_lines)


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


def passe_colonnes_fantomes(g):
    g.rows = merge_ghost_columns(g.table, g.rows, g.segments)
