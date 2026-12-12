"""Passes de découpage des rangées dans un tableau : rangées empilées, rangées par montants,
montants fusionnés entre colonnes voisines."""

import re

from ..geometrie import mid_x, mid_y, split_line_by_cols
from ..modele import Cellule, morceaux
from ..pipeline import compte
from ..tableaux import is_value
from ..texte import clean_cell, join_lines
from .tableaux_cellules import comment_col_levels, ghost_seps, split_header_subcols

LABEL_LEADING = 1.4  # deux lignes d'un même libellé : au plus cet interligne (en tailles de police)
LABEL_CENTER = 0.75  # une ligne d'un libellé centré sur son montant : au plus cet écart (en tailles de police)


def band_lines(body_lines, a, b, x0, x1):
    """Lignes dont le milieu tombe entre `a` et `b` (en y), dans la largeur du tableau."""
    return [l for l in body_lines if a <= mid_y(l) < b and x0 - 3 <= l["bbox"][0] and l["bbox"][2] <= x1 + 3]


def band_row(page, lines, cols, present):
    """Une rangée : le texte de chaque cellule. `present` : séparations ayant un filet vertical
    dans cette bande. Une cellule qui en couvre plusieurs va dans la première ; dans une bande sans
    montant (en-tête), une séparation sans filet reste active si deux textes se font face."""
    eff = list(present)
    if present:
        for c0, c1 in zip([cols[0]] + present, present + [cols[-1]]):
            sub = [l for l in lines if c0 - 1 <= mid_x(l) < c1 + 1]
            if any(is_value(clean_cell(l["text"])) for l in sub):
                continue
            for x in cols[1:-1]:
                if c0 < x < c1 and not any(l["bbox"][0] + 1 < x < l["bbox"][2] - 1 for l in sub):
                    left = [l for l in sub if mid_x(l) < x]
                    right = [l for l in sub if mid_x(l) >= x]
                    if left and right and any(abs(a["bbox"][1] - b["bbox"][1]) <= 2 for a in left for b in right):
                        eff.append(x)
        eff = sorted(set(eff))
    elif len(cols) > 2:
        vals = [l for l in lines if is_value(clean_cell(l["text"]))]
        cand = [x for x in cols[1:-1] if not any(l["bbox"][0] + 1 < x < l["bbox"][2] - 1 for l in lines)
                and any(abs(a["bbox"][1] - b["bbox"][1]) <= 2 for a in lines if mid_x(a) < x for b in lines if mid_x(b) >= x)]
        if cand and (len(vals) >= 2 or (not vals and len(cand) >= 2)):
            eff = cand
            compte("rangee-sans-filet-separee")
    bounds = [cols[0]] + eff + [cols[-1]]
    pieces = []
    for l in lines:
        b = l["bbox"]
        if any(b[0] + 1 < x < b[2] - 1 for x in present):
            pieces.extend(split_line_by_cols(page, l, bounds, tol=0.0))
        else:
            pieces.append(l)
    row = [""] * (len(cols) - 1)
    for c0, c1 in zip(bounds, bounds[1:]):
        cell = sorted((pc for pc in pieces if c0 - 1 <= mid_x(pc) < c1 + 1),
                      key=lambda pc: (round(pc["bbox"][1]), pc["bbox"][0]))
        row[cols.index(c0)] = Cellule(clean_cell(join_lines(pc["text"] for pc in cell)), cell, (c0, None, c1, None))
    return row


def stacked_rows(lines, cols, present=None):
    """Sépare plusieurs rangées empilées sans filet entre elles quand chaque colonne remplie a
    exactement une ligne par hauteur et qu'une colonne de valeurs n'a que des nombres."""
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
            xm = mid_x(l)
            j = next((cols.index(a) for a, b in zip(bounds, bounds[1:]) if a - 1 <= xm < b + 1), None)
            if j is None or rows[k][j]:
                return None
            rows[k][j] = Cellule(clean_cell(l["text"]), [l])
            filled.add(j)
    if len(filled) < 2 or any(not r[j] for r in rows for j in filled):
        return None
    if not any(all(is_value(r[j]) for r in rows[1:]) for j in filled if j > 0):
        return None
    return rows


def _is_number_line(l):
    s = clean_cell(l["text"])
    return bool(is_value(s) or re.fullmatch(r"\d{5,}", s))


def _split_two_panels(by_col, cols, present, mid):
    """Tableau à deux volets (Charges / Produits, Dépenses / Recettes) : découpe chaque volet
    indépendamment autour de la colonne de libellés centrale `mid`."""
    ncols = len(cols) - 1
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
                row[j - start] = Cellule(join_lines(clean_cell(l["text"]) for l in sorted(by_col[j], key=lambda l: l["bbox"][1])),
                                         by_col[j])
        return [row]

    lrows = lrows or single(0, mid)
    rrows = rrows or single(mid, ncols - mid)
    n = max(len(lrows), len(rrows))
    return [(lrows[k] if k < len(lrows) else [""] * mid)
            + (rrows[k] if k < len(rrows) else [""] * (ncols - mid)) for k in range(n)]


def _extract_value_levels(values, labels):
    """Sépare un éventuel en-tête inclus dans la cellule, puis regroupe les montants par hauteur
    (en fusionnant les pourcentages légèrement décalés sur la même rangée)."""
    first = min((l["bbox"][1] for _, l in values if _is_number_line(l)), default=None)
    if first is None:
        return None
    head = [(j, l) for j, l in values if not _is_number_line(l) and l["bbox"][3] <= first + 1]
    if head:
        bottom = max(l["bbox"][3] for _, l in head)
        head += [(j, l) for j, l in labels if l["bbox"][1] < bottom]
        values = [v for v in values if v not in head]
        labels = [v for v in labels if v not in head]
    if not labels:
        return None
    if not head and len(labels) == 1:
        # Un seul libellé en face d'un nombre coupé sur deux lignes (« 1 » / « 672 020 194 ») : une seule rangée.
        by_c = {}
        for j, l in values:
            by_c.setdefault(j, []).append(l)
        if any(len(ls) == 1 for ls in by_c.values()):
            for ls in by_c.values():
                ls.sort(key=lambda l: l["bbox"][1])
                for a, b in zip(ls, ls[1:]):
                    if b["bbox"][1] - a["bbox"][1] <= 2.5 * a["size"] \
                            and re.match(r"^[-−–+]?[1-9]\d{0,2}$", clean_cell(a["text"])) \
                            and re.match(r"^\d{3}(?:(?:[ \u00a0\u202f]\d{3})+(?:,\d+)?|,\d+)$", clean_cell(b["text"])):
                        return None
    levels = []
    for j, l in sorted((v for v in values if _is_number_line(v[1])), key=lambda v: v[1]["bbox"][1]):
        if levels and abs(l["bbox"][1] - levels[-1][0]) <= 2:
            if j in levels[-1][1]:
                return None
            levels[-1][1][j] = Cellule(clean_cell(l["text"]), [l])
        else:
            levels.append([l["bbox"][1], {j: Cellule(clean_cell(l["text"]), [l])}])
    num_cols, text_cols = {j for j, l in values if _is_number_line(l)}, {}
    for j, l in values:
        if _is_number_line(l):
            continue
        if j not in num_cols:
            text_cols.setdefault(j, []).append(l)
        else:
            level = next((v for v in levels if abs(l["bbox"][1] - v[0]) <= 2), None)
            if level is None or j in level[1]:
                return None
            level[1][j] = Cellule(clean_cell(l["text"]), [l])
    for j, clines in text_cols.items():
        if (mapped := comment_col_levels(clines, levels, LABEL_LEADING)) is None:
            return None
        for k, cell in mapped.items():
            levels[k][1][j] = cell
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
    if len(merged) < 2 and not head:
        return None
    if text_cols:
        compte("colonne-commentaire-rangees")
    return head, labels, values, merged


def _pair_labels_to_levels(labels, values, levels, cols, head):
    """Regroupe les lignes de libellés par interligne et les associe aux hauteurs de montants."""
    clusters = []
    for jl in sorted(labels, key=lambda v: (v[1]["bbox"][1], v[0])):
        if clusters and jl[1]["bbox"][1] - clusters[-1][-1][1]["bbox"][1] <= LABEL_LEADING * jl[1]["size"]:
            clusters[-1].append(jl)
        else:
            clusters.append([jl])
    groups, taken = [], set()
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

    def make_row(lbls, level):
        row = [""] * (len(cols) - 1)
        for j in sorted({j for j, _ in lbls}):
            ls = [l for j2, l in lbls if j2 == j]
            row[j] = Cellule(join_lines(clean_cell(l["text"]) for l in sorted(ls, key=lambda l: (round(l["bbox"][0] / 3), l["bbox"][1]))), ls)
        for j, v in (level[1].items() if level else ()):
            row[j] = v
        return row

    rows, used = [], 0
    for c, level in groups:
        used += level is not None
        rows.append(make_row(c, level))
    if used != len(levels) or len(rows) - used > used:
        n_label_ys = len({round(l["bbox"][1] / 2) for _, l in labels})
        if not head and n_label_ys < len(levels) and all(_is_number_line(l) for _, l in values) \
                and any(sum(1 for j2, _ in values if j2 == j) >= 2 for j, _ in values):
            by_lvl = [[] for _ in levels]
            for j, l in sorted(labels, key=lambda v: (v[1]["bbox"][1], v[0])):
                k = 0 if n_label_ys == 1 else min(range(len(levels)), key=lambda m: abs(levels[m][0] - l["bbox"][1]))
                by_lvl[k].append((j, l))
            return [make_row(by_lvl[k], level) for k, level in enumerate(levels)]
        return None
    if head:
        top = [""] * (len(cols) - 1)
        for j, l in sorted(head, key=lambda v: v[1]["bbox"][1]):
            top[j] = Cellule(join_lines([top[j], clean_cell(l["text"])]) if top[j] else clean_cell(l["text"]),
                             morceaux(top[j]) + (l,))
        rows.insert(0, top)
    return rows


def labelled_rows(lines, cols, present=None, strict=True):
    """Sépare plusieurs rangées d'une même cellule par leurs hauteurs de montants (avec intertitres,
    libellés multi-lignes, tableaux à deux volets, ou un libellé en face de plusieurs montants)."""
    bounds = cols if present is None else [cols[0]] + present + [cols[-1]]
    by_col = {}
    for l in lines:
        xm = mid_x(l)
        j = next((cols.index(a) for a, b in zip(bounds, bounds[1:]) if a - 1 <= xm < b + 1), None)
        if j is None:
            return None
        by_col.setdefault(j, []).append(l)
    ncols = len(cols) - 1
    mids = [j for j in range(1, ncols - 1) if j in by_col and not any(_is_number_line(l) for l in by_col[j])
            and (present is None or cols[j] in present)
            and any(any(_is_number_line(l) for l in by_col.get(c, ())) for c in range(1, j))
            and any(any(_is_number_line(l) for l in by_col.get(c, ())) for c in range(j + 1, ncols))]
    if len(mids) == 1:
        return _split_two_panels(by_col, cols, present, mids[0])
    val_start = 2 if (1 in by_col and not any(_is_number_line(l) for l in by_col[1])
                      and any(any(_is_number_line(l) for l in by_col.get(c, ())) for c in range(2, ncols))) else 1
    labels = [(j, l) for j in range(val_start) for l in by_col.get(j, ())]
    if present is not None and strict and any(
            _is_number_line(l) and mid_x(l) >= cols[j + 1] - 1 for j, ls in by_col.items() for l in ls):
        return None
    values = [(j, l) for j, ls in by_col.items() if j >= val_start for l in ls]
    if not (extracted := _extract_value_levels(values, labels)):
        return None
    head, labels, values, levels = extracted
    return _pair_labels_to_levels(labels, values, levels, cols, head)


def _may_split_line(l):
    return not is_value(clean_cell(l["text"])) or "  " in l["text"].strip()

def _unmerge_numbers(r, ls, cols, page=None, start_col=0, ghosts=()):
    """Montants de colonnes voisines sans filet vertical fondus dans une cellule suivie de vides."""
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
                    if _may_split_line(l) and any(b[0] + 1 < cols[c] < b[2] - 1 for c in range(k, m + 1)):
                        parts.extend(split_line_by_cols(page, l, cols[k:m + 1]))
                    elif b[0] >= cols[k] - 2 and cols[k] - 2 <= mid_x(l) < cols[m] + 2:
                        parts.append(l)
                sub = parts
            else:
                sub = [l for l in sub if cols[k] - 2 <= mid_x(l) < cols[m] + 2]
            if sub:
                placed, lbls, ok = {}, [], True
                for l in sub:
                    xm = mid_x(l)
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
                    placed[c] = Cellule(txt, [l])
                if ok and any(c > k for c in placed) and (not lbls or 0 not in placed) \
                        and not (len(placed) == 1 and all(cols[c] in ghosts for c in placed)) and (len(placed) >= 2 or lbls or all(cols[c + 1] - cols[c] >= 20 for c in placed)):
                    for c in range(k, m):
                        nr[c] = placed.get(c, "")
                    if lbls:
                        nr[0] = Cellule(clean_cell(join_lines(l["text"] for l in sorted(lbls, key=lambda l: (round(l["bbox"][1]), l["bbox"][0])))),
                                        lbls)
                    changed = True
            k = m
        else:
            k += 1
    if page is not None:
        for c in range(1, len(nr)):
            if nr[c] and not nr[c - 1]:
                cross = [l for l in ls if l["bbox"][0] + 1 < cols[c] < l["bbox"][2] - 1
                         and l["bbox"][0] >= cols[c - 1] - 2 and l["bbox"][2] <= cols[c + 1] + 2]
                if len(cross) == 1 and _may_split_line(cross[0]):
                    pcs = split_line_by_cols(page, cross[0], [cols[c - 1] - 2, cols[c], cols[c + 1] + 2], tol=0.0)
                    if len(pcs) == 2:
                        left, right = clean_cell(pcs[0]["text"]), clean_cell(pcs[1]["text"])
                        if left and right and is_value(left):
                            nr[c - 1], nr[c] = Cellule(left, [pcs[0]]), Cellule(right, [pcs[1]])
                            changed = True
    if changed:
        compte("montants-fusionnes-separes")
    return nr


def band_rows(page, body_lines, edges, cols, present, min_height=0.0, labelled=True):
    """Les rangées d'une grille : une par bande entre deux bords consécutifs (`edges`), découpée en
    colonnes sur `cols`."""
    rows, pending, bands, any_labelled = [], [], [], False
    for a, b in zip(edges, edges[1:]):
        lines = band_lines(body_lines, a, b, cols[0], cols[-1]) if b - a >= min_height else []
        if lines:
            pres = present(a, b)
            bands.append((lines, pres))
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
            elif hsplit := split_header_subcols(lines, cols, pres):
                if labelled:
                    compte("entete-sous-colonnes-separes")
                rows.append(band_row(page, hsplit[0], cols, pres))
                rows.append(band_row(page, hsplit[1], cols, pres))
            else:
                if pres:
                    pending.append((len(rows), len(rows) + 1, lines, False))
                rows.append(band_row(page, lines, cols, pres))
    if labelled and not any_labelled:
        ghosts = ghost_seps(bands, cols)
        eff = [x for x in cols[1:-1] if x not in ghosts] if ghosts else None
        for lo, hi, lines, was_stacked in reversed(pending):
            if split := stacked_rows(lines, cols, eff):
                if not was_stacked:
                    compte("rangees-empilees-separees")
                rows[lo:hi] = split
            elif not was_stacked and (split := labelled_rows(lines, cols, eff, strict=False)):
                compte("rangees-par-montants")
                rows[lo:hi] = split
            elif not was_stacked:
                rows[lo] = _unmerge_numbers(rows[lo], lines, cols, page, start_col=1, ghosts=ghosts)
    return rows


_HEAD_NUM = re.compile(r"-?\s?\d+(?: \d{3})*")
_TAIL_NUM = re.compile(r"\d{3}(?: \d{3})*")

def _wrapped_number(lines, cols):
    """Vrai si un montant est coupé sur deux lignes dans sa cellule trop étroite (« 1 265 880 » puis « 460 »)."""
    by_col = [sorted((l for l in lines if c0 - 1 <= mid_x(l) < c1 + 1), key=lambda l: l["bbox"][1])
              for c0, c1 in zip(cols, cols[1:])]
    if any(sum(1 for l in cl if _is_number_line(l)) > 3 for cl in by_col):
        return False
    def is_wrap(c0, c1, cl):
        if len(cl) != 2:
            return False
        a, b = cl
        sz = a.get("size") or (a["bbox"][3] - a["bbox"][1])
        return bool(_HEAD_NUM.fullmatch(clean_cell(a["text"])) and _TAIL_NUM.fullmatch(clean_cell(b["text"]))
                    and 0 < b["bbox"][1] - a["bbox"][1] <= LABEL_LEADING * sz
                    and (a["bbox"][2] - a["bbox"][0]) + (b["bbox"][2] - b["bbox"][0]) + 0.3 * sz >= 0.75 * (c1 - c0))
    pairs = list(zip(cols, cols[1:], by_col))
    wrapped = [(c0, c1, cl) for c0, c1, cl in pairs if is_wrap(c0, c1, cl)]
    if not wrapped:
        return False
    if any(is_value(clean_cell(l["text"])) and abs(mid_y(l) - (mid_y(a) + mid_y(b)) / 2) <= 1.5
           and not c0 - 1 <= mid_x(l) < c1 + 1 for c0, c1, (a, b) in wrapped for l in lines):
        return True
    num_cols = [(c0, c1, cl) for c0, c1, cl in pairs if cl and all(_is_number_line(l) for l in cl)]
    return any(len(cl) == 1 for _, _, cl in num_cols) and all(
        is_wrap(c0, c1, cl) and re.fullmatch(r"\d{3}", clean_cell(cl[1]["text"])) for c0, c1, cl in num_cols if len(cl) >= 2)


def split_stacked(t, rows, body_lines, page=None, right=None):
    """`stacked_rows`, `labelled_rows` et `_unmerge_numbers` sur les rangées lues par PyMuPDF."""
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
    nchars = lambda rs: sum(len(re.sub(r"\s+", "", c or "")) for r in rs for c in r)

    def split_crossing(ls):
        if page is None:
            return ls
        out_ls = []
        for l in ls:
            b = l["bbox"]
            if _may_split_line(l) and any(b[0] + 1 < cols[c] < b[2] - 1 for c in range(1, len(cols) - 1)):
                pieces = split_line_by_cols(page, l, cols)
                if len(pieces) >= 2 and any(is_value(clean_cell(p["text"])) for p in pieces):
                    out_ls += pieces
                    continue
            out_ls.append(l)
        return out_ls

    out = []
    for i, j in zip(cuts, cuts[1:]):
        chunk = rows[i:j]
        lines = band_lines(body_lines, ys[i], ys[j], cols[0], cols[-1]) if any(any(r) for r in chunk) else []
        if lines:
            lines = split_crossing(lines)
        need = nchars(chunk) - 2
        n_chunk = sum(1 for r in chunk if any(r))
        wrapped = n_chunk == 1 and lines and _wrapped_number(lines, cols)
        if wrapped:
            compte("montant-coupe-meme-rangee")
        split = stacked_rows(lines, cols) if lines and not wrapped else None
        if split and len(split) > n_chunk and nchars(split) >= need:
            compte("rangees-empilees-separees")
            out += split
        elif lines and not wrapped and (split := labelled_rows(lines, cols)) and len(split) > n_chunk and nchars(split) >= need:
            compte("rangees-par-montants")
            out += split
        elif len(chunk) == 1:
            nr = _unmerge_numbers(chunk[0], lines, cols, page)
            if extended and lines and not any(c[0] < cols[-2] - 1 and c[2] > cols[-2] + 1 and min(c[3], ys[j]) - max(c[1], ys[i]) > 1 for c in cells):
                last = sorted((l for l in lines if cols[-2] - 1 <= mid_x(l) <= cols[-1] + 2),
                              key=lambda l: (round(l["bbox"][1]), l["bbox"][0]))
                if last:
                    txt = clean_cell(join_lines(l["text"] for l in last))
                    if len(txt) > len(nr[-1]):
                        nr[-1] = Cellule(txt, last)
            out.append(nr)
        else:
            out += chunk
    return out


def passe_rangees(g):
    g.rows = split_stacked(g.table, g.rows, g.body_lines, g.page, g.right)
