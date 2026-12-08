"""La structure logique des tableaux : valeurs, hiérarchie des rangées et colonnes, légende et observations.

Les formules de totaux (`calculs`, `somme`, `retombe`) vivent dans `totaux.py`.
"""

import functools
import re

from .parseur.modele import morceaux
from .parseur.pipeline import compte
from .parseur.tableaux import is_unit, unit_label
from .parseur.texte import NUM_FR as NUM, NUM_POINT, NUM_POINTS, join_lines, parse_nombre

DECIMALE = re.compile(r"^[-−–+]?\s?(?:0\.\d+|\d+\.\d{1,2}|\d+\.\d{4,}|\d[\d   ]*,\d+\s*%?)$")  # « 0.644 », « +66,7 »
MONNAIE = re.compile(r"(?i)\beuros?\b|€")
ZERO_LIKE = {"", "-", "–", "ε", "Aucun", "Aucune"}  # « Aucun » plafond : rien à sommer
TOTAL = re.compile(r"(?i)^(sous(?:\s*[-–—]\s*|\s+)|s/)?tota(l|ux)")
LEGENDE = re.compile(r"(?i)pr[ée]vision|consommation")  # la légende des lignes, redite en haut de page
DONT = re.compile(r"(?i)^(?:[-–—•(]\s*)?dont\b")
DASH_SUB = re.compile(r"^[-–—•]\s*\S")
ANNEE = re.compile(r"^(?:19|20)\d\d$")
CODE_HEADER = re.compile(r"(?i)^num[ée]ro")
ANNEE_ESP = re.compile(r"^2[   ]0[0-3]\d$")
DIFFERENCE = re.compile(r"(?i)^[ée]carts?\s*[:(]")  # rangée de différence (« Écart (d-c) ») : ni un total, ni un terme
RAPPORTE = re.compile(r"(?i)\bconstat[ée]e?s?\b")  # « Total dépense constatée INDI » : un chiffre rapporté, pas une somme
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
    return parse_nombre(cell, points=points)


_POINTS = None  # {id(tableau): milliers_points(tableau)}, le temps d'un appel de `points_memorises`


def points_memorises(fn):
    """`fn` ne relit qu'une fois chaque tableau pour `milliers_points` : `totaux.retombe` le demande pour chaque
    terme de chaque somme essayée (118 000 fois pour les 975 tableaux d'un RAP). Rien ne change les cellules
    pendant `fn` ; un appel imbriqué partage la mémoire."""
    @functools.wraps(fn)
    def appel(*a, **k):
        global _POINTS
        if _POINTS is not None:
            return fn(*a, **k)
        _POINTS = {}
        try:
            return fn(*a, **k)
        finally:
            _POINTS = None
    return appel


def milliers_points(t):
    """Vrai si le tableau `t` sépare les milliers par des points, ce qui tranche « 340.289 » (340 289, et non
    340,289) : l'une de ses cellules imprime plusieurs groupes (« 9.228.962.631 »), ou son unité est une somme
    d'argent (« millions d'euros », « M € ») ; et aucune n'imprime de décimale (« 0.644 », « 12.5 », « +66,7 ») :
    un tableau qui en imprime peut aussi écrire « 5.283 » pour 5,283 millions (RAP 2006 Recherche, à côté de
    « 5.550.000 »). Sinon un seul groupe après le point n'est pas lu."""
    if _POINTS is not None and id(t) in _POINTS:
        return _POINTS[id(t)]
    cells = [(c or "").strip() for r in t.get("lignes") or [] for c in r]
    oui = not any(DECIMALE.match(c) for c in cells) and \
        (any(NUM_POINTS.match(c) for c in cells) or bool(MONNAIE.search(t.get("unite") or "")))
    if _POINTS is not None:
        _POINTS[id(t)] = oui
    return oui


def table_values(t):
    """`valeurs` d'un tableau : la valeur numérique de chaque cellule, ou None.

    Une cellule est un nombre si elle n'est faite que d'un nombre (« 1 289 », « 6589 », « -0,5 »).
    Un code (colonne « Numéro… », ou nombre à zéro de tête comme « 040101 ») n'est pas un nombre :
    il garde son zéro dans `lignes`. « nc », « ε », « - », un pourcentage, du texte : None. Un seul groupe
    après un point (« 340.289 ») n'est lu en milliers que si le tableau sépare ainsi les milliers
    (`milliers_points`).
    """
    code_cols = {j for j, c in enumerate(t.get("colonnes") or []) if CODE_HEADER.match(c or "")}
    points = milliers_points(t)
    out = []
    for r in t["lignes"]:
        row = []
        for j, c in enumerate(r):
            s = (c or "").strip()
            if j in code_cols or re.match(r"^0\d", s):
                row.append(None)
                continue
            v = value(s, points)
            if points and v is not None and NUM_POINT.match(s):
                compte("milliers-points-du-tableau")
            row.append(int(v) if v is not None and v.is_integer() and "," not in s else v)
        out.append(row)
    return out


def lisible(cell, points=False):
    """Une cellule qui compte dans une somme : un nombre, ou un zéro écrit autrement (« - », « Aucun »)."""
    return value(cell, points) is not None or (cell or "").strip() in ZERO_LIKE


def row_label(row):
    return next((c for c in row if c and c.strip()), "").strip()


def is_group(row):
    return len(row) > 1 and bool(row[0]) and not any(row[1:])


def has_text(cell, points=False):
    c = (cell or "").strip()
    return bool(c) and c not in ZERO_LIKE and value(c, points) is None


def is_header(row, cols_titres=(), points=False):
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


def close(a, b, n):
    return abs(a - b) <= max(1.0, 0.5 * n)


def niveau(cell):
    """Le niveau imprimé d'un libellé : profondeur de son code (« 06 », « 06-83 », « 11.01 »), retrait de
    sa première ligne, gras (un libellé en gras est au-dessus d'un libellé maigre de même retrait)."""
    m = CODE_NIVEAU.match((cell or "").strip())
    ms = sorted(morceaux(cell), key=lambda l: (l["bbox"][1], l["bbox"][0]))
    return (len(re.findall(r"[.\-–]", m.group(2))) if m else None,
            round(ms[0]["bbox"][0]) if ms else None, 0 if ms and ms[0].get("bold") else 1)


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
    la rangée de niveau imprimé plus haut (code, retrait, gras : `niveau`) qui précède."""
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
        total_multi = TOTAL.match(libelles[h]) and not lbl \
            and not any(has_text(c, points) and not (c or "").strip().endswith("%") for c in r[nl:]) \
            and sum(1 for x in range(h) if tete[x] != x and chiffre[x] and out[x].get("role") != "suite") >= 2 if h is not None else False
        if has and h is not None and prev_has and libelles[h] and (not TOTAL.match(libelles[h]) or total_multi) \
                and (not lbl or lbl[:1].islower() or lbl[:1] in SUITE
                     or (codee and sum(1 for x in tete if x == h) == 1 and CODE_LIBELLE.match(libelles[h])
                         and not CODE_LIBELLE.match(lbl) and not TOTAL.match(lbl)
                         and not re.search(r"\d[  ]\d{3}\b", lbl))) \
                and not DONT.match(lbl) and sum(1 for x in tete if x == h) < 4:
            tete[i] = h
            if lbl:
                libelles[h] = join_lines([libelles[h], lbl])
            continue
        if has and not lbl and h is not None and not prev_has and h == i - 1 and libelles[h] \
                and not TOTAL.match(libelles[h]) and not DONT.match(libelles[h]) and not is_header(rows[h], cols_titres, points):
            tete[i] = h  # montants centrés sur un libellé imprimé sur deux lignes, au-dessus et au-dessous
            continue
        dessus_h = tete[i - 1] if i and tete[i - 1] is not None else i - 1
        if not has and i and lbl and libelles[dessus_h] and (
                lbl[:1].islower() or lbl[:1] in SUITE
                or (codee and CODE_LIBELLE.match(libelles[dessus_h]) and not CODE_LIBELLE.match(lbl)
                    and not TOTAL.match(lbl) and not DASH_SUB.match(lbl) and not DONT.match(lbl)
                    and not LEGENDE.match(lbl) and not is_header(r, cols_titres, points))):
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
    texte = lambda i: next((c for j, c in enumerate(rows[i][:nl]) if j not in cles and has_text(c, points)), "")

    def dessus(a, b):
        """Le libellé de la rangée a est imprimé au-dessus de celui de b (code moins profond, moins en retrait,
        ou en gras sur un libellé maigre) ; None si les cellules ne le disent pas (pas de morceaux)."""
        na, nb = (niveau(libelles[a])[0],) + niveau(texte(a))[1:], (niveau(libelles[b])[0],) + niveau(texte(b))[1:]
        if na[0] is not None and nb[0] is not None and na[0] != nb[0]:
            return na[0] < nb[0]
        if na[1] is None or nb[1] is None:
            return None
        return na[1] < nb[1] - 2 or (abs(na[1] - nb[1]) <= 2 and na[2] < nb[2])

    for n, i in enumerate(heads):
        r, lbl = rows[i], libelles[i]
        if is_header(r, cols_titres, points):
            out[i]["role"] = "entete"
            groupe = None
            continue
        if is_group(r) and not lignes_de[i] or (lbl and not lignes_de[i] and not TOTAL.match(lbl)):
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
    niv = {i: (niveau(libelles[i])[0],) + niveau(texte(i))[1:] for i in detail}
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
        juste = [close(sum(value(rows[f][j], points) or 0 for f in fils if j < len(rows[f])), value(rows[p][j], points), len(fils))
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
                c = next((r[k] for k in range(min(j, len(r)) - 1, -1, -1) if (r[k] or "").strip()
                          and getattr(r[k], "cadre", None) and r[k].cadre[0] <= milieux[j] <= r[k].cadre[2]), "")
            c = " ".join((c or "").split())
            if c and (not chemin or chemin[-1] != c):
                chemin.append(c)
        out.append(chemin)
    return out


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