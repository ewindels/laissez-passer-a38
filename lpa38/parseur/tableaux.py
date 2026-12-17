"""Le modèle de tableau : en-têtes, valeurs, notes, unité. Indépendant de la façon dont le tableau a été repéré."""

import re

from .geometrie import mid_x, mid_y
from .modele import joindre, morceaux
from .pipeline import compte
from .texte import NUM_POINTS, VALUE, coupe, deux_montants_lus, join_lines


UNIT = re.compile(r"^\(\s*(?:montants?\s+)?en\s+[^()]{1,50}\)$", re.I)


NON_VALUES = {"nc", "nd", "ε", "-nc", "n.c.", "n.d.", "-", "–", "—"}


MAX_HEADER_ROWS = 5


IDEM = re.compile(r"^(idem|id\.)$", re.I)


# Les territoires d'outre-mer, libellés des rangées des tableaux d'application outre-mer.
TERRITOIRE = re.compile(r"^(Guadeloupe|Guyane|Martinique|(La )?R[ée]union|Mayotte|Saint-Barth[ée]lemy|Saint-Martin"
                        r"|Saint-Pierre-et-Miquelon|Wallis[- ]et[- ]Futuna|Polyn[ée]sie fran[çc]aise|Nouvelle-Cal[ée]donie"
                        r"|Terres australes)\b")
# « Février 2023 », « 2005 » : date d'une liste de publications, chaque rangée en porte une
DATE_LISTE = re.compile(r"^((janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[ûu]t|septembre|octobre|novembre"
                        r"|d[ée]cembre) )?\d{4}$", re.I)
# « Article L. 13 actuel », « Art. 21. » : intitulé d'article, en-tête d'un tableau comparatif (texte actuel, texte modifié)
INTITULE_ARTICLE = re.compile(r"^Art(icle|\.)\s", re.I)


def intitules_article(r):
    """Rangée dont chaque cellule écrite est un intitulé d'article (en-tête d'un tableau comparatif)."""
    return any(r) and all(INTITULE_ARTICLE.match(c) for c in r if c)


CODE_NIVEAU = re.compile(r"^(\d{2,3})((?:[.\-–]\d{2})*)(?=\s|$)")


def niveau(cell):
    """Le niveau imprimé d'un libellé : profondeur de son code (« 06 », « 06-83 », « 11.01 »), retrait de
    sa première ligne, gras (un libellé en gras est au-dessus d'un libellé maigre de même retrait)."""
    m = CODE_NIVEAU.match((cell or "").strip())
    ms = sorted(morceaux(cell), key=lambda l: (l["bbox"][1], l["bbox"][0]))
    return (len(re.findall(r"[.\-–]", m.group(2))) if m else None,
            round(ms[0]["bbox"][0]) if ms else None, 0 if ms and ms[0].get("bold") else 1)


def codes_programme(row, cols_titres, est_nombre):
    """« 180 | 313 | 334 | Mission » sous des colonnes « Programme » : la rangée des numéros de programme de l'en-tête."""
    codes = [j for j in range(1, len(row)) if re.fullmatch(r"[1-9]\d\d", (row[j] or "").strip())]
    if len(codes) >= 2 and all(re.search(r"(?i)programme", cols_titres[j] if j < len(cols_titres) else "") for j in codes) \
            and not any(est_nombre(row[j]) for j in range(1, len(row)) if j not in codes):
        compte("en-tete-codes-programme")
        return True
    return False


def is_unit(text):
    return bool(UNIT.match((text or "").strip()))


def unit_label(raw):
    """« (en millions d’euros) » -> « millions d’euros »."""
    return re.sub(r"^\(\s*(?:montants?\s+)?en\s+|\)$", "", raw.strip(), flags=re.I).strip()


def is_value(cell):
    c = (cell or "").strip()
    if not c:
        return False
    if c.lower() in NON_VALUES:
        return True
    # Une année seule est un libellé ; cinq chiffres ou plus sans espace, un code (numéro de mesure) :
    # en français, un montant de 10 000 ou plus s'écrit avec des espaces (ou des points, ex. 865.551.577).
    return (bool(VALUE.match(c)) or bool(NUM_POINTS.match(c))) and not re.fullmatch(r"(19|20)\d{2}|\d{5,}", c)


def is_group_row(r):
    """Rangée de regroupement : seule la première cellule est remplie (« Suppressions votées », « 1996 »)."""
    return len(r) > 1 and bool(r[0]) and not any(r[1:])


def is_continuation_row(r):
    """Fin d'une cellule commencée à la page précédente : une seule cellule remplie, pas la première,
    ou des cellules qui commencent toutes par une minuscule (« maladies « longues et coûteuses » »),
    sauf une valeur (« nc ») ou une énumération (« b) Droits simples rappelés »)."""
    filled = [c for c in r if c]
    if len(r) > 1 and not r[0] and len(filled) == 1:
        return True
    return bool(filled) and all(c[0].islower() and not is_value(c) and not re.match(r"[a-z]\)", c)
                                for c in filled)


def is_code(cell):
    """Un code seul (numéro de mesure, cinq chiffres ou plus ; rubrique « 200-11-01 ») : une donnée, jamais un libellé d'en-tête."""
    return bool(re.fullmatch(r"\d{5,}|\d{3}(-\d{2})+", (cell or "").strip()))


def header_row_count(rows):
    """Nombre de rangées d'en-tête : les premières rangées sans valeur ni code, jusqu'à une rangée de
    regroupement (sauf si elle commence par une minuscule : suite d'un libellé d'en-tête). Dans un tableau sans valeurs, une seule rangée d'en-tête, aucune si la première
    rangée porte un code (règle `code-en-premiere-rangee-sans-entete`)."""
    n, code = 0, False
    for r in rows[:MAX_HEADER_ROWS]:
        if any(is_value(c) or is_code(c) for c in r):
            code = True
            break
        if n and is_group_row(r):
            # « au journal officiel » sous « Date de publication » : suite du libellé, pas un regroupement
            if not (r[0][:1].islower() and n + 1 < len(rows) and not is_group_row(rows[n + 1])):
                break
            compte("entete-suite-minuscule")
        n += 1
    # tableau sans valeurs : seule la première rangée est un en-tête, sauf si elle porte un code
    # (numéro de mesure) : c'est une rangée de données (suite d'un tableau, liste de mesures)
    if not any(is_value(c) for r in rows for c in r):
        if code and n == 0:
            compte("code-en-premiere-rangee-sans-entete")
            return 0
        n = min(1, len(rows))
        if n and repeats_in_body(rows):
            compte("premiere-rangee-repetee-sans-entete")
            n = 0
        elif n and meme_style_que_le_corps(rows):
            compte("premiere-rangee-du-style-du-corps")
            n = 0
    return n


def _style(c):
    """Gras, italique et taille de la première ligne d'une cellule ; None sans morceaux (texte refait)."""
    ms = morceaux(c)
    return (bool(ms[0].get("bold")), bool(ms[0].get("italic")), ms[0].get("size")) if ms else None


def meme_style_que_le_corps(rows):
    """Un tableau de texte à deux colonnes sans en-tête (glossaire de sigles, liste de personnes, articles
    et leur modification) : chaque cellule de sa première rangée a le style (gras, italique, taille) de la
    majorité des cellules de sa colonne plus bas, et une longueur entre le tiers et le triple de leur
    médiane, avec des chiffres si la plupart des cellules de la colonne en ont. Un en-tête imprimé se distingue
    du corps par son style, la longueur de ses libellés (« Objet » sur des phrases) ou l'absence de chiffres."""
    body = rows[1:]
    if not body or any(len(r) != 2 for r in rows) or not all(rows[0]):
        return False
    for j in (0, 1):
        s = _style(rows[0][j])
        col = [r[j] for r in body if r[j]]
        styles = [x for c in col if (x := _style(c))]
        if s is None or not styles or 2 * styles.count(s) <= len(styles):
            return False
        mediane = sorted(len(c) for c in col)[len(col) // 2]
        if not mediane / 3 <= len(rows[0][j]) <= 3 * mediane:
            return False
        # « Moyenne » sur « 45 ans et 5 mois », « Numéro et intitulé du programme » sur « P209 – … » : un en-tête
        if not re.search(r"\d", rows[0][j]) and 2 * sum(1 for c in col if re.search(r"\d", c)) > len(col):
            return False
    return True


def repeats_in_body(rows):
    """La première rangée est une rangée de données comme les suivantes, et le tableau n'a pas d'en-tête,
    quand chacune de ses cellules, hors de la première colonne, est redite dans la même colonne plus bas
    (« NON », « Application de plein droit »), reprise juste dessous par « Idem », ou seule dans sa
    colonne (cellule fusionnée sur toutes les rangées, à côté de libellés seuls). Elle l'est aussi quand
    elle nomme un territoire d'outre-mer, comme d'autres rangées plus bas : chaque rangée est un territoire."""
    cells = [(i, c) for i, c in enumerate(rows[0]) if i and c]
    body = rows[1:]

    def at(r, i):
        return r[i] if i < len(r) else ""

    def data(i, c):
        return any(at(r, i) == c for r in body) or (body and IDEM.match(at(body[0], i)))

    # cellule fusionnée : un libellé et une seule autre cellule, puis des libellés seuls
    merged = (rows[0][0] and len(cells) == 1 and len(body) > 1
              and all(r[0] and not any(r[1:]) for r in body))
    if TERRITOIRE.match(rows[0][0] or "") and any(TERRITOIRE.match(r[0] or "") for r in body if r):
        return True
    return bool(cells) and (merged or all(data(i, c) for i, c in cells))


def merge_header(rows, width):
    """Fusionne des rangées d'en-tête colonne par colonne : un libellé par colonne."""
    return [join_lines(r[i] for r in rows if i < len(r)) for i in range(width)]


OBJECTIF_INDICATEUR = re.compile(r"^(OBJECTIF|INDICATEUR) \d+(\.\d+)?$")


_NUMERO_OBJECTIF = re.compile(r"^\d+(\.\d+)?$")


def _objectifs_quatre_colonnes(rows):
    """« INDICATEUR » | "" | « 1.1 » | intitulé (ou "" | « OBJECTIF » | « 1 » | intitulé) devient
    « INDICATEUR 1.1 » | intitulé ; une rangée à une seule cellule remplie, en colonne 0 ou 3, devient
    "" | suite. Renvoie None si le tableau n'a pas cette forme."""
    if not rows or any(len(r) != 4 for r in rows):
        return None
    out = []
    for a, b, n, t in rows:
        label = f"{a or b} {n}"
        if bool(a) != bool(b) and _NUMERO_OBJECTIF.match(n) and OBJECTIF_INDICATEUR.match(label):
            out.append([label, t])
        elif sum(1 for c in (a, b, n, t) if c) == 1 and (a or t) and out:
            out.append(["", a or t])
        else:
            return None
    return out


def objectives_rows(rows):
    """Récapitulatif des objectifs et indicateurs (« OBJECTIF n » / « INDICATEUR n.n » | intitulé) :
    la suite d'un intitulé sur deux lignes, lue comme une rangée à première colonne vide, rejoint
    l'intitulé de la rangée numérotée qui la précède. Renvoie None si le tableau n'a pas cette forme.
    La forme à quatre colonnes des éditions anciennes (« INDICATEUR » | « OBJECTIF » | numéro | intitulé,
    suite d'intitulé seule en colonne 0 ou 3) est d'abord ramenée à ces deux colonnes."""
    rows = _objectifs_quatre_colonnes(rows) or rows
    if not rows or any(len(r) != 2 for r in rows) or not OBJECTIF_INDICATEUR.match(rows[0][0]):
        return None
    if not all(OBJECTIF_INDICATEUR.match(r[0]) or not r[0] for r in rows):
        return None
    return recolle_intitules(rows, colonne=1, sure=True)


UN_NOMBRE = re.compile(r"\d,\d|\d[ \u00a0\u202f]\d{3}\b")  # décimale ou milliers : une rangée lue en une cellule


def _montant(c, k):
    c = (c or "").strip()
    return bool(VALUE.match(c)) and not (k == 0 and re.fullmatch(r"\d{1,6}", c))  # « 05 », « 120114 » en tête : un code


def _ecrites(r):
    return [j for j, c in enumerate(r) if (c or "").strip()]


def recolle_intitules(rows, colonne=None, sure=False):
    """Intitulé imprimé sur plusieurs lignes, dont la suite est lue comme une rangée de plus : une rangée
    dont une seule cellule est écrite rejoint la cellule du dessus si elle est dans la colonne d'intitulé
    (`colonne`, sinon une colonne de texte qu'aucun montant ne précède dans la rangée du dessus ; un code
    « 05 » ou « 120114 » en première colonne n'est pas un montant) et la continue (`coupe` : minuscule après un fragment
    sans ponctuation, ni « dont … » ni « b. … » ; et sans montant `UN_NOMBRE`) ; avec `sure`, la forme du tableau
    suffit. Un intitulé recollé resté seul sur sa rangée, que la rangée suivante (à montants) continue,
    descend sur celle-ci : les montants étaient sur sa dernière ligne."""
    out, recollee = [], False
    deux_lignes = set()
    if colonne is None and not sure:
        for r in rows:
            e = _ecrites(r)
            if e and any(_montant(r[k], k) for k in e):
                for j in range(e[0]):
                    deux_lignes.add(j)
    for r in rows:
        r, p = list(r), out[-1] if out else None
        e = _ecrites(r)
        if p and len(e) == 1 and (j := e[0]) < len(p) and (sure or (p[j] or "").strip()) and (
                j == colonne if colonne is not None else not any(_montant(c, k) for k, c in enumerate(p[:j + 1]))) \
                and (sure or (coupe(p[j], r[j]) and not UN_NOMBRE.search(r[j]))):
            p[j], recollee = joindre((p[j], r[j]), join_lines([p[j], r[j]])), True
            compte("intitule-objectif-indicateur-recolle" if sure else "intitule-recolle")
            continue
        if p and colonne is None and not sure and len(e) >= 2 and (j := e[0]) in deux_lignes and j < len(p) \
                and (p[j] or "").strip() and not any(_montant(c, k) for k, c in enumerate(p[:j + 1])) \
                and any(_montant(c, k) for k, c in enumerate(p[j + 1:], j + 1)) \
                and any(_montant(c, k) for k, c in enumerate(r[j + 1:], j + 1)) \
                and not _montant(r[j], j) and coupe(p[j], r[j]) and not UN_NOMBRE.search(r[j]):
            p[j] = joindre((p[j], r[j]), join_lines([p[j], r[j]]))
            r[j] = ""
            compte("intitule-recolle-avec-montants")
        if recollee and len(e) > 1 and _ecrites(p) == [e[0]] and coupe(p[j := e[0]], r[j]):
            r[j] = joindre((p[j], r[j]), join_lines([p[j], r[j]]))
            out.pop()
            compte("intitule-recolle-sur-montants")
        out.append(r)
        recollee = False
    return out


TETE_MONTANT = re.compile(r"-?[1-9]\d?|-?[1-9]\d{0,2}(?: \d{3})+")  # « 450 » au-dessus de « 200 » : deux montants
FIN_MONTANT = re.compile(r"\d{3}(?:,\d+)?(?: ?€)?")


def _suite_libelle(t):
    """« MEN », « salarié », « et + » ; pas « Fonds propres », « PLAI hébergement », « A » : une autre rangée."""
    return len(t) >= 2 and (t[0].islower() or len(t.split()) <= 2 and (t.isupper() or not t[0].isupper()))


def recolle_montants_centres(rows):
    """Rangée centrée verticalement autour d'un montant coupé sur trois lignes : la première porte le libellé
    et le début des montants (« 1 364 230 »), la deuxième les cellules d'une ligne, la troisième la fin des
    montants (un groupe de trois chiffres, « 093 ») et la suite du libellé (`_suite_libelle`). Recollées en une
    rangée quand la deuxième n'écrit que là où les deux autres sont vides, sauf un code de niveau en
    première colonne (« OB »), mis devant le libellé."""
    out, i = [], 0
    while i < len(rows):
        a, b, c = (list(rows[i:i + 3]) + [None, None])[:3]
        code = c is not None and re.fullmatch(r"[A-Z]{2,6}", (b[0] or "").strip())  # « OB », « ACT » : colonne Niveau fondue
        if c is not None and len(a) == len(b) == len(c) and (a[0] or "").strip() and (code or not (b[0] or "").strip()) \
                and _ecrites(b) and not any((a[j] or "").strip() or (c[j] or "").strip() for j in _ecrites(b) if j or not code):
            paires = [(a[j] or "").strip() and (TETE_MONTANT.fullmatch(a[j].strip()) and FIN_MONTANT.fullmatch(c[j].strip())
                      or j == 0 and not is_value(a[j]) and not is_value(c[j]) and _suite_libelle(c[j].strip()))
                      for j in _ecrites(c)]
            if paires and all(paires) and any(j > 0 for j in _ecrites(c)):
                ordre = lambda j: (b[j], a[j], c[j]) if j == 0 and code else (a[j], b[j], c[j])
                out.append([joindre([x for x in ordre(j) if (x or "").strip()],
                                    " ".join(x.strip() for x in ordre(j) if (x or "").strip()))
                            for j in range(len(a))])
                compte("montant-centre-sur-trois-rangees")
                i += 3
                continue
        out.append(rows[i])
        i += 1
    return out


def liste_datee(rows):
    """Liste de publications : la première rangée commence par une date (« Février 2023 », « 2005 »), comme
    au moins les deux tiers des rangées suivantes (les autres : suite d'un titre, date coupée)."""
    firsts = [r[0] for r in rows[1:] if r and r[0]]
    return (bool(rows[0]) and bool(DATE_LISTE.match(rows[0][0] or "")) and len(firsts) >= 2
            and 3 * sum(1 for c in firsts if DATE_LISTE.match(c)) >= 2 * len(firsts))


def make_table(rows, header_rows=None):
    """`header_rows` impose le nombre de rangées d'en-tête quand la mise en page le dit (bandeau de fond)."""
    rows = [r for r in rows if any(r)]
    if (objectifs := objectives_rows(rows)) is not None:
        rows, header_rows = objectifs, 0
    unit = None
    # première rangée qui n'est que l'unité, dans une cellule ou coupée sur plusieurs (« (en » | « milliers d'euros) »)
    if rows and is_unit(" ".join(c for c in rows[0] if c)):
        unit = " ".join(c for c in rows[0] if c)
        if sum(1 for c in rows[0] if c) > 1:
            compte("unite-coupee-en-cellules")
        rows = rows[1:]
    width = max((len(r) for r in rows), default=0)
    n = header_row_count(rows) if header_rows is None else min(header_rows, len(rows))
    if n and liste_datee(rows):
        compte("liste-datee-sans-entete")
        n = 0
    head, body = rows[:n], recolle_intitules(recolle_montants_centres(rows[n:]))
    t = {"titre": None, "unite": unit_label(unit) if unit else None, "unite_brut": unit,
         "colonnes": merge_header(head, width) if head else [], "en_tetes": head, "lignes": body}
    set_notes(t)
    return t


TABLE_NOTE = re.compile(r"^(\*|\(\d+\)|\d+\s|Source|Note|Lecture|Champ)", re.I)


def set_notes(t):
    """Sépare les notes du tableau : une rangée à une seule cellule qui commence par « * », « Source »,
    « Note »… est une note du tableau, pas un groupe : elle sort des lignes et va dans `notes`, si aucune
    rangée de montants ne la suit."""
    keep = []
    rows = t["lignes"]
    # une rangée suivie de montants est un intitulé numéroté (« 1 Droits simples rappelés : »), pas une note
    last = max((i for i, r in enumerate(rows) if any(is_value(c) for c in r[1:])), default=-1)
    for i, r in enumerate(rows):
        if is_group_row(r) and TABLE_NOTE.match(r[0]) and i > last:
            t.setdefault("notes", []).append(r[0])
        else:
            keep.append(r)
    t["lignes"] = keep


def _deux_montants_horizontaux(c, ms):
    """Vrai si deux morceaux chiffrés de la cellule sont imprimés côte à côte sur une même ligne,
    séparés par un blanc trop large pour une espace de millier (deux colonnes lues en une)."""
    n_c = len(re.sub(r"\s+", "", c))
    vals = sorted((m for m in ms if is_value(m["text"])), key=lambda m: (round(m["bbox"][1] / 3), m["bbox"][0]))
    for a, b in zip(vals, vals[1:]):
        if abs(a["bbox"][1] - b["bbox"][1]) <= 2:
            size = a.get("size") or (a["bbox"][3] - a["bbox"][1])
            ta, tb = " ".join(a["text"].split()), " ".join(b["text"].split())
            if (b["bbox"][0] - a["bbox"][2] >= max(6.0, 1.2 * size)
                    and ta in c and tb in c and n_c >= len(re.sub(r"\s+", "", ta + tb))):
                return True
    return False


def defauts_grille(rows, rect, body_lines):
    """Ce que les morceaux des cellules disent de l'extraction, compté sans rien changer :
    - `invariant-ligne-non-lue` : une ligne du PDF dans le cadre du tableau n'est dans aucune cellule ;
    - `invariant-cellule-sans-morceaux` : une cellule remplie ne dit pas de quelles lignes elle vient ;
    - `invariant-texte-hors-morceaux` : le texte d'une cellule n'est pas fait de ses morceaux (texte
      PyMuPDF coupé entre deux cellules, ou pris ailleurs) ;
    - `invariant-deux-montants` : une cellule porte deux montants imprimés à deux hauteurs (deux rangées lues en une) ;
    - `invariant-deux-montants-groupes` : deux montants côte à côte, dans une seule ligne du PDF, lus comme un seul
      nombre (`deux_montants_lus`) ;
    - `invariant-hors-colonne` : un montant imprimé hors de l'alignement des autres montants de sa colonne
      (au moins trois), sans les recouvrir ; deux montants dans une cellule restent `deux-montants`.
    Une cellule en défaut le porte (`defaut`) : le contrôle `totaux-tableaux` en tire la cause d'un écart."""
    x0, y0, x1, y1 = rect
    cells = [c for r in rows for c in r if c]
    lues = {id(m.get("ligne", m)) for c in cells for m in morceaux(c)}
    compte("invariant-ligne-non-lue", sum(1 for l in body_lines if x0 <= mid_x(l) <= x1 and y0 <= mid_y(l) <= y1
                                         and l["text"].strip() and id(l) not in lues))
    compte("invariant-cellule-sans-morceaux", sum(1 for c in cells if not morceaux(c)))
    chars = lambda t: sorted(ch for ch in t if not ch.isspace())
    compte("invariant-texte-hors-morceaux", sum(
        1 for c in cells if morceaux(c) and chars(c) != chars("".join(m["text"] for m in morceaux(c)))))
    for c in cells:
        ms = morceaux(c)
        if len({round(m["bbox"][1]) for m in ms if is_value(m["text"])}) >= 2:
            c.defaut = "deux-montants"
            compte("invariant-deux-montants")
        elif _deux_montants_horizontaux(c, ms):
            c.defaut = "deux-montants"
            c.cote_a_cote = True
            compte("invariant-deux-montants-groupes")
        elif ms and deux_montants_lus(c):
            c.defaut = "deux-montants"
            compte("invariant-deux-montants-groupes")
    for j in range(max((len(r) for r in rows), default=0)):
        xs = [(c, (min(m["bbox"][0] for m in morceaux(c)), max(m["bbox"][2] for m in morceaux(c))))
              for c in (r[j] for r in rows if j < len(r)) if c and is_value(c) and morceaux(c)]
        if len(xs) >= 3:
            a, b = sorted(x[0] for _, x in xs)[len(xs) // 2], sorted(x[1] for _, x in xs)[len(xs) // 2]
            for c, (x0_, x1_) in xs:
                if (x1_ < a - 1 or x0_ > b + 1) and getattr(c, "defaut", None) != "deux-montants":
                    c.defaut = "hors-colonne"
                    compte("invariant-hors-colonne")


def attach_units(body):
    """Rattache un paragraphe « (en millions d’euros) » au tableau qu'il précède sur la page."""
    out = []
    for i, b in enumerate(body):
        if b["type"] == "paragraphe" and is_unit(b["texte"]):
            nxt = next((x for x in body[i + 1:] if x["type"] != "note"), None)
            if nxt and nxt["type"] == "tableau" and 0 <= nxt["bbox"][1] - b["bbox"][3] < 30 \
                    and not nxt["tableau"]["unite_brut"]:
                set_unit(nxt, b)
                compte("unite-rattachee")
                continue
        out.append(b)
    return out


def set_unit(table_block, unit_block):
    t = table_block["tableau"]
    t["unite_brut"] = unit_block["texte"]
    t["unite"] = unit_label(unit_block["texte"])
    table_block["unite_bbox"] = {"page": unit_block.get("page"), "bbox": unit_block["bbox"]}
