"""Passes de découpage des rangées dans un tableau : rangées empilées, rangées par montants,
montants fusionnés entre colonnes voisines."""

import re

import pymupdf

from ..geometrie import mid_y
from ..pipeline import compte
from ..tableaux import is_value
from ..texte import clean_cell, join_lines

LABEL_LEADING = 1.4  # deux lignes d'un même libellé : au plus cet interligne (en tailles de police)
LABEL_CENTER = 0.75  # une ligne d'un libellé centré sur son montant : au plus cet écart (en tailles de police)


def band_lines(body_lines, a, b, x0, x1):
    """Lignes dont le milieu tombe entre `a` et `b` (en y), dans la largeur du tableau."""
    return [l for l in body_lines if a <= mid_y(l) < b and x0 - 3 <= l["bbox"][0] and l["bbox"][2] <= x1 + 3]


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


def stacked_rows(lines, cols, present=None):
    """Plusieurs rangées imprimées dans une seule rangée de la grille, sans filet entre elles : une
    ligne d'impôt et ses lignes « dont » (« Impôt sur le revenu / dont crédit d'impôt / dont
    réduction d'impôt », avec trois montants empilés dans chaque colonne). On les sépare quand
    chaque colonne remplie a exactement une ligne à chaque hauteur, et qu'au moins une colonne,
    hors de la première, n'a que des nombres (sauf à la première hauteur, qui peut être un en-tête
    pris dans la même cellule : « Fiabilité / Très bonne / Bonne… »). Sinon (un libellé sur deux
    lignes à côté d'un seul montant), renvoie None."""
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
    if not any(all(is_value(r[j]) for r in rows[1:]) for j in filled if j > 0):
        return None
    return rows


def labelled_rows(lines, cols, present=None):
    """Plusieurs rangées imprimées dans une seule rangée de la grille, quand `stacked_rows` ne peut
    pas les séparer : des libellés sans montant (« A. Contrôle sur place », « b. Résultats : ») et
    des libellés sur plusieurs lignes, centrés sur leur montant (« dont vérifications-diagnostics /
    arrêtées »), un tableau à deux volets (Charges / Produits), ou un seul libellé en face de
    plusieurs hauteurs de montants empilés (Prévision / Consommation)."""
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

    val_start = 1
    if 1 in by_col and not any(number(l) for l in by_col[1]) \
            and any(any(number(l) for l in by_col.get(c, ())) for c in range(2, ncols)):
        val_start = 2
    labels = [(j, l) for j in range(val_start) for l in by_col.get(j, ())]
    values = [(j, l) for j, ls in by_col.items() if j >= val_start for l in ls]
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
    for j, l in values:
        if not number(l):
            level = next((v for v in levels if abs(l["bbox"][1] - v[0]) <= 2), None)
            if level is None or j in level[1]:
                return None
            level[1][j] = clean_cell(l["text"])
    size = max(l["size"] for _, l in values)
    merged = []
    for v in levels:
        if merged and v[0] - merged[-1][0] <= LABEL_CENTER * size and not set(v[1]) & set(merged[-1][1]) \
                and all(t.endswith("%") for t in merged[-1][1].values()):
            compte("montants-decales-meme-rangee")
            merged[-1][1].update(v[1])
            merged[-1][0] = v[0]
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
    groups = []
    taken = set()
    for c in clusters:
        top, bottom = min(l["bbox"][1] for _, l in c), max(l["bbox"][1] for _, l in c)
        tol = LABEL_CENTER * max(l["size"] for _, l in c)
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
            groups = []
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
    if used != len(levels) or len(rows) - used > used:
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


def band_rows(page, body_lines, edges, cols, present, min_height=0.0, labelled=True):
    """Les rangées d'une grille : une par bande entre deux bords consécutifs (`edges`), découpée en
    colonnes sur `cols`. `present(a, b)` : les séparations qui ont un filet vertical dans la bande."""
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


def split_stacked(t, rows, body_lines, page=None, right=None):
    """`stacked_rows` et `labelled_rows` sur les rangées lues par PyMuPDF : chaque rangée est bornée
    par ses cellules. Les rangées liées par une cellule fusionnée en hauteur forment un bloc découpé
    d'un seul tenant s'il donne plus de rangées que PyMuPDF n'en a lu."""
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


def passe_rangees(g):
    g.rows = split_stacked(g.table, g.rows, g.body_lines, g.page, g.right)
