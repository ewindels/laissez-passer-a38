"""Une page sans parseur de collection : sommaire, ou blocs et tableaux dans l'ordre de lecture."""

import collections

from .blocs import block_items, merge_within_page
from .geometrie import centre_in
from .passes.tableaux import read_tables
from .pipeline import compte
from .sommaire import is_toc_page, toc_items
from .tableaux import attach_units
from .zones import furniture, zone


def framed_heading(table, body_lines, styles):
    """Un titre encadré (« Article 2 : Indexation du barème… ») : un cadre d'une seule cellule, sans
    en-tête, dont chaque ligne a le style d'un titre. Ses lignes redeviennent du texte courant."""
    b, rect = table
    t = b["tableau"]
    if t["en_tetes"] or len(t["lignes"]) != 1 or len(t["lignes"][0]) != 1:
        return False
    inside = [l for l in body_lines if centre_in(l, [rect])]
    if not inside or not all(styles.is_heading_line(l) for l in inside):
        return False
    compte("titre-encadre")
    return True


def generic_page(page, lines, styles, suite_sommaire=None):
    """Blocs d'une page sans parseur dédié, dans l'ordre de lecture. `suite_sommaire` : le dernier
    numéro de page du sommaire de la page précédente, s'il y en a un (`is_toc_page`)."""
    h, w = page.rect.height, page.rect.width
    head = [l for l in lines if zone(l, h) == "entete"]
    foot = [l for l in lines if zone(l, h) == "pied"]
    body_lines = [l for l in lines if zone(l, h) == "corps"]
    if is_toc_page(body_lines, w, page.parent.page_count, suite_sommaire):
        compte("sommaire")
        return furniture(head, "entete-page") + toc_items(body_lines, w, styles) + furniture(foot, "pied-page")
    tables = [t for t in read_tables(page, body_lines) if not framed_heading(t, body_lines, styles)]
    rects = [r for _, r in tables]
    # Ligne de la marge d'en-tête ou de pied lue aussi dans un tableau (en-tête de colonnes
    # réimprimé haut sur la page, dernière rangée basse sur la page) : elle reste au tableau,
    # pas en double dans l'en-tête ou le pied de page. Dans le pied, seulement si les cellules du
    # tableau ont bien lu chaque ligne à cette hauteur (sinon la rangée manque au tableau).
    cells = [" ".join(c.split()) for b, _ in tables for r in b["tableau"]["en_tetes"] + b["tableau"]["lignes"]
             for c in r]
    read = lambda l: centre_in(l, rects) and any(" ".join(l["text"].split()) in c for c in cells)
    inside = [l for l in head if centre_in(l, rects)] + \
        [l for l in foot if centre_in(l, rects) and all(read(o) for o in foot if abs(o["bbox"][1] - l["bbox"][1]) <= 2)]
    if inside:
        compte("marge-dans-tableau")
        head = [l for l in head if l not in inside]
        foot = [l for l in foot if l not in inside]
    groups = collections.OrderedDict()
    for ln in body_lines:
        if centre_in(ln, rects):
            continue
        groups.setdefault(ln["block"], []).append(ln)
    body = []
    for grp in groups.values():
        body.extend(block_items(grp, styles, h))
    body.extend(b for b, _ in tables)
    body.sort(key=lambda it: (it["type"] == "note", round(it["bbox"][1] / 3), it["bbox"][0]))
    body = attach_units(merge_within_page(body))
    return furniture(head, "entete-page") + body + furniture(foot, "pied-page")
