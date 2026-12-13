"""Inférence des totaux des tableaux : quelles rangées somme chaque total (`calculs`).

Un calcul : {"rangee": i, "termes": [(k, i2), …], "colonnes": [j, …], "lecture": nom, "min": n}.
Termes spéciaux : (k, i2, "etendue"|"etendue-large") sur cellule fusionnée, (k, i2, "-") retranché. `diviseur` (2 ou 3) : nomenclature à niveaux complets. `min` : termes remplis minimaux."""

from itertools import takewhile
import re

from .parseur.modele import morceaux
from .structure import (
    DASH_SUB, DIFFERENCE, DONT, RAPPORTE, TOTAL, ZERO_LIKE, close, colonnes_chemins, has_text, is_group, is_header, lisible, milliers_points, niveau, points_memorises, row_label, value,
)

MOYENNE = re.compile(r"(?i)\bmoyen|\bratio\b|co[ûu]t\s+unitaire")  # colonne non additive : son total n'est pas une somme
UNITAIRE = re.compile(r"(?i)co[ûu]t\s+(?:moyen|par\b|de\s+la\s+journ)|co[ûu]t\s*/|€\s*(?:\(CP\)\s*)?/|/\s*(?:m²|tep|ETPT)|(?:montant|subvention)\s+(?:m\s?aximum|minimum)\b|par\s+euro\b|%\s*variation")  # dans tout le chemin d'en-tête
INCLUS = re.compile(r"(?i)\(\s*inclus(?:es?)?\b")
RATIO = re.compile(r"(?i)\ben %|\[%\]|\(%\)")
TOTAL_CAT = re.compile(r"(?i)^(?:sous(?:\s*[-–—]\s*|\s+)|s/)?total\s+(?:des?\s+|du\s+|de\s+la\s+|d['’])?(.+)$")
SOUS_TOTAL = re.compile(r"(?i)^(sous(?:\s*[-–—]\s*|\s+)|s/)tota(l|ux)")
REFERENCE = re.compile(r"(?:LFI|LFR|PLF)\b")
FORMULE = re.compile(r"\[\d+\](?:\s*\+\s*\[\d+\])+")
REPERE = re.compile(r"\[(\d+)\]")
ECART = re.compile(r"(?i)\b[ée]carts?\b")  # un total d'écarts n'est pas une somme
NIVEAUX = {"sous-totaux-implicites", "paires", "niveau-imprime", "nomenclature-a-niveaux-complets"}  # repli d'une colonne
TOP_CODE = re.compile(r"^\d{2,3}(?:\s*$|\s*[–—/]\s|\s+[^\d.\-])")
PLAGE_ANNEES = re.compile(r"\b((?:19|20)\d{2})\s*(?:[-–—]|à)\s*((?:19|20)\d{2})\b")
ANNEE_LIGNE = re.compile(r"^((?:19|20)\d{2})(?:\s|$|[*†(])")
DIFF_LIBELLE = re.compile(r"\((?:[IVX]+|[A-Z])\s*[-–—]\s*(?:[IVX]+|[A-Z])\)")
FORMULE_RESULTAT = re.compile(r"\([A-Z]\s*=\s*[A-Z]\s*[-+–—]")


def _is_heading(row):
    """Rangée d'intitulé de section en capitales (« SECTEUR AGRICOLE », « DIVERS »)."""
    lettres = [c for c in row_label(row) if c.isalpha()]
    return len(lettres) >= 4 and all(c.isupper() for c in lettres)


def _without_dont(idx, label, is_dont=None):
    """Retire les rangées « dont … » et leurs sous-lignes immédiates à tiret (« - Personnel … »)."""
    out, in_dont = [], False
    for i in idx:
        lbl = label(i)
        if is_dont(i) if is_dont else DONT.match(lbl):
            in_dont = True
            continue
        if in_dont and DASH_SUB.match(lbl):
            continue
        in_dont = False
        out.append(i)
    return out


def _formula_rows(rows, i):
    """Rangées que somme un total à formule (« Total : CP [4] = [1]+[3] »), ou None."""
    label = rows[i][0] or ""
    if len(FORMULE.findall(label)) != 1:
        return None
    tags = {}
    for k, x in enumerate(rows):
        found = REPERE.findall(FORMULE.sub("", x[0] or "")) if x else []
        for n in found:
            tags[n] = k if len(found) == 1 and n not in tags else None
    terms = REPERE.findall(FORMULE.search(label).group())
    if any(tags.get(n) is None for n in terms):
        return None
    return [tags[n] for n in terms]


def _key_rows(rows, i, points=False):
    """(rangées, termes minimaux) d'un total qualifié par ses cellules de texte ou une catégorie nommée (« Total des transferts » : rangées « Transferts », même seule si une autre catégorie du tableau a les siennes), ou None."""
    r = rows[i]
    lead = next((j for j in range(len(r)) if value(r[j], points) is not None), len(r))
    at = next((j for j in range(lead) if TOTAL.match((r[j] or "").strip())), None)
    if at is None:
        return None

    def filled(k, j):
        return next(((x[j] or "").strip() for x in reversed(rows[:k + 1]) if j < len(x) and (x[j] or "").strip()), "")

    detail = lambda k: not TOTAL.match(row_label(rows[k])) and not DONT.match(row_label(rows[k])) and not RATIO.search(row_label(rows[k]))
    keys = [j for j in range(lead) if j != at and (j < at or (r[j] or "").strip())]
    if not keys:
        # total par catégorie nommée dans son libellé (« Total des subventions… », « Sous-total FAS »)
        if m := TOTAL_CAT.match((r[at] or "").strip()):
            cat = m.group(1).strip().lower()
            exact = matched = [k for k in range(i) if row_label(rows[k]).lower() == cat]
            if len(matched) < 2 and at == 0:
                matched = [k for k in range(i) if filled(k, 0).lower() == cat and detail(k)]
            if len(matched) < 2 and at == 0:
                start = max((k + 1 for k in range(i) if TOTAL.match((rows[k][0] or "").strip())), default=0)
                matched = [k for k in range(start, i) if (f := filled(k, 0).lower()) and len(f) >= 12 and cat.startswith(f) and detail(k)]
            if len(matched) >= 2 or at == 0 and any((c := TOTAL_CAT.match(row_label(x))) and c.group(1).strip().lower() in {row_label(y).lower() for y in rows} for x in rows if x is not r):
                return (matched if len(matched) >= 2 else exact), 1
        return None
    want = [filled(i, j) for j in keys]
    if not all(want):
        return None
    return (found := [k for k in range(i) if [filled(k, j) for j in keys] == want and detail(k)]), (1 if len(found) >= 2 else 2)


def _collapse(rows, idx, cols, sans_zeros=False, points=False):
    """Rangées de `idx` hors lignes filles d'un sous-total implicite (parent au-dessus ou sous-total en bas)."""
    vecs = []
    for i in idx:
        r, v = rows[i], []
        for j in cols:
            c = r[j] if j < len(r) else ""
            x = value(c, points)
            v.append(x if x is not None else (0.0 if (c or "").strip() in ZERO_LIKE else None))
        if not (sans_zeros and all(x == 0 for x in v)):
            vecs.append((i, v))
    def sweep(unique):
        done = False
        for k in range(len(vecs) - 2, -1, -1):
            head = vecs[k][1]
            if k + 1 >= len(vecs) or any(x is None for x in head) or not any(head):
                continue
            if unique:
                if all(x is not None and abs(x - h) <= 0.5 for x, h in zip(vecs[k + 1][1], head)):
                    del vecs[k + 1]
                    done = True
                continue
            acc, fit, nonzero = [0.0] * len(cols), None, 0
            for m in range(k + 1, len(vecs)):
                if any(x is None for x in vecs[m][1]):
                    break
                acc = [a + x for a, x in zip(acc, vecs[m][1])]
                nonzero += any(vecs[m][1])
                err = sum((a - h) ** 2 for a, h in zip(acc, head))
                # écart quadratique attendu de l'arrondi : (termes + 1) / 12 par colonne
                if m > k + 1 and nonzero >= 2 and err <= (nonzero + 1) / 12 * (3 * len(cols) + 2):
                    if fit is None or err < fit[0]:
                        fit = (err, m)
            if fit is not None:
                del vecs[k + 1:fit[1] + 1]
                done = True
        return done
    while sweep(False) or sweep(True):
        pass
    for m in range(2, len(vecs) - 1):
        head = vecs[m][1]
        if any(x is None for x in head) or not any(head) or any(any(x is None for x in v) for _, v in vecs[:m]):
            continue
        acc = [sum(v[c] for _, v in vecs[:m]) for c in range(len(cols))]
        nonzero = sum(1 for _, v in vecs[:m] if any(v))
        if nonzero >= 2 and sum((a - h) ** 2 for a, h in zip(acc, head)) <= (nonzero + 1) / 12 * (3 * len(cols) + 2):
            del vecs[:m]
            break
    return [i for i, _ in vecs]


def _top_level(rows, idx, side, points=False, multipage=False):
    """Les rangées de plus haut niveau parmi `idx` (code, retrait, gras), ou None."""
    cells = {i: c for i in idx if (c := rows[i][side] if side < len(rows[i]) and (rows[i][side] or "").strip()
                                   else next((x for x in rows[i] if has_text(x, points)), ""))}
    if len(cells) < 2:
        return None
    rel = multipage and all(getattr(c, "cadre", None) for c in cells.values())
    keys = {i: (n[0], round(n[1] - c.cadre[0]) if rel and n[1] is not None else n[1], n[2])
            for i, c in cells.items() for n in (niveau(c),)}
    if any(k[0] is not None for k in keys.values()):
        top = min(k[0] if k[0] is not None else 99 for k in keys.values())
        out = [i for i, k in keys.items() if (k[0] if k[0] is not None else 99) == top]
    else:
        xs = sorted({k[1] for k in keys.values() if k[1] is not None})
        rank = lambda x: next((n for n, v in enumerate(xs) if x is not None and abs(x - v) <= 2), 0)
        best = min((rank(k[1]), k[2]) for k in keys.values())
        out = [i for i, k in keys.items() if (rank(k[1]), k[2]) == best]
    return out if 2 <= len(out) < len(keys) else None


def _paired(rows, idx, cols, points=False, lbl_tot=""):
    """Rangées en paires/trios : 1res de chaque groupe (ou rang qualifié par le libellé du total),
    paires à niveaux, et codes de premier niveau (« 10 », « 15 – … », « 150 / … »)."""
    num = [i for i in idx if any(c < len(rows[i]) and value(rows[i][c], points) is not None for c in cols)]
    out = []
    mots = lambda s: {w.rstrip("s") for w in re.findall(r"[a-zà-öø-ÿ]{5,}", s.lower())}
    ml = lambda i, lim=min(cols, default=1): mots(" ".join((c or "") for c in rows[i][:lim]))
    for step in (2, 3):
        if len(num) >= step and not len(num) % step:
            firsts = num[0::step]
            out.append(("paires", firsts))
            out.extend(("paires-a-niveaux", k) for sz in (False, True) if len(k := _collapse(rows, firsts, cols, sz, points)) < len(firsts))
            if lbl_tot and len(num) >= 2 * step:
                out.extend(("paires", sl) for off in range(1, step) if (sl := num[off::step])
                           and (set.intersection(*(ml(i) for i in sl)) & mots(lbl_tot)) - set().union(*(ml(i) for i in num if i not in sl)))
    tops = [i for i in num if TOP_CODE.match((rows[i][0] or "").strip())]
    return out + ([("codes-de-premier-niveau", tops)] if 2 <= len(tops) < len(num) else [])


def _detail_prefix(rows, idx, label):
    """True si toutes les rangées non vides de `idx[1:]` détaillent `idx[0]` (reprennent ses trois premiers mots)."""
    clean = lambda s: re.sub(r"^[-–—•·]\s*", "", s.strip()).lower()
    words = clean(label(idx[0])).split() if len(idx) >= 2 else []
    if len(words) < 3:
        return False
    prefix = " ".join(words[:3])
    rest = [clean(label(i)) for i in idx[1:] if label(i).strip()]
    return bool(rest) and all(s.startswith(prefix) for s in rest)


def _section_rows(tables, k):
    """Rangées d'une section qui commence avant le tableau k : les tableaux qui le précèdent,
    sur les pages juste avant et avec le même nombre de colonnes, jusqu'au dernier total."""
    t = tables[k]["tableau"]
    width, first = len(t["colonnes"]), (t.get("pages") or [tables[k]["page"]])[0]
    out = []
    for q in range(k - 1, -1, -1):
        pt = tables[q]["tableau"]
        pages = pt.get("pages") or [tables[q]["page"]]
        if len(pt["colonnes"]) != width or pages[-1] not in (first, first - 1):
            break
        rows = pt["lignes"]
        last = max((i for i, r in enumerate(rows) if TOTAL.match(row_label(r))), default=None)
        out = [(q, i) for i in range((last + 1) if last is not None else 0, len(rows))] + out
        if last is not None:
            break
        first = pages[0]
    return out


TITRE_BUDGET = re.compile(r"^[2-7]\s*[–—-]\s+D[ée]penses\b")


def _decalage_montant(r, cols, points=False):
    """Sous-lignes vides en tête si le premier montant est imprimé sous la ligne unique de son libellé."""
    lbl_ms = [m for c in r[:min(cols, default=1)] for m in morceaux(c)]
    val_ms = [m for c in cols if c < len(r) and value(r[c], points) is not None for m in morceaux(r[c])]
    if not lbl_ms or not val_ms:
        return 0
    y0, y1 = min(m["bbox"][1] for m in lbl_ms), max(m["bbox"][3] for m in lbl_ms)
    if y1 - y0 > 1.5 * max(m.get("size", 8) for m in lbl_ms):
        return 0
    vy = min(m["bbox"][1] for m in val_ms)
    return max(1, round((vy - y0) / max(y1 - y0, 1))) if vy >= y1 - 1 else 0

def _sous_lignes(rows, i, cols, points=False):
    """Total d'un rang de ligne sous des rangées imprimées sur plusieurs lignes (Prévision / Consommation)."""
    groups = []
    for k in range(i):
        r, lbl = rows[k], row_label(rows[k])
        has = any(c < len(r) and value(r[c], points) is not None for c in cols)
        if TOTAL.match(lbl) or DIFFERENCE.match(lbl):
            groups.append(None)
        elif has and groups and groups[-1] and not any(
                has_text(c, points) and not c.strip()[:1].islower() for c in r[:min(cols, default=1)]):
            groups[-1].append(k)
        elif has:
            groups.append([None] * _decalage_montant(r, cols, points) + [k])
    groups = [g for g in groups if g]
    if sum(1 for g in groups if len(g) >= 2) < 2 and not (len(groups) == 1 and len(groups[0]) >= 2 and all(  # un seul titre : le total a autant de lignes sans libellé
            x < len(rows) and not any(has_text(c, points) for c in rows[x][:min(cols, default=1)]) and any(c < len(rows[x]) and value(rows[x][c], points) is not None for c in cols) for x in range(i + 1, i + len(groups[0])))):
        return []
    first_of = lambda g: next(x for x in g if x is not None)
    titres = [g for g in groups if TITRE_BUDGET.match(row_label(rows[first_of(g)]))]
    firsts = [first_of(g) for g in groups]
    hauts = set(_top_level(rows, firsts, 0, points) or firsts)
    top_g = titres if len(titres) >= 2 else [g for g in groups if first_of(g) in hauts]
    out = [(f"lignes-de-rang-{n + 1}", [g[n] for g in top_g if n < len(g) and g[n] is not None])
           for n in range(max(len(g) for g in groups))]
    r1 = [g[0] for g in top_g if g[0] is not None]
    r1_comp = [g[0] for g in top_g if len(g) >= 2 and g[0] is not None]
    if any(len(g) == 1 for g in top_g) and sum(1 for g in top_g if len(g) >= 2) >= 2:
        out += [("lignes-de-rang-1-completes", r1_comp),
                ("lignes-de-dernier-rang", [g[-1] for g in top_g if g[-1] is not None])]
    for nom, base in (("lignes-de-rang-1-a-niveaux", r1), ("lignes-de-rang-1-completes-a-niveaux", r1_comp)):
        for sz in (False, True):
            if len(base) >= 3 and len(kept := _collapse(rows, base, cols, sz, points)) < len(base):
                out.append((nom, kept))
    return out


def _sous_total(rows, seg, cols, points=False):
    """La dernière rangée de `seg` vaut la somme des précédentes, dans chaque colonne où elle a un montant."""
    last, ok = rows[seg[-1]], False
    for c in cols:
        lv = value(last[c], points) if c < len(last) else None
        if lv is None:
            continue
        vs = [value(rows[x][c], points) for x in seg[:-1] if c < len(rows[x])]
        if not close(sum(v for v in vs if v is not None), lv, len(vs)):
            return False
        ok = True
    return ok


def _mate(rows, i, seg, cols, points=False):
    """Le total qui se partage avec `rows[i]` les rangées `seg` (« Total AE » puis « Total CP » sous les mêmes
    lignes) : une rangée sans libellé, ou un total, dans les cinq qui suivent, telle que les deux totaux
    ensemble valent la somme de `seg` dans au moins deux colonnes."""
    def s(c):
        vs = [value(rows[x][c], points) for x in seg if c < len(rows[x])]
        return sum(v for v in vs if v is not None), sum(1 for v in vs if v is not None)
    for i2 in range(i + 1, min(i + 6, len(rows))):
        lbl = (rows[i2][0] or "").strip()
        if lbl and not TOTAL.search(lbl):
            continue
        matched = sum(1 for c in cols if (tv1 := value(rows[i][c], points) if c < len(rows[i]) else None) is not None
                      and (tv2 := value(rows[i2][c], points) if c < len(rows[i2]) else None) is not None
                      and (sc := s(c))[1] >= 2 and close(sc[0], tv1 + tv2, sc[1]))
        if matched >= 2:
            return i2
    return None


def _cols(r, cols_titres, lbl_tot, points=False, exclure_colonne=None, chemins=()):
    """Les colonnes de montants d'un total : ni moyennes, ni pourcentages, ni exclusions de collection."""
    return [j for j in range(1, len(r))
            if value(r[j], points) is not None
            and not MOYENNE.search(title := cols_titres[j] if j < len(cols_titres) else "") and not RATIO.search(title)
            and not UNITAIRE.search(" ".join(chemins[j]) if j < len(chemins) else "")
            and not (exclure_colonne and exclure_colonne(lbl_tot, title, cols_titres[j - 1] if j - 1 < len(cols_titres) else ""))]


def cellule(tables, q, i, j):
    r = tables[q]["tableau"]["lignes"][i]
    return r[j] if j < len(r) else ""


def _etendue(r, j, large=False):
    """Les colonnes que couvre la cellule j de la rangée r : j et les cellules vides à sa droite (cellule
    fusionnée sur plusieurs colonnes, son texte lu dans la première), et, si `large`, à sa gauche (texte
    centré dans la cellule fusionnée)."""
    beg = j
    while large and beg > 1 and not (r[beg - 1] or "").strip():
        beg -= 1
    return range(beg, next((c for c in range(j + 1, len(r)) if (r[c] or "").strip()), len(r)))


def somme(tables, c, j):
    """La somme des termes du calcul `c` dans la colonne j, et le nombre de termes remplis ; None si un
    terme n'est pas lisible (« nc », « nd »)."""
    total = tables[c["table"]]["tableau"]["lignes"][c["rangee"]]
    pts = {}
    cells = []
    for t in c["termes"]:
        p = pts.setdefault(t[0], milliers_points(tables[t[0]]["tableau"]))
        sign = -1 if t[2:] == ("-",) else 1
        for col in (_etendue(total, j, t[2] == "etendue-large") if t[2:3] in (("etendue",), ("etendue-large",)) else [j]):
            cells.append((cellule(tables, t[0], t[1], col), sign, p))
    if any(not lisible(x, p) for x, _, p in cells):
        return None, 0
    nums = [sign * v for x, sign, p in cells if (v := value(x, p)) is not None]
    return sum(nums) / c.get("diviseur", 1), len(nums)


def retombe(tables, k, c, j):
    """La somme du calcul retombe-t-elle sur son total dans la colonne j ? None si ce n'est pas vérifiable
    (total ou terme illisible, moins de `min` termes remplis)."""
    tv = value(cellule(tables, k, c["rangee"], j), milliers_points(tables[k]["tableau"]))
    s, n = somme(tables, c, j)
    if tv is None or s is None:
        return None
    if n < c["min"]:
        return True if n == 0 and tv == 0 else None  # aucun montant, total nul : rien à sommer
    return close(s, tv, n)


@points_memorises
def calculs(tables, k, exclure_colonne=None):
    """Les calculs du tableau k (dans `tables`, les blocs tableau du document) : un par total et par volet."""
    t = tables[k]["tableau"]
    rows, cols_titres, chemins, points = t["lignes"], t.get("colonnes") or [], ("en_tetes" in t and colonnes_chemins(t)) or (), milliers_points(t)
    multipage = len(t.get("pages") or ()) >= 2
    out, since_group, since_total = [], 0, 0
    for i, r in enumerate(rows):
        lead = next((c for c in range(len(r)) if value(r[c], points) is not None), len(r))
        lbl_tot = next(((r[c] or "").strip() for c in range(lead) if TOTAL.match((r[c] or "").strip())), "")
        if not lbl_tot or ECART.search(lbl_tot):
            if is_group(r) or is_header(r, cols_titres, points):
                since_group = i + 1
            continue
        if RAPPORTE.search(lbl_tot):
            since_total = since_group = i + 1
            continue
        cols = _cols(r, cols_titres, lbl_tot, points, exclure_colonne, chemins)
        text_cols = [c for c in range(len(r)) if has_text(r[c], points)]
        prev = since_total - 1 if since_total and TOTAL.match(row_label(rows[since_total - 1])) else None
        sides = {}
        for j in cols:
            side = max((c for c in text_cols if c < j), default=0) if len(text_cols) >= 2 else 0
            if side == 0 or TOTAL.match((r[side] or "").strip()):
                sides.setdefault(side, []).append(j)
        for side, side_cols in sides.items():
            label = (lambda x, s=side: (rows[x][s] or "").strip() if s < len(rows[x]) else "") if len(text_cols) >= 2 \
                else (lambda x: row_label(rows[x]))
            is_dont = (lambda x: bool(DONT.match(label(x)))) if len(text_cols) >= 2 \
                else (lambda x, lim=min(side_cols, default=1): any(DONT.match((c or "").strip()) for c in rows[x][:lim]))
            here = lambda idx: [(k, x) for x in idx]
            keep = lambda x: not TOTAL.match(label(x)) and not INCLUS.search(label(x)) and not RATIO.search(label(x)) \
                and not DIFFERENCE.match(label(x)) and not is_group(rows[x]) and not is_header(rows[x][side:], cols_titres[side:], points)  # par volet
            cands = []
            if (formula := _formula_rows(rows, i)) is not None:
                cands.append(("formule", here(formula), 1))
            if (keyed := _key_rows(rows, i, points)) and (keyed[0] or keyed[1] == 1):
                cands.append(("categorie", here(keyed[0]), keyed[1]))
            if below := list(takewhile(lambda x: DONT.match(label(x)), range(i + 1, len(rows)))):
                cands.append(("detail-dont-dessous", here(below), 1))
            for start in sorted({since_group, since_total}):
                seg = [x for x in _without_dont(range(start, i), label, is_dont) if keep(x)]
                if not seg:
                    continue
                cands.append(("portee", here(seg), 2))
                if (ma := PLAGE_ANNEES.search(lbl_tot)) and int(ma.group(1)) < int(ma.group(2)) \
                        and 2 <= len(yrs := [x for x in seg if (my := ANNEE_LIGNE.match(label(x))) and int(ma.group(1)) <= int(my.group(1)) <= int(ma.group(2))]) < len(seg):
                    cands.append(("plage-annees", here(yrs), 2))
                if top := _top_level(rows, seg, side, points, multipage):
                    cands.append(("niveau-imprime", here(top), 2))
                cands.extend((name, here(idx), 1) for name, idx in _paired(rows, seg, side_cols, points, lbl_tot))
                seg_dont = [x for x in range(start, i) if keep(x)]
                for cand in ([seg, seg_dont] if len(seg_dont) > len(seg) else [seg]):
                    for ccols in [side_cols] + ([[j] for j in side_cols] if len(side_cols) > 1 else []):
                        for sz in (False, True):
                            kept = _collapse(rows, cand, ccols, sz, points)
                            if len(kept) < len(cand):
                                cands.append(("sous-totaux-implicites", here(kept), 1, None, ccols))
                                if prev is not None and start == since_total:
                                    cands.append(("total-precedent-et-sous-totaux-implicites", here([prev] + kept), 2, None, ccols))
                if prev is not None and start == since_total:
                    cands.append(("total-cumule", here([prev] + seg), 3))
                    for large in (False, True):
                        if any(len(_etendue(r, j, large)) > 1 for j in side_cols):
                            cands.append(("total-cumule-sur-cellule-fusionnee",
                                          [(k, prev, "etendue-large" if large else "etendue")] + here(seg), 3))
                    if _detail_prefix(rows, seg, label):
                        cands.append(("total-precedent-et-detail", here([prev, seg[0]]), 2))
                    if len(seg) >= 2 and _sous_total(rows, seg, side_cols, points):
                        cands.append(("total-precedent-et-dernier-sous-total", here([prev, seg[-1]]), 2))
                if len(seg) >= 3 and _sous_total(rows, seg, side_cols, points) and any(value(rows[seg[0]][c], points) is not None for c in side_cols if c < len(rows[seg[0]])):
                    cands.append(("mouvements-entre-initial-et-total", here(seg[1:-1]), 1))
                if len(seg) >= 3 and not SOUS_TOTAL.match(lbl_tot) and REFERENCE.match(label(seg[0])):  # « LFI » en tête : on la saute
                    cands.append(("reference-en-tete", here(seg[1:]), 2))
                if (d := max((n for n, x in enumerate(seg) if DIFF_LIBELLE.search(label(x))), default=None)) and len(seg) - d >= 2:
                    cands.append(("depuis-sous-total-net", here(seg[d:]), 2))
                cands.extend(("nomenclature-a-niveaux-complets", here(seg), 4, d, None) for d in (2, 3) if len(seg) >= 4)
                if (mate := _mate(rows, i, seg, side_cols, points)) is not None:
                    cands.append(("total-apparie", here(seg) + [(k, mate, "-")], 3))
                if SOUS_TOTAL.match(lbl_tot) and i + 1 < len(rows) and TOTAL.match(label(i + 1)) and not SOUS_TOTAL.match(label(i + 1)):
                    for m in range(1, len(seg) - 1):
                        if any(value(rows[i + 1][j], points) is not None and value(rows[i][j], points) is not None
                               and close(sum(value(rows[x][j], points) or 0 for x in seg[:m]) + value(rows[i][j], points), value(rows[i + 1][j], points), m + 1)
                               for j in side_cols if j < len(rows[i + 1]) and j < len(rows[i])):
                            cands.append(("sous-total-partiel", here(seg[m:]), 2)); break
            if prev == i - 1 and out and out[-1]["rangee"] == prev and out[-1]["lecture"] == "sous-total-partiel":
                used = {x for _, x in out[-1]["termes"]}
                ps = max((x + 1 for x in range(prev) if TOTAL.match(label(x)) or is_group(rows[x]) or is_header(rows[x], cols_titres, points)), default=0)
                if pre := [x for x in _without_dont(range(ps, prev), label, is_dont) if keep(x) and x not in used]:
                    cands.append(("total-precedent-et-reste", here(pre) + [(k, prev)], 2))
            if since_total:
                prev_tots = [x for x in range(i) if TOTAL.match(label(x)) and not ECART.search(label(x))
                             and not RAPPORTE.search(label(x))]
                if len(prev_tots) >= 2:
                    cands.append(("sous-totaux", here(prev_tots), 2))
                    if tail := [x for x in _without_dont(range(since_total, i), label, is_dont) if keep(x)]:
                        cands.append(("sous-totaux-et-queue", here(prev_tots + tail), 3))
            below_grp = list(takewhile(lambda x: not (TOTAL.match(label(x)) or DIFFERENCE.match(label(x)) or FORMULE_RESULTAT.search(label(x)) or is_group(rows[x]) or is_header(rows[x], cols_titres, points)), range(i + 1, len(rows))))
            if below_grp := [x for x in _without_dont(below_grp, label, is_dont) if not INCLUS.search(label(x)) and not RATIO.search(label(x))]:
                cands.append(("total-en-tete-de-groupe", here(below_grp), 2))
            cands.extend((name, here(idx), 1) for name, idx in _sous_lignes(rows, i, side_cols, points) if idx)
            if not since_total:
                heads = [q for q in _section_rows(tables, k) if _is_heading(tables[q[0]]["tableau"]["lignes"][q[1]])]
                heads += here(x for x in range(i) if _is_heading(rows[x]))
                if heads:
                    cands.append(("section", heads, 2))
            vus, uniques = set(), []
            for c in cands:
                cle = (c[0], tuple(c[1])) + tuple(tuple(x) if isinstance(x, list) else x for x in c[3:])
                if cle not in vus:
                    vus.add(cle)
                    uniques.append({"table": k, "rangee": i, "termes": c[1],
                                    "colonnes": c[4] if len(c) > 4 and c[4] else side_cols, "lecture": c[0], "min": c[2],
                                    **({"diviseur": c[3]} if len(c) > 3 and c[3] else {})})
            if not uniques:
                continue
            reste, n0 = list(side_cols), len(out)
            while reste:
                fits = [[j for j in reste if j in c["colonnes"] and retombe(tables, k, c, j)] for c in uniques]
                best = max(range(len(uniques)), key=lambda n: len(fits[n]))  # à égalité, la première
                if not fits[best]:
                    break
                out.append(dict(uniques[best], colonnes=fits[best]))
                reste = [j for j in reste if j not in fits[best]]
            if reste and (portee := next((c for c in uniques if c["lecture"] == "portee"), None)):  # ou la 1re ligne de rangées sur plusieurs lignes ; ou les niveaux des voisines
                vois = [j for j in reste if len(out) > n0 and out[n0]["lecture"] in NIVEAUX and None not in (retombe(tables, k, portee, j), retombe(tables, k, out[n0], j))]
                portee = next((c for c in uniques if c["lecture"] == "lignes-de-rang-1" and c["termes"][0] >= portee["termes"][0] and 3 * len(c["termes"]) <= 2 * len(portee["termes"])
                               and any(retombe(tables, k, portee, j) is not None for j in reste)), portee)  # une portée vérifiable, deux lignes ou plus par rangée
                out.extend(dict(c, colonnes=cs) for c, cs in ((out[n0] if vois else None, vois), (portee, [j for j in reste if j not in vois])) if cs)
        since_total = since_group = i + 1
    return out


@points_memorises
def calculs_publies(tables, k, calc):
    """Les calculs tels que publiés : les rangs des termes (un objet pour un terme retranché, sur une cellule
    fusionnée, ou d'un autre tableau), les colonnes, celles où le contrôle a pu sommer (`verifiees` : le total
    et ses termes y sont lisibles), la lecture."""
    def terme(t):
        if t[0] != k:
            return {"tableau": tables[t[0]]["id"], "rangee": t[1]}
        return {"rangee": t[1], "signe": -1} if t[2:] == ("-",) else \
            {"rangee": t[1], "etendue": "large" if t[2] == "etendue-large" else "droite"} if t[2:] else t[1]
    return [{"rangee": c["rangee"], "termes": [terme(t) for t in c["termes"]], "colonnes": c["colonnes"],
             "verifiees": [j for j in c["colonnes"] if retombe(tables, k, c, j) is not None],
             "lecture": c["lecture"], **({"diviseur": c["diviseur"]} if c.get("diviseur") else {})} for c in calc]
