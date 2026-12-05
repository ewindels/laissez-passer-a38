"""La structure des tableaux : quelles rangées somme chaque total (`calculs`).

Lue une fois par tableau, après les corrections et `valeurs`, sur le texte, la géométrie des cellules
(`Cellule.morceaux` : retrait et gras des libellés) et, en dernier recours, les valeurs. Le contrôle
`totaux-tableaux` ne fait que sommer ce que la structure nomme.

Un calcul : {"rangee": i, "termes": [(k, i2), …], "colonnes": [j, …], "lecture": nom, "min": n}. Un terme
est une rangée (`k` : rang du tableau parmi ceux du document, pour une section commencée dans un tableau
précédent) ; un terme (k, i2, "etendue") compte, dans la colonne j, toutes les cellules de la rangée i2 sous
la cellule du total qui couvre j (cellule fusionnée sur plusieurs colonnes : « Ouvertures hors titre 2 ») ;
un terme (k, i2, "etendue-large") compte aussi
les cellules vides à gauche de la cellule du total ; un terme (k, i2, "-") se retranche (deux totaux qui se partagent les mêmes rangées). `diviseur` (2 ou 3) : une
nomenclature à niveaux complets, où chaque montant est compté une fois par niveau. `colonnes` : les colonnes de montants du volet du total. `min` : le nombre de termes remplis
en dessous duquel une colonne n'est pas vérifiable.

Pour chaque total, la lecture retenue est celle qui retombe dans le plus de colonnes, parmi des lectures
de la structure ; les colonnes où elle ne retombe pas prennent la lecture qui y retombe le plus (un total
sous une cellule fusionnée sur plusieurs colonnes ne se lit pas comme ses autres colonnes) ; celles où
aucune ne retombe gardent les rangées de sa portée, et font un écart (sans rangée dans sa portée, le total
n'est pas vérifiable). Les lectures, dans cet ordre (à
égalité, la première) : formule (« [4] = [1]+[3] »), catégorie ou clé,
détail « dont » dessous, rangées de sa portée, rangées de plus haut niveau imprimé (code, retrait, gras),
rangées en paires (prévision / consommation), sous-totaux implicites (par les valeurs), total précédent
plus rangées (total cumulé), total précédent plus le dernier sous-total, nomenclature à niveaux complets,
total apparié, sous-totaux, total en tête de groupe, lignes de même rang des rangées sur plusieurs lignes,
section commencée dans un tableau précédent.
"""

import re

from .parseur.modele import morceaux
from .parseur.tableaux import is_unit, unit_label
from .parseur.texte import join_lines

NUM = re.compile(r"^[-−–+]?\s?\d{1,3}(?:[ \u00a0\u202f]\d{3})*(?:,\d+)?$|^[-−–+]?\d+(?:,\d+)?$")
NUM_POINTS = re.compile(r"^[-−–+]?\s?\d{1,3}(?:\.\d{3}){2,}$")  # milliers séparés par des points
NUM_POINT = re.compile(r"^[-−–+]?\s?[1-9]\d{0,2}\.\d{3}$")  # « 340.289 » : milliers ou décimale, selon le tableau
DECIMALE = re.compile(r"^[-−–+]?\s?(?:0\.\d+|\d+\.\d{1,2}|\d+\.\d{4,}|\d[\d   ]*,\d+\s*%?)$")  # « 0.644 », « +66,7 »
MONNAIE = re.compile(r"(?i)\beuros?\b|€")
ZERO_LIKE = {"", "-", "–", "ε", "Aucun", "Aucune"}  # « Aucun » plafond : rien à sommer
MOYENNE = re.compile(r"(?i)\bmoyen")  # colonne de moyennes : son total n'est pas une somme
TOTAL = re.compile(r"(?i)^(sous-|s/)?total")
LEGENDE = re.compile(r"(?i)pr[ée]vision|consommation")  # la légende des lignes, redite en haut de page
TOTAUX = re.compile(r"(?i)^(sous-|s/)?tota(l|ux)")
DONT = re.compile(r"(?i)^(?:[-–—•]\s*)?dont\b")
DASH_SUB = re.compile(r"^[-–—•]\s*\S")
INCLUS = re.compile(r"(?i)\(\s*inclus(?:es?)?\b")
RATIO = re.compile(r"(?i)\ben %|\[%\]|\(%\)")
TOTAL_CAT = re.compile(r"(?i)^(?:sous-|s/)?total\s+(?:des?\s+|du\s+|de\s+la\s+|d['’])?(.+)$")
FORMULE = re.compile(r"\[\d+\](?:\s*\+\s*\[\d+\])+")
REPERE = re.compile(r"\[(\d+)\]")
ANNEE = re.compile(r"^(?:19|20)\d\d$")
ANNEE_ESP = re.compile(r"^2[   ]0[0-3]\d$")
ECART = re.compile(r"(?i)\b[ée]carts?\b")  # un total d'écarts n'est pas une somme
DIFFERENCE = re.compile(r"(?i)^[ée]carts?\s*[:(]")  # rangée de différence (« Écart (d-c) ») : ni un total, ni un terme
RAPPORTE = re.compile(r"(?i)\bconstat[ée]e?s?\b")  # « Total dépense constatée INDI » : un chiffre rapporté, pas une somme
Y_C_FDC = re.compile(r"(?i)y\.?\s*c\.?\s*fdc")
PREVU_LFI = re.compile(r"(?i)pr[ée]vue?s?\s+en\s+lfi")
TOP_CODE = re.compile(r"^\d{2,3}(?:\s*$|\s*[–—/]\s|\s+[^\d.\-])")
# le code en tête d'un libellé : « 06 », « 05-83 », « 11.01 », « 178_06 », « P178 », « 200-03-01 »,
# « Action n° 02 : … », « Programme 113 : … »
CODE_LIBELLE = re.compile(r"^(?:(?:Action|Programme)\s+(?:n°\s*)?)?(P?\d{2,3}(?:[.\-–_]\d{2})*)(?=\s|$|\s?[:–—-])")
# le nom d'une ligne d'une rangée sur plusieurs lignes, imprimé en légende dans l'en-tête
PHASE = re.compile(r"(?i)pr[ée]vision|consommation|r[ée]alis|ex[ée]cution|\bLFI\b|\bPLF\b|\bPAP\b|\bRAP\b|ouverts|engag|pay")
SUITE = ("(", '"', "«", "“")  # un libellé qui commence ainsi finit celui du dessus
CODE_NIVEAU = re.compile(r"^(\d{2,3})((?:[.\-–]\d{2})*)(?=\s|$)")


def value(cell, points=False):
    """Nombre lu dans une cellule (« 1 289 », « -0,5 », « 9.228.962.631 » au PAP 2006), ou None. Avec `points`
    (le tableau sépare les milliers par des points, `milliers_points`), « 340.289 » vaut 340 289."""
    c = (cell or "").strip()
    if NUM_POINTS.match(c) or points and NUM_POINT.match(c):
        c = c.replace(".", "")
    elif not NUM.match(c):
        return None
    c = c.replace("−", "-").replace("–", "-")
    return float(re.sub(r"[\s  ]", "", c).replace(",", "."))


def milliers_points(t):
    """Vrai si le tableau `t` sépare les milliers par des points, ce qui tranche « 340.289 » (340 289, et non
    340,289) : l'une de ses cellules imprime plusieurs groupes (« 9.228.962.631 »), ou son unité est une somme
    d'argent (« millions d'euros », « M € ») ; et aucune n'imprime de décimale (« 0.644 », « 12.5 », « +66,7 ») :
    un tableau qui en imprime peut aussi écrire « 5.283 » pour 5,283 millions (RAP 2006 Recherche, à côté de
    « 5.550.000 »). Sinon un seul groupe après le point n'est pas lu."""
    cells = [(c or "").strip() for r in t.get("lignes") or [] for c in r]
    if any(DECIMALE.match(c) for c in cells):
        return False
    return any(NUM_POINTS.match(c) for c in cells) or bool(MONNAIE.search(t.get("unite") or ""))


def lisible(cell, points=False):
    """Une cellule qui compte dans une somme : un nombre, ou un zéro écrit autrement (« - », « Aucun »)."""
    return value(cell, points) is not None or (cell or "").strip() in ZERO_LIKE


def _label(row):
    return next((c for c in row if c and c.strip()), "").strip()


def _is_group(row):
    return len(row) > 1 and bool(row[0]) and not any(row[1:])


def _has_text(cell, points=False):
    c = (cell or "").strip()
    return bool(c) and c not in ZERO_LIKE and value(c, points) is None


def _is_header(row, cols_titres=(), points=False):
    """Rangée d'en-tête restée dans les lignes : sans intitulé, des millésimes (ou au moins deux numéros de
    colonnes 1..9, -1..-9, (1)..(9), avec un libellé ou une formule) et du texte, aucun montant ; ou, même
    avec un intitulé en colonne 0, au moins deux millésimes distincts (ou un millésime répété de l'en-tête
    de sa colonne) et aucun montant dans les colonnes de valeurs."""
    if not row:
        return False
    vals = [c.strip() for c in row[1:] if c and c.strip()]
    years = [c for c in vals if ANNEE.match(c)]
    if all(ANNEE.match(c) or value(c, points) is None for c in vals):
        if len(set(years)) >= 2:
            return True
        if years and cols_titres and any(
                ANNEE.match((row[j] or "").strip()) and (row[j] or "").strip() in (cols_titres[j] if j < len(cols_titres) else "")
                for j in range(1, len(row))):
            return True
    esp = [int(re.sub(r"[\s  ]", "", c)) for c in vals if ANNEE_ESP.match(c)]
    if len(esp) >= 3 and all(b == a + 1 for a, b in zip(esp, esp[1:])) \
            and all(ANNEE_ESP.match(c) or value(c, points) is None for c in vals):
        return True
    cells = [c.strip() for c in row if c and c.strip()]
    if (row[0] or "").strip() or not cells:
        return False
    if any(ANNEE.match(c) for c in cells) and all(ANNEE.match(c) or value(c, points) is None for c in cells):
        return True
    # « 1 », « (1) », ou « -1 » (le « (1) » d'un tableur lu comme négatif).
    col_idx = lambda c: bool(re.fullmatch(r"-?[1-9]|\([1-9]\)", c))
    return (len({c for c in cells if col_idx(c)}) >= 2 and any(value(c, points) is None for c in cells)
            and all(col_idx(c) or value(c, points) is None for c in cells))


def _is_heading(row):
    """Rangée d'intitulé de section en capitales (« SECTEUR AGRICOLE », « DIVERS »)."""
    lettres = [c for c in _label(row) if c.isalpha()]
    return len(lettres) >= 4 and all(c.isupper() for c in lettres)


def _without_dont(idx, label):
    """Retire les rangées « dont … » et leurs sous-lignes immédiates à tiret (« - Personnel … »)."""
    out, in_dont = [], False
    for i in idx:
        lbl = label(i)
        if DONT.match(lbl):
            in_dont = True
            continue
        if in_dont and DASH_SUB.match(lbl):
            continue
        in_dont = False
        out.append(i)
    return out


def _formula_rows(rows, i):
    """Rangées que somme un total à formule (« Total pour l'État : CP [4] = [1]+[3] »), ou None.

    Chaque terme [n] est la seule rangée qui porte ce repère, et un seul, hors de sa propre
    formule. Des rangées fondues à la lecture (« … [5] Sécurité sociale [6] … ») : pas de formule.
    """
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
    """Rangées d'un total qualifié par ses autres cellules de texte, ou None.

    Un total dont l'intitulé n'est pas en première colonne clôt le groupe ouvert par la
    première colonne (« 2014 », puis « 12 % », « 18 % », « Total ») ; un total qui porte une
    autre cellule de texte (« Total période » | « IR ») somme les rangées qui la partagent.
    Une cellule vide reprend la valeur de la rangée au-dessus (cellule fusionnée).
    """
    r = rows[i]
    lead = next((j for j in range(len(r)) if value(r[j], points) is not None), len(r))
    at = next((j for j in range(lead) if TOTAL.match((r[j] or "").strip())), None)
    if at is None:
        return None

    def filled(k, j):
        return next(((x[j] or "").strip() for x in reversed(rows[:k + 1]) if j < len(x) and (x[j] or "").strip()), "")

    detail = lambda k: not TOTAL.match(_label(rows[k])) and not DONT.match(_label(rows[k])) and not RATIO.search(_label(rows[k]))
    keys = [j for j in range(lead) if j != at and (j < at or (r[j] or "").strip())]
    if not keys:
        # total par catégorie nommée dans son libellé (« Total des subventions… », « Sous-total FAS »)
        m = TOTAL_CAT.match((r[at] or "").strip())
        if m:
            cat = m.group(1).strip().lower()
            matched = [k for k in range(i) if _label(rows[k]).lower() == cat]
            if len(matched) < 2 and at == 0:
                matched = [k for k in range(i) if filled(k, 0).lower() == cat and detail(k)]
            if len(matched) >= 2:
                return matched
        return None
    want = [filled(i, j) for j in keys]
    if not all(want):
        return None
    return [k for k in range(i) if [filled(k, j) for j in keys] == want and detail(k)]


def _close(a, b, n):
    return abs(a - b) <= max(1.0, 0.5 * n)


def _collapse(rows, idx, cols, sans_zeros=False, points=False):
    """Les rangées de `idx` qui ne sont pas les lignes d'un sous-total implicite d'une nomenclature.

    Une rangée dont chaque montant (colonnes `cols`) est la somme des rangées qui la suivent
    (« 200 » puis « 11 », « 12 », « 13 » ; une rubrique puis ses lignes) est un sous-total : ses lignes
    ne comptent pas dans le total. On lit de bas en haut, pour replier d'abord les niveaux les plus
    profonds ; à chaque rangée, on garde la suite de lignes qui retombe le plus près de son montant.
    Plusieurs lignes filles doivent compter au moins deux montants non nuls, et leur écart à la rangée
    (somme des carrés sur toutes les colonnes) rester dans ce que l'arrondi explique. Une rubrique à une
    seule ligne (deux rangées égales qui se suivent) ne se replie que quand aucune rubrique à plusieurs
    lignes ne le peut plus. `sans_zeros` retire d'abord les rangées nulles (une rangée nulle peut être une
    ligne fille, ou séparer deux lignes égales par hasard).
    """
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
    return [i for i, _ in vecs]


def _niveau(cell):
    """Le niveau imprimé d'un libellé : profondeur de son code (« 06 », « 06-83 », « 11.01 »), retrait de
    sa première ligne, gras (un libellé en gras est au-dessus d'un libellé maigre de même retrait)."""
    m = CODE_NIVEAU.match((cell or "").strip())
    ms = sorted(morceaux(cell), key=lambda l: (l["bbox"][1], l["bbox"][0]))
    return (len(re.findall(r"[.\-–]", m.group(2))) if m else None,
            round(ms[0]["bbox"][0]) if ms else None, 0 if ms and ms[0].get("bold") else 1)


def _top_level(rows, idx, side, points=False):
    """Les rangées de plus haut niveau parmi `idx`, si leurs libellés impriment des niveaux différents
    (code, retrait, gras), ou None."""
    keys = {}
    for i in idx:
        r = rows[i]
        cell = r[side] if side < len(r) and (r[side] or "").strip() else next((c for c in r if _has_text(c, points)), "")
        if cell:
            keys[i] = _niveau(cell)
    if len(keys) < 2:
        return None
    if any(k[0] is not None for k in keys.values()):
        depth = lambda k: k[0] if k[0] is not None else 99
        top = min(depth(k) for k in keys.values())
        out = [i for i, k in keys.items() if depth(k) == top]
    else:
        xs = sorted({k[1] for k in keys.values() if k[1] is not None})
        rank = lambda x: next((n for n, v in enumerate(xs) if x is not None and abs(x - v) <= 2), 0)
        best = min((rank(k[1]), k[2]) for k in keys.values())
        out = [i for i, k in keys.items() if (rank(k[1]), k[2]) == best]
    return out if 2 <= len(out) < len(keys) else None


def _num_rows(rows, idx, cols, points=False):
    return [i for i in idx if any(c < len(rows[i]) and value(rows[i][c], points) is not None for c in cols)]


def _paired(rows, idx, cols, points=False):
    """Rangées en paires (Prévision / Consommation) ou en trios : les premières de chaque groupe ; dans des
    paires à deux niveaux (action, sous-action), celles qui ne sont pas des sous-totaux implicites ; et les
    rangées d'une nomenclature numérotée de premier niveau (« 10 », « 15 – … », « 150 / … »)."""
    num = _num_rows(rows, idx, cols, points)
    out = []
    for step in (2, 3):
        if len(num) >= step and not len(num) % step:
            firsts = num[0::step]
            out.append(("paires", firsts))
            for sz in (False, True):
                kept = _collapse(rows, firsts, cols, sz, points)
                if len(kept) < len(firsts):
                    out.append(("paires-a-niveaux", kept))
    tops = [i for i in num if TOP_CODE.match((rows[i][0] or "").strip())]
    if 2 <= len(tops) < len(num):
        out.append(("codes-de-premier-niveau", tops))
    return out


def _detail_prefix(rows, idx, label):
    """True si toutes les rangées non vides de `idx[1:]` détaillent `idx[0]` (reprennent ses trois
    premiers mots, éventuellement après un tiret)."""
    if len(idx) < 2:
        return False
    clean = lambda s: re.sub(r"^[-–—•·]\s*", "", s.strip()).lower()
    words = clean(label(idx[0])).split()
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
        last = max((i for i, r in enumerate(rows) if TOTAL.match(_label(r))), default=None)
        out = [(q, i) for i in range((last + 1) if last is not None else 0, len(rows))] + out
        if last is not None:
            break
        first = pages[0]
    return out


def _sous_lignes(rows, i, cols, points=False):
    """Total d'un rang de ligne (« Total des crédits consommés » sous des actions imprimées sur deux lignes,
    Prévision / Consommation) : pour chaque rang, les lignes de ce rang des rangées de premier niveau
    au-dessus. Une rangée sur plusieurs lignes : une rangée à libellé suivie de rangées à montants sans
    libellé, ou dont le libellé finit le sien (minuscule)."""
    groups = []
    for k in range(i):
        r = rows[k]
        lbl = _label(r)
        has = any(c < len(r) and value(r[c], points) is not None for c in cols)
        if TOTAL.match(lbl) or DIFFERENCE.match(lbl):
            groups.append(None)
            continue
        if has and groups and groups[-1] and not any(
                _has_text(c, points) and not c.strip()[:1].islower() for c in r[:min(cols, default=1)]):
            groups[-1].append(k)
        elif has:
            groups.append([k])
    groups = [g for g in groups if g]
    if sum(1 for g in groups if len(g) >= 2) < 2:
        return []
    firsts = [g[0] for g in groups]
    top = set(_top_level(rows, firsts, 0, points) or firsts)
    return [(f"lignes-de-rang-{n + 1}", [g[n] for g in groups if g[0] in top and n < len(g)])
            for n in range(max(len(g) for g in groups))]


def _sous_total(rows, seg, cols, points=False):
    """La dernière rangée de `seg` vaut la somme des précédentes, dans chaque colonne où elle a un montant."""
    last, ok = rows[seg[-1]], False
    for c in cols:
        lv = value(last[c], points) if c < len(last) else None
        if lv is None:
            continue
        vs = [value(rows[x][c], points) for x in seg[:-1] if c < len(rows[x])]
        if not _close(sum(v for v in vs if v is not None), lv, len(vs)):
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
        matched = 0
        for c in cols:
            tv1 = value(rows[i][c], points) if c < len(rows[i]) else None
            tv2 = value(rows[i2][c], points) if c < len(rows[i2]) else None
            sc, nc = s(c)
            if tv1 is not None and tv2 is not None and nc >= 2 and _close(sc, tv1 + tv2, nc):
                matched += 1
        if matched >= 2:
            return i2
    return None


def _cols(r, cols_titres, lbl_tot, points=False):
    """Les colonnes de montants d'un total : ni moyennes, ni pourcentages ; un total « prévu en LFI » hors
    fonds de concours ne se lit pas dans une colonne « y.c. FDC »."""
    out = []
    for j in range(1, len(r)):
        title = cols_titres[j] if j < len(cols_titres) else ""
        fdc = title or (cols_titres[j - 1] if j - 1 < len(cols_titres) else "")
        if value(r[j], points) is None or MOYENNE.search(title) or RATIO.search(title) \
                or (PREVU_LFI.search(lbl_tot) and not Y_C_FDC.search(lbl_tot) and Y_C_FDC.search(fdc)):
            continue
        out.append(j)
    return out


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
    return _close(s, tv, n)


def calculs(tables, k):
    """Les calculs du tableau k (dans `tables`, les blocs tableau du document) : un par total et par volet."""
    t = tables[k]["tableau"]
    rows, cols_titres, points = t["lignes"], t.get("colonnes") or [], milliers_points(t)
    out = []
    since_group = since_total = 0
    for i, r in enumerate(rows):
        lead = next((c for c in range(len(r)) if value(r[c], points) is not None), len(r))
        lbl_tot = next(((r[c] or "").strip() for c in range(lead) if TOTAL.match((r[c] or "").strip())), "")
        if not lbl_tot or ECART.search(lbl_tot):
            if _is_group(r) or _is_header(r, cols_titres, points):
                since_group = i + 1
            continue
        if RAPPORTE.search(lbl_tot):
            since_total = since_group = i + 1
            continue
        cols = _cols(r, cols_titres, lbl_tot, points)
        text_cols = [c for c in range(len(r)) if _has_text(r[c], points)]
        prev = since_total - 1 if since_total and TOTAL.match(_label(rows[since_total - 1])) else None
        # tableau à deux volets (Charges / Produits) : chaque volet a son libellé et ses colonnes
        sides = {}
        for j in cols:
            side = max((c for c in text_cols if c < j), default=0) if len(text_cols) >= 2 else 0
            if side > 0 and not TOTAL.match((r[side] or "").strip()):
                continue
            sides.setdefault(side, []).append(j)
        for side, side_cols in sides.items():
            if len(text_cols) >= 2:
                label = lambda x, s=side: (rows[x][s] or "").strip() if s < len(rows[x]) else ""
            else:
                label = lambda x: _label(rows[x])
            here = lambda idx: [(k, x) for x in idx]
            keep = lambda x: not TOTAL.match(label(x)) and not INCLUS.search(label(x)) and not RATIO.search(label(x)) \
                and not DIFFERENCE.match(label(x)) and not _is_group(rows[x]) and not _is_header(rows[x], cols_titres, points)
            cands = []
            formula = _formula_rows(rows, i)
            if formula is not None:
                cands.append(("formule", here(formula), 1))
            keyed = _key_rows(rows, i, points)
            if keyed:
                cands.append(("categorie", here(keyed), 1 if len(keyed) >= 2 else 2))
            below = []
            for x in range(i + 1, len(rows)):
                if not DONT.match(label(x)):
                    break
                below.append(x)
            if below:
                cands.append(("detail-dont-dessous", here(below), 1))
            for start in sorted({since_group, since_total}):
                seg = [x for x in _without_dont(range(start, i), label) if keep(x)]
                if not seg:
                    continue
                cands.append(("portee", here(seg), 2))
                top = _top_level(rows, seg, side, points)
                if top:
                    cands.append(("niveau-imprime", here(top), 2))
                for name, idx in _paired(rows, seg, side_cols, points):
                    cands.append((name, here(idx), 1))
                seg_dont = [x for x in range(start, i) if keep(x)]
                for cand in ([seg, seg_dont] if len(seg_dont) > len(seg) else [seg]):
                    # sur toutes les colonnes, puis colonne par colonne (une colonne aux cellules vides
                    # ne replie pas comme les autres)
                    for ccols in [side_cols] + ([[j] for j in side_cols] if len(side_cols) > 1 else []):
                        for sz in (False, True):
                            kept = _collapse(rows, cand, ccols, sz, points)
                            if len(kept) < len(cand):  # repliées sur `ccols` : elles ne valent que là
                                cands.append(("sous-totaux-implicites", here(kept), 1, None, ccols))
                                if prev is not None and start == since_total:
                                    cands.append(("total-precedent-et-sous-totaux-implicites", here([prev] + kept), 2, None,
                                                  ccols))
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
                if len(seg) >= 4:
                    for d in (2, 3):
                        cands.append(("nomenclature-a-niveaux-complets", here(seg), 4, d, None))
                mate = _mate(rows, i, seg, side_cols, points)
                if mate is not None:
                    cands.append(("total-apparie", here(seg) + [(k, mate, "-")], 3))
            if since_total:
                prev_tots = [x for x in range(i) if TOTAL.match(label(x)) and not ECART.search(label(x))
                             and not RAPPORTE.search(label(x))]
                if len(prev_tots) >= 2:
                    cands.append(("sous-totaux", here(prev_tots), 2))
                    tail = [x for x in _without_dont(range(since_total, i), label) if keep(x)]
                    if tail:
                        cands.append(("sous-totaux-et-queue", here(prev_tots + tail), 3))
            below_grp = []
            for x in range(i + 1, len(rows)):
                if TOTAL.match(label(x)) or _is_group(rows[x]) or _is_header(rows[x], cols_titres, points):
                    break
                below_grp.append(x)
            below_grp = [x for x in _without_dont(below_grp, label) if not INCLUS.search(label(x)) and not RATIO.search(label(x))]
            if below_grp:
                cands.append(("total-en-tete-de-groupe", here(below_grp), 2))
            for name, idx in _sous_lignes(rows, i, side_cols, points):
                if idx:
                    cands.append((name, here(idx), 2))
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
                    uniques.append(c)
            cands = uniques
            cands = [{"table": k, "rangee": i, "termes": c[1], "colonnes": c[4] if len(c) > 4 and c[4] else side_cols,
                      "lecture": c[0], "min": c[2], **({"diviseur": c[3]} if len(c) > 3 and c[3] else {})} for c in cands]
            if not cands:
                continue
            reste = list(side_cols)
            while reste:
                fits = [[j for j in reste if j in c["colonnes"] and retombe(tables, k, c, j)] for c in cands]
                best = max(range(len(cands)), key=lambda n: len(fits[n]))  # à égalité, la première
                if not fits[best]:
                    break
                out.append(dict(cands[best], colonnes=fits[best]))
                reste = [j for j in reste if j not in fits[best]]
            portee = next((c for c in cands if c["lecture"] == "portee"), None)
            if reste and portee:
                out.append(dict(portee, colonnes=reste))
        since_total = since_group = i + 1
    return out


# ---------------------------------------------------------------- le tableau abstrait publié

def _libelle(r, cols):
    """Le libellé d'une rangée : ses cellules dans les colonnes `cols` (code compris : « 06 »), jointes."""
    return join_lines(r[j] for j in cols if j < len(r) and (r[j] or "").strip())


def _colonnes_cles(rows, nl, points=False):
    """Les colonnes de libellés qui sont des clés de groupe (« AOP », « FAS », « AE » : une cellule
    fusionnée en hauteur, lue dans une seule rangée) : les premières colonnes de libellés, avant la
    dernière, remplies dans au plus la moitié des rangées à montants, et pas des codes. Une colonne plus à
    droite, remplie par endroits, porte des fins de libellés coupés (« Enseignants du » | « 1er degré »)."""
    num = [r for r in rows if any(value(c, points) is not None for c in r[nl:])]
    out = []
    for j in range(nl - 1):
        cells = [(r[j] or "").strip() for r in rows if j < len(r) and (r[j] or "").strip()]
        filled = sum(1 for r in num if j < len(r) and (r[j] or "").strip())
        if not (cells and filled <= len(num) / 2 and any(re.search(r"[^\W\d_]", c) for c in cells)
                and not all(CODE_NIVEAU.match(c) for c in cells)):
            break
        out.append(j)
    return out


def _cles(rows, j):
    """La clé de la colonne j pour chaque rangée : sa cellule, ou la cellule fusionnée en hauteur dont le
    cadre PyMuPDF la couvre. Sans cadre, une clé ne s'étend pas : imprimée au milieu de son bloc (« AE » sur
    la rangée de son total), on ne sait pas où le bloc commence. Un total dans la colonne n'est pas une clé."""
    def y(r):
        ms = [m for c in r for m in morceaux(c)]
        return (min(m["bbox"][1] for m in ms) + max(m["bbox"][3] for m in ms)) / 2 if ms else None
    hautes = [r[j] for r in rows if j < len(r) and (r[j] or "").strip() and getattr(r[j], "cadre", None)
              and r[j].cadre[1] is not None]
    out = []
    for r in rows:
        c = (r[j] or "").strip() if j < len(r) else ""
        if c:
            out.append(None if TOTAL.match(c) else c)
            continue
        ym = y(r)
        haute = next((h for h in hautes if ym is not None and h.cadre[1] <= ym <= h.cadre[3]), None)
        out.append(" ".join(haute.split()) if haute is not None else None)
    return out


def _colonnes_libelle(rows, valeurs=None, points=False):
    """Nombre de colonnes de libellés : celles qui précèdent la première colonne où une rangée a un montant.
    Avec `valeurs`, un code n'est pas un montant (« 144 » dans la colonne « Numéro… »)."""
    firsts = [next((j for j, c in enumerate(r) if value(c, points) is not None
                    and (valeurs is None or i >= len(valeurs) or j >= len(valeurs[i]) or valeurs[i][j] is not None)),
                   None) for i, r in enumerate(rows)]
    firsts = [j for j in firsts if j]
    if not firsts and valeurs is not None:
        return _colonnes_libelle(rows, points=points)  # aucun montant : les codes séparent les libellés des autres colonnes
    return min(firsts) if firsts else max((len(r) for r in rows), default=1)


def _noms_de_lignes(t, nl, cles, n):
    """Les noms des n lignes d'une rangée imprimée sur plusieurs lignes, quand l'en-tête des colonnes de
    libellés les imprime en légende, une par ligne, sous son intitulé (« Numéro et intitulé de l'action »,
    puis « Prévision LFI », « Consommation ») : les n dernières lignes du PDF de cette cellule, courtes, et
    qui nomment une phase du budget. Sinon aucun nom."""
    if n < 2:
        return []
    ms = sorted((m for r in t["en_tetes"] for j, c in enumerate(r[:nl]) if j not in cles for m in morceaux(c)),
                key=lambda m: (m["bbox"][1], m["bbox"][0]))
    noms = [" ".join(m["text"].split()) for m in ms[-n:]]
    if len(ms) <= n or len(set(noms)) < n or not all(len(x) <= 40 and PHASE.search(x) for x in noms):
        return []
    return noms


def rangees(t, calc):
    """Ce que chaque rangée de `t["lignes"]` mesure : `chemin` (ses clés de groupe, les libellés de ses
    parents, puis son libellé complet : code et fin de libellé imprimée sur la ligne suivante compris),
    `code` (le code en tête du libellé : « 06 », « 05-83 », « Action n° 02 » donne « 02 »), `ligne` (rang de la
    ligne d'une rangée imprimée sur plusieurs lignes, à partir de 1) et `ligne_nom` (son nom, quand l'en-tête
    l'imprime en légende : « Prévision LFI », « Consommation »), `agregat` (total,
    sous-total, ou parent qui somme ses enfants), `role` (`groupe`, `dont`, `entete`, `ecart`, `suite` : une
    rangée qui n'est pas une donnée). Les valeurs par défaut sont omises.

    Une rangée sur plusieurs lignes : une rangée à montants sans libellé, ou dont le libellé commence par
    une minuscule, sous une rangée à montants ; elle prend le chemin de la première, qui reçoit la fin de
    son libellé. Une rangée sans montant dont le libellé finit celui du dessus (minuscule, parenthèse) en
    est la suite. Les parents : l'intitulé de groupe pour les rangées qui le suivent, puis, parmi elles,
    la rangée de niveau imprimé plus haut (code, retrait, gras : `_niveau`) qui précède."""
    rows, cols_titres, points = t["lignes"], t.get("colonnes") or [], milliers_points(t)
    nl = _colonnes_libelle(rows, t.get("valeurs"), points)
    cles = _colonnes_cles(rows, nl, points)
    valeurs_cles = [_cles(rows, j) for j in cles]
    out = [{} for _ in rows]
    tete = [None] * len(rows)  # première ligne de la rangée dont chaque ligne fait partie
    libelles = [_libelle(r, [j for j in range(nl) if j not in cles]) or _libelle(r, cles) for r in rows]
    # une nomenclature codée dont les rangées tiennent sur deux lignes (Prévision / Consommation) : la fin
    # d'un libellé sans code ni montant (« France ») est la seconde ligne de la rangée, pas une rangée
    chiffre = [any(value(c, points) is not None for c in r[nl:]) for r in rows]
    chiffrees = [i for i, lbl in enumerate(libelles)
                 if (lbl[:1].isupper() or lbl[:1].isdigit()) and not TOTAL.match(lbl) and chiffre[i]]
    codees = [i for i in chiffrees if CODE_LIBELLE.match(libelles[i])]
    codee = len(chiffrees) >= 3 and len(codees) >= 0.8 * len(chiffrees) and sum(
        1 for i in codees if i + 1 < len(rows) and chiffre[i + 1]
        and (not libelles[i + 1] or libelles[i + 1][:1].islower())) >= 0.5 * len(codees)
    for i, r in enumerate(rows):
        lbl = libelles[i]
        has = any(value(c, points) is not None for c in r[nl:])
        h = i - 1 if i else None
        while h is not None and tete[h] is not None and tete[h] != h:
            h = tete[h]
        prev_has = h is not None and any(value(c, points) is not None for c in rows[h][nl:])
        if has and h is not None and prev_has and libelles[h] and not TOTAL.match(libelles[h]) \
                and (not lbl or lbl[:1].islower() or lbl[:1] in SUITE
                     or (codee and sum(1 for x in tete if x == h) == 1 and CODE_LIBELLE.match(libelles[h])
                         and not CODE_LIBELLE.match(lbl) and not TOTAUX.match(lbl)
                         and not re.search(r"\d[  ]\d{3}\b", lbl))) \
                and not DONT.match(lbl) and sum(1 for x in tete if x == h) < 3:
            tete[i] = h
            if lbl:
                libelles[h] = join_lines([libelles[h], lbl])
            continue
        if has and not lbl and h is not None and not prev_has and h == i - 1 and libelles[h] \
                and not TOTAL.match(libelles[h]) and not DONT.match(libelles[h]) and not _is_header(rows[h], cols_titres, points):
            tete[i] = h  # montants centrés sur un libellé imprimé sur deux lignes, au-dessus et au-dessous
            continue
        dessus_h = tete[i - 1] if i and tete[i - 1] is not None else i - 1
        if not has and i and lbl and libelles[dessus_h] and (
                lbl[:1].islower() or lbl[:1] in SUITE
                or (codee and CODE_LIBELLE.match(libelles[dessus_h]) and not CODE_LIBELLE.match(lbl)
                    and not TOTAUX.match(lbl) and not DASH_SUB.match(lbl) and not DONT.match(lbl)
                    and not LEGENDE.match(lbl) and not _is_header(r, cols_titres, points))):
            out[i]["role"] = "suite"
            tete[i] = tete[i - 1] if tete[i - 1] is not None else i - 1
            libelles[tete[i]] = join_lines([libelles[tete[i]], lbl])
            continue
        tete[i] = i
    heads = [i for i in range(len(rows)) if tete[i] == i]
    lignes_de = {h: [] for h in heads}
    for x in range(len(rows)):
        if tete[x] in lignes_de and chiffre[x] and out[x].get("role") != "suite":
            lignes_de[tete[x]].append(x)
    multi = sum(1 for h in heads if len(lignes_de[h]) >= 2)
    noms = _noms_de_lignes(t, nl, cles, max((sum(1 for x in tete if x == h) for h in heads), default=1))
    agregats = {c["rangee"] for c in calc}
    parent = {}
    groupe = None
    texte = lambda i: next((c for j, c in enumerate(rows[i][:nl]) if j not in cles and _has_text(c, points)), "")

    def dessus(a, b):
        """Le libellé de la rangée a est imprimé au-dessus de celui de b (code moins profond, moins en retrait,
        ou en gras sur un libellé maigre) ; None si les cellules ne le disent pas (pas de morceaux)."""
        na, nb = (_niveau(libelles[a])[0],) + _niveau(texte(a))[1:], (_niveau(libelles[b])[0],) + _niveau(texte(b))[1:]
        if na[0] is not None and nb[0] is not None and na[0] != nb[0]:
            return na[0] < nb[0]
        if na[1] is None or nb[1] is None:
            return None
        return na[1] < nb[1] - 2 or (abs(na[1] - nb[1]) <= 2 and na[2] < nb[2])

    for n, i in enumerate(heads):
        r, lbl = rows[i], libelles[i]
        if _is_header(r, cols_titres, points):
            out[i]["role"] = "entete"
            groupe = None
            continue
        if _is_group(r) and not lignes_de[i] or (lbl and not lignes_de[i] and not TOTAL.match(lbl)):
            # un intitulé sans montant n'ouvre un groupe que s'il est imprimé au-dessus de la rangée qui le
            # suit ; sinon c'est une rangée de données sans montant (« Dépenses de personnel [1] »)
            suivante = next((x for x in heads[n + 1:] if not TOTAL.match(libelles[x])), None)
            if suivante is None or dessus(i, suivante) is not False:
                out[i]["role"] = "groupe"
                groupe = i
                continue
        if DONT.match(lbl):
            out[i]["role"] = "dont"
        elif DIFFERENCE.match(lbl):
            out[i]["role"] = "ecart"
        if TOTAL.match(lbl) or RAPPORTE.search(lbl):
            agregats.add(i)
            groupe = None
            continue  # un total n'a pas de parent : il clôt ce qui le précède, groupe compris
        parent[i] = groupe
    # parmi les rangées de détail d'un même groupe, entre deux totaux, la plus proche au-dessus de niveau
    # imprimé plus haut : code du libellé, retrait et gras de sa cellule de texte
    detail = [i for i in heads if i in parent and not out[i].get("role")]
    niv = {i: (_niveau(libelles[i])[0],) + _niveau(texte(i))[1:] for i in detail}
    codes = any(n[0] is not None for n in niv.values())
    xs = sorted({n[1] for n in niv.values() if n[1] is not None})
    rang_x = lambda x: next((n for n, v in enumerate(xs) if x is not None and abs(x - v) <= 2), 0)
    gras = len({n[2] for n in niv.values()}) > 1
    cle = lambda n: ((n[0] if n[0] is not None else 9) if codes else 0, rang_x(n[1]), n[2] if gras else 0)
    pile = []
    for i in detail:
        if pile and any(TOTAL.match(libelles[x]) for x in range(pile[-1] + 1, i)):
            pile = []
        while pile and (parent[pile[-1]] != parent[i] or cle(niv[pile[-1]]) >= cle(niv[i])):
            pile.pop()
        if pile:
            parent[i] = pile[-1]
        pile.append(i)
    # un parent imprimé vaut la somme de ses enfants : sinon (libellé en gras sous les rangées qu'il somme,
    # « Subvention de l'État »), ses rangées suivantes ne sont pas ses enfants
    enfants = {}
    for i in detail:
        if parent.get(i) in niv:
            enfants.setdefault(parent[i], []).append(i)
    for p, fils in enfants.items():
        cols = [j for j in range(nl, len(rows[p])) if value(rows[p][j], points) is not None]
        juste = [_close(sum(value(rows[f][j], points) or 0 for f in fils if j < len(rows[f])), value(rows[p][j], points), len(fils))
                 for j in cols]
        if juste and sum(juste) * 2 >= len(juste):
            agregats.add(p)
        else:
            for f in fils:
                parent[f] = parent.get(p)
    for i in range(len(rows)):
        h = tete[i] if tete[i] is not None else i
        chemin, p = [libelles[h]], parent.get(h)
        while p is not None:
            chemin.insert(0, libelles[p])
            p = parent.get(p)
        chemin = [c for c in [v[h] for v in valeurs_cles] + chemin if c]
        out[i]["chemin"] = [c for n, c in enumerate(chemin) if not n or chemin[n - 1] != c]
        if (m := CODE_LIBELLE.match(libelles[h])) and not out[i].get("role"):
            out[i]["code"] = m.group(1)
        if multi >= 2 and len(lignes_de[h]) >= 2 and i in lignes_de[h]:
            out[i]["ligne"] = 1 + lignes_de[h].index(i)
            if out[i]["ligne"] <= len(noms):
                out[i]["ligne_nom"] = noms[out[i]["ligne"] - 1]
        if h in agregats:
            out[i]["agregat"] = True
    return out


def colonnes_chemins(t):
    """Pour chaque colonne, ses libellés d'en-tête du plus général au plus précis. Une cellule d'en-tête
    fusionnée sur plusieurs colonnes (« Autorisations d'engagement » au-dessus de « Titre 2 » et « Autres
    titres ») est en tête du chemin de chacune : son cadre couvre le milieu de leurs cellules."""
    head, rows = t["en_tetes"], t["lignes"]
    width = max((len(r) for r in head + rows), default=0)
    milieux = []
    for j in range(width):
        xs = sorted((c.cadre[0] + c.cadre[2]) / 2 for r in rows + head if j < len(r)
                    for c in [r[j]] if getattr(c, "cadre", None))
        milieux.append(xs[len(xs) // 2] if xs else None)
    out = []
    for j in range(width):
        chemin = []
        for r in head:
            c = r[j] if j < len(r) else ""
            if not (c or "").strip() and milieux[j] is not None:
                c = next((r[k] for k in range(j - 1, -1, -1) if (r[k] or "").strip()
                          and getattr(r[k], "cadre", None) and r[k].cadre[0] <= milieux[j] <= r[k].cadre[2]), "")
            c = " ".join((c or "").split())
            if c and (not chemin or chemin[-1] != c):
                chemin.append(c)
        out.append(chemin)
    return out


def calculs_publies(tables, k, calc):
    """Les calculs tels que publiés : les rangs des termes (un objet pour un terme retranché, sur une cellule
    fusionnée, ou d'un autre tableau), les colonnes, celles où le contrôle a pu sommer (`verifiees` : le total
    et ses termes y sont lisibles), la lecture."""
    def terme(t):
        if t[0] != k:
            return {"tableau": tables[t[0]]["id"], "rangee": t[1]}
        if t[2:] == ("-",):
            return {"rangee": t[1], "signe": -1}
        if t[2:]:
            return {"rangee": t[1], "etendue": "large" if t[2] == "etendue-large" else "droite"}
        return t[1]
    return [{"rangee": c["rangee"], "termes": [terme(t) for t in c["termes"]], "colonnes": c["colonnes"],
             "verifiees": [j for j in c["colonnes"] if retombe(tables, k, c, j) is not None],
             "lecture": c["lecture"], **({"diviseur": c["diviseur"]} if c.get("diviseur") else {})} for c in calc]


def legende(blocks, b):
    """L'identifiant du bloc qui sert de légende au tableau `b` : un titre, ou un paragraphe court (200
    caractères au plus), imprimé juste au-dessus (moins de 40 points), sur la même page ; sinon None."""
    i = next(n for n, x in enumerate(blocks) if x is b)
    p = next((x for x in reversed(blocks[:i]) if x["type"] not in ("entete-page", "pied-page", "note")), None)
    if p is None or p.get("page") != b.get("page") or p["type"] not in ("titre", "paragraphe") or not p.get("bbox"):
        return None
    if not 0 <= b["bbox"][1] - p["bbox"][3] < 40 or (p["type"] == "paragraphe" and len(p.get("texte", "")) > 200):
        return None
    return p["id"]


ETATS = {"nc": "nc", "n.c.": "nc", "-nc": "nc", "nd": "nd", "n.d.": "nd", "-": "neant", "–": "neant", "—": "neant",
         "ε": "neant"}


def observations(t, ecarts=()):
    """Le tableau en format long : une observation par nombre de `valeurs`, et par cellule d'une colonne de
    montants qui dit qu'un nombre manque (« nc », « nd », « - », « ε » : `etat`). Chacune dit ce que mesurent
    sa rangée et sa colonne, son unité, et ce qu'en dit le contrôle `totaux-tableaux` (`ecarts` : ceux du
    tableau dans `controles.json`) : `verifie` (un total qui retombe, ou un terme d'un total qui retombe),
    `ecart-structure`, `ecart-source`, `ecart-reconnu`, ou rien si aucun total vérifiable ne la couvre."""
    lignes, valeurs, rangees_ = t["lignes"], t.get("valeurs", []), t.get("rangees", [])
    cols = t.get("colonnes_chemins", [])
    montants = {j for r in valeurs for j, v in enumerate(r) if v is not None}
    unites = [next((unit_label(x) for x in c if is_unit(x)), None) for c in cols]
    pages = [(0, t["pages"][0] if t.get("pages") else None)] + [(s.get("ligne", 0), s["page"]) for s in t.get("suite", [])]
    defauts = {(i, j): d for i, j, d in t.get("defauts", [])}
    etat_ecart = {(e["ligne"], e["colonne"]): "ecart-reconnu" if e.get("reconnu") else f"ecart-{e['cause']}"
                  for e in ecarts}
    controle = {}
    for c in t.get("calculs", []):
        termes = [x if isinstance(x, int) else x["rangee"] for x in c["termes"] if isinstance(x, int) or "tableau" not in x]
        for j in c.get("verifiees", []):
            etat = etat_ecart.get((c["rangee"], j), "verifie")
            for i in [c["rangee"]] + termes:
                if controle.get((i, j), "verifie") == "verifie":
                    controle[(i, j)] = etat
    out = []
    for i, (row, vals) in enumerate(zip(lignes, valeurs)):
        r = rangees_[i] if i < len(rangees_) else {}
        if r.get("role") in ("groupe", "entete", "suite"):
            continue
        chemin = r.get("chemin", [])
        for j, v in enumerate(vals):
            texte = (row[j] if j < len(row) else "") or ""
            etat = ETATS.get(texte.strip().lower()) if v is None and j in montants else None
            if v is None and etat is None:
                continue
            col = cols[j] if j < len(cols) else []
            out.append({"rangee": i, "colonne": j, "page": next(p for k, p in reversed(pages) if k <= i),
                        "valeur": v, "etat": etat, "texte": " ".join(texte.split()),
                        "unite": t.get("unite") or (unites[j] if j < len(unites) else None),
                        "rangee_code": r.get("code"), "rangee_libelle": chemin[-1] if chemin else None,
                        "rangee_chemin": chemin, "ligne": r.get("ligne"), "ligne_nom": r.get("ligne_nom"),
                        "colonne_libelle": col[-1] if col else None, "colonne_chemin": col,
                        "agregat": bool(r.get("agregat")), "role": r.get("role"),
                        "controle": controle.get((i, j)), "defaut": defauts.get((i, j))})
    return out