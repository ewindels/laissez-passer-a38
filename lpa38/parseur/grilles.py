"""Repérer un tableau et lire ses rangées : tableaux PyMuPDF, grilles refaites sur leurs filets, tableaux à filets horizontaux."""

import collections
import re

import pymupdf

from .geometrie import VERTICAL_TOL, column_separators, mid_y, on_x, vertical_at
from .profil import actif
from .regles import compte
from .source import horizontal_rules, page_tables, thin_segments
from .tableaux import TABLE_NOTE, is_value, make_table
from .texte import clean_cell, join_lines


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


def band_lines(body_lines, a, b, x0, x1):
    """Lignes dont le milieu tombe entre `a` et `b` (en y), dans la largeur du tableau."""
    return [l for l in body_lines if a <= mid_y(l) < b and x0 - 3 <= l["bbox"][0] and l["bbox"][2] <= x1 + 3]


def band_rows(page, body_lines, edges, cols, present, min_height=0.0, labelled=True):
    """Les rangées d'une grille : une par bande entre deux bords consécutifs (`edges`), découpée en
    colonnes sur `cols`. `present(a, b)` : les séparations qui ont un filet vertical dans la bande.
    Une bande sans texte, ou plus basse que `min_height`, ne donne pas de rangée. `labelled` : essayer
    aussi `labelled_rows` (sans compter la règle si False)."""
    rows, pending, any_labelled = [], [], False
    for a, b in zip(edges, edges[1:]):
        lines = band_lines(body_lines, a, b, cols[0], cols[-1]) if b - a >= min_height else []
        if lines:
            pres = present(a, b)
            split = stacked_rows(lines, cols, pres)
            if split:
                if labelled:
                    compte("rangees-empilees-separees")
                    if len(pres) < len(cols) - 2 and pres:
                        pending.append((len(rows), len(rows) + len(split), lines, True))
                rows += split
            elif labelled and (split := labelled_rows(lines, cols, pres)):
                compte("rangees-par-montants")
                any_labelled = True
                rows += split
            else:
                if pres:
                    pending.append((len(rows), len(rows) + 1, lines, False))
                rows.append(_band_row(page, lines, cols, pres))
    if labelled and not any_labelled:
        for lo, hi, lines, was_stacked in reversed(pending):
            if split := stacked_rows(lines, cols):
                if not was_stacked:
                    compte("rangees-empilees-separees")
                rows[lo:hi] = split
            elif not was_stacked and (split := labelled_rows(lines, cols)):
                compte("rangees-par-montants")
                rows[lo:hi] = split
            elif not was_stacked:
                rows[lo] = _unmerge_numbers(rows[lo], lines, cols, page, start_col=1)
    return rows


def stacked_rows(lines, cols, present=None):
    """Plusieurs rangées imprimées dans une seule rangée de la grille, sans filet entre elles : une
    ligne d'impôt et ses lignes « dont » (« Impôt sur le revenu / dont crédit d'impôt / dont
    réduction d'impôt », avec trois montants empilés dans chaque colonne). On les sépare quand
    chaque colonne remplie a exactement une ligne à chaque hauteur, et qu'au moins une colonne,
    hors de la première, n'a que des nombres (sauf à la première hauteur, qui peut être un en-tête
    pris dans la même cellule : « Fiabilité / Très bonne / Bonne… »). Sinon (un libellé sur deux lignes à côté d'un seul
    montant), renvoie None. `present` : comme pour `_band_row`, les séparations qui ont un filet
    vertical ; une cellule qui en couvre plusieurs va dans la première."""
    bounds = cols if present is None else [cols[0]] + present + [cols[-1]]
    levels = []
    for l in sorted(lines, key=lambda l: l["bbox"][1]):
        if levels and abs(l["bbox"][1] - levels[-1][0]["bbox"][1]) <= 2:
            levels[-1].append(l)
        else:
            levels.append([l])
    if len(levels) < 2:
        return None
    rows = [[""] * (len(cols) - 1) for _ in levels]
    filled = set()
    for k, level in enumerate(levels):
        for l in level:
            xm = (l["bbox"][0] + l["bbox"][2]) / 2
            j = next((cols.index(a) for a, b in zip(bounds, bounds[1:]) if a - 1 <= xm < b + 1), None)
            if j is None or rows[k][j]:
                return None
            rows[k][j] = clean_cell(l["text"])
            filled.add(j)
    if len(filled) < 2 or any(not r[j] for r in rows for j in filled):
        return None
    # la première rangée peut être l'en-tête (« Fiabilité / PLF 2016 », puis les montants)
    if not any(all(is_value(r[j]) for r in rows[1:]) for j in filled if j > 0):
        return None
    return rows


LABEL_LEADING = 1.4  # deux lignes d'un même libellé : au plus cet interligne (en tailles de police)
LABEL_CENTER = 0.75  # une ligne d'un libellé centré sur son montant : au plus cet écart (en tailles de police)


def labelled_rows(lines, cols, present=None):
    """Plusieurs rangées imprimées dans une seule rangée de la grille, quand `stacked_rows` ne peut
    pas les séparer : des libellés sans montant (« A. Contrôle sur place », « b. Résultats : ») et
    des libellés sur plusieurs lignes, centrés sur leur montant (« dont vérifications-diagnostics /
    arrêtées »). Les montants donnent les rangées : chaque hauteur où une colonne de valeurs, hors
    de la première, a une ligne. Les lignes de la première colonne se groupent en libellés par leur
    interligne serré (`LABEL_LEADING`) ; un libellé prend le montant compris dans sa hauteur, ou
    reste seul (rangée de groupe). Renvoie None si une colonne de valeurs a autre chose qu'un
    nombre, si un libellé couvre deux montants, si un montant n'a pas de libellé, ou si les
    libellés sans montant sont plus nombreux que les rangées à montants. Un en-tête pris dans la
    même cellule (texte au-dessus de tout montant, dans les colonnes de valeurs) devient la première
    rangée."""
    bounds = cols if present is None else [cols[0]] + present + [cols[-1]]

    def column(l):
        xm = (l["bbox"][0] + l["bbox"][2]) / 2
        return next((cols.index(a) for a, b in zip(bounds, bounds[1:]) if a - 1 <= xm < b + 1), None)

    number = lambda l: is_value(clean_cell(l["text"])) or re.fullmatch(r"\d{5,}", clean_cell(l["text"]))
    by_col = {}
    for l in lines:
        j = column(l)
        if j is None:
            return None
        by_col.setdefault(j, []).append(l)
    # tableau à deux volets (Charges / Produits, Dépenses / Recettes) : une colonne de libellés au
    # milieu, encadrée de colonnes de montants ; chaque volet se découpe indépendamment
    ncols = len(cols) - 1
    mids = [j for j in range(1, ncols - 1) if j in by_col and not any(number(l) for l in by_col[j])
            and (present is None or cols[j] in present)
            and any(any(number(l) for l in by_col.get(c, ())) for c in range(1, j))
            and any(any(number(l) for l in by_col.get(c, ())) for c in range(j + 1, ncols))]
    if len(mids) == 1:
        mid = mids[0]
        l_lines = [l for j, ls in by_col.items() if j < mid for l in ls]
        r_lines = [l for j, ls in by_col.items() if j >= mid for l in ls]
        lcols, rcols = cols[:mid + 1], cols[mid:]
        lpres = [x for x in present if x < cols[mid]] if present is not None else None
        rpres = [x for x in present if x > cols[mid]] if present is not None else None
        lrows = stacked_rows(l_lines, lcols, lpres) or labelled_rows(l_lines, lcols, lpres)
        rrows = stacked_rows(r_lines, rcols, rpres) or labelled_rows(r_lines, rcols, rpres)
        if not lrows and not rrows:
            return None
        def single(start, width):
            row = [""] * width
            for j in range(start, start + width):
                if j in by_col:
                    row[j - start] = join_lines(clean_cell(l["text"]) for l in sorted(by_col[j], key=lambda l: l["bbox"][1]))
            return [row]
        lrows = lrows or single(0, mid)
        rrows = rrows or single(mid, ncols - mid)
        n = max(len(lrows), len(rrows))
        return [(lrows[k] if k < len(lrows) else [""] * mid)
                + (rrows[k] if k < len(rrows) else [""] * (ncols - mid)) for k in range(n)]

    # Colonnes de libellés à gauche : la première, plus la suivante si elle ne porte que du texte
    # alors que les colonnes à sa droite portent des montants (ex. Numéro | Intitulé | Titre 2…).
    val_start = 1
    if 1 in by_col and not any(number(l) for l in by_col[1]) \
            and any(any(number(l) for l in by_col.get(c, ())) for c in range(2, ncols)):
        val_start = 2
    labels = [(j, l) for j in range(val_start) for l in by_col.get(j, ())]
    values = [(j, l) for j, ls in by_col.items() if j >= val_start for l in ls]
    # l'en-tête pris dans la même cellule (« 2009 », « % Evolution ») : au-dessus de tout montant
    first = min((l["bbox"][1] for _, l in values if number(l)), default=None)
    if first is None:
        return None
    head = [(j, l) for j, l in values if not number(l) and l["bbox"][3] <= first + 1]
    if head:
        bottom = max(l["bbox"][3] for _, l in head)
        head += [(j, l) for j, l in labels if l["bbox"][1] < bottom]
        values = [v for v in values if v not in head]
        labels = [v for v in labels if v not in head]
    if not labels:
        return None
    levels = []  # [y, {colonne: texte}] : une hauteur par montant
    for j, l in sorted((v for v in values if number(v[1])), key=lambda v: v[1]["bbox"][1]):
        if levels and abs(l["bbox"][1] - levels[-1][0]) <= 2:
            if j in levels[-1][1]:
                return None
            levels[-1][1][j] = clean_cell(l["text"])
        else:
            levels.append([l["bbox"][1], {j: clean_cell(l["text"])}])
    # un texte dans une colonne de valeurs (« 1bis ») n'est admis qu'à la hauteur d'un montant
    for j, l in values:
        if not number(l):
            level = next((v for v in levels if abs(l["bbox"][1] - v[0]) <= 2), None)
            if level is None or j in level[1]:
                return None
            level[1][j] = clean_cell(l["text"])
    # Deux hauteurs proches, sans colonne commune, la première faite de pourcentages : une seule
    # rangée dont le libellé tient sur deux lignes, le pourcentage sur la première, les montants
    # centrés entre les deux (règle
    # `montants-decales-meme-rangee`).
    size = max(l["size"] for _, l in values)
    merged = []
    for v in levels:
        if merged and v[0] - merged[-1][0] <= LABEL_CENTER * size and not set(v[1]) & set(merged[-1][1]) \
                and all(t.endswith("%") for t in merged[-1][1].values()):
            compte("montants-decales-meme-rangee")
            merged[-1][1].update(v[1])
            merged[-1][0] = v[0]  # la hauteur des montants, au centre du libellé
        else:
            merged.append(v)
    levels = merged
    if len(levels) < 2 and not head:
        return None
    clusters = []
    for jl in sorted(labels, key=lambda v: (v[1]["bbox"][1], v[0])):
        if clusters and jl[1]["bbox"][1] - clusters[-1][-1][1]["bbox"][1] <= LABEL_LEADING * jl[1]["size"]:
            clusters[-1].append(jl)
        else:
            clusters.append([jl])
    # Interligne régulier (libellés et rangées au même pas) : un groupe couvre plusieurs montants.
    # Chaque ligne va alors au montant à moins de `LABEL_CENTER` tailles de police (libellé centré sur
    # son montant) ; les autres sont des intertitres, une ligne qui commence par une minuscule
    # continuant la précédente.
    groups = []  # (lignes, hauteur de montant ou None)
    taken = set()
    for c in clusters:
        top, bottom = min(l["bbox"][1] for _, l in c), max(l["bbox"][1] for _, l in c)
        tol = LABEL_CENTER * max(l["size"] for _, l in c)  # un montant un peu décalé de son libellé
        inside = [v for v in levels if top - tol <= v[0] <= bottom + tol and id(v) not in taken]
        taken |= {id(v) for v in inside}
        if len(inside) <= 1:
            groups.append((c, inside[0] if inside else None))
            continue
        start = len(groups)
        for j, l in c:
            near = min(inside, key=lambda v: abs(v[0] - l["bbox"][1]))
            near = near if abs(near[0] - l["bbox"][1]) <= LABEL_CENTER * l["size"] else None
            if groups and groups[-1][1] is near and (near is not None or clean_cell(l["text"])[:1].islower()):
                groups[-1][0].append((j, l))
            else:
                groups.append(([(j, l)], near))
        got = [id(g[1]) for g in groups[start:] if g[1] is not None]
        if len(got) != len(inside) or len(set(got)) != len(got):
            groups = []  # un montant sans libellé, ou un libellé coupé par un intertitre
            break

    def _make_row(lbls, level):
        row = [""] * (len(cols) - 1)
        for j in sorted({j for j, _ in lbls}):
            ls = [l for j2, l in lbls if j2 == j]
            row[j] = join_lines(clean_cell(l["text"]) for l in sorted(ls, key=lambda l: (round(l["bbox"][0] / 3), l["bbox"][1])))
        for j, v in (level[1].items() if level else ()):
            row[j] = v
        return row

    rows, used = [], 0
    for c, level in groups:
        used += level is not None
        rows.append(_make_row(c, level))
    # les rangées sans montant sont des intertitres : moins nombreuses que les rangées à montants
    # (sinon, ce sont les paragraphes d'une description : « Textes législatifs », « Organismes… »)
    if used != len(levels) or len(rows) - used > used:
        # un seul libellé (ex. une action) en face de plusieurs hauteurs de montants empilés
        # (Prévision / Consommation) : on sépare par hauteur de montant
        n_label_ys = len({round(l["bbox"][1] / 2) for _, l in labels})
        if not head and n_label_ys < len(levels) and all(number(l) for _, l in values) \
                and any(sum(1 for j2, _ in values if j2 == j) >= 2 for j, _ in values):
            by_lvl = [[] for _ in levels]
            for j, l in sorted(labels, key=lambda v: (v[1]["bbox"][1], v[0])):
                k = 0 if n_label_ys == 1 else min(range(len(levels)), key=lambda m: abs(levels[m][0] - l["bbox"][1]))
                by_lvl[k].append((j, l))
            return [_make_row(by_lvl[k], level) for k, level in enumerate(levels)]
        return None
    if head:
        top = [""] * (len(cols) - 1)
        for j, l in sorted(head, key=lambda v: v[1]["bbox"][1]):
            top[j] = join_lines([top[j], clean_cell(l["text"])]) if top[j] else clean_cell(l["text"])
        rows.insert(0, top)
    return rows


def _unmerge_numbers(r, ls, cols, page=None, start_col=0):
    """Montants dans des colonnes voisines sans filet vertical (rangée Total grisée, ou cellule
    vide à gauche d'un montant) que PyMuPDF a fondus dans une cellule suivie de cellules vides :
    chacun retrouve sa colonne (y compris derrière un libellé en colonne 0)."""
    if not ls or "" not in r:
        return r
    nr, changed = list(r), False
    k = start_col
    while k < len(nr):
        if nr[k] and k + 1 < len(nr) and nr[k + 1] == "":
            m = k + 1
            while m < len(nr) and nr[m] == "":
                m += 1
            sub = [l for l in ls if l["bbox"][2] > cols[k] + 2 and l["bbox"][0] < cols[m] - 2]
            if sub and page is not None:
                # une ligne qui franchit une séparation de colonnes (« 201 746 1 229 700 1 193 886 »)
                # se coupe par mots sur les bornes des colonnes `k..m`
                parts = []
                for l in sub:
                    b = l["bbox"]
                    if not is_value(clean_cell(l["text"])) and any(b[0] + 1 < cols[c] < b[2] - 1 for c in range(k, m + 1)):
                        words = [w for w in page.get_text("words", clip=pymupdf.Rect(b))
                                 if b[1] <= (w[1] + w[3]) / 2 <= b[3]]
                        for c in range(k, m):
                            ws = [w for w in words if cols[c] - 1 <= (w[0] + w[2]) / 2 < cols[c + 1] + 1]
                            if ws:
                                parts.append({"bbox": [min(w[0] for w in ws), b[1], max(w[2] for w in ws), b[3]],
                                              "text": " ".join(w[4] for w in ws)})
                    elif l["bbox"][0] >= cols[k] - 2 and cols[k] - 2 <= (b[0] + b[2]) / 2 < cols[m] + 2:
                        parts.append(l)
                sub = parts
            else:
                sub = [l for l in sub if cols[k] - 2 <= (l["bbox"][0] + l["bbox"][2]) / 2 < cols[m] + 2]
            if sub:
                placed, lbls = {}, []
                ok = True
                for l in sub:
                    xm = (l["bbox"][0] + l["bbox"][2]) / 2
                    c = next((c for c in range(k, m) if cols[c] - 1 <= xm < cols[c + 1] + 1), None)
                    txt = clean_cell(l["text"])
                    if c is None:
                        ok = False
                        break
                    if k == 0 and c == 0 and not is_value(txt):
                        lbls.append(l)
                        continue
                    if not is_value(txt) or c in placed or l["bbox"][0] + 8 < cols[c] or l["bbox"][2] - 8 > cols[c + 1]:
                        ok = False
                        break
                    placed[c] = txt
                if ok and any(c > k for c in placed) and (not lbls or 0 not in placed) \
                        and (len(placed) >= 2 or lbls or all(cols[c + 1] - cols[c] >= 20 for c in placed)):
                    for c in range(k, m):
                        nr[c] = placed.get(c, "")
                    if lbls:
                        nr[0] = clean_cell(join_lines(l["text"] for l in sorted(lbls, key=lambda l: (round(l["bbox"][1]), l["bbox"][0]))))
                    changed = True
            k = m
        else:
            k += 1
    # Montant d'une colonne vide à gauche collé au texte de la colonne suivante dans la même
    # ligne PyMuPDF (ex. « 4 916 Ressources de l’État » dans un tableau à deux volets)
    if page is not None:
        for c in range(1, len(nr)):
            if nr[c] and not nr[c - 1]:
                cross = [l for l in ls if l["bbox"][0] + 1 < cols[c] < l["bbox"][2] - 1
                         and l["bbox"][0] >= cols[c - 1] - 2 and l["bbox"][2] <= cols[c + 1] + 2]
                if len(cross) == 1 and not is_value(clean_cell(cross[0]["text"])):
                    b = cross[0]["bbox"]
                    words = [w for w in page.get_text("words", clip=pymupdf.Rect(b))
                             if b[1] <= (w[1] + w[3]) / 2 <= b[3]]
                    left = clean_cell(" ".join(w[4] for w in words if (w[0] + w[2]) / 2 < cols[c]))
                    right = clean_cell(" ".join(w[4] for w in words if (w[0] + w[2]) / 2 >= cols[c]))
                    if left and right and is_value(left):
                        nr[c - 1], nr[c] = left, right
                        changed = True
    if changed:
        compte("montants-fusionnes-separes")
    return nr


def split_stacked(t, rows, body_lines, page=None, right=None):
    """`stacked_rows` sur les rangées lues par PyMuPDF : chaque rangée est bornée par ses cellules.
    Les rangées liées par une cellule fusionnée en hauteur forment un bloc découpé d'un seul tenant
    s'il donne plus de rangées que PyMuPDF n'en a lu."""
    cells = [c for c in t.cells if c]
    ys, xs = [], []
    for c in cells:
        for y in (c[1], c[3]):
            if not any(abs(y - u) <= 1.5 for u in ys):
                ys.append(y)
        if not any(abs(c[0] - u) <= 1.5 for u in xs):
            xs.append(c[0])
    ys.sort()
    xs.sort()
    if len(ys) - 1 != len(rows) or len(xs) != t.col_count or any(len(r) != t.col_count for r in rows):
        return rows
    extended = right is not None and right > t.bbox[2] + 2
    right = max([round(right if extended else t.bbox[2], 1)] + [round(l["bbox"][2], 1) for l in body_lines
                if ys[0] <= mid_y(l) <= ys[-1] and xs[-1] <= l["bbox"][0] < (right if extended else t.bbox[2])])
    cols = xs + [right]
    cuts = [i for i, y in enumerate(ys) if not any(c[1] < y - 1.5 and c[3] > y + 1.5 for c in cells)]
    def _nchars(rs):
        return sum(len(re.sub(r"\s+", "", c or "")) for r in rs for c in r)

    def _split_crossing(ls):
        if page is None:
            return ls
        out_ls = []
        for l in ls:
            b = l["bbox"]
            if not is_value(clean_cell(l["text"])) and any(b[0] + 1 < cols[c] < b[2] - 1 for c in range(1, len(cols) - 1)):
                words = [w for w in page.get_text("words", clip=pymupdf.Rect(b))
                         if b[1] <= (w[1] + w[3]) / 2 <= b[3]]
                pieces = []
                for c in range(len(cols) - 1):
                    ws = [w for w in words if cols[c] - 1 <= (w[0] + w[2]) / 2 < cols[c + 1] + 1]
                    if ws:
                        pieces.append({**l, "bbox": [min(w[0] for w in ws), b[1], max(w[2] for w in ws), b[3]],
                                       "text": " ".join(w[4] for w in ws)})
                if len(pieces) >= 2 and any(is_value(clean_cell(p["text"])) for p in pieces):
                    out_ls += pieces
                    continue
            out_ls.append(l)
        return out_ls

    out = []
    for i, j in zip(cuts, cuts[1:]):
        chunk = rows[i:j]
        lines = band_lines(body_lines, ys[i], ys[j], cols[0], cols[-1]) if any(any(r) for r in chunk) else []
        if lines and len(chunk) >= 1:
            lines = _split_crossing(lines)
        need = _nchars(chunk) - 2
        split = stacked_rows(lines, cols) if lines else None
        if split and len(split) > len(chunk) and _nchars(split) >= need:
            compte("rangees-empilees-separees")
            out += split
        elif lines and (split := labelled_rows(lines, cols)) and len(split) > len(chunk) and _nchars(split) >= need:
            compte("rangees-par-montants")
            out += split
        elif len(chunk) == 1:
            nr = _unmerge_numbers(chunk[0], lines, cols, page)
            if extended and lines:
                last = sorted((l for l in lines if cols[-2] - 1 <= (l["bbox"][0] + l["bbox"][2]) / 2 <= cols[-1] + 2),
                              key=lambda l: (round(l["bbox"][1]), l["bbox"][0]))
                if last:
                    txt = clean_cell(join_lines(l["text"] for l in last))
                    if len(txt) > len(nr[-1]):
                        nr[-1] = txt
            out.append(nr)
        else:
            out += chunk
    return out


def table_item(t, grid=None, body_lines=(), segments=None, page=None, right=None):
    """Bloc tableau d'un tableau PyMuPDF, ou des rangées refaites sur ses filets (`grid_rows`).

    L'en-tête « externe » de PyMuPDF (les lignes au-dessus du cadre) n'est jamais gardé : ces lignes
    sont hors du cadre, donc déjà lues dans le texte courant (titre, légende, intertitre, rangée
    d'un autre tableau). Le garder les mettrait en double."""
    if grid:
        return {"type": "tableau", "bbox": [round(v, 1) for v in grid["rect"]], "tableau": make_table(grid["rows"])}
    raw = nested_cells(t, [[clean_cell(c) for c in r] for r in t.extract()])
    rows = split_amount_column(t, raw, body_lines)
    if rows is raw:
        rows = spanning_group_rows(t, split_stacked(t, fill_header_cells(t, fill_missing_cells(t, raw, body_lines), body_lines),
                                                    body_lines, page, right), body_lines, segments)
    bbox = [round(v, 1) for v in t.bbox]
    if right is not None and right > bbox[2]:
        bbox[2] = round(right, 1)
    return {"type": "tableau", "bbox": bbox, "tableau": make_table(rows)}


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
    # les rangées : bornées par les cellules de la colonne de gauche, une par rangée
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

AMOUNT_MIN_GAP = 30.0        # au moins, entre le bord gauche de la cellule et un montant aligné à droite


def split_amount_column(t, rows, body_lines):
    """Colonne des montants que PyMuPDF n'a pas séparée (pas de filet vertical) : le montant,
    imprimé à droite du libellé, aligné sur le bord droit du tableau, est lu dans la cellule du
    libellé (« Effet de l'évolution spontanée -132 000 », ou au milieu d'un libellé sur deux
    lignes, « à la -1 272 000 suite »). Les lignes qui ne sont qu'un montant, alignées sur le bord
    droit, à droite d'un libellé (de la même cellule dans au moins la moitié des rangées), en au moins
    deux rangées, passent dans une colonne ajoutée à
    droite ; la légende alignée à droite (« En milliers d'euros ») aussi. On ne sépare pas si une
    autre ligne traverse la séparation."""
    cells = [c for c in t.cells if c]
    xs = sorted({round(c[0], 1) for c in cells})
    if not rows or len(xs) != t.col_count or any(len(r) != t.col_count for r in rows):
        return rows
    bands = sorted({(round(c[1], 1), round(c[3], 1)) for c in cells})
    if len(bands) != len(rows) or any(b[0] < a[1] - 1 for a, b in zip(bands, bands[1:])):
        return rows
    right = t.bbox[2]
    per_row = []  # (colonne de la cellule de droite, lignes de la cellule)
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
    # le montant est à droite d'un libellé de sa rangée ; dans au moins la moitié des rangées, de la même cellule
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



GRID_MAX_GAP = 120.0         # au-delà, deux filets ne bornent pas une même rangée


GROUP_ROW_MAX_HEIGHT = 30.0


GRID_MAX_MERGE = 2.0         # au plus, en moyenne, rangées PyMuPDF fondues en une rangée refaite


def _band_row(page, lines, cols, present):
    """Une rangée : le texte de chaque cellule. `present` : les séparations de colonnes qui ont un
    filet vertical dans cette bande. Une cellule qui en couvre plusieurs va dans la première ; dans
    une bande sans montant (en-tête), une séparation sans filet vertical reste active si des textes
    distincts se font face de part et d'autre sans la traverser."""
    eff = list(present)
    if present:
        for c0, c1 in zip([cols[0]] + present, present + [cols[-1]]):
            sub = [l for l in lines if c0 - 1 <= (l["bbox"][0] + l["bbox"][2]) / 2 < c1 + 1]
            if any(is_value(clean_cell(l["text"])) for l in sub):
                continue
            for x in cols[1:-1]:
                if c0 < x < c1 and not any(l["bbox"][0] + 1 < x < l["bbox"][2] - 1 for l in sub):
                    left = [l for l in sub if (l["bbox"][0] + l["bbox"][2]) / 2 < x]
                    right = [l for l in sub if (l["bbox"][0] + l["bbox"][2]) / 2 >= x]
                    if left and right and any(abs(a["bbox"][1] - b["bbox"][1]) <= 2 for a in left for b in right):
                        eff.append(x)
        eff = sorted(set(eff))
    bounds = [cols[0]] + eff + [cols[-1]]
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

SNAP_MAX = 4.0  # au plus, écart entre une séparation de PyMuPDF et le filet vertical sur lequel on la recale


def snap_separators(seps, vs, y0, y1, lines=(), bx0=None, bx1=None):
    """Séparations de colonnes recalées sur le filet vertical imprimé : PyMuPDF place parfois la
    séparation au bord du texte, à 2 ou 3 points du filet (332,5 pour un filet à 330), ou sur un
    trait de hachure à l'intérieur d'une colonne, en travers du texte, à côté d'un filet pleine
    hauteur ignoré. Renvoie `(seps, moved_far)`."""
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


def on_x_value(a, b):
    return abs(a - b) <= VERTICAL_TOL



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
    hs, vs = segments or thin_segments(page)
    ext = [h.x1 for h in hs if by0 - 2 <= (h.y0 + h.y1) / 2 <= by1 + 2
           and h.x0 >= bx0 - 3 and h.x0 <= bx1 and 2 < h.x1 - bx1 <= 40]
    if len(ext) >= 2:
        bx1 = max(ext)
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

    def lines_in(a, b):
        return band_lines(body_lines, a, b, bx0, bx1)

    def present(a, b):
        ym = (a + b) / 2
        return [x for x in seps if vertical_at(vs, x, ym)
                or (vertical_at(vs, x, (a + ym) / 2) and vertical_at(vs, x, (ym + b) / 2))]

    above, low = [], inside[0]
    # on ne remonte que depuis un filet au ras du haut du tableau
    for up in reversed([y for y in full if y < inside[0] - 3] if inside[0] <= by0 + 3 else []):
        if low - up > GRID_MAX_GAP:
            break
        if any(o.intersects(pymupdf.Rect(bx0 + 1, up + 1, bx1 - 1, low - 1)) for o in others):
            break
        lines = lines_in(up, low)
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
        lines = lines_in(high, down)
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
            lines = lines_in(high, end)
            if lines and end - high <= GRID_MAX_GAP:
                below.append(_band_row(page, lines, cols, present(high, end)))
                high = end
        lines = lines_in(high, high + GROUP_ROW_MAX_HEIGHT)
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
    rows = band_rows(page, body_lines, edges, cols, present, min_height=3, labelled=False)
    if below:
        rows = band_rows(page, body_lines, edges, cols, present, min_height=3)
        return {"rows": above + rows + below,
                "rect": pymupdf.Rect(bx0, min(top, by0), bx1, max(high, by1))}
    if not above and not moved_far:
        # Un filet partiel dans une bande sépare des sous-rangées voulues : PyMuPDF a raison.
        if any(r.width >= 30 and r.x0 >= bx0 - 2 and r.x1 <= bx1 + 2 and a + 2 < (r.y0 + r.y1) / 2 < b - 2
               for r in hs for a, b in zip(edges, edges[1:])):
            return None
        native = [r for r in t.extract() if any(r)]
        # jugé sans `labelled_rows` : elle ne décide pas de refaire la grille
        if not (len(native) <= GRID_MAX_MERGE * len(rows) and len(rows) < len(native)):
            return None
    rows = band_rows(page, body_lines, edges, cols, present, min_height=3)
    if not above and not moved_far:
        n_nat = sum(1 for r in native if any(is_value(c) for c in r[1:]))
        n_grd = sum(1 for r in rows if any(is_value(c) for c in r[1:]))
        if n_nat >= 3 and 2 * n_grd <= n_nat:
            return None
        clean_nat = nested_cells(t, [[clean_cell(c) for c in r] for r in native])
        if any((n_c := sum(1 for r in clean_nat if c < len(r) and is_value(r[c]))) >= 3
               and 2 * sum(1 for r in rows if c < len(r) and is_value(r[c])) < n_c
               for c in range(1, len(cols) - 1)):
            return None
    return {"rows": above + rows, "rect": pymupdf.Rect(bx0, min(top, by0), bx1, by1)}


BAR_ROW_MAX = 60.0     # hauteur maximale d'une rangée entre un bandeau d'en-tête et le premier filet


RULE_MAX_GAP = 120.0    # au-delà, deux filets n'appartiennent pas au même tableau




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
        elif a - end >= actif().column_gap:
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
    dans la largeur du tableau. Les colonnes se déduisent des blancs verticaux du texte. Si du
    texte entre les filets déborde de leur largeur, ce n'est pas un tableau (titres soulignés).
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
            if len(ys_run) < 3 or ys_run[0] < actif().header_margin:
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
            if any(top <= mid_y(l) <= region.y1 and not inside(l) and l["bbox"][2] > x0 and l["bbox"][0] < x1
                   for l in body_lines):
                # du texte déborde des filets : ce sont des soulignés (titres), pas un tableau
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


def read_tables(page, body_lines):
    """Les tableaux de la page, chacun lu de la meilleure façon. Renvoie [(bloc tableau, rectangle occupé)].

    Pour chaque tableau repéré par PyMuPDF, dans l'ordre :
    0. un tableau contenu dans un autre (PyMuPDF relit parfois un morceau du grand) : ignoré ;
    1. une grille mal lue par PyMuPDF : ses rangées sont refaites sur ses filets (`grid_rows`) ;
    2. sinon, la lecture de PyMuPDF (`table_item`).
    Puis les tableaux sans filets verticaux, hors des précédents (`ruled_tables`).
    """
    tabs = page_tables(page)
    segments = thin_segments(page) if tabs else None
    found = []  # (tableau PyMuPDF, rangées refaites ou None)
    for t in tabs:
        if any(o is not t and pymupdf.Rect(t.bbox) in pymupdf.Rect(o.bbox) + (-2, -2, 2, 2)
               and pymupdf.Rect(t.bbox).get_area() < pymupdf.Rect(o.bbox).get_area() for o in tabs):
            compte("tableau-inclus-ignore")  # un morceau d'un tableau plus grand, lu une seconde fois
            continue
        grid = grid_rows(page, t, body_lines, segments, [pymupdf.Rect(o.bbox) for o in tabs if o is not t])
        if grid:
            compte("grille-refaite-sur-filets")
        found.append((t, grid))
    hs = segments[0] if segments else ()
    rects = []
    for t, g in found:
        if g:
            rects.append(g["rect"])
        else:
            r = pymupdf.Rect(t.bbox)
            ext = [h.x1 for h in hs if r.y0 - 2 <= (h.y0 + h.y1) / 2 <= r.y1 + 2
                   and h.x0 >= r.x0 - 3 and h.x0 <= r.x1 and 2 < h.x1 - r.x1 <= 40]
            if len(ext) >= 2:
                r = pymupdf.Rect(r.x0, r.y0, max(ext), r.y1)
            rects.append(r)
    out = [(table_item(t, g, body_lines, segments, page, None if g else rect.x1), rect) for (t, g), rect in zip(found, rects)]
    ruled = ruled_tables(page, body_lines, [r for _, r in out])
    compte("tableau-a-filets-horizontaux", len(ruled))
    return out + [(b, pymupdf.Rect(b["bbox"])) for b in ruled]

