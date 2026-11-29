"""Ce qu'on lit du PDF avec PyMuPDF : lignes et spans, filets dessinés, tableaux (gardés en cache)."""

import atexit
import json
import os

import pymupdf

from ..depot import main_root, sha256
from .profil import actif


def _span(s):
    f = s["flags"]
    return {
        "t": s["text"],
        "b": bool(f & 16) or "bold" in s["font"].lower(),
        "i": bool(f & 2) or "italic" in s["font"].lower(),
        "sup": bool(f & 1),
        "size": round(s["size"], 1),
        "color": s["color"],
    }


def page_lines(page):
    """Toutes les lignes non vides d'une page, avec position, spans et style dominant."""
    out = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            spans = [_span(s) for s in l["spans"]]
            text = "".join(s["t"] for s in spans)
            if not text.strip():
                continue
            best = max(spans, key=lambda s: len(s["t"].strip()))
            out.append({
                "block": b["number"],
                "bbox": [round(v, 1) for v in l["bbox"]],
                "text": text,
                "spans": spans,
                "size": best["size"],
                "bold": best["b"],
                "italic": best["i"],
                "colored": best["color"] not in actif().text_colors,
            })
    return out


RULE_MAX_HEIGHT = 1.5   # un filet : un trait ou un rectangle très plat




_SHAPES = {}


def shapes(page):
    """Les traits et rectangles dessinés sur la page, lus une seule fois : (rectangle, peinture, fond).

    `peinture` est le fond, sinon la couleur du trait ; `fond` est le fond seul (None pour un trait).
    """
    key = (page.parent.name, page.number)
    if key not in _SHAPES:
        out = []
        for d in page.get_drawings():
            for it in d["items"]:
                if it[0] == "re":
                    r = pymupdf.Rect(it[1])
                elif it[0] == "l":
                    r = pymupdf.Rect(it[1], it[2])
                    r.normalize()
                else:
                    continue
                out.append((r, d.get("fill") or d.get("color"), d.get("fill")))
        _SHAPES[key] = out
    return _SHAPES[key]


def thin_segments(page):
    """Filets du dessin de la page : (horizontaux, verticaux), en rectangles. Les traits de couleur
    claire sont écartés : ce sont les bords d'un bandeau, pas des filets."""
    hs, vs = [], []
    for r, paint, _ in shapes(page):
        if paint and min(paint) > 0.8:
            continue
        if r.height <= RULE_MAX_HEIGHT and r.width > r.height:
            hs.append(r)
        elif r.width <= RULE_MAX_HEIGHT and r.height > r.width:
            vs.append(r)
    return hs, vs


def horizontal_rules(page):
    """Filets horizontaux longs (au moins `rule_min_width` du profil) et bandeaux de fond (rectangles pleins de 6 à 40 points)."""
    rules, bars = [], []
    min_width = actif().rule_min_width
    for r, _, fill in shapes(page):
        if r.width >= min_width and r.height <= RULE_MAX_HEIGHT:
            rules.append(r)
        elif r.width >= min_width and 6 <= r.height <= 40 and fill:
            bars.append(r)
    # les bords d'un bandeau (souvent de fins rectangles) font partie du bandeau, pas des filets
    rules = [r for r in rules if not any(b.y0 - 1 <= r.y0 and r.y1 <= b.y1 + 0.2 and abs(b.x0 - r.x0) <= 4
                                         for b in bars)]
    return rules, bars


_TABLES = {}


# Cache sur disque des tableaux repérés par PyMuPDF. `find_tables` fait l'essentiel du temps de
# construction, et son résultat ne dépend que du PDF et de PyMuPDF : une règle du parseur, qui
# travaille après lui, ne l'invalide pas. Clé : SHA-256 du PDF, version de PyMuPDF, version du
# format du cache. Pour s'en passer : LPA38_SANS_CACHE=1.
TABLES_CACHE_VERSION = 1


# Le cache est partagé avec le dépôt principal quand on travaille dans un worktree.
CACHE_DIR = os.environ.get("LPA38_CACHE") or os.path.join(
    main_root(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "dist", "cache", "tables")


_DISK = {}


class CachedHeader:
    def __init__(self, external, names):
        self.external, self.names = external, names


class CachedTable:
    """Ce que le parseur lit d'un tableau PyMuPDF : cadre, cellules, texte, en-tête externe."""

    def __init__(self, d):
        self.bbox = tuple(d["bbox"])
        self.cells = [tuple(c) if c else None for c in d["cells"]]
        self.row_count, self.col_count = d["row_count"], d["col_count"]
        self.header = CachedHeader(d["header_external"], d["header_names"])
        self._rows = d["rows"]

    def extract(self):
        return [list(r) for r in self._rows]

    @staticmethod
    def dump(t):
        return {"bbox": list(t.bbox), "cells": [list(c) if c else None for c in t.cells],
                "row_count": t.row_count, "col_count": t.col_count,
                "header_external": bool(t.header.external), "header_names": list(t.header.names),
                "rows": t.extract()}


def _disk(doc):
    if os.environ.get("LPA38_SANS_CACHE"):
        return None
    name = doc.name
    if name not in _DISK:
        key = f"{sha256(name)[:20]}-pymupdf{pymupdf.VersionBind}-v{TABLES_CACHE_VERSION}.json"
        path = os.path.join(CACHE_DIR, key)
        data = {}
        if os.path.exists(path):
            try:
                with open(path) as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = {}
        _DISK[name] = {"path": path, "pages": data, "dirty": False}
    return _DISK[name]


def flush_table_cache():
    """Écrit sur disque les pages calculées depuis le dernier appel (appelé aussi à la sortie)."""
    for entry in _DISK.values():
        if entry["dirty"]:
            os.makedirs(os.path.dirname(entry["path"]), exist_ok=True)
            tmp = entry["path"] + f".{os.getpid()}.tmp"
            with open(tmp, "w") as f:
                json.dump(entry["pages"], f)
            os.replace(tmp, entry["path"])
            entry["dirty"] = False


atexit.register(flush_table_cache)


def page_tables(page):
    """Tableaux repérés par PyMuPDF sur une page, d'au moins deux rangées et deux colonnes.

    Le calcul est coûteux : il est gardé en mémoire et sur disque (voir CACHE_DIR).
    """
    key = (page.parent.name, page.number)
    if key not in _TABLES:
        disk = _disk(page.parent)
        pkey = str(page.number)
        if disk is not None and pkey in disk["pages"]:
            tabs = [CachedTable(d) for d in disk["pages"][pkey]]
        else:
            try:
                raw = [t for t in page.find_tables().tables if t.row_count >= 2 and t.col_count >= 2]
                dumped = [CachedTable.dump(t) for t in raw]
            except Exception:
                dumped = []
            # on relit toujours la forme sérialisée : avec ou sans cache, le parseur voit la même chose
            tabs = [CachedTable(json.loads(json.dumps(d))) for d in dumped]
            if disk is not None:
                disk["pages"][pkey] = dumped
                disk["dirty"] = True
        _TABLES[key] = tabs
    return _TABLES[key]
