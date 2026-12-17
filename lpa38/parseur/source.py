"""Ce qu'on lit du PDF avec PyMuPDF : lignes et spans, filets dessinés, tableaux (gardés en cache)."""

import atexit
import json
import os
import re
import statistics

import onnxruntime
import pymupdf

from ..depot import main_root, sha256
from .gabarits import actif
from .pipeline import compte
from .texte import union


class _UnFil(onnxruntime.SessionOptions):
    """Le modèle de mise en page que `find_tables` fait tourner (pymupdf_layout, ONNX) prend par défaut
    tous les cœurs pour chaque page, sans aller plus vite : on lui en laisse un seul, et on répartit
    les pages entre processus (`prefetch_tables`). Mesuré : même durée par page, sept fois moins de calcul."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.intra_op_num_threads = 1
        self.inter_op_num_threads = 1


onnxruntime.SessionOptions = _UnFil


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


# Cinq lettres isolées de suite : un texte peut-être imprimé en lettres espacées.
SPACED_LETTERS = re.compile(r"(?<!\S)(?:[^\W\d_] ){4,}[^\W\d_](?!\S)")


def _close_letter_spacing(spans, raw_spans):
    """Une ligne en lettres espacées (« A N N E X E A U ») : PyMuPDF met une espace entre toutes les
    lettres et les mots se confondent. On les retrouve à la position des lettres : l'écart entre deux
    mots est au moins le double de l'écart courant entre deux lettres."""
    chars = [(i, c) for i, s in enumerate(raw_spans) for c in s["chars"] if not c["c"].isspace()]
    gaps = [b["bbox"][0] - a["bbox"][2] for (_, a), (_, b) in zip(chars, chars[1:])]
    usual = statistics.median(gaps)
    if usual <= 0:
        return False
    texts = [""] * len(spans)
    for n, (i, c) in enumerate(chars):
        if n and gaps[n - 1] > 2 * usual:
            texts[i] += " "
        texts[i] += c["c"]
    for span, t in zip(spans, texts):
        span["t"] = t
    return True


VERTICAL_YEAR_MAX_GAP = 12  # entre la fin de la ligne et l'année posée à sa droite


def _attach_vertical_year(lines):
    """Une année écrite à la verticale, juste à droite d'une ligne et à sa hauteur, la termine
    (« … LOI DE FINANCES POUR 2021 »). La ligne prend le corps de l'année : l'ensemble se lit comme un titre."""
    for year in [l for l in lines if l["vertical"] and re.fullmatch(r"(?:19|20)\d\d", l["text"].strip())]:
        x0, y0, _, y1 = year["bbox"]
        before = [l for l in lines if not l["vertical"]
                  and 0 <= x0 - l["bbox"][2] <= VERTICAL_YEAR_MAX_GAP
                  and y0 <= (l["bbox"][1] + l["bbox"][3]) / 2 <= y1]
        if len(before) != 1:
            continue
        ln = before[0]
        last = ln["spans"][-1]
        last["t"] = last["t"].rstrip() + " "
        ln["spans"].append(dict(last, t=year["text"].strip()))
        ln["text"] = "".join(s["t"] for s in ln["spans"])
        ln["bbox"] = union([ln["bbox"], year["bbox"]])
        ln["size"] = year["size"]
        lines.remove(year)
        compte("annee-verticale")


_REDRESSEES = {}  # nom du PDF -> {page dont la rotation a été retirée : (matrice vers le repère d'origine, hauteur)}


def redresser(doc):
    """Retire la rotation des pages tournées dont le texte est perpendiculaire (`redresser_page`)."""
    faites = _REDRESSEES.setdefault(doc.name, {})
    for page in doc:
        origine = (~page.rotation_matrix, page.mediabox.height) if getattr(page, "rotation", 0) else None
        if redresser_page(page):
            faites[page.number] = origine
    return doc


def redresser_page(page):
    """Page tournée (`/Rotate`) dont le texte est perpendiculaire (tableau paysage) : PyMuPDF lit ses lignes
    dans le repère non tourné, à la verticale. On retire la rotation en gardant l'apparence : texte, filets et
    tableaux se lisent alors dans le sens de lecture, comme une page ordinaire. Ne touche que le document ouvert."""
    if not getattr(page, "rotation", 0):
        return False
    lignes = [l for b in page.get_text("dict")["blocks"] if b["type"] == 0 for l in b["lines"]]
    n = lambda ls: sum(len(s["text"].strip()) for l in ls for s in l["spans"])
    if n([l for l in lignes if abs(l["dir"][1]) > 0.9]) * 2 <= n(lignes):
        return False
    page.remove_rotation()
    compte("page-tournee")
    return True


def _cle_cache(doc, pno):
    return f"{pno}r" if pno in _REDRESSEES.get(doc.name, ()) else str(pno)


def page_lines(page):
    """Toutes les lignes non vides d'une page, avec position, spans et style dominant."""
    out = []
    raw = None  # le détail par caractère, lu seulement si une ligne en a besoin
    tp = page.get_textpage(flags=pymupdf.TEXTFLAGS_DICT)
    # le texte brut de la page sort de la même page de texte (les drapeaux de `get_text()` n'en diffèrent que
    # par les images, qui n'ont pas de texte) : `texte(page)` ne refait pas la lecture
    _TEXTES[(page.parent.name, page.number)] = page.get_text("text", textpage=tp)
    for b in page.get_text("dict", textpage=tp)["blocks"]:
        if b["type"] != 0:
            continue
        for n, l in enumerate(b["lines"]):
            spans = [_span(s) for s in l["spans"]]
            text = "".join(s["t"] for s in spans)
            if SPACED_LETTERS.search(text):
                if raw is None:
                    raw = {r["number"]: r for r in page.get_text("rawdict")["blocks"]}
                if _close_letter_spacing(spans, raw[b["number"]]["lines"][n]["spans"]):
                    compte("lettres-espacees")
                    text = "".join(s["t"] for s in spans)
            if not text.strip():
                continue
            best = max(spans, key=lambda s: len(s["t"].strip()))
            out.append({
                "block": b["number"],
                "bbox": [round(v, 1) for v in l["bbox"]],
                "vertical": abs(l["dir"][1]) > 0.9,
                "text": text,
                "spans": spans,
                "size": best["size"],
                "bold": best["b"],
                "italic": best["i"],
                "colored": best["color"] not in actif().text_colors,
            })
    _gabarit_d_origine(page, out)
    _attach_vertical_year(out)
    _mark_underlined(page, out)
    return out


_TEXTES = {}


def texte(page):
    """Le texte brut de la page (`page.get_text()`), déjà lu par `page_lines` s'il est passé."""
    return _TEXTES.get((page.parent.name, page.number)) or page.get_text()


def _gabarit_d_origine(page, lines):
    """Page redressée (`redresser`) : en-tête et pied imprimés dans le sens d'origine (numéro de page) sont
    désormais verticaux ; leur zone se lit dans le repère d'origine."""
    origine = _REDRESSEES.get(getattr(getattr(page, "parent", None), "name", None), {}).get(page.number)
    if not origine:
        return
    m, h = origine
    for l in lines:
        if l["vertical"]:
            r = pymupdf.Rect(l["bbox"]) * m
            if r.y1 <= actif().header_margin or r.y0 >= h - actif().footer_margin:
                l["zone"] = "entete" if r.y1 <= actif().header_margin else "pied"
                compte("page-tournee-gabarit")


def _mark_underlined(page, lines):
    """Marque `underlined` les lignes soulignées : des filets fins, juste sous la ligne, en couvrent
    presque toute la largeur (intertitres soulignés « 1.1 Situation actuelle »)."""
    hs = thin_segments(page)[0]
    if not hs:
        return
    for ln in lines:
        x0, _, x1, y1 = ln["bbox"]
        under = [r for r in hs if y1 - 3 <= r.y0 <= y1 + 2 and r.x1 > x0 and r.x0 < x1]
        if not under:
            continue
        # le numéro de tête (« 1.1. ») peut rester hors du soulignement : seul le libellé est souligné
        if LEADING_NUMBER.match(ln["text"].strip()) and 0 < min(r.x0 for r in under) - x0 <= 40:
            x0 = min(r.x0 for r in under)
        cover = sum(max(0, min(r.x1, x1) - max(r.x0, x0)) for r in under)
        if x1 - x0 > 0 and cover >= 0.85 * (x1 - x0):
            ln["underlined"] = True


LEADING_NUMBER = re.compile(r"^\d{1,2}(\.\d{1,2})*\.?\s")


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


_MOTS = {}


def mots(page, rect):
    """Les mots PyMuPDF de `rect` (`get_text("words", clip=…)`), lus une seule fois par page et par cadre : une
    même ligne se recoupe souvent plusieurs fois, et chaque lecture refait toute la page de texte."""
    key = (page.parent.name, page.number, tuple(rect))
    if key not in _MOTS:
        _MOTS[key] = page.get_text("words", clip=pymupdf.Rect(rect))
    return _MOTS[key]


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


def _merge_h_segments(segs, bars):
    """Recolle les segments horizontaux colinéaires qui se touchent (<= 0.5 pt) lorsqu'ils
    reconstituent la largeur d'un bandeau d'en-tête (filet dessiné par cellule)."""
    out = []
    for r in sorted(segs, key=lambda r: (round((r.y0 + r.y1) / 2, 1), r.x0)):
        ym = (r.y0 + r.y1) / 2
        if out and abs((out[-1].y0 + out[-1].y1) / 2 - ym) <= 0.6 and r.x0 <= out[-1].x1 + 0.5:
            out[-1] = pymupdf.Rect(out[-1].x0, min(out[-1].y0, r.y0), max(out[-1].x1, r.x1), max(out[-1].y1, r.y1))
        else:
            out.append(r)
    return [r for r in out if any(abs(b.x0 - r.x0) <= 4 and abs(b.x1 - r.x1) <= 4 for b in bars)]


def horizontal_rules(page):
    """Filets horizontaux longs (au moins `rule_min_width` du profil) et bandeaux de fond (rectangles pleins de 6 à 40 points)."""
    rules, raw_segs, bars = [], [], []
    min_width = actif().rule_min_width
    for r, _, fill in shapes(page):
        if r.height <= RULE_MAX_HEIGHT:
            if r.width >= min_width:
                rules.append(r)
            if r.width >= 5:
                raw_segs.append(r)
        elif r.width >= min_width and 6 <= r.height <= 40 and fill:
            bars.append(r)
    if bars:
        seen = {(round(r.x0, 1), round(r.y0, 1), round(r.x1, 1)) for r in rules}
        for r in _merge_h_segments(raw_segs, bars):
            if r.width >= min_width and (round(r.x0, 1), round(r.y0, 1), round(r.x1, 1)) not in seen:
                rules.append(r)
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


class CachedTable:
    """Ce que le parseur lit d'un tableau PyMuPDF : cadre, cellules, texte."""

    def __init__(self, d):
        self.bbox = tuple(d["bbox"])
        self.cells = [tuple(c) if c else None for c in d["cells"]]
        self.row_count, self.col_count = d["row_count"], d["col_count"]
        self._rows = d["rows"]

    def extract(self):
        return [list(r) for r in self._rows]

    @staticmethod
    def dump(t):
        return {"bbox": list(t.bbox), "cells": [list(c) if c else None for c in t.cells],
                "row_count": t.row_count, "col_count": t.col_count,
                "rows": t.extract()}


def _chemin_disque(pdf):
    return os.path.join(CACHE_DIR, f"{sha256(pdf)[:20]}-pymupdf{pymupdf.VersionBind}-v{TABLES_CACHE_VERSION}.json")


def tableaux_en_cache(pdf):
    """Les tableaux PyMuPDF du PDF `pdf` sont-ils déjà sur disque ? Sa construction n'appelle alors pas d'aide
    (`prefetch_tables`) et reste légère en mémoire (`parallele.MO_DOCUMENT_EN_CACHE`)."""
    return not os.environ.get("LPA38_SANS_CACHE") and os.path.isfile(pdf) and os.path.exists(_chemin_disque(pdf))


def _disk(doc):
    if os.environ.get("LPA38_SANS_CACHE"):
        return None
    name = doc.name
    if name not in _DISK:
        path = _chemin_disque(name)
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


def oublier():
    """Écrit les pages calculées sur disque, puis retire de la mémoire tout ce qui est gardé par page
    (tableaux, traits, mots, texte). Un processus qui construit plusieurs documents à la suite garderait sinon
    ceux de tous (plusieurs Go)."""
    flush_table_cache()
    _TABLES.clear()
    _DISK.clear()
    _SHAPES.clear()
    _MOTS.clear()
    _TEXTES.clear()


# PDF que MuPDF ne lit pas avec le réglage par défaut de `pymupdf.layout` : SHA-256 du PDF -> motif. Le modèle
# de mise en page de `find_tables` construit sa page de texte avec `TEXT_COLLECT_STRUCTURE`, `TEXT_TABLE_HUNT`,
# `TEXT_COLLECT_VECTORS` et `TEXT_LAZY_VECTORS` : sur certains PDF balisés, MuPDF 1.28.6 plante alors (erreur de
# segmentation). Sans le premier drapeau, il lit la page ; on ne l'enlève que pour ces PDF, pour que le cache
# reste ce que le réglage par défaut calcule (sur les repères balisés, l'enlever partout change 9 pages sur
# 1 084). Un nouveau cas se voit au build : « processus mort pendant <doc-id> ».
SANS_STRUCTURE = {
    "304be4726df8d38a36c925ab18d04051610035f65fb04dae06912bd4ac4925c2":
        "cour-des-comptes-2012-ralfss (Word 2010) : plante sur 296 pages sur 576",
    "51f74f0827388fd9ab05ab2a5c0d2b4022c11c5dcb3190270eb968e8ae2c8e1c":
        "cour-des-comptes-2013-neb-regimes-sociaux-et-de-retraite (Word 2010) : processus mort au build",
    "ceed74a3700af27b0775ea4e64e8381b35383864548caac9afb7fecea8fcba4d":
        "cour-des-comptes-2013-neb-sante (Word 2010) : processus mort au build",
    "d25ae2bbb6133ce0f86cdc00756105354667625617990e8e437d2204908980bf":
        "cour-des-comptes-2014-rbde (PDFMaker 10.1 pour Word) : processus mort au build",
    "ff9141de471bde1090910b7ba6b3334d6e1a7ee12a7ff70ec6fff6610a7dad95":
        "plr-2022-projet-de-loi (Acrobat 11) : processus mort au build",
    "8eef752bb1d51e2fbc5174bd0f72ec6818b95195718040ead5ed05f4f5f70295":
        "igf-2025-revue-depenses-associations (Acrobat 25.1) : processus mort au build",
}
_SANS_STRUCTURE = {}  # chemin du PDF -> dans SANS_STRUCTURE ?


def _sans_structure(pdf):
    if pdf not in _SANS_STRUCTURE:
        _SANS_STRUCTURE[pdf] = sha256(pdf) in SANS_STRUCTURE
    return _SANS_STRUCTURE[pdf]


def _page_de_texte(lire):
    """`create_stext_page` de `pymupdf.layout`, sans `TEXT_COLLECT_STRUCTURE` pour les PDF de SANS_STRUCTURE."""
    def page_de_texte(page, flags):
        if _sans_structure(page.parent.name):
            flags &= ~pymupdf.TEXT_COLLECT_STRUCTURE
        return lire(page, flags)
    page_de_texte.lpa38 = True
    return page_de_texte


def _find_tables(page):
    """Le calcul lui-même, sous la forme sérialisée."""
    from pymupdf.layout import pymupdf_util_base as base
    if not getattr(base.create_stext_page, "lpa38", False):
        base.create_stext_page = _page_de_texte(base.create_stext_page)
    try:
        raw = [t for t in page.find_tables().tables if t.row_count >= 2 and t.col_count >= 2]
        return [CachedTable.dump(t) for t in raw]
    except Exception:
        return []


def _find_tables_worker(args):
    path, pnos = args
    with pymupdf.open(path) as doc:
        redresser(doc)
        return [(pno, _find_tables(doc[pno])) for pno in pnos]


# Nombre de processus pour les pages hors cache (`lpa38.parallele` le fixe lors d'un build).
# 1 : tout dans le processus courant.
WORKERS = os.cpu_count() or 1


def _store(page_key, disk, pkey, dumped):
    # on relit toujours la forme sérialisée : avec ou sans cache, le parseur voit la même chose
    _TABLES[page_key] = [CachedTable(json.loads(json.dumps(d))) for d in dumped]
    if disk is not None:
        disk["pages"][pkey] = dumped
        disk["dirty"] = True


def prefetch_tables(doc, pnos):
    """Calcule d'un coup, en parallèle, les tableaux des pages `pnos` qui ne sont pas en cache.

    Le résultat est le même qu'avec `page_tables` page par page : seul le temps change.
    """
    disk = _disk(doc)
    todo = [p for p in pnos if (doc.name, p) not in _TABLES and (disk is None or _cle_cache(doc, p) not in disk["pages"])]
    workers = min(WORKERS, len(todo))
    if workers <= 1:
        return
    import concurrent.futures
    import multiprocessing
    # des paquets de pages contiguës, plus nombreux que les processus : la charge s'équilibre
    size = max(1, len(todo) // (workers * 4))
    chunks = [todo[i:i + size] for i in range(0, len(todo), size)]
    with concurrent.futures.ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("fork")) as ex:
        for part in ex.map(_find_tables_worker, [(doc.name, c) for c in chunks]):
            for pno, dumped in part:
                _store((doc.name, pno), disk, _cle_cache(doc, pno), dumped)
    flush_table_cache()


def page_tables(page):
    """Tableaux repérés par PyMuPDF sur une page, d'au moins deux rangées et deux colonnes.

    Le calcul est coûteux : il est gardé en mémoire et sur disque (voir CACHE_DIR). Pour beaucoup de
    pages, appeler d'abord `prefetch_tables`, qui les calcule en parallèle.
    """
    key = (page.parent.name, page.number)
    if key not in _TABLES:
        disk = _disk(page.parent)
        pkey = _cle_cache(page.parent, page.number)
        if disk is not None and pkey in disk["pages"]:
            _TABLES[key] = [CachedTable(d) for d in disk["pages"][pkey]]
        else:
            _store(key, disk, pkey, _find_tables(page))
    return _TABLES[key]
