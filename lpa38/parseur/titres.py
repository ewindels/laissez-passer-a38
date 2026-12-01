"""Styles de titres : taille du corps, tailles et niveaux des titres, mesurés sur tout le document."""

import collections
import re

from .geometrie import centre_in
from .profil import actif
from .zones import zone


MAX_HEADING_CHARS = 300


MAX_HEADING_LINES = 3


# Numéro d'intertitre à trois rangs ou plus : « 4.1.2 », « 1.2.1. »
SUBSECTION_NUMBER = re.compile(r"^\d{1,2}(\.\d{1,2}){2,}\.?\s")


class HeadingStyles:
    """Reconnaît les titres et leur niveau.

    Une ligne a un style de titre si elle est plus grande que le corps de texte, ou
    à taille égale mais en gras ou en couleur. Un bloc n'est un titre que si
    toutes ses lignes ont un style de titre et qu'il est court : une phrase en
    gras au milieu d'un paragraphe reste dans le paragraphe.
    Le niveau dépend de la taille : la plus grande taille de titre est le niveau 1.
    """

    def __init__(self, body, sizes):
        self.body = body
        self.sizes = sizes  # tailles de titres, de la plus grande à la plus petite

    def is_heading_line(self, ln):
        if ln["size"] >= self.body + 0.7:
            return True
        return ln["size"] >= self.body - 0.05 and (ln["bold"] or ln["colored"])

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
        plus petit titre ; ou en italique et numéroté sur trois rangs (« 4.1.2 Coûts et bénéfices »),
        deux niveaux sous lui. None sinon."""
        if len(lines) > MAX_HEADING_LINES or any(abs(l["size"] - self.body) > 0.6 for l in lines):
            return None
        first = lines[0]["text"].strip()
        # une puce, un tiret de liste, une minuscule (suite d'une phrase), un guillemet seul : pas un intertitre
        if first[:1] in "•▪◦■□➢►–-" or first[:1].islower() or sum(c.isalpha() for l in lines for c in l["text"]) < 3:
            return None
        # une phrase soulignée pour l'insister (finie par un point, sans numéro) reste du texte
        sentence = lines[-1]["text"].rstrip().endswith(".") and not re.match(r"^(\d|[a-z]\W)", first)
        if all(l.get("underlined") for l in lines) and not sentence:
            return min(6, len(self.sizes) + 1)
        if all(l["italic"] for l in lines) and SUBSECTION_NUMBER.match(first):
            return min(6, len(self.sizes) + 2)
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
    probe = HeadingStyles(body, [])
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
    return HeadingStyles(body, sizes or [body])


def push_heading(stack, level, texte):
    """Met à jour la pile des titres en cours (index 0 = niveau 1)."""
    while len(stack) < 6:
        stack.append(None)
    lv = min(level, 6)
    stack[lv - 1] = texte
    for n in range(lv, 6):
        stack[n] = None
