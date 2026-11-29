"""Zones de la page : en-tête, corps, pied ; décalage des numéros de page imprimés."""

import collections
import re

from .texte import join_lines, union


HEADER_MARGIN = 55.0  # points depuis le haut : en-tête de page


FOOTER_MARGIN = 40.0  # points depuis le bas : pied de page


def zone(line, page_height):
    if line.get("zone"):
        return line["zone"]
    if line["bbox"][3] <= HEADER_MARGIN:
        return "entete"
    if line["bbox"][1] >= page_height - FOOTER_MARGIN:
        return "pied"
    return "corps"


RUNNING_HEADER_LIMIT = 100.0  # points depuis le haut : limite basse d'un en-tête courant sur plusieurs lignes


RUNNING_HEADER_GAP = 4.0  # interligne maximal entre deux lignes d'un même en-tête courant


def mark_running_header(all_lines, heights):
    """Prolonge l'en-tête de page vers le bas quand l'en-tête courant tient sur plusieurs lignes.

    Une ligne du corps appartient à l'en-tête si elle colle à l'en-tête (interligne d'au plus
    RUNNING_HEADER_GAP), finit avant RUNNING_HEADER_LIMIT, et si son rang sous l'en-tête et sa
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
        out, rank, top = [], -1, None
        for l in sorted((l for l in lines if zone(l, h) == "corps"), key=lambda l: l["bbox"][1]):
            if l["bbox"][1] - bottom > RUNNING_HEADER_GAP or l["bbox"][3] > RUNNING_HEADER_LIMIT:
                break
            if top is None or l["bbox"][1] - top > 1:  # nouvelle rangée de l'en-tête
                rank, top = rank + 1, l["bbox"][1]
            out.append(((rank, round(l["size"], 1)), l))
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
