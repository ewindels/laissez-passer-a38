"""Styles de titres : taille du corps, tailles et niveaux des titres, mesurés sur tout le document."""

import collections
import re

from .geometrie import centre_in
from .profil import actif
from .zones import zone


MAX_HEADING_CHARS = 300


MAX_HEADING_LINES = 3
# Un titre plus long, si toutes ses lignes sont au-dessus de la taille du corps et la première en gras (`block_items`).
MAX_LONG_HEADING_LINES = 6
MAX_LONG_HEADING_CHARS = 450


def rows(lines):
    """Nombre de lignes visuelles : PyMuPDF coupe parfois une ligne en plusieurs (« 3.3 », puis le libellé,
    puis sa fin soulignée à part) à la même hauteur."""
    tops = sorted(l["bbox"][1] for l in lines)
    return sum(1 for i, y in enumerate(tops) if i == 0 or y - tops[i - 1] > 2)


# Numéro d'intertitre à trois rangs ou plus : « 4.1.2 », « 1.2.1. »
# (la majuscule peut suivre le numéro sans espace : « 4.1.1.1.Modernisation »)
SUBSECTION_NUMBER = re.compile(r"^\d{1,2}(\.\d{1,2}){2,}\.?(\s|(?=[A-ZÀÂÇÉÈÊÎÔÛ]))")
# Numéro d'intertitre à deux rangs ou plus : « 1.1. Assiette », « 1.1 Situation »
SECTION_RANKS = re.compile(r"^\d{1,2}(\.\d{1,2})+\.?(\s|(?=[A-ZÀÂÇÉÈÊÎÔÛ]))")
# Numéro d'intertitre à deux rangs ou plus, suivi d'une majuscule : « 6.2 Le cas échéant… »
SECTION_NUMBER = re.compile(r"^\d{1,2}(\.\d{1,2})+\.?\s*[A-ZÀÂÇÉÈÊÎÔÛ]")


class HeadingStyles:
    """Reconnaît les titres et leur niveau.

    Une ligne a un style de titre si elle est plus grande que le corps de texte, ou
    à taille égale mais en gras ou en couleur. Un bloc n'est un titre que si
    toutes ses lignes ont un style de titre et qu'il est court : une phrase en
    gras au milieu d'un paragraphe reste dans le paragraphe.
    Le niveau dépend de la taille : la plus grande taille de titre est le niveau 1.
    """

    def __init__(self, body, sizes, others=()):
        self.body = body
        self.others = others  # autres tailles de corps, plus petites (`heading_styles`)
        self.sizes = sizes  # tailles de titres, de la plus grande à la plus petite

    def is_heading_line(self, ln):
        if ln["size"] >= self.body + 0.7:
            return True
        return ln["size"] >= min((self.body, *self.others)) - 0.05 and (ln["bold"] or ln["colored"])

    def level(self, ln):
        if not self.is_heading_line(ln):
            return None
        for i, s in enumerate(self.sizes):
            if ln["size"] >= s - 0.05:
                return i + 1
        return len(self.sizes) or 1

    def minor_level(self, lines):
        """Niveau d'un intertitre au corps du texte, sans gras ni couleur, sous les titres repérés
        par leur taille : toutes ses lignes soulignées (« 1.1 Situation actuelle »), un niveau sous le
        plus petit titre ; ou numéroté, sur deux rangs ou plus en italique (« 1.1. Assiette »), sur trois
        rangs ou plus en romain sans ponctuation finale (« 4.1.2 Coûts et bénéfices »), un niveau sous lui par rang au-delà du premier.
        Les lignes se comptent à l'œil (`rows`). None sinon."""
        if rows(lines) > MAX_HEADING_LINES or any(min(abs(l["size"] - b) for b in (self.body, *self.others)) > 0.6 for l in lines):
            return None
        first = lines[0]["text"].strip()
        # une puce, un tiret de liste, une minuscule (suite d'une phrase), un guillemet seul : pas un intertitre
        if first[:1] in "•▪◦■□➢►–-" or first[:1].islower() or sum(c.isalpha() for l in lines for c in l["text"]) < 3:
            return None
        # une phrase soulignée pour l'insister (finie par un point, sans numéro) reste du texte
        sentence = lines[-1]["text"].rstrip().endswith(".") and not re.match(r"^(\d|[a-z]\W)", first)
        if all(l.get("underlined") for l in lines) and not sentence:
            return min(6, len(self.sizes) + 1)
        # numéroté sur trois rangs ou plus : en italique, ou en romain sans ponctuation finale ni deux-points
        # (un alinéa de loi « 3.1.2.2 Au deuxième alinéa, le mot : « deux »… » coupé par la page) ;
        # un rang de numéro de plus, un niveau de plus (« 4.1.2 » deux niveaux sous le plus petit titre)
        # en italique, deux rangs suffisent (« 1.1. Assiette ») ; en romain, il en faut trois
        num = SUBSECTION_NUMBER.match(first)
        plain = not any(l["italic"] or l.get("underlined") for l in lines)
        if all(l["italic"] for l in lines):
            num = SECTION_RANKS.match(first)
        if num and (all(l["italic"] for l in lines) or plain and not re.search(r"[.;:,!?]\s*$", lines[-1]["text"])
                    and not any(":" in l["text"] for l in lines)):
            return min(6, len(self.sizes) + num.group(0).count(".") - num.group(0).rstrip().endswith("."))
        return None

    def minor_prefix(self, lines):
        """Intertitre numéroté collé à sa première phrase dans un même bloc : ses lignes entières,
        soulignées ou en italique, précèdent du texte sans ce style, à la ligne. Si ce texte ne commence
        pas par une majuscule et tient sur une ligne, c'est la fin de l'intertitre, restée sans le style :
        tout le bloc est l'intertitre. Rend (nombre de lignes de l'intertitre, niveau) ou None."""
        if not SECTION_NUMBER.match(" ".join(l["text"].strip() for l in lines[:3])):
            return None
        styled = {"underlined": lambda l: l.get("underlined"),
                  "italic": lambda l: all(s["i"] for s in l["spans"] if s["t"].strip())}
        for has in styled.values():
            k = next((i for i, l in enumerate(lines) if not has(l)), 0)
            if not 0 < k < len(lines) or rows(lines[:k]) > MAX_HEADING_LINES:
                continue
            if lines[k]["bbox"][1] - lines[k - 1]["bbox"][1] <= 2:
                continue  # le style s'arrête au milieu d'une ligne
            level = self.minor_level(lines[:k])
            if not level:
                continue
            if re.match(r"[A-ZÀÂÇÉÈÊÎÔÛ«]", lines[k]["text"].strip()):
                return k, level
            if rows(lines[k:]) == 1:
                return len(lines), level
        return None

    def as_dict(self):
        return {"taille_corps": self.body, "tailles_titres": self.sizes}


def heading_styles(all_lines, heights, exclude_pages=(), table_rects=None):
    # Taille du corps : mesurée sur le texte courant (blocs d'au moins trois lignes larges),
    # pour que les cellules de tableaux, courtes et nombreuses, ne l'emportent pas.
    # Les lignes situées dans un tableau repéré (table_rects : page -> rectangles) sont
    # écartées : des cellules larges, sur plusieurs lignes, imitent sinon du texte courant.
    table_rects = table_rects or {}
    chars = collections.Counter()
    for pno, lines in enumerate(all_lines):
        if pno in exclude_pages:
            continue
        per_block = collections.Counter(ln["block"] for ln in lines)
        rects = table_rects.get(pno, ())
        for ln in lines:
            if zone(ln, heights[pno]) != "corps" or ln["bold"] or ln["italic"]:
                continue
            if rects and centre_in(ln, rects):
                continue
            if per_block[ln["block"]] >= 3 and ln["bbox"][2] - ln["bbox"][0] > actif().body_line_min_width:
                chars[ln["size"]] += len(ln["text"].strip())
    body = max(chars, key=chars.get)
    # un second corps, un peu plus petit, qui porte une bonne part du texte courant (une partie
    # du document composée en 8 pt, le reste en 9 pt) : ses lignes en gras sont des titres
    others = tuple(s for s, n in chars.items() if 0 < body - s <= 1.5 and n >= chars[body] / 3)
    probe = HeadingStyles(body, [], others)
    pages_by_size = collections.defaultdict(set)
    for pno, lines in enumerate(all_lines):
        blocks = collections.defaultdict(list)
        for ln in lines:
            if zone(ln, heights[pno]) == "corps":
                blocks[ln["block"]].append(ln)
        for grp in blocks.values():
            if len(grp) <= MAX_HEADING_LINES and all(probe.is_heading_line(l) for l in grp):
                pages_by_size[grp[0]["size"]].add(pno)
    sizes = sorted((s for s, p in pages_by_size.items() if len(p) >= 2), reverse=True)
    return HeadingStyles(body, sizes or [body], others)


def push_heading(stack, level, texte):
    """Met à jour la pile des titres en cours (index 0 = niveau 1)."""
    while len(stack) < 6:
        stack.append(None)
    lv = min(level, 6)
    stack[lv - 1] = texte
    for n in range(lv, 6):
        stack[n] = None
