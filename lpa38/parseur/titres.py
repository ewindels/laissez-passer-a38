"""Styles de titres : taille du corps, tailles et niveaux des titres, mesurés sur tout le document."""

import collections
import re

from .geometrie import centre_in
from .gabarits import actif
from .pipeline import compte
from .zones import zone


MAX_HEADING_CHARS = 300


MAX_HEADING_LINES = 3
# Repli quand aucune ligne n'atteint la largeur du profil : part du 9e décile des largeurs (`heading_styles`).
BODY_LINE_NARROW_RATIO = 0.75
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
SUBSECTION_NUMBER = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){2,})\.?(?:\s|(?=[A-ZÀÂÇÉÈÊÎÔÛ]))")
# Numéro d'intertitre à deux rangs ou plus : « 1.1. Assiette », « 1.1 Situation »
SECTION_RANKS = re.compile(r"^(\d{1,2}(?:\.\d{1,2})+)\.?(?:\s|(?=[A-ZÀÂÇÉÈÊÎÔÛ]))")
# Numéro d'intertitre à deux rangs ou plus, suivi d'une majuscule : « 6.2 Le cas échéant… »
SECTION_NUMBER = re.compile(r"^(\d{1,2}(?:\.\d{1,2})+)\.?\s*[A-ZÀÂÇÉÈÊÎÔÛ]")
# Numéro ou lettre d'intertitre en tête : « 4. », « 2) », « b. », « 1.2 », « II – »
ENUMERATED = re.compile(r"^(\d{1,2}(?:\.\d{1,2})*\s?[.)–-]|\d{1,2}(?:\.\d{1,2})+|[A-Za-z][.)]|[IVX]+\s?[.)–-])(?:\s|(?=[A-ZÀ-Ý]))")
# Verbe conjugué courant : sépare une phrase (« Ces crédits sont stables. ») d'un intitulé nominal
# fini par un point (« Le dialogue entre la science et la société. »).
FINITE_VERB = re.compile(r"\b(?:est|sont|a|ont|étai(?:t|ent)|serai(?:t|ent)|fait|font|peu[tv]\w*|doi[tv]\w*"
                         r"|[sn][’']\w+|\w*(?:pond|prend|met)|[a-zà-ÿ]{3,}(?<!m)ent|[a-zà-ÿ]{2,}r(?:a|ont)|[a-zà-ÿ]{2,}ai(?:t|ent))\b")


def _small_caps_size(ln):
    """Taille nominale d'une ligne en petites capitales (initiales et espaces à la taille nominale,
    lettres en capitales réduites ~80 %), quand le plus long span de la ligne est réduit ; sinon None."""
    spans = ln.get("spans")
    if not spans or len(spans) < 2:
        return None
    best = max(spans, key=lambda s: len(s["t"].strip()))
    small = best["size"]
    if best["sup"] or small != ln["size"] or not any(c.isupper() for c in best["t"]) or any(c.islower() for c in best["t"]):
        return None
    style = (best["b"], best["i"], best["color"])
    bigs = [s["size"] for s in spans
            if not s["sup"] and (s["b"], s["i"], s["color"]) == style
            and s["size"] > small and 0.65 <= small / s["size"] <= 0.88]
    if not bigs:
        return None
    for a, b in zip(spans, spans[1:]):
        if (b["size"] == small and not a["sup"] and not b["sup"]
                and (a["b"], a["i"], a["color"]) == (b["b"], b["i"], b["color"]) == style
                and a["size"] > small and 0.65 <= small / a["size"] <= 0.88
                and a["t"][-1:].isupper() and b["t"][:1].isupper()
                and not any(c.islower() for c in b["t"])):
            return a["size"]
    if (len(bigs) >= 2 and len(set(bigs)) == 1
            and all(not any(c.islower() for c in s["t"]) for s in spans if s["size"] == small)
            and any(s["t"] == " " for s in spans if s["size"] == bigs[0])):
        return bigs[0]
    return None


class HeadingStyles:
    """Reconnaît les titres et leur niveau.

    Une ligne a un style de titre si elle est plus grande que le corps de texte, ou
    à taille égale mais en gras ou en couleur. Un bloc n'est un titre que si
    toutes ses lignes ont un style de titre et qu'il est court : une phrase en
    gras au milieu d'un paragraphe reste dans le paragraphe.
    Le niveau dépend de la taille : la plus grande taille de titre est le niveau 1.
    """

    def __init__(self, body, sizes, others=(), body_colors=()):
        self.body = body
        self.others = others  # autres tailles de corps, plus petites (`heading_styles`)
        self.sizes = sizes  # tailles de titres, de la plus grande à la plus petite
        self.body_colors = body_colors  # couleurs du texte courant (`heading_styles`)

    def _size_matches(self, size, ln):
        if size >= self.body + 0.7:
            return True
        return size >= min((self.body, *self.others)) - 0.05 and (ln["bold"] or ln["colored"])

    def body_prose(self, lines):
        """Vrai pour des lignes au corps du texte, mises en valeur par le gras ou par une couleur du texte
        courant, qui se lisent comme une phrase : ce n'est pas un titre.
        En gras (noir ou couleur du texte courant) : une phrase d'au moins 40 caractères finie par un point,
        avec un verbe conjugué, sans numéro d'intertitre en tête ni deux-points (« Objectif n° 1 : … ») :
        « Les crédits … s'élèvent à 6,8 M€. ».
        En couleur sans gras (paragraphes en bleu d'une présentation stratégique) : elles finissent par une
        ponctuation ou commencent par une puce, ou commencent par une minuscule (pas « e) ») sur plus de
        120 caractères (suite d'un paragraphe de la page précédente), hors capitales ; la fin courte d'un
        intitulé coupé (« niveau de formation ») reste un titre."""
        if not lines or any(l["size"] >= self.body + 0.7 for l in lines):
            return False
        text = " ".join(l["text"].strip() for l in lines)
        if not any(c.islower() for c in text):
            return False
        if all(l["bold"] and (not l["colored"] or line_color(l) in self.body_colors) for l in lines):
            prose = (len(text) >= 40 and bool(re.search(r"[.!?…]$", text)) and ":" not in text
                     and not ENUMERATED.match(text) and not text[:1].islower() and bool(FINITE_VERB.search(text)))
            if prose and self.sizes:
                compte("paragraphe-gras")
            return prose
        if any(l["bold"] or not l["colored"] or line_color(l) not in self.body_colors for l in lines):
            return False
        return bool(re.search(r"[.;:,!?…]$", text)) or text[:1] in "•▪◦■□➢►–-" or (
            text[:1].islower() and len(text) > 120 and not re.match(r"[a-z]\)", text))

    def is_heading_line(self, ln):
        if self._size_matches(ln["size"], ln):
            return True
        sc = _small_caps_size(ln)
        if sc is not None and self._size_matches(sc, ln):
            if self.sizes:
                compte("titre-petites-capitales")
            return True
        return False

    def level(self, ln):
        size = ln["size"]
        if not self._size_matches(size, ln):
            size = _small_caps_size(ln)
            if size is None or not self._size_matches(size, ln):
                return None
        for i, s in enumerate(self.sizes):
            if size >= s - 0.05:
                return i + 1
        return len(self.sizes) or 1

    def minor_level(self, lines):
        """Niveau d'un intertitre au corps du texte, sans gras ni couleur, sous les titres repérés
        par leur taille : toutes ses lignes soulignées (« 1.1 Situation actuelle »), un niveau sous le
        plus petit titre ; ou numéroté sur deux rangs ou plus, en italique (« 1.1. Assiette » ; sur trois rangs
        au-dessous du corps, « 2.1.1 Taux de couverture… » des précisions méthodologiques) ou en
        romain suivi d'une majuscule sans ponctuation finale ni deux-points (« 5.2 Autorisations… »,
        « 4.1.2 Coûts et bénéfices »), un niveau sous lui par rang au-delà du premier.
        Les lignes se comptent à l'œil (`rows`). None sinon."""
        if rows(lines) > MAX_HEADING_LINES:
            return None
        near_body = all(min(abs(l["size"] - b) for b in (self.body, *self.others)) <= 0.6 for l in lines)
        if not near_body and not all(self.body - 2.1 <= l["size"] <= self.body + 0.6 for l in lines):
            return None
        first = lines[0]["text"].strip()
        # une puce, un tiret de liste, une minuscule (suite d'une phrase), un guillemet seul : pas un intertitre
        if first[:1] in "•▪◦■□➢►–-" or first[:1].islower() or sum(c.isalpha() for l in lines for c in l["text"]) < 3:
            return None
        # une phrase soulignée pour l'insister (finie par un point, sans numéro) reste du texte
        sentence = lines[-1]["text"].rstrip().endswith(".") and not re.match(r"^(\d|[a-z]\W)", first)
        # un numéro seul sur sa ligne, sans le soulignement de son libellé (« 1.2.1.1. Programmes… ») :
        # le niveau suit alors le nombre de rangs du numéro
        words = [l for l in lines if any(c.isalnum() for c in l["text"])
                 and not re.fullmatch(r"\d{1,2}(?:\.\d{1,2})+\.?", l["text"].strip())]
        if near_body and words and all(l.get("underlined") for l in words) and not sentence:
            num = SECTION_RANKS.match(" ".join(l["text"].strip() for l in lines))
            if num and words[0] is not lines[0]:
                compte("intertitre-numero-sans-style")
                return min(6, len(self.sizes) + num.group(1).count("."))
            return min(6, len(self.sizes) + 1)
        # numéroté sur deux rangs ou plus : en italique, souligné au-dessous du corps (trois rangs),
        # ou en romain suivi d'une majuscule sans ponctuation finale ni deux-points (un alinéa de loi
        # « 3.1.2.2 Au deuxième alinéa, le mot : « deux »… » coupé par la page) ; un rang de numéro de
        # plus, un niveau de plus
        plain = not any(l["italic"] or l.get("underlined") for l in lines)
        joined = " ".join(l["text"].strip() for l in lines)
        if all(l["italic"] for l in lines):
            # au-dessous du corps (petit texte des précisions méthodologiques) : trois rangs au moins
            num = SECTION_RANKS.match(joined) if near_body else SUBSECTION_NUMBER.match(joined)
            if num and not near_body:
                compte("intertitre-italique-petit")
        elif words and all(l.get("underlined") for l in words) and not sentence:
            num = SUBSECTION_NUMBER.match(joined)
        elif plain and not re.search(r"[.;:,!?]\s*$", lines[-1]["text"]) and (
                not any(":" in l["text"] for l in lines) or (SUBSECTION_NUMBER.match(joined) and len(joined) <= 120 and "«" not in joined)):
            num = SUBSECTION_NUMBER.match(joined) if not near_body and "..." not in joined else (
                (SUBSECTION_NUMBER.match(first) or SECTION_NUMBER.match(joined)) if near_body else None)
        else:
            num = None
        if num:
            return min(6, len(self.sizes) + num.group(1).count("."))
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
            if re.match(r"[A-ZÀÂÇÉÈÊÎÔÛ«]", lines[k]["text"].strip()) or self.minor_level(lines[k:]):
                return k, level
            if rows(lines[k:]) == 1:
                return len(lines), level
        return None

    def as_dict(self):
        return {"taille_corps": self.body, "tailles_titres": self.sizes}


def line_color(ln):
    """Couleur de la ligne : celle de son plus long span."""
    return max(ln["spans"], key=lambda s: len(s["t"].strip()))["color"] if ln["spans"] else 0


def heading_styles(all_lines, heights, exclude_pages=(), table_rects=None):
    # Taille du corps : mesurée sur le texte courant (blocs d'au moins trois lignes larges),
    # pour que les cellules de tableaux, courtes et nombreuses, ne l'emportent pas.
    # Les lignes situées dans un tableau repéré (table_rects : page -> rectangles) sont
    # écartées : des cellules larges, sur plusieurs lignes, imitent sinon du texte courant.
    table_rects = table_rects or {}
    chars, colors = collections.Counter(), collections.Counter()
    courantes, n_couv = [], 0
    for pno, lines in enumerate(all_lines):
        if pno == 1:
            n_couv = len(courantes)
        if pno in exclude_pages:
            continue
        per_block = collections.Counter(ln["block"] for ln in lines)
        rects = table_rects.get(pno, ())
        courantes += [ln for ln in lines if zone(ln, heights[pno]) == "corps" and not ln["bold"] and not ln["italic"]
                      and not (rects and centre_in(ln, rects)) and per_block[ln["block"]] >= 3]
    largeur = actif().body_line_min_width
    larges = sorted(ln["bbox"][2] - ln["bbox"][0] for ln in courantes)
    if larges and max((ln["bbox"][2] - ln["bbox"][0] for ln in courantes[n_couv:]), default=0) <= largeur:
        # colonne de texte étroite (Cour des comptes, CPO, petit format) : aucune ligne n'atteint la largeur du
        # profil, hors couverture (un titre en grand corps, à la ligne pleine d'espaces) ; le texte courant est
        # alors ce qui approche la largeur de la colonne
        compte("corps-colonne-etroite")
        largeur = BODY_LINE_NARROW_RATIO * larges[int(len(larges) * 0.9)]
    for ln in courantes:
        if ln["bbox"][2] - ln["bbox"][0] > largeur:
            chars[ln["size"]] += len(ln["text"].strip())
            colors[line_color(ln)] += len(ln["text"].strip())
    body = max(chars, key=chars.get)
    # un second corps, un peu plus petit, qui porte une bonne part du texte courant (une partie
    # du document composée en 8 pt, le reste en 9 pt) : ses lignes en gras sont des titres
    others = tuple(s for s, n in chars.items() if 0 < body - s <= 1.5 and n >= chars[body] / 3)
    # une couleur qui porte une part du texte courant (paragraphes en bleu d'une présentation
    # stratégique) : à la taille du corps, sans gras, une phrase dans cette couleur n'est pas un titre
    body_colors = tuple(c for c, n in colors.items() if n >= sum(colors.values()) * 0.05)
    probe = HeadingStyles(body, [], others, body_colors)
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
    return HeadingStyles(body, sizes or [body], others, body_colors)


def push_heading(stack, level, texte):
    """Met à jour la pile des titres en cours (index 0 = niveau 1)."""
    while len(stack) < 6:
        stack.append(None)
    lv = min(level, 6)
    stack[lv - 1] = texte
    for n in range(lv, 6):
        stack[n] = None
