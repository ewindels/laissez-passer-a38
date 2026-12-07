"""Texte : normalisation, assemblage de lignes, marques de mise en forme (gras, italique, exposant)."""

import re
import unicodedata


TERMINAL = tuple(".:;!?»)…")
FIN_FRAGMENT = re.compile(r"[.!?:;…»)\]]\s*$")
SOUS_LIGNE = re.compile(r"dont\b|[a-z][.)](\s|$)")  # sous-ligne « dont … » ou énumération « b. … », « e) … »


def coupe(a, b):
    """Deux fragments de texte où l'on lit une phrase coupée : le premier finit sans ponctuation et le
    second commence par une minuscule, sans être une sous-ligne « dont … » ni une énumération « b. … »."""
    a, b = (a or "").strip(), (b or "").strip()
    return bool(a and b and b[0].islower() and not FIN_FRAGMENT.search(a) and not SOUS_LIGNE.match(b))


def norm(s):
    """Texte normalisé pour comparer deux libellés (casse, accents, espaces, ponctuation)."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def norm_libelle(s):
    """Minuscules, espaces compactés, accents et apostrophe courbe ramenés (ponctuation conservée)."""
    s = " ".join((s or "").split()).lower()
    for a, b in (("é", "e"), ("è", "e"), ("ê", "e"), ("ë", "e"), ("à", "a"), ("â", "a"), ("î", "i"),
                 ("ï", "i"), ("ô", "o"), ("ù", "u"), ("û", "u"), ("ç", "c"), ("’", "'"), ("œ", "oe")):
        s = s.replace(a, b)
    return s


def slug(s):
    """Forme de clé d'un libellé : sans accents, ni casse, ni ponctuation, ni marque d'appel (« * »)."""
    s = (s or "").replace("œ", "oe").replace("Œ", "Oe").replace("’", "'")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def norm_text(s):
    """Forme comparable d'un intitulé : seule la typographie s'efface (casse, accent d'une majuscule,
    apostrophes, « oe », ponctuation, espaces, « euros »). Une lettre ou un accent de minuscule qui
    diffère reste un écart : c'est de l'orthographe, une faute à corriger quand l'autre édition
    prouve la bonne forme (docs/format.md, section 11)."""
    s = (s or "").replace("œ", "oe").replace("Œ", "Oe").replace("’", "'")
    s = "".join(unicodedata.normalize("NFD", c)[0] if c.isupper() else c for c in s).lower()
    s = re.sub(r"\beuros?\b", "€", s)
    s = re.sub(r"[^\w€%¿]+", " ", s)
    return " ".join(s.split())


NUM_FR = re.compile(r"^[-−–+]?\s?\d{1,3}(?:[ \u00a0\u202f]\d{3})*(?:,\d+)?$|^[-−–+]?\d+(?:,\d+)?$")
NUM_POINTS = re.compile(r"^[-−–+]?\s?\d{1,3}(?:\.\d{3}){2,}$")  # milliers séparés par des points
NUM_POINT = re.compile(r"^[-−–+]?\s?[1-9]\d{0,2}\.\d{3}$")  # « 340.289 » : milliers ou décimale, selon le tableau
NUM_DOT_DEC = re.compile(r"^[-−–+]?\s?\d+\.\d{1,2}$")  # « 12.5 » : décimale avec point
VALUE = re.compile(r"^[-+–]?\s*(\d{1,3}(?:[ \u202f\xa0]\d{3})+|\d+)(?:[,.]\d+)?\s*(%|M€|Md€|€)?$")
UN_MONTANT = re.compile(r"[+-]?\d{1,3}(?:[ \u00a0\u202f]\d{3})*")


def parse_nombre(cell, points=False, point_decimal=False):
    """Nombre français lu dans une cellule (« 1 289 », « -0,5 », « 9.228.962.631 »), ou None.
    Avec `points` (tableau à milliers séparés par des points), « 340.289 » vaut 340 289.
    Avec `point_decimal`, un point suivi d'un ou deux chiffres (« 12.5 ») vaut une décimale."""
    c = (cell or "").strip()
    if NUM_POINTS.match(c) or (points and NUM_POINT.match(c)):
        c = c.replace(".", "")
    elif point_decimal and NUM_DOT_DEC.match(c):
        pass
    elif not NUM_FR.match(c):
        return None
    c = c.replace("−", "-").replace("–", "-")
    return float(re.sub(r"[\s\u00a0\u202f]", "", c).replace(",", "."))


def deux_montants_lus(cell, colles=False):
    """Deux montants côte à côte lus comme un seul nombre (« 622 723 215 676 589 340 ») : cinq groupes de chiffres
    séparés par des espaces ou plus, quand aucun montant des documents n'atteint 10^12. Avec `colles=True`,
    reconnaît aussi deux montants juxtaposés qui ne forment pas un seul nombre (« 0 3 088 167 542 »)."""
    m = VALUE.match((cell or "").strip())
    if m and len(re.split(r"[ \u202f\xa0]", m.group(1))) >= 5:
        return True
    if colles:
        s = " ".join((cell or "").split())
        if s and not UN_MONTANT.fullmatch(s):
            a, _, b = s.partition(" ")
            return bool(UN_MONTANT.fullmatch(a) and UN_MONTANT.fullmatch(b))
    return False


def etat_cellule(raw):
    """État d'une cellule non chiffrée : `epsilon`, `non-chiffre`, `non-disponible`, `sans-objet` ou `autre`."""
    r = (raw or "").replace("\u202f", " ").replace("\xa0", " ").strip()
    low = r.lower()
    if r in ("ε", "-ε", "đ"):
        return "epsilon"
    if low in ("nc", "-nc", "n.c."):
        return "non-chiffre"
    if low in ("nd", "n.d.", "-nd"):
        return "non-disponible"
    if r in ("-", "–", "—", "_", ""):
        return "sans-objet"
    return "autre"


ADVERBES_LATINS = (
    r"bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies|"
    r"undecies|duodecies|terdecies|quaterdecies|quindecies|sexdecies|septdecies|octodecies|novodecies|"
    r"vicies|unvicies|duovicies|tervicies|quatervicies|quinvicies|sexvicies|septvicies|octovicies|novovicies|tricies"
)
ADVERBE_LATIN_RE = re.compile(rf"^(?:{ADVERBES_LATINS})$", re.I)


def norm_cgi(s):
    """Forme normalisée d'un numéro d'article CGI / code des douanes (« 244 quater B » → « 244-quater-B »)."""
    s = re.sub(r"\s+", "-", re.sub(r"\s*-\s*", "-", s.strip()))
    return "-".join(t.lower() if ADVERBE_LATIN_RE.fullmatch(t) else t for t in s.split("-"))


def norm_cibs(s):
    """Forme normalisée d'un numéro d'article CIBS (« L. 312-48 » → « L.-312-48 »)."""
    return re.sub(r"\s+", "-", re.sub(r"^L\.?\s*", "L.-", s.strip()))


def squash(s):
    return " ".join((s or "").split())  # split() coupe aussi aux espaces insécables


MARK_KEYS = (("b", "gras"), ("i", "italique"), ("sup", "exposant"))


def _line_chars(ln):
    chars = []
    for s in ln["spans"]:
        st = (s["b"], s["i"], s["sup"])
        chars.extend((c, st) for c in s["t"])
    while chars and chars[0][0].isspace():
        chars.pop(0)
    while chars and chars[-1][0].isspace():
        chars.pop()
    return chars


def join_rich(lines, with_marks=True):
    """Assemble des lignes en un texte, avec les marques de mise en forme (gras, italique, exposant)."""
    out = []
    for ln in lines:
        ch = _line_chars(ln)
        if not ch:
            continue
        if out:
            if not (out[-1][0] == "-" and (len(out) < 2 or out[-2][0] != " ")):
                same = out[-1][1] if out[-1][1] == ch[0][1] else (False, False, False)
                out.append((" ", same))
        out.extend(ch)
    text = "".join(c for c, _ in out)
    if not with_marks:
        return text, []
    marks = []
    for idx, (_, name) in enumerate(MARK_KEYS):
        start = None
        for pos, (c, st) in enumerate(out + [("", (False, False, False))]):
            if st[idx] and start is None:
                start = pos
            elif not st[idx] and start is not None:
                a, b = start, pos
                while a < b and text[a].isspace():
                    a += 1
                while b > a and text[b - 1].isspace():
                    b -= 1
                if b > a:
                    marks.append({"type": name, "debut": a, "fin": b})
                start = None
    marks.sort(key=lambda m: (m["debut"], m["type"]))
    return text, marks


def join_lines(texts):
    out = ""
    for t in texts:
        t = t.strip()
        if not t:
            continue
        if not out:
            out = t
        elif out.endswith("-") and not out.endswith(" -"):
            out += t
        else:
            out += " " + t
    return out


def union(bboxes):
    return [round(min(b[0] for b in bboxes), 1), round(min(b[1] for b in bboxes), 1),
            round(max(b[2] for b in bboxes), 1), round(max(b[3] for b in bboxes), 1)]


def clean_cell(c):
    """Une cellule sur une ligne. Comme `join_lines`, une coupure après un tiret collé au mot ne laisse pas
    d'espace (« 2020-\n317 » donne « 2020-317 »)."""
    c = re.sub(r"(?<=\S)-[ \t]*\n\s*", "-", c or "")
    return re.sub(r"\s+", " ", c.replace("\n", " ")).strip()
