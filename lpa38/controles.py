"""Contrôles déterministes sur la sortie : totaux des tableaux, continuité d'une collection annuelle, intertitres numérotés,
en-têtes de tableaux.

Ils ne corrigent rien. Ils disent ce qu'un relecteur aurait à vérifier, sans modèle de langue.
"""

import re

NUM = re.compile(r"^[-−–+]?\s?\d{1,3}(?:[   ]\d{3})*(?:,\d+)?$|^[-−–+]?\d+(?:,\d+)?$")
ZERO_LIKE = {"", "-", "–", "ε", "Aucun", "Aucune"}  # « Aucun » plafond : rien à sommer
MOYENNE = re.compile(r"(?i)\bmoyen")  # colonne de moyennes : son total n'est pas une somme
TOTAL = re.compile(r"(?i)^(sous-|s/)?total")
DONT = re.compile(r"(?i)^(?:[-–—•]\s*)?dont\b")
DASH_SUB = re.compile(r"^[-–—•]\s*\S")


def _without_dont(seq, row_label):
    """Retire les rangées « dont … » et leurs sous-lignes immédiates à tiret (« - Personnel … »)."""
    out, in_dont = [], False
    for x in seq:
        lbl = row_label(x)
        if DONT.match(lbl):
            in_dont = True
            continue
        if in_dont and DASH_SUB.match(lbl):
            continue
        in_dont = False
        out.append(x)
    return out
INCLUS = re.compile(r"(?i)\(\s*inclus(?:es?)?\b")
RATIO = re.compile(r"(?i)\ben %|\[%\]|\(%\)")
TOTAL_CAT = re.compile(r"(?i)^(?:sous-|s/)?total\s+(?:des?\s+|du\s+|de\s+la\s+|d['’])?(.+)$")
CODE = re.compile(r"^\d{5,7}$")
CODE_HEADER = re.compile(r"(?i)^num[ée]ro")
FORMULE = re.compile(r"\[\d+\](?:\s*\+\s*\[\d+\])+")
REPERE = re.compile(r"\[(\d+)\]")
ANNEE = re.compile(r"^(?:19|20)\d\d$")
ANNEE_ESP = re.compile(r"^2[ \u00a0\u202f]0[0-3]\d$")


def value(cell):
    """Nombre lu dans une cellule (« 1 289 », « -0,5 »), ou None."""
    c = (cell or "").strip()
    if not NUM.match(c):
        return None
    c = c.replace("−", "-").replace("–", "-")
    return float(re.sub(r"[\s  ]", "", c).replace(",", "."))


def table_values(t):
    """`valeurs` d'un tableau : la valeur numérique de chaque cellule, ou None.

    Une cellule est un nombre si elle n'est faite que d'un nombre (« 1 289 », « 6589 », « -0,5 »).
    Un code (colonne « Numéro… », ou nombre à zéro de tête comme « 040101 ») n'est pas un nombre :
    il garde son zéro dans `lignes`. « nc », « ε », « - », un pourcentage, du texte : None.
    """
    code_cols = {j for j, c in enumerate(t.get("colonnes") or []) if CODE_HEADER.match(c or "")}
    out = []
    for r in t["lignes"]:
        row = []
        for j, c in enumerate(r):
            s = (c or "").strip()
            if j in code_cols or re.match(r"^0\d", s):
                row.append(None)
                continue
            v = value(s)
            row.append(int(v) if v is not None and v.is_integer() and "," not in s else v)
        out.append(row)
    return out


def _label(row):
    return next((c for c in row if c and c.strip()), "").strip()


def _is_group(row):
    return len(row) > 1 and bool(row[0]) and not any(row[1:])


def _is_header(row, cols_titres=()):
    """Rangée d'en-tête restée dans les lignes : sans intitulé, des millésimes (ou au moins deux numéros de
    colonnes 1..9 (ou -1..-9, (1)..(9)) accompagnés d'un libellé/formule) et du texte, aucun montant ; ou, même avec un
    intitulé en colonne 0, au moins deux millésimes distincts (ou un millésime répété de l'en-tête
    de sa colonne) et aucun montant dans les colonnes de valeurs."""
    if not row:
        return False
    vals = [c.strip() for c in row[1:] if c and c.strip()]
    years = [c for c in vals if ANNEE.match(c)]
    if all(ANNEE.match(c) or value(c) is None for c in vals):
        if len(set(years)) >= 2:
            return True
        if years and cols_titres and any(
                ANNEE.match((row[j] or "").strip()) and (row[j] or "").strip() in (cols_titres[j] if j < len(cols_titres) else "")
                for j in range(1, len(row))):
            return True
    esp = [int(re.sub(r"[\s\u00a0\u202f]", "", c)) for c in vals if ANNEE_ESP.match(c)]
    if len(esp) >= 3 and all(b == a + 1 for a, b in zip(esp, esp[1:])) \
            and all(ANNEE_ESP.match(c) or value(c) is None for c in vals):
        return True
    cells = [c.strip() for c in row if c and c.strip()]
    if (row[0] or "").strip() or not cells:
        return False
    if any(ANNEE.match(c) for c in cells) and all(ANNEE.match(c) or value(c) is None for c in cells):
        return True
    # « 1 », « (1) », ou « -1 » (le « (1) » d'un tableur lu comme négatif).
    col_idx = lambda c: bool(re.fullmatch(r"-?[1-9]|\([1-9]\)", c))
    return (len({c for c in cells if col_idx(c)}) >= 2 and any(value(c) is None for c in cells)
            and all(col_idx(c) or value(c) is None for c in cells))


def _formula_rows(rows, i):
    """Rangées que somme un total à formule (« Total pour l'État : CP [4] = [1]+[3] »), ou None.

    Chaque terme [n] est la seule rangée qui porte ce repère, et un seul, hors de sa propre
    formule. Des rangées fondues à la lecture (« … [5] Sécurité sociale [6] … ») : pas de formule.
    """
    label = rows[i][0] or ""
    if len(FORMULE.findall(label)) != 1:
        return None
    tags = {}
    for x in rows:
        found = REPERE.findall(FORMULE.sub("", x[0] or "")) if x else []
        for n in found:
            tags[n] = x if len(found) == 1 and n not in tags else None
    terms = REPERE.findall(FORMULE.search(label).group())
    if any(tags.get(n) is None for n in terms):
        return None
    return [tags[n] for n in terms]


def _key_rows(rows, i):
    """Rangées d'un total qualifié par ses autres cellules de texte, ou None.

    Un total dont l'intitulé n'est pas en première colonne clôt le groupe ouvert par la
    première colonne (« 2014 », puis « 12 % », « 18 % », « Total ») ; un total qui porte une
    autre cellule de texte (« Total période » | « IR ») somme les rangées qui la partagent.
    Une cellule vide reprend la valeur de la rangée au-dessus (cellule fusionnée).
    """
    r = rows[i]
    lead = next((j for j in range(len(r)) if value(r[j]) is not None), len(r))
    at = next((j for j in range(lead) if TOTAL.match((r[j] or "").strip())), None)
    if at is None:
        return None
    def filled(k, j):
        return next(((x[j] or "").strip() for x in reversed(rows[:k + 1]) if j < len(x) and (x[j] or "").strip()), "")

    keys = [j for j in range(lead) if j != at and (j < at or (r[j] or "").strip())]
    if not keys:
        # total par catégorie nommée dans son libellé (« Total des subventions… », « Sous-total FAS »)
        m = TOTAL_CAT.match((r[at] or "").strip())
        if m:
            cat = m.group(1).strip().lower()
            matched = [x for x in rows[:i] if _label(x).lower() == cat]
            if len(matched) < 2 and at == 0:
                matched = [x for k, x in enumerate(rows[:i]) if filled(k, 0).lower() == cat
                           and not TOTAL.match(_label(x)) and not DONT.match(_label(x)) and not RATIO.search(_label(x))]
            if len(matched) >= 2:
                return matched
        return None

    want = [filled(i, j) for j in keys]
    if not all(want):
        return None
    return [x for k, x in enumerate(rows[:i]) if [filled(k, j) for j in keys] == want
            and not TOTAL.match(_label(x)) and not DONT.match(_label(x)) and not RATIO.search(_label(x))]


def _sum(rows, j):
    """Somme de la colonne j, ou None si une cellule n'est pas lisible (« nc », « nd »…)."""
    total, n = 0.0, 0
    for r in rows:
        c = r[j] if j < len(r) else ""
        v = value(c)
        if v is None:
            if (c or "").strip() not in ZERO_LIKE:
                return None, 0
            continue
        total += v
        n += 1
    return total, n


def _is_heading(row):
    """Rangée d'intitulé de section en capitales (« SECTEUR AGRICOLE », « DIVERS »)."""
    lettres = [c for c in _label(row) if c.isalpha()]
    return len(lettres) >= 4 and all(c.isupper() for c in lettres)


def _section_rows(tables, k):
    """Rangées d'une section qui commence avant le tableau k : les tableaux qui le précèdent,
    sur les pages juste avant et avec le même nombre de colonnes, jusqu'au dernier total."""
    t = tables[k]["tableau"]
    width, first = len(t["colonnes"]), (t.get("pages") or [tables[k]["page"]])[0]
    out = []
    for b in reversed(tables[:k]):
        pt = b["tableau"]
        pages = pt.get("pages") or [b["page"]]
        if len(pt["colonnes"]) != width or pages[-1] not in (first, first - 1):
            break
        rows = pt["lignes"]
        last = max((i for i, r in enumerate(rows) if TOTAL.match(_label(r))), default=None)
        out = rows[(last + 1) if last is not None else 0:] + out
        if last is not None:
            break
        first = pages[0]
    return out


def _close(a, b, n):
    return abs(a - b) <= max(1.0, 0.5 * n)


def _collapse(seg, cols, sans_zeros=False):
    """Les rangées qui ne sont pas des sous-totaux implicites d'une nomenclature.

    Une rangée dont chaque montant (colonnes `cols`) est la somme des rangées qui la suivent
    (« 200 » puis « 11 », « 12 », « 13 » ; une rubrique en gras puis ses lignes) est un
    sous-total : ses lignes ne comptent pas dans le total général. On lit de bas en haut,
    pour replier d'abord les niveaux les plus profonds ; à chaque rangée, on garde la suite de
    lignes qui retombe le plus près de son montant. Plusieurs lignes filles doivent compter au
    moins deux montants non nuls, et leur écart à la rangée (somme des carrés sur toutes les
    colonnes) rester dans ce que l'arrondi explique. Une rubrique à une seule ligne (deux
    rangées égales qui se suivent) est ambiguë : elle ne se replie que quand aucune rubrique à
    plusieurs lignes ne le peut plus. Une rangée nulle peut être une ligne fille (« 5 » puis
    « 0 » et « 5 ») ou séparer deux lignes égales par hasard : `sans_zeros` les retire avant de
    replier, et le contrôle essaie les deux lectures.
    """
    vecs = []
    for r in seg:
        v = []
        for j in cols:
            c = r[j] if j < len(r) else ""
            x = value(c)
            v.append(x if x is not None else (0.0 if (c or "").strip() in ZERO_LIKE else None))
        if not (sans_zeros and all(x == 0 for x in v)):
            vecs.append(v)

    def sweep(unique):
        done = False
        for k in range(len(vecs) - 2, -1, -1):
            head = vecs[k]
            if k + 1 >= len(vecs) or any(x is None for x in head) or not any(head):
                continue
            if unique:
                if all(x is not None and abs(x - h) <= 0.5 for x, h in zip(vecs[k + 1], head)):
                    del vecs[k + 1]
                    done = True
                continue
            acc, fit, nonzero = [0.0] * len(cols), None, 0
            for m in range(k + 1, len(vecs)):
                if any(x is None for x in vecs[m]):
                    break
                acc = [a + x for a, x in zip(acc, vecs[m])]
                nonzero += any(vecs[m])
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
    return vecs


def _has_text(cell):
    c = (cell or "").strip()
    return bool(c) and c not in ZERO_LIKE and value(c) is None


TOP_CODE = re.compile(r"^\d{2,3}(?:\s*$|\s*[–—/]\s|\s+[^\d.\-])")


def _paired_rows(seg, cols, rows, i):
    """Rangées groupées par 2 (Prévision / Consommation) ou par 3 (Réalisation N-1 / Prévision N /
    Réalisation N) : si les premières de chaque groupe retombent sur `rows[i]` dans au moins deux
    colonnes sans contredire aucune autre (ou, pour un seul élément, si les `step` rangées de total
    recopient les `step` rangées au-dessus), renvoie ces premières rangées."""
    num_rows = [x for x in seg if any(c < len(x) and value(x[c]) is not None for c in cols)]
    total_row = rows[i]

    def simple_matches(firsts):
        matched = 0
        for c in cols:
            tv = value(total_row[c]) if c < len(total_row) else None
            if tv is None:
                continue
            s, n = _sum(firsts, c)
            if s is not None and n >= 2 and _close(s, tv, n):
                matched += 1
        return matched

    # groupes par 2 ou par 3 : le pas qui retombe dans le plus de colonnes (la tolérance
    # d'arrondi laisse retomber par hasard une colonne de petits nombres)
    scored = [(simple_matches(num_rows[0::step]), -step, step) for step in (2, 3)
              if len(num_rows) >= 2 * step and not len(num_rows) % step]
    if scored and max(scored)[0] >= 2:
        return num_rows[0::max(scored)[2]]
    for step in (2, 3):
        if len(num_rows) < step or len(num_rows) % step:
            continue
        firsts = num_rows[0::step]
        if len(firsts) == 1:
            if i + step <= len(rows) and all(not (rows[i + d][0] or "").strip() for d in range(1, step)):
                if all(all(_close(value(num_rows[d][c]), value(rows[i + d][c]), 1)
                           for c in cols if c < len(num_rows[d]) and c < len(rows[i + d])
                           and value(num_rows[d][c]) is not None and value(rows[i + d][c]) is not None)
                       for d in range(step)):
                    return firsts
            continue
        matched = 0
        for c in cols:
            tv = value(total_row[c]) if c < len(total_row) else None
            if tv is None:
                continue
            s, n = _sum(firsts, c)
            if s is not None and n >= 2 and _close(s, tv, n):
                matched += 1
        if matched >= 2:
            return firsts
        # hiérarchie à 2 niveaux dans les rangées paires (Action + Sous-action, chacune en Prévision / Consommation)
        for sz in (False, True):
            vecs = _collapse(firsts, cols, sz)
            if len(vecs) < len(firsts):
                matched = 0
                for idx, c in enumerate(cols):
                    tv = value(total_row[c]) if c < len(total_row) else None
                    if tv is None:
                        continue
                    vs = [v[idx] for v in vecs]
                    if None in vs:
                        continue
                    nz = sum(1 for x in vs if x)
                    if nz >= 2 and _close(sum(vs), tv, nz):
                        matched += 1
                if matched >= 2:
                    return vecs
    # Tableaux à nomenclature numérotée (actions « 10 », « 15 – … », programmes « 150 / … ») avec
    # sous-actions (« 10-01 », « 17.02 ») et/ou rangées paires incomplètes : les rangées de premier
    # niveau (code à 2 ou 3 chiffres sans subdivision) somment au total dans au moins deux colonnes.
    tops = [x for x in num_rows if TOP_CODE.match((x[0] or "").strip())]
    if 2 <= len(tops) < len(num_rows):
        matched = 0
        for c in cols:
            tv = value(total_row[c]) if c < len(total_row) else None
            if tv is None:
                continue
            s, n = _sum(tops, c)
            if s is not None and n >= 2 and _close(s, tv, n):
                matched += 1
        if matched >= 2:
            return tops
    return None


def _detail_prefix(seg, row_label):
    """True si toutes les rangées non vides de `seg[1:]` détaillent `seg[0]` (reprennent ses trois
    premiers mots, éventuellement après un tiret)."""
    if len(seg) < 2:
        return False
    clean = lambda s: re.sub(r"^[-–—•·]\s*", "", s.strip()).lower()
    words = clean(row_label(seg[0])).split()
    if len(words) < 3:
        return False
    prefix = " ".join(words[:3])
    rest = [clean(row_label(x)) for x in seg[1:] if row_label(x).strip()]
    return bool(rest) and all(s.startswith(prefix) for s in rest)


ECART = re.compile(r"(?i)\bécarts?\b")
Y_C_FDC = re.compile(r"(?i)y\.?\s*c\.?\s*fdc")
PREVU_LFI = re.compile(r"(?i)pr[ée]vue?s?\s+en\s+lfi")


def totaux_tableaux(blocks, known=()):
    """Pour chaque rangée « Total », la somme des lignes au-dessus doit retomber dessus.

    Les lignes « dont … » et les lignes en pourcentage (« en % ») sont des détails, pas des termes
    de la somme. La somme se prend depuis la dernière rangée de regroupement, ou depuis le dernier
    total (un total général couvre plusieurs groupes). Deux autres lectures sont admises : le
    total précédent plus les lignes qui suivent (tableau d'évolution : « Total 2025 », mesures,
    « Total 2026 »), et la somme sans les lignes de détail d'un sous-total implicite
    (`_collapse`), ou le double ou le triple du total imprimé (une nomenclature à deux ou trois
    niveaux complets, où chaque ligne est comptée une fois par niveau). Un premier total qui
    ne retombe pas se lit aussi comme la somme des intitulés de section en capitales, depuis le
    dernier total des tableaux qui le précèdent (`_section_rows` : section sur plusieurs pages). Une colonne qui contient « nc » ou « nd » n'est pas vérifiable.
    Tolérance : une demi-unité par terme (arrondis), au moins une unité.
    """
    verifies, ecarts = 0, []
    tables = [b for b in blocks if b["type"] == "tableau"]
    for k, b in enumerate(tables):
        rows = b["tableau"]["lignes"]
        cols_titres = b["tableau"].get("colonnes") or []
        since_group = since_total = 0
        for i, r in enumerate(rows):
            lead = next((c for c in range(len(r)) if value(r[c]) is not None), len(r))
            lbl_tot = next(((r[c] or "").strip() for c in range(lead) if TOTAL.match((r[c] or "").strip())), "")
            if lbl_tot and not ECART.search(lbl_tot):
                cols = [j for j in range(1, len(r)) if value(r[j]) is not None
                        and not MOYENNE.search(cols_titres[j] if j < len(cols_titres) else "")
                        and not RATIO.search(cols_titres[j] if j < len(cols_titres) else "")]
                text_cols = [c for c in range(len(r)) if _has_text(r[c])]
                prev = rows[since_total - 1] if since_total and TOTAL.match(_label(rows[since_total - 1])) else None
                collapsed = {}
                formula = _formula_rows(rows, i)
                keyed = _key_rows(rows, i)
                for j in range(1, len(r)):
                    tv = value(r[j])
                    col_title = cols_titres[j] if j < len(cols_titres) else ""
                    fdc_title = col_title or (cols_titres[j - 1] if j > 0 and j - 1 < len(cols_titres) else "")
                    if tv is None or MOYENNE.search(col_title) or RATIO.search(col_title) \
                            or (PREVU_LFI.search(lbl_tot) and not Y_C_FDC.search(lbl_tot) and Y_C_FDC.search(fdc_title)):
                        continue
                    if formula is not None:
                        # total à formule : la somme des rangées qu'il nomme
                        s, n = _sum(formula, j)
                        if s is not None and _close(s, tv, max(n, 1)):
                            verifies += 1
                            continue
                    if keyed:
                        # total qualifié : la somme des rangées de son groupe ou de sa catégorie
                        s, n = _sum(keyed, j)
                        # une seule cellule remplie parmi les rangées de la catégorie : elle est le total
                        if s is not None and (n >= 2 or (n == 1 and len(keyed) >= 2)) and _close(s, tv, max(n, 1)):
                            verifies += 1
                            continue
                    # tableau à deux volets (Charges / Produits, Dépenses / Recettes) : chaque volet a son libellé et ses colonnes
                    side_start = max((c for c in text_cols if c < j), default=0)
                    if len(text_cols) >= 2 and side_start > 0 and not TOTAL.match((r[side_start] or "").strip()):
                        continue  # l'autre volet de cette rangée n'est pas un total
                    if len(text_cols) >= 2:
                        side_end = min((c for c in text_cols if c > j), default=len(r))
                        side_cols = [c for c in cols if side_start < c < side_end]
                        row_label = lambda x, s=side_start: (x[s] or "").strip() if s < len(x) else ""
                    else:
                        side_cols = cols
                        row_label = _label
                    # total détaillé dessous (« Total des charges non décaissables » suivi de ses lignes « dont … »)
                    below = []
                    for x in rows[i + 1:]:
                        if DONT.match(row_label(x)):
                            below.append(x)
                        else:
                            break
                    if below:
                        sb, nb = _sum(below, j)
                        if sb is not None and nb >= 1 and _close(sb, tv, max(nb, 1)):
                            verifies += 1
                            continue
                    best, unverifiable = None, False
                    for start in sorted({since_group, since_total}):
                        seg = [x for x in _without_dont(rows[start:i], row_label) if not TOTAL.match(row_label(x))
                               and not INCLUS.search(row_label(x)) and not RATIO.search(row_label(x))
                               and not _is_group(x) and not _is_header(x, cols_titres)]
                        s, n = _sum(seg, j)
                        if s is None:
                            unverifiable = True
                            continue
                        ok = n >= 2 and _close(s, tv, n)
                        if not ok and prev is not None and start == since_total and n >= 1:
                            pv = value(prev[j]) if j < len(prev) else None
                            if pv is not None and _close(s + pv, tv, n + 1):
                                ok = True
                            elif pv is not None and len(seg) >= 2 and (lv := value(seg[-1][j])) is not None \
                                    and _close(s, 2 * lv, n) and _close(pv + lv, tv, 2):
                                ok = True  # dernière rangée du segment = sous-total des précédentes, ajouté au total précédent
                            else:
                                # cellule fusionnée horizontalement (ex. « hors titre 2 » couvrant les titres 3 à 7)
                                beg = j
                                while beg > 1 and not (r[beg - 1] or "").strip():
                                    beg -= 1
                                end = next((c for c in range(j + 1, len(r)) if (r[c] or "").strip()), len(r))
                                if end > beg + 1:
                                    pvals = [value(prev[c]) for c in range(beg, min(end, len(prev))) if value(prev[c]) is not None]
                                    if len(pvals) >= 2 and _close(s + sum(pvals), tv, n + len(pvals)):
                                        ok = True
                        if not ok and prev is not None and start == since_total and _detail_prefix(seg, row_label):
                            pv = value(prev[j]) if j < len(prev) else None
                            sv = value(seg[0][j]) if j < len(seg[0]) else None
                            if pv is not None and sv is not None and _close(pv + sv, tv, 2):
                                ok = True
                        if not ok and n >= 4 and any(_close(s, d * tv, d * n) for d in (2, 3)):
                            ok = True  # nomenclature à niveaux complets : chaque montant compté par niveau
                        if not ok and len(side_cols) >= 2 and j in side_cols:
                            pkey = ("paired", start, tuple(side_cols))
                            if pkey not in collapsed:
                                collapsed[pkey] = _paired_rows(seg, side_cols, rows, i)
                            pr = collapsed[pkey]
                            if pr is not None:
                                if pr and isinstance(pr[0], list) and pr[0] and isinstance(pr[0][0], (int, float, type(None))):
                                    vs = [v[side_cols.index(j)] for v in pr]
                                    if None not in vs and _close(sum(vs), tv, max(sum(1 for x in vs if x), 1)):
                                        ok = True
                                else:
                                    sp, np = _sum(pr, j)
                                    if sp is not None and _close(sp, tv, max(np, 1)):
                                        ok = True
                        if not ok and len(side_cols) >= 2 and j in side_cols:
                            ptkey = ("paired_tot", start, tuple(side_cols))
                            if ptkey not in collapsed:
                                mate = None
                                for i2 in range(i + 1, min(i + 6, len(rows))):
                                    lbl2 = (rows[i2][0] or "").strip()
                                    if lbl2 and not TOTAL.search(lbl2):
                                        continue
                                    matched = 0
                                    for c in side_cols:
                                        tv1 = value(r[c]) if c < len(r) else None
                                        tv2 = value(rows[i2][c]) if c < len(rows[i2]) else None
                                        sc, nc = _sum(seg, c)
                                        if tv1 is not None and tv2 is not None and sc is not None and nc >= 2 and _close(sc, tv1 + tv2, nc):
                                            matched += 1
                                    if matched >= 2:
                                        mate = rows[i2]
                                        break
                                collapsed[ptkey] = mate
                            mate = collapsed[ptkey]
                            if mate is not None:
                                tv2 = value(mate[j]) if j < len(mate) else None
                                if tv2 is not None and _close(s, tv + tv2, n):
                                    ok = True
                        if not ok and n >= 2 and j in side_cols:
                            seg_dont = [x for x in rows[start:i] if not TOTAL.match(row_label(x))
                                        and not INCLUS.search(row_label(x)) and not RATIO.search(row_label(x))
                                        and not _is_group(x) and not _is_header(x, cols_titres)]
                            cands = [(seg, "")] + ([(seg_dont, "dont")] if len(seg_dont) > len(seg) else [])
                            for cand, tag in cands:
                                for ccols in ([side_cols, [j]] if len(side_cols) >= 2 else [side_cols]):
                                    for sz in (False, True):
                                        key = (start, tuple(ccols), sz, tag)
                                        if key not in collapsed:
                                            collapsed[key] = _collapse(cand, ccols, sz)
                                        vs = [v[ccols.index(j)] for v in collapsed[key]]
                                        if None not in vs and sum(1 for x in vs if x) < len(cand):
                                            if _close(sum(vs), tv, max(sum(1 for x in vs if x), 1)):
                                                ok = True
                                                break
                                            if prev is not None and start == since_total:
                                                pv = value(prev[j]) if j < len(prev) else None
                                                if pv is not None and _close(sum(vs) + pv, tv, max(sum(1 for x in vs if x), 1) + 1):
                                                    ok = True
                                                    break
                                    if ok:
                                        break
                                if ok:
                                    break
                        if n < 2 and not ok:
                            continue
                        if best is None or ok:
                            best = (ok, s, n)
                        if ok:
                            break
                    if (best is None or not best[0]) and since_total:
                        # total général : somme des sous-totaux (« Total … ») au-dessus,
                        # éventuellement augmentée des rangées sans sous-total depuis le dernier total
                        prev_tots = [x for x in rows[:i] if TOTAL.match(row_label(x))]
                        if len(prev_tots) >= 2:
                            st, nt = _sum(prev_tots, j)
                            if st is not None and nt >= 2 and _close(st, tv, nt):
                                best = (True, st, nt)
                            elif st is not None:
                                tail = [x for x in _without_dont(rows[since_total:i], row_label)
                                        if not TOTAL.match(row_label(x)) and not INCLUS.search(row_label(x))
                                        and not RATIO.search(row_label(x)) and not _is_group(x) and not _is_header(x, cols_titres)]
                                s_tail, n_tail = _sum(tail, j)
                                if s_tail is not None and n_tail >= 1 and _close(st + s_tail, tv, nt + n_tail):
                                    best = (True, st + s_tail, nt + n_tail)
                    if best is None or not best[0]:
                        # total en tête de groupe (« Total civils », « Total militaires » suivis de leurs lignes)
                        below_grp = []
                        for x in rows[i + 1:]:
                            if TOTAL.match(row_label(x)) or _is_group(x) or _is_header(x, cols_titres):
                                break
                            below_grp.append(x)
                        below_grp = [x for x in _without_dont(below_grp, row_label)
                                     if not INCLUS.search(row_label(x)) and not RATIO.search(row_label(x))]
                        sb, nb = _sum(below_grp, j)
                        if sb is not None and nb >= 2 and _close(sb, tv, nb):
                            best = (True, sb, nb)
                    if (best is None or not best[0]) and not since_total:
                        # total de section imprimé sur plusieurs pages : somme des intitulés de
                        # section en capitales, depuis le dernier total des tableaux précédents
                        heads = [x for x in _section_rows(tables, k) + rows[:i] if _is_heading(x)]
                        s, n = _sum(heads, j)
                        if s is not None and n >= 2 and _close(s, tv, n):
                            best = (True, s, n)
                    # un écart n'est sûr que si toutes les lectures possibles du total sont vérifiables
                    if best is None or (not best[0] and unverifiable):
                        continue
                    verifies += 1
                    if not best[0]:
                        ecarts.append({"tableau": b["id"], "ligne": i, "colonne": j, "total": r[j],
                                       "somme": round(best[1], 3), "termes": best[2]})
                since_total = since_group = i + 1
            elif _is_group(r) or _is_header(r, cols_titres):
                since_group = i + 1
    # Un total faux dans la source (on ne corrige pas le fond) se reconnaît par un signalement `source` :
    # {"controle": "totaux-tableaux", "tableau": "p148-t1", "ligne": 12, "colonne": 1, "constat": "…"}.
    # Sans "colonne", toute la ligne est reconnue. Un écart reconnu reste listé, mais ne compte plus.
    ks = [k for k in known if k.get("controle") == "totaux-tableaux"]
    match = lambda k, e: (k.get("tableau") == e["tableau"] and k.get("ligne") == e["ligne"]
                          and k.get("colonne", e["colonne"]) == e["colonne"])
    for e in ecarts:
        if any(match(k, e) for k in ks):
            e["reconnu"] = True
    sans_objet = [k for k in ks if not any(match(k, e) for e in ecarts)]
    ouverts = [e for e in ecarts if not e.get("reconnu")]
    reconnus = len(ecarts) - len(ouverts)
    check = {"nom": "totaux-tableaux",
             "resultat": "non-lance" if not verifies else ("ok" if not ouverts else "avertissement"),
             "detail": f"{verifies} total(s) vérifié(s), {len(ouverts)} écart(s)"
                       + (" : " + ", ".join(f"{e['tableau']} ligne {e['ligne']} col. {e['colonne']} "
                                             f"({e['total']} imprimé, {e['somme']:g} calculé)" for e in ouverts[:8])
                          if ouverts else "")
                       + (f" ; {reconnus} écart(s) de la source reconnu(s)" if reconnus else "")
                       + (" ; écarts reconnus sans objet : "
                          + ", ".join(f"{k['tableau']} ligne {k['ligne']}" for k in sans_objet) if sans_objet else "")}
    return check, ecarts


def table_codes(blocks):
    """Les codes (5 à 7 chiffres) des colonnes « Numéro… » des tableaux : (tableau, ligne, colonne, code)."""
    out = []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = b["tableau"]
        for j, col in enumerate(t["colonnes"]):
            if not CODE_HEADER.match(col or ""):
                continue
            for i, r in enumerate(t["lignes"]):
                c = (r[j] if j < len(r) else "").strip()
                if CODE.match(c):
                    out.append((b["id"], i, j, c))
    return out


def continuite_collection(records, blocks, voisins, prev):
    """Continuité d'une collection annuelle (passe de collection, `rapprochements.passe`).

    `voisins` : {doc-id: ensemble des numéros} des éditions voisines ; `prev` : l'édition précédente.
    - Compte les numéros apparus et disparus depuis l'édition précédente (pour information).
    - Signale les numéros de fiche dont la longueur s'écarte de celle de la collection.
    - Signale les codes cités dans un tableau qui ne sont connus d'aucune édition, mais le
      deviennent avec un zéro de tête (« 40101 » pour « 040101 ») : une coquille de la source.
    """
    nums = {r["numero"] for r in records if r.get("numero")}
    # Une édition qui lit bien moins de fiches que ses voisines a un parseur qui ne la reconnaît pas :
    # aucun autre contrôle ne le voit (pas de fiche, pas d'avertissement de lecture).
    voisines = [len(v) for v in voisins.values() if v]
    if voisines and len(nums) < 0.8 * min(voisines):
        return {"nom": "continuite-collection", "resultat": "avertissement",
                "detail": f"{len(nums)} fiche(s) lue(s), contre {min(voisines)} au moins dans les éditions voisines : "
                          "le parseur ne reconnaît sans doute pas les fiches de cette édition"}, {"trop_peu": True}
    if not nums:
        return {"nom": "continuite-collection", "resultat": "non-lance", "detail": "pas d'enregistrements numérotés"}, {}
    known = set(nums).union(*voisins.values()) if voisins else set(nums)
    lengths = {}
    for n in nums:
        lengths[len(n)] = lengths.get(len(n), 0) + 1
    usual = max(lengths, key=lengths.get)
    bad_len = sorted(n for n in nums if len(n) != usual)
    zero, unknown = [], []
    for tid, i, j, c in table_codes(blocks):
        if c in known:
            continue
        if c.zfill(usual) in known:
            zero.append({"tableau": tid, "ligne": i, "colonne": j, "code": c, "attendu": c.zfill(usual)})
        else:
            unknown.append({"tableau": tid, "ligne": i, "colonne": j, "code": c})
    parts = []
    details = {"zero_de_tete": zero, "codes_inconnus": unknown, "longueur_anormale": bad_len}
    if prev in voisins:
        new, gone = sorted(nums - voisins[prev]), sorted(voisins[prev] - nums)
        details.update(nouveaux=new, disparus=gone, edition_precedente=prev)
        parts.append(f"depuis {prev} : {len(new)} numéro(s) apparu(s), {len(gone)} disparu(s)")
    else:
        parts.append("édition précédente non construite")
    parts.append(f"{len(unknown)} code(s) de tableau inconnu(s) de la collection")
    if zero:
        parts.append(f"{len(zero)} code(s) sans zéro de tête : "
                     + ", ".join(f"{z['tableau']} ligne {z['ligne']} « {z['code']} »" for z in zero[:6]))
    if bad_len:
        parts.append(f"numéros de longueur inhabituelle : {bad_len[:6]}")
    check = {"nom": "continuite-collection", "resultat": "avertissement" if zero or bad_len else "ok",
             "detail": " ; ".join(parts)}
    return check, details


def pagination(empty_pages, blank_pages, known=()):
    """Contrôle `pagination` : chaque page du PDF a au moins un bloc.

    Une page sans bloc dont le contenu n'est pas extractible (un tableau en image, sans couche
    texte) se reconnaît par un signalement `source` : {"controle": "pagination", "pages": [17, 18],
    "constat": "…"}. Seules les pages listées sont reconnues ; une autre page sans bloc reste un
    avertissement. Une page listée qui a retrouvé des blocs est ignorée, comme tout écart reconnu
    qui ne correspond plus à rien, et le détail la cite."""
    ok_pages = {p for k in known if k.get("controle") == "pagination" for p in k.get("pages", [])}
    reconnues = [p for p in empty_pages if p in ok_pages]
    open_ = [p for p in empty_pages if p not in ok_pages]
    sans_objet = sorted(p for p in ok_pages if p not in empty_pages)
    parts = [f"pages sans bloc : {open_}" if open_ else "chaque page a au moins un bloc"
             + (", hors pages reconnues" if reconnues else "")]
    if reconnues:
        parts.append(f"pages sans bloc reconnues (contenu non extrait, absent de la sortie) : {reconnues}")
    if sans_objet:
        parts.append(f"pages reconnues qui ont un bloc (écart sans objet) : {sans_objet}")
    if blank_pages:
        parts.append(f"pages blanches dans le PDF : {blank_pages}")
    return {"nom": "pagination", "resultat": "ok" if not open_ else "avertissement", "detail": " ; ".join(parts)}


# Numéro d'intertitre à deux niveaux au moins (« 3.1 », « 4.1.2. »), suivi d'une majuscule. Un montant
# (« 1.500 »), une date (« 12.03.2015 ») ou une liste « 1. » n'y répondent pas.
INTERTITRE = re.compile(r"^(\d{1,2}(?:\.\d{1,2})+)\.?\s*[A-ZÀÂÇÉÈÊÎÔÛ]")
FIN_PHRASE = re.compile(r"[.;:,]\s*$")


def intertitres_numerotes(blocks):
    """Contrôle `intertitres-numerotes` : un intertitre numéroté n'est pas lu comme un paragraphe.

    Parmi les blocs `titre` et `paragraphe` qui commencent par un numéro « n.n », un paragraphe est
    un intertitre manqué s'il en a l'air (120 caractères au plus, sans ponctuation finale), ou si le
    plus proche de ses frères (« n.n-1 » avant lui, « n.n+1 » après lui) est un titre et qu'il ne
    finit pas par « ; » ou « : » (alinéa de loi numéroté). Le second cas attrape l'intertitre collé à
    sa première phrase. Rend (contrôle, (défauts, blocs numérotés))."""
    nums = []
    for b in blocks:
        m = b["type"] in ("titre", "paragraphe") and INTERTITRE.match(b.get("texte") or "")
        if m:
            nums.append((tuple(int(x) for x in m.group(1).split(".")), b))
    defauts = []
    for j, (k, b) in enumerate(nums):
        t = b["texte"]
        if b["type"] != "paragraphe" or len(t) > 200:
            continue
        manque = len(t) <= 120 and not FIN_PHRASE.search(t)
        if not manque and not re.search(r"[;:]\s*$", t):
            for autres, frere in ((reversed(nums[:j]), k[:-1] + (k[-1] - 1,)), (nums[j + 1:], k[:-1] + (k[-1] + 1,))):
                f = next((x for x in autres if x[0] == frere), None)
                if f and f[1]["type"] == "titre":
                    manque = True
        if manque:
            defauts.append(b["id"])
    detail = (f"{len(nums)} blocs numérotés « n.n » ; " +
              (f"{len(defauts)} intertitre(s) lu(s) comme paragraphe : {defauts[:12]}"
               + (" …" if len(defauts) > 12 else "") if defauts else "aucun intertitre lu comme paragraphe"))
    return ({"nom": "intertitres-numerotes", "resultat": "avertissement" if defauts else "ok", "detail": detail},
            (len(defauts), len(nums)))


UNITE = re.compile(r"(?i)^\(?en (?:milliers|millions|milliards|euros|M€|k€|%)")
MOT = re.compile(r"[^\W\d_]{2,}")


def _forme(c):
    """Forme d'une cellule : millésime, nombre, ou texte."""
    return "annee" if ANNEE.match(c) else "nombre" if value(c) is not None else "texte"


def en_tete_donnees(t):
    """L'en-tête d'un tableau est une rangée de données : chacune de ses cellules, hors de la première
    colonne et hors unité (« En milliers d'euros »), a la forme de sa colonne (millésime, nombre ou texte,
    la plus fréquente dans le corps) et le même premier mot qu'une cellule de cette colonne, sur une rangée
    dont l'intitulé est autre (« NON5 » sur « Saint-Martin », « NON » sur « Wallis et Futuna »)."""
    head, rows = t.get("colonnes") or [], t["lignes"]
    if len(t.get("en_tetes") or []) != 1 or len(rows) < 2:
        return False
    cells = [(j, c.strip()) for j, c in enumerate(head) if j and (c or "").strip()]
    if not cells or any(UNITE.match(c) for _, c in cells):
        return False
    h0 = (head[0] or "").strip()

    def mot(c):
        m = MOT.search(c)
        return m and m.start() == 0 and m.group(0).lower()

    def redite(j, c):
        col = [(r[j] or "").strip() for r in rows if j < len(r) and (r[j] or "").strip()]
        formes = [_forme(v) for v in col]
        if max(set(formes), key=formes.count, default=None) != _forme(c):
            return False
        return any(j < len(r) and (r[0] or "").strip() not in ("", h0)
                   and ((r[j] or "").strip() == c or (mot(c) and mot((r[j] or "").strip()) == mot(c)))
                   for r in rows)
    return all(redite(j, c) for j, c in cells)


def en_tete_tableaux(blocks):
    """Contrôle `en-tete-tableaux` : l'en-tête d'un tableau n'est pas une rangée de données
    (`en_tete_donnees`). Rend (contrôle, (défauts, tableaux))."""
    tables = [b for b in blocks if b["type"] == "tableau"]
    defauts = [b["id"] for b in tables if en_tete_donnees(b["tableau"])]
    detail = (f"{len(tables)} tableaux ; " +
              (f"{len(defauts)} en-tête(s) lu(s) dans une rangée de données : {defauts[:12]}"
               + (" …" if len(defauts) > 12 else "") if defauts else "aucun en-tête lu dans une rangée de données"))
    return ({"nom": "en-tete-tableaux", "resultat": "avertissement" if defauts else "ok", "detail": detail},
            (len(defauts), len(tables)))
