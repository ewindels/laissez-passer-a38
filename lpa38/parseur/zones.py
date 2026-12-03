"""Zones de la page : en-tête, corps, pied ; décalage des numéros de page imprimés."""

import collections
import re

from .gabarits import actif
from .pipeline import compte
from .texte import join_lines, union






def zone(line, page_height):
    if line.get("zone"):
        return line["zone"]
    if line["bbox"][3] <= actif().header_margin:
        return "entete"
    if line["bbox"][1] >= page_height - actif().footer_margin:
        return "pied"
    return "corps"




RUNNING_HEADER_GAP = 4.0  # interligne maximal entre deux lignes d'un même en-tête courant


def mark_running_header(all_lines, heights):
    """Prolonge l'en-tête de page vers le bas quand l'en-tête courant tient sur plusieurs lignes.

    Une ligne du corps appartient à l'en-tête si elle colle à l'en-tête (interligne d'au plus
    RUNNING_HEADER_GAP), finit avant `running_header_limit` (profil), et si son rang sous l'en-tête et sa
    taille se retrouvent sur au moins un quart des pages (un titre courant, pas le début du texte).
    La suite d'une ligne d'en-tête trop longue (même taille, juste dessous) en fait aussi partie.
    Ces lignes sont marquées `zone = "entete"`, que `zone` respecte.
    """
    def chain(lines, h):
        """Lignes du corps accrochées à l'en-tête, de haut en bas."""
        head = [l for l in lines if zone(l, h) == "entete"]
        if not head:
            return []
        bottom = max(l["bbox"][3] for l in head)
        out, rank, top, prev_sz = [], -1, None, None
        for l in sorted((l for l in lines if zone(l, h) == "corps"), key=lambda l: l["bbox"][1]):
            if l["bbox"][1] - bottom > RUNNING_HEADER_GAP or l["bbox"][3] > actif().running_header_limit:
                break
            sz = round(l["size"], 1)
            if top is None or l["bbox"][1] - top > 1:  # nouvelle rangée de l'en-tête
                if sz != prev_sz:  # suite d'une ligne trop longue : même niveau d'en-tête
                    rank += 1
                top, prev_sz = l["bbox"][1], sz
            out.append(((rank, sz), l))
            bottom = max(bottom, l["bbox"][3])
        return out

    seen = collections.Counter()
    for lines, h in zip(all_lines, heights):
        seen.update({k for k, _ in chain(lines, h)})
    minimum = max(3, len(all_lines) / 4)
    for lines, h in zip(all_lines, heights):
        prev = None
        for k, l in chain(lines, h):
            # une ligne d'en-tête trop longue passe à la ligne : sa suite a la même taille
            wrapped = prev is not None and k[1] == prev[1]
            if seen[k] < minimum and not wrapped:
                break
            l["zone"] = "entete"
            compte("entete-courant-sur-plusieurs-lignes")
            prev = k


def page_offset(all_lines, heights):
    """Décalage entre numéro imprimé et numéro de page du PDF, lu dans les en-têtes et pieds de page."""
    votes = collections.Counter()
    for pno, lines in enumerate(all_lines):
        for ln in lines:
            if zone(ln, heights[pno]) != "corps" and re.fullmatch(r"\d{1,4}", ln["text"].strip()):
                votes[pno + 1 - int(ln["text"].strip())] += 1
    return votes.most_common(1)[0][0] if votes else 0


def furniture(lines, kind):
    if not lines:
        return []
    return [{"type": kind, "bbox": union([l["bbox"] for l in lines]),
             "texte": join_lines(l["text"] for l in sorted(lines, key=lambda l: l["bbox"][0]))}]
