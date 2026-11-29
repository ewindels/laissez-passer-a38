"""Une page sans parseur de série : sommaire, ou blocs et tableaux dans l'ordre de lecture."""

import collections

import pymupdf

from .blocs import block_items, merge_within_page
from .geometrie import centre_in
from .grilles import grid_rows, ruled_tables, split_at_rule_break, table_item
from .sommaire import is_toc_page, toc_items
from .source import page_tables, thin_segments
from .tableaux import attach_units
from .zones import furniture, zone


def generic_page(page, lines, styles):
    """Blocs d'une page sans parseur dédié, dans l'ordre de lecture."""
    h, w = page.rect.height, page.rect.width
    head = [l for l in lines if zone(l, h) == "entete"]
    foot = [l for l in lines if zone(l, h) == "pied"]
    body_lines = [l for l in lines if zone(l, h) == "corps"]
    if is_toc_page(body_lines, w, page.parent.page_count):
        return furniture(head, "entete-page") + toc_items(body_lines, w, styles) + furniture(foot, "pied-page")
    tabs = page_tables(page)
    segments = thin_segments(page) if tabs else None
    split = [split_at_rule_break(page, t, body_lines, segments) if tabs else None for t in tabs]
    grids = [grid_rows(page, t, body_lines, segments, [pymupdf.Rect(o.bbox) for o in tabs if o is not t])
             if sp is None else None for t, sp in zip(tabs, split)]
    # un tableau PyMuPDF qui en recouvrait deux devient deux tableaux refaits sur leurs filets
    tabs = [t for t, sp in zip(tabs, split) for _ in (sp or [None])]
    grids = [g for g, sp in zip(grids, split) for g in (sp or [g])]
    rects = [g["rect"] if g else pymupdf.Rect(t.bbox) for t, g in zip(tabs, grids)]
    ruled = ruled_tables(page, body_lines, rects)
    rects += [pymupdf.Rect(r["bbox"]) for r in ruled]
    groups = collections.OrderedDict()
    for ln in body_lines:
        if centre_in(ln, rects):
            continue
        groups.setdefault(ln["block"], []).append(ln)
    body = []
    for grp in groups.values():
        body.extend(block_items(grp, styles, h))
    body.extend(table_item(t, g, body_lines, segments) for t, g in zip(tabs, grids))
    body.extend(ruled)
    body.sort(key=lambda it: (it["type"] == "note", round(it["bbox"][1] / 3), it["bbox"][0]))
    body = attach_units(merge_within_page(body))
    return furniture(head, "entete-page") + body + furniture(foot, "pied-page")
