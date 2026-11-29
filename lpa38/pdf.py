"""Extraction générique d'un PDF : lignes, styles de titres, blocs, marques, notes, tableaux, sommaire."""

import atexit
import collections
import hashlib
import json
import os
import re
import unicodedata

import pymupdf

HEADER_MARGIN = 55.0  # points depuis le haut : en-tête de page
FOOTER_MARGIN = 40.0  # points depuis le bas : pied de page
BULLETS = {"•", "▪", "◦", "", "", "■", "□", "➢", "►"}
# Tiret de liste : un tiret suivi d'une espace en début de ligne (« – la mesure… »). Jamais « -0,6 ».
DASH_ITEM = re.compile(r"^[–-]\s+\S")
MAX_HEADING_CHARS = 300
MAX_HEADING_LINES = 3
TERMINAL = tuple(".:;!?»)…")


def main_root(root):
    """Racine du dépôt principal, quand `root` est un worktree git (sinon `root` lui-même).

    `archive/` (les PDF), `.venv/` et `dist/` sont ignorés par git : un worktree neuf ne les a pas.
    """
    import subprocess
    try:
        common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root,
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return root
    common = os.path.abspath(os.path.join(root, common))
    return os.path.dirname(common) if os.path.basename(common) == ".git" else root


def source_path(root, rel):
    """Chemin d'un PDF de `archive/` : dans le dépôt, sinon dans le dépôt principal (worktree)."""
    p = os.path.join(root, rel)
    if os.path.exists(p):
        return p
    alt = os.path.join(main_root(root), rel)
    return alt if os.path.exists(alt) else p


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm(s):
    """Texte normalisé pour comparer deux libellés (casse, accents, espaces, ponctuation)."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# ---------------------------------------------------------------- lignes et styles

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
                "colored": best["color"] not in (0, 0x231F20, 0x1D1D1B),
            })
    return out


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

    def as_dict(self):
        return {"taille_corps": self.body, "tailles_titres": self.sizes}


def _inside(ln, rects):
    b = ln["bbox"]
    centre = pymupdf.Point((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    return any(r.contains(centre) for r in rects)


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
            if rects and _inside(ln, rects):
                continue
            if per_block[ln["block"]] >= 3 and ln["bbox"][2] - ln["bbox"][0] > 350:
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


# ---------------------------------------------------------------- texte et marques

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


def is_dash_item(txt, cur):
    """Vrai si la ligne `txt` ouvre un élément de liste à tiret.

    Elle commence par un tiret et une espace, et ne continue pas une phrase : c'est la première ligne
    du bloc, ou la ligne d'avant finit par « : », « ; » ou « . ». Sinon « … de 2018\\n– 2020 » serait
    pris pour une puce.
    """
    if not DASH_ITEM.match(txt):
        return False
    if cur is None or not cur["_lines"]:
        return True
    return cur["_lines"][-1]["text"].rstrip().endswith((":", ";", "."))


def _text_block(kind, lines, **extra):
    texte, marks = join_rich(lines, with_marks=kind != "titre")
    b = {"type": kind, "texte": texte, "bbox": union([l["bbox"] for l in lines]), **extra}
    if marks:
        b["marques"] = marks
    return b


# ---------------------------------------------------------------- sommaire

# Entrée de sommaire en une ligne : libellé, points de conduite, numéro de page.
LEADER_ENTRY = re.compile(r"^\s*(\S.*?)\s*\.{4,}\s*(\d{1,4})\s*$")


def page_number_rows(lines, width):
    """Rangées d'une page de sommaire : (lignes du libellé, numéro de page, ligne du numéro)."""
    rows = []
    for ln in sorted(lines, key=lambda l: (l["bbox"][1], l["bbox"][0])):
        if rows and abs(ln["bbox"][1] - rows[-1][0]["bbox"][1]) <= 3:
            rows[-1].append(ln)
        else:
            rows.append([ln])
    out = []
    for r in rows:
        r.sort(key=lambda l: l["bbox"][0])
        last = r[-1]
        lead = LEADER_ENTRY.match(last["text"])
        if len(r) >= 2 and re.fullmatch(r"\d{1,4}", last["text"].strip()) and last["bbox"][0] > width * 0.75:
            out.append((r[:-1], int(last["text"].strip()), last))
        elif lead and last["bbox"][2] > width * 0.75:
            # Libellé, points de conduite et numéro dans une seule ligne : « Introduction.....6 ».
            out.append((r[:-1] + [dict(last, text=lead.group(1))], int(lead.group(2)), last))
        else:
            out.append((r, None, None))
    return out


def is_toc_page(lines, width, n_pages):
    """Sommaire : au moins six libellés suivis d'un numéro de page, croissants et dans le document."""
    nums = [n for _, n, _ in page_number_rows(lines, width) if n is not None]
    return len(nums) >= 6 and nums == sorted(nums) and max(nums) <= n_pages + 20


def toc_items(lines, width, styles):
    """Un titre « Sommaire » éventuel, puis un bloc `sommaire` avec ses entrées."""
    rows = page_number_rows(lines, width)
    items, entries, pending = [], [], []
    for label, num, numline in rows:
        if num is None:
            if not entries and len(label) == 1 and styles.level(label[0]):
                items.append(_text_block("titre", label, niveau=styles.level(label[0])))
            else:
                pending.extend(label)
            continue
        lab = pending + label
        pending = []
        entries.append({"texte": join_lines(l["text"] for l in lab), "page": num,
                        "_x": min(l["bbox"][0] for l in lab), "_bold": any(l["bold"] for l in lab),
                        "_size": max(l["size"] for l in lab),
                        "_lines": lab + [numline]})
    # Niveau : le retrait, puis, à retrait égal, le corps (une partie en 10 pt, ses entrées en 9 pt).
    keys = sorted({(round(e["_x"] / 4), -e["_size"]) for e in entries})
    for e in entries:
        e["niveau"] = keys.index((round(e["_x"] / 4), -e["_size"])) + 1
    all_lines = [l for e in entries for l in e["_lines"]] + pending
    if entries:
        items.append({"type": "sommaire", "bbox": union([l["bbox"] for l in all_lines]),
                      "entrees": [{"texte": e["texte"], "page": e["page"], "niveau": e["niveau"]} for e in entries]})
    if pending:
        items.append(_text_block("paragraphe", pending))
    return items


# ---------------------------------------------------------------- blocs

NOTE_START = re.compile(r"^\[?(\d{1,3})\]?\s")
NOTE_SEARCH_PAGES = 12  # une note peut être regroupée en fin de partie, quelques pages plus loin
# appel de note « [1] » collé au mot, imprimé à la taille du corps (export de traitement de texte)
BRACKET_CALL = re.compile(r"(?<=[^\s\[(])\[(\d{1,2})\]")


def _block_items(lines, styles, page_height):
    """Transforme les lignes d'un bloc PyMuPDF en titres, paragraphes, puces ou notes."""
    if (len(lines) <= MAX_HEADING_LINES and all(styles.is_heading_line(l) for l in lines)):
        b = _text_block("titre", lines, niveau=min(styles.level(l) for l in lines))
        if len(b["texte"]) <= MAX_HEADING_CHARS:
            return [b]
    first = lines[0]
    # Note de bas de page : petit corps, bas de page, commence par un numéro en exposant ou suivi d'une espace.
    # La forme « [n] » est assez distinctive pour être acceptée partout sur la page.
    bracketed = re.match(r"^\[\d{1,3}\]", first["text"].strip())
    if first["size"] < styles.body - 0.5 and (bracketed or first["bbox"][1] > page_height * 0.6):
        lead = next((s for s in first["spans"] if s["t"].strip()), None)
        m = NOTE_START.match(first["text"].strip())
        if lead and (lead["sup"] and lead["t"].strip().isdigit() or m):
            numero = lead["t"].strip() if lead["sup"] and lead["t"].strip().isdigit() else m.group(1)
            if not bracketed:
                return [_text_block("note", lines, numero=numero)]
            # Notes « [1] … [2] … » d'un même bloc : chaque ligne qui commence par « [n] » ouvre une note.
            groups = []
            for ln in lines:
                if not groups or re.match(r"^\[\d{1,3}\]", ln["text"].strip()):
                    groups.append([ln])
                else:
                    groups[-1].append(ln)
            return [_text_block("note", g, numero=NOTE_START.match(g[0]["text"].strip()).group(1)) for g in groups]
    items, cur, pending_bullet = [], None, None
    for ln in lines:
        txt = ln["text"].strip()
        if txt in BULLETS:
            pending_bullet = ln
            continue
        lead = txt[:1]
        if pending_bullet is not None or (lead in BULLETS and len(txt) > 1) or is_dash_item(txt, cur):
            if pending_bullet is None:
                # retire la puce du premier span qui la porte
                ln = dict(ln, spans=[dict(s) for s in ln["spans"]])
                for s in ln["spans"]:
                    if s["t"].strip():
                        s["t"] = s["t"].replace(lead, "", 1)
                        break
            cur = {"type": "liste", "puce": pending_bullet["text"].strip() if pending_bullet else lead,
                   "_lines": [ln], "_extra": [pending_bullet] if pending_bullet else []}
            items.append(cur)
            pending_bullet = None
            continue
        if cur is None:
            cur = {"type": "paragraphe", "_lines": [], "_extra": []}
            items.append(cur)
        cur["_lines"].append(ln)
    if pending_bullet is not None:
        items.append({"type": "paragraphe", "_lines": [pending_bullet], "_extra": []})
    out = []
    for it in items:
        b = _text_block(it["type"], it["_lines"])
        if it["_extra"]:
            b["bbox"] = union([b["bbox"]] + [l["bbox"] for l in it["_extra"]])
        if it["type"] == "liste":
            b["puce"] = it["puce"]
        out.append(b)
    return out


UNIT = re.compile(r"^\(\s*en\s+[^()]{1,50}\)$", re.I)
VALUE = re.compile(r"^[-+–]?\s*(\d{1,3}(?:[ \u202f\xa0]\d{3})+|\d+)(?:[,.]\d+)?\s*(%|M€|Md€|€)?$")
NON_VALUES = {"nc", "nd", "ε", "-nc", "n.c.", "n.d.", "-", "–", "—"}
MAX_HEADER_ROWS = 5


def is_unit(text):
    return bool(UNIT.match((text or "").strip()))


def unit_label(raw):
    """« (en millions d’euros) » -> « millions d’euros »."""
    return re.sub(r"^\(\s*en\s+|\)$", "", raw.strip(), flags=re.I).strip()


def is_value(cell):
    c = (cell or "").strip()
    if not c:
        return False
    if c.lower() in NON_VALUES:
        return True
    # Une année seule est un libellé ; cinq chiffres ou plus sans espace, un code (numéro de mesure) :
    # en français, un montant de 10 000 ou plus s'écrit avec des espaces.
    return bool(VALUE.match(c)) and not re.fullmatch(r"(19|20)\d{2}|\d{5,}", c)


def is_group_row(r):
    """Rangée de regroupement : seule la première cellule est remplie (« Suppressions votées », « 1996 »)."""
    return len(r) > 1 and bool(r[0]) and not any(r[1:])


def is_continuation_row(r):
    """Fin d'une cellule commencée à la page précédente : une seule cellule remplie, pas la première.

    Dans un tableau d'une seule colonne, c'est une cellule qui commence par une minuscule.
    """
    if len(r) == 1:
        return bool(r[0]) and r[0][0].islower()
    filled = [c for c in r if c]
    return len(r) > 1 and not r[0] and len(filled) == 1


def is_code(cell):
    """Un code seul (numéro de mesure, cinq chiffres ou plus) : une donnée, jamais un libellé d'en-tête."""
    return bool(re.fullmatch(r"\d{5,}", (cell or "").strip()))


def header_row_count(rows):
    """Nombre de rangées d'en-tête : les premières rangées sans valeur ni code, jusqu'à une rangée de
    regroupement."""
    n = 0
    for r in rows[:MAX_HEADER_ROWS]:
        if any(is_value(c) or is_code(c) for c in r):
            break
        if n and is_group_row(r):
            break
        n += 1
    if not any(is_value(c) for r in rows for c in r):  # tableau sans valeurs : seule la première rangée est un en-tête
        n = min(1, len(rows))
    return n


def merge_header(rows, width):
    """Fusionne des rangées d'en-tête colonne par colonne : un libellé par colonne."""
    return [join_lines(r[i] for r in rows if i < len(r)) for i in range(width)]


def make_table(rows, header_rows=None):
    """`header_rows` impose le nombre de rangées d'en-tête quand la mise en page le dit (bandeau de fond)."""
    rows = [r for r in rows if any(r)]
    unit = None
    if rows and sum(1 for c in rows[0] if c) == 1 and is_unit(next(c for c in rows[0] if c)):
        unit = next(c for c in rows[0] if c)
        rows = rows[1:]
    width = max((len(r) for r in rows), default=0)
    n = header_row_count(rows) if header_rows is None else min(header_rows, len(rows))
    head, body = rows[:n], rows[n:]
    t = {"titre": None, "unite": unit_label(unit) if unit else None, "unite_brut": unit,
         "colonnes": merge_header(head, width) if head else [], "en_tetes": head, "lignes": body}
    set_groups(t)
    return t


TABLE_NOTE = re.compile(r"^(\*|\(\d+\)|\d+\s|Source|Note|Lecture|Champ)", re.I)


def set_groups(t):
    """Sépare les notes du tableau, puis liste les rangées de regroupement.

    Une rangée à une seule cellule qui commence par « * », « Source », « Note »… est une note du
    tableau, pas un groupe : elle sort des lignes et va dans `notes`.
    Une rangée de regroupement s'applique aux lignes qui la suivent, jusqu'à la suivante.
    """
    keep = []
    for r in t["lignes"]:
        if is_group_row(r) and TABLE_NOTE.match(r[0]):
            t.setdefault("notes", []).append(r[0])
        else:
            keep.append(r)
    t["lignes"] = keep
    groups = [{"ligne": i, "libelle": r[0]} for i, r in enumerate(t["lignes"]) if is_group_row(r)]
    if groups:
        t["groupes"] = groups
    else:
        t.pop("groupes", None)


def external_header_is_title(t, body_lines):
    """L'en-tête « externe » que PyMuPDF lit au-dessus du cadre est un morceau du titre qui précède
    le tableau quand la ligne d'où il vient déborde le cadre à gauche ou à droite (« Dépenses
    fi|scales par impôt », coupé au bord du tableau)."""
    bx0, by0, bx1, _ = t.bbox
    above = [l for l in body_lines if by0 - 30 <= l["bbox"][3] <= by0 + 2
             and l["bbox"][2] > bx0 and l["bbox"][0] < bx1]
    return bool(above) and all(l["bbox"][0] < bx0 - 3 or l["bbox"][2] > bx1 + 3 for l in above)


def spanning_group_rows(t, rows, body_lines, segments):
    """Une rangée de regroupement pleine largeur (« Suppressions proposées en PLF 2021 ») que PyMuPDF
    a rangée dans la colonne de son centre : une seule cellule remplie, pas la première, et aucun
    filet vertical ne traverse sa ligne. On la remet dans la première cellule, comme les autres
    rangées de groupe ; sinon elle reste dans l'en-tête ou passe pour une ligne vide."""
    if not segments:
        return rows
    bx0, by0, bx1, by1 = t.bbox
    seps = sorted({round(c[0], 1) for c in t.cells if c and c[0] > bx0 + 2})
    vs = segments[1]
    if not seps or not any(abs((v.x0 + v.x1) / 2 - x) <= 1.5 for v in vs for x in seps):
        return rows
    inside = [l for l in body_lines if bx0 - 3 <= l["bbox"][0] and l["bbox"][2] <= bx1 + 3
              and by0 - 2 <= (l["bbox"][1] + l["bbox"][3]) / 2 <= by1 + 2]
    out = []
    for r in rows:
        filled = [i for i, c in enumerate(r) if c]
        if len(r) > 1 and len(filled) == 1 and filled[0] > 0:
            same = [l for l in inside if clean_cell(l["text"]) == r[filled[0]]]
            if len(same) == 1:
                ym = (same[0]["bbox"][1] + same[0]["bbox"][3]) / 2
                if not any(abs((v.x0 + v.x1) / 2 - x) <= 1.5 and v.y0 <= ym <= v.y1 for v in vs for x in seps):
                    r = [r[filled[0]]] + [""] * (len(r) - 1)
        out.append(r)
    return out


RULE_BREAK_MIN = 15.0  # un blanc d'au moins cette hauteur dans les filets verticaux sépare deux tableaux


def split_at_rule_break(page, t, body_lines, segments):
    """Deux tableaux superposés, de mêmes colonnes, que PyMuPDF a lus comme un seul (« Bulletin
    Officiel des Finances Publiques », puis « Lois ») : chaque filet vertical de séparation
    s'interrompt sur un même blanc, et un bandeau de fond ouvre le second tableau juste en dessous.
    On refait alors chaque tableau sur ses filets : bandes entre le haut des filets verticaux, les
    filets horizontaux pleine largeur et leur bas. Renvoie la liste des tableaux refaits, ou None."""
    if not segments:
        return None
    hs, vs = segments
    bx0, by0, bx1, by1 = t.bbox
    seps = sorted({round(c[0], 1) for c in t.cells if c and c[0] > bx0 + 2})
    if not seps:
        return None
    runs = []
    for x in seps:
        segs = sorted((v.y0, v.y1) for v in vs if abs((v.x0 + v.x1) / 2 - x) <= 1.5
                      and v.y1 > by0 + 5 and v.y0 < by1 - 5)
        if len(segs) != 2 or segs[1][0] - segs[0][1] < RULE_BREAK_MIN:
            return None
        runs.append(segs)
    if any(abs(r[0][1] - runs[0][0][1]) > 1 or abs(r[1][0] - runs[0][1][0]) > 1 for r in runs):
        return None
    _, bars = _horizontal_rules(page)
    gap_end = runs[0][1][0]
    if not any(abs(b.y0 - gap_end) <= 2 and b.x1 > bx0 and b.x0 < bx1 for b in bars):
        return None
    xs0 = min(r.x0 for r in hs if r.width > (bx1 - bx0) * 0.8 and by0 - 30 < r.y0 < by1 + 30)
    xs1 = max(r.x1 for r in hs if r.width > (bx1 - bx0) * 0.8 and by0 - 30 < r.y0 < by1 + 30)
    cols = [xs0] + seps + [xs1]
    mid = lambda l: (l["bbox"][1] + l["bbox"][3]) / 2
    out = []
    for top, bottom in runs[0]:
        ys = sorted({round((r.y0 + r.y1) / 2, 1) for r in hs
                     if r.width >= 0.95 * (xs1 - xs0) and top + 2 < (r.y0 + r.y1) / 2 < bottom - 2})
        edges = [top] + ys + [bottom]
        rows = []
        for a, b in zip(edges, edges[1:]):
            lines = [l for l in body_lines if a <= mid(l) < b and xs0 - 3 <= l["bbox"][0] and l["bbox"][2] <= xs1 + 3]
            if lines:
                rows.append(_band_row(page, lines, cols, seps))
        if len(rows) < 2:
            return None
        out.append({"rows": rows, "rect": pymupdf.Rect(xs0, top, xs1, bottom)})
    return out


def table_item(t, grid=None, body_lines=(), segments=None):
    """Bloc tableau d'un tableau PyMuPDF, ou des rangées refaites sur ses filets (`grid_rows`)."""
    if grid:
        return {"type": "tableau", "bbox": [round(v, 1) for v in grid["rect"]], "tableau": make_table(grid["rows"])}
    rows = spanning_group_rows(t, [[clean_cell(c) for c in r] for r in t.extract()], body_lines, segments)
    if t.header.external and not external_header_is_title(t, body_lines):
        rows = [[clean_cell(n) for n in t.header.names]] + rows
    return {"type": "tableau", "bbox": [round(v, 1) for v in t.bbox], "tableau": make_table(rows)}


GRID_MAX_GAP = 120.0         # au-delà, deux filets ne bornent pas une même rangée
GROUP_ROW_MAX_HEIGHT = 30.0
GRID_MAX_MERGE = 2.0         # au plus, en moyenne, rangées PyMuPDF fondues en une rangée refaite


def _thin_segments(page):
    """Filets du dessin de la page : (horizontaux, verticaux), en rectangles."""
    hs, vs = [], []
    for d in page.get_drawings():
        paint = d.get("fill") or d.get("color")
        if paint and min(paint) > 0.8:  # fond clair : le bord d'un bandeau, pas un filet
            continue
        for it in d["items"]:
            if it[0] == "re":
                r = pymupdf.Rect(it[1])
            elif it[0] == "l":
                r = pymupdf.Rect(it[1], it[2])
                r.normalize()
            else:
                continue
            if r.height <= RULE_MAX_HEIGHT and r.width > r.height:
                hs.append(r)
            elif r.width <= RULE_MAX_HEIGHT and r.height > r.width:
                vs.append(r)
    return hs, vs


def _band_row(page, lines, cols, present):
    """Une rangée : le texte de chaque cellule. `present` : les séparations de colonnes qui ont un
    filet vertical dans cette bande. Une cellule qui en couvre plusieurs va dans la première."""
    bounds = [cols[0]] + present + [cols[-1]]
    pieces = []
    for l in lines:
        b = l["bbox"]
        if any(b[0] + 1 < x < b[2] - 1 for x in present):
            # une ligne qui franchit un filet vertical (« 2024 2025 ») se coupe par mots
            words = [w for w in page.get_text("words", clip=pymupdf.Rect(b)) if b[1] <= (w[1] + w[3]) / 2 <= b[3]]
            for c0, c1 in zip(bounds, bounds[1:]):
                ws = [w for w in words if c0 <= (w[0] + w[2]) / 2 < c1]
                if ws:
                    pieces.append(([min(w[0] for w in ws), b[1], max(w[2] for w in ws), b[3]],
                                   " ".join(w[4] for w in ws)))
        else:
            pieces.append((b, l["text"]))
    row = [""] * (len(cols) - 1)
    for c0, c1 in zip(bounds, bounds[1:]):
        cell = sorted((pc for pc in pieces if c0 - 1 <= (pc[0][0] + pc[0][2]) / 2 < c1 + 1),
                      key=lambda pc: (round(pc[0][1]), pc[0][0]))
        row[cols.index(c0)] = clean_cell(join_lines(pc[1] for pc in cell))
    return row


def grid_rows(page, t, body_lines, segments=None, others=()):
    """Les rangées d'un tableau à filets, refaites sur ses filets horizontaux pleine largeur.

    PyMuPDF se trompe sur deux mises en page de grille :
    - une rangée de groupe pleine largeur (« Suppressions votées »), sans filets verticaux, coupe
      la grille : PyMuPDF ne garde que le morceau du bas, et prend parfois la rangée de groupe pour
      un en-tête « externe » ;
    - dans une cellule à plusieurs paragraphes (intitulé, puis fondement juridique), il voit
      plusieurs rangées. S'ils sont séparés par un filet partiel, ce sont de vraies sous-rangées :
      on garde alors la lecture de PyMuPDF.
    On découpe alors le tableau en bandes, d'un filet pleine largeur au suivant. Au-dessus du
    tableau, on remonte tant que chaque bande est une rangée de la grille (un filet vertical à
    chaque séparation de colonnes) ou une rangée de groupe (aucun filet vertical, une ligne,
    peu haute), sans jamais entrer dans un autre tableau (`others`). Renvoie None si PyMuPDF
    avait déjà raison, ou si les filets ne bornent pas les rangées (filets d'en-tête seulement).
    """
    bx0, by0, bx1, by1 = t.bbox
    width = bx1 - bx0
    seps = sorted({round(c[0], 1) for c in t.cells if c and c[0] > bx0 + 2})
    if not seps:
        return None
    hs, vs = segments or _thin_segments(page)
    spans = collections.defaultdict(list)
    for r in hs:
        if r.x1 > bx0 - 2 and r.x0 < bx1 + 2:
            spans[round((r.y0 + r.y1) / 2)].append((max(r.x0, bx0), min(r.x1, bx1)))

    def covered(iv):
        total, end = 0.0, bx0
        for a, b in sorted(iv):
            if b > end:
                total += b - max(a, end)
                end = b
        return total

    full = sorted(y for y, iv in spans.items() if covered(iv) >= 0.95 * width)
    inside = [y for y in full if by0 - 2 <= y <= by1 + 2]
    if not inside:
        return None
    cols = [bx0] + seps + [bx1]
    mid = lambda l: (l["bbox"][1] + l["bbox"][3]) / 2

    def band_lines(a, b):
        return [l for l in body_lines if a <= mid(l) < b and bx0 - 3 <= l["bbox"][0] and l["bbox"][2] <= bx1 + 3]

    def present(a, b):
        ym = (a + b) / 2
        return [x for x in seps if any(abs((v.x0 + v.x1) / 2 - x) <= 1.5 and v.y0 <= ym <= v.y1 for v in vs)]

    above, low = [], inside[0]
    # on ne remonte que depuis un filet au ras du haut du tableau
    for up in reversed([y for y in full if y < inside[0] - 3] if inside[0] <= by0 + 3 else []):
        if low - up > GRID_MAX_GAP:
            break
        if any(o.intersects(pymupdf.Rect(bx0 + 1, up + 1, bx1 - 1, low - 1)) for o in others):
            break
        lines = band_lines(up, low)
        pr = present(up, low)
        if not lines:
            break
        group = not pr and low - up <= GROUP_ROW_MAX_HEIGHT \
            and max(l["bbox"][3] for l in lines) - min(l["bbox"][1] for l in lines) <= 12
        if len(pr) != len(seps) and not group:
            break
        above.insert(0, _band_row(page, lines, cols, pr))
        low = up
    top = low

    # Symétrique : une rangée de groupe a pu couper la grille et laisser le morceau du bas hors du
    # tableau. On descend depuis un filet au ras du bas, par rangées de la grille, rangées de groupe,
    # ou rangées de total (filets verticaux sur les dernières séparations seulement).
    start = [y for y in full if abs(y - by1) <= 3]
    below, high = [], (start[-1] if start else inside[-1])
    for down in ([y for y in full if y > high + 3] if start else []):
        if down - high > GRID_MAX_GAP:
            break
        if any(o.intersects(pymupdf.Rect(bx0 + 1, high + 1, bx1 - 1, down - 1)) for o in others):
            break
        lines = band_lines(high, down)
        pr = present(high, down)
        if not lines and len(pr) == len(seps):
            high = down  # rangée vide de la grille
            continue
        if not lines:
            break
        group = not pr and down - high <= GROUP_ROW_MAX_HEIGHT \
            and max(l["bbox"][3] for l in lines) - min(l["bbox"][1] for l in lines) <= 12
        if not (group or (pr and pr == seps[len(seps) - len(pr):])):
            break
        below.append(_band_row(page, lines, cols, pr))
        high = down
    descended = len(below)
    if start and (below or high == start[-1]) and not [y for y in full if y > high + 3]:
        # En bas de page, la dernière rangée n'a pas de filet dessous (le tableau continue page
        # suivante) : une rangée de la grille bornée par ses filets verticaux, ou une rangée de
        # groupe qui est la dernière ligne de la page.
        tops = [v for v in vs if v.y0 <= high + 2 and v.y1 > high + 5 and any(abs((v.x0 + v.x1) / 2 - x) <= 1.5 for x in seps)]
        if len({round((v.x0 + v.x1) / 2) for v in tops}) == len(seps):
            end = min(v.y1 for v in tops)
            lines = band_lines(high, end)
            if lines and end - high <= GRID_MAX_GAP:
                below.append(_band_row(page, lines, cols, present(high, end)))
                high = end
        lines = band_lines(high, high + GROUP_ROW_MAX_HEIGHT)
        if lines and not tops and not present(high, high + GROUP_ROW_MAX_HEIGHT) \
                and not any(TABLE_NOTE.match(l["text"].strip()) for l in lines) \
                and max(l["bbox"][3] for l in lines) - min(l["bbox"][1] for l in lines) <= 12 \
                and not any(mid(l) > high for l in body_lines if l not in lines):
            below.append(_band_row(page, lines, cols, []))
            high = max(l["bbox"][3] for l in lines)

    # Vérifié après le bas de page : une rangée de groupe en bas de page peut précéder la dernière
    # rangée de la grille, qui n'a pas de filet dessous.
    if descended and not any(len(r) == len(seps) + 1 and all(r) for r in below):
        below = []  # aucune vraie rangée de la grille : ce n'est pas la suite du tableau
    edges = ([by0] if inside[0] > by0 + 3 else []) + inside + ([by1] if by1 > inside[-1] + 3 else [])
    rows = []
    for a, b in zip(edges, edges[1:]):
        lines = band_lines(a, b) if b - a >= 3 else []
        if lines:
            rows.append(_band_row(page, lines, cols, present(a, b)))
    if below:
        return {"rows": above + rows + below,
                "rect": pymupdf.Rect(bx0, min(top, by0), bx1, max(high, by1))}
    if not above:
        # Un filet partiel dans une bande sépare des sous-rangées voulues : PyMuPDF a raison.
        if any(r.width >= 30 and r.x0 >= bx0 - 2 and r.x1 <= bx1 + 2 and a + 2 < (r.y0 + r.y1) / 2 < b - 2
               for r in hs for a, b in zip(edges, edges[1:])):
            return None
        native = [r for r in t.extract() if any(r)]
        if not (len(native) <= GRID_MAX_MERGE * len(rows) and len(rows) < len(native)):
            return None
    return {"rows": above + rows, "rect": pymupdf.Rect(bx0, min(top, by0), bx1, by1)}


def attach_units(body):
    """Rattache un paragraphe « (en millions d’euros) » au tableau qu'il précède sur la page."""
    out = []
    for i, b in enumerate(body):
        if b["type"] == "paragraphe" and is_unit(b["texte"]):
            nxt = next((x for x in body[i + 1:] if x["type"] != "note"), None)
            if nxt and nxt["type"] == "tableau" and 0 <= nxt["bbox"][1] - b["bbox"][3] < 30 \
                    and not nxt["tableau"]["unite_brut"]:
                set_unit(nxt, b)
                continue
        out.append(b)
    return out


def set_unit(table_block, unit_block):
    t = table_block["tableau"]
    t["unite_brut"] = unit_block["texte"]
    t["unite"] = unit_label(unit_block["texte"])
    table_block["unite_bbox"] = {"page": unit_block.get("page"), "bbox": unit_block["bbox"]}


RULE_MAX_HEIGHT = 1.5   # un filet : un trait ou un rectangle très plat
RULE_MIN_WIDTH = 150.0
BAR_ROW_MAX = 60.0     # hauteur maximale d'une rangée entre un bandeau d'en-tête et le premier filet
RULE_MAX_GAP = 120.0    # au-delà, deux filets n'appartiennent pas au même tableau
COLUMN_GAP = 10.0       # largeur minimale d'une colonne vide entre deux colonnes de texte


def _horizontal_rules(page):
    rules, bars = [], []
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "re":
                r = pymupdf.Rect(it[1])
            elif it[0] == "l":
                r = pymupdf.Rect(it[1], it[2])
                r.normalize()
            else:
                continue
            if r.width >= RULE_MIN_WIDTH and r.height <= RULE_MAX_HEIGHT:
                rules.append(r)
            elif r.width >= RULE_MIN_WIDTH and 6 <= r.height <= 40 and d.get("fill"):
                bars.append(r)
    # les bords d'un bandeau (souvent de fins rectangles) font partie du bandeau, pas des filets
    rules = [r for r in rules if not any(b.y0 - 1 <= r.y0 and r.y1 <= b.y1 + 0.2 and abs(b.x0 - r.x0) <= 4
                                         for b in bars)]
    return rules, bars


def _columns(lines, x0, x1):
    """Bornes des colonnes : les bandes verticales où aucune ligne de texte n'est imprimée."""
    covered = []
    for ln in lines:
        covered.append((ln["bbox"][0], ln["bbox"][2]))
    covered.sort()
    cols, start, end = [], None, None
    for a, b in covered:
        if start is None:
            start, end = a, b
        elif a - end >= COLUMN_GAP:
            cols.append((start, end))
            start, end = a, b
        else:
            end = max(end, b)
    if start is not None:
        cols.append((start, end))
    return cols or [(x0, x1)]


def ruled_tables(page, body_lines, taken):
    """Tableaux sans filets verticaux : des filets horizontaux de même largeur, empilés.

    Chaque bande entre deux filets est une rangée. Un bandeau de fond juste au-dessus du premier
    filet est l'en-tête. La dernière rangée, sans filet en dessous, s'étend tant que le texte suit
    dans la largeur du tableau. Les colonnes se déduisent des blancs verticaux du texte.
    """
    rules, bars = _horizontal_rules(page)
    spans = collections.defaultdict(list)
    for r in rules:
        spans[(round(r.x0 / 3), round(r.x1 / 3))].append(r)
    out = []
    for group in spans.values():
        ys = sorted({round((r.y0 + r.y1) / 2, 1) for r in group})
        runs, cur = [], [ys[0]] if ys else []
        for y in ys[1:]:
            if y - cur[-1] <= RULE_MAX_GAP:
                cur.append(y)
            else:
                runs.append(cur)
                cur = [y]
        if cur:
            runs.append(cur)
        x0, x1 = min(r.x0 for r in group), max(r.x1 for r in group)
        for ys_run in runs:
            if len(ys_run) < 3 or ys_run[0] < HEADER_MARGIN:
                continue
            inside = lambda ln: ln["bbox"][0] >= x0 - 3 and ln["bbox"][2] <= x1 + 3
            bands = []
            bar = next((b for b in bars if abs(b.y1 - ys_run[0]) <= 3 and abs(b.x0 - x0) <= 4), None)
            if bar is not None:
                bands.append((bar.y0, ys_run[0], True))
            else:
                # bandeau d'en-tête sans filet dessous : la première rangée va du bandeau au premier filet
                bar = next((b for b in bars if 0 < ys_run[0] - b.y1 <= BAR_ROW_MAX
                            and abs(b.x0 - x0) <= 4 and abs(b.x1 - x1) <= 4), None)
                between = [l for l in body_lines if bar is not None
                           and bar.y1 - 1 <= l["bbox"][1] and l["bbox"][3] <= ys_run[0] + 1]
                if between and all(inside(l) for l in between):
                    bands += [(bar.y0, bar.y1, True), (bar.y1, ys_run[0], False)]
            bands += [(a, b, False) for a, b in zip(ys_run, ys_run[1:])]
            # rangée finale sans filet en dessous : le texte qui suit sans blanc, dans la largeur du tableau
            after = sorted((l for l in body_lines if inside(l) and l["bbox"][1] >= ys_run[-1] - 1),
                           key=lambda l: l["bbox"][1])
            bottom, last = ys_run[-1], ys_run[-1]
            for l in after:
                if l["bbox"][1] - last > 6:
                    break
                last = bottom = l["bbox"][3]
            if bottom > ys_run[-1]:
                bands.append((ys_run[-1], bottom + 0.5, False))
            top = bands[0][0]
            region = pymupdf.Rect(x0, top, x1, bands[-1][1])
            if any(region.intersects(t) for t in taken):
                continue
            mid = lambda l: (l["bbox"][1] + l["bbox"][3]) / 2
            lines = [l for l in body_lines if inside(l) and top <= mid(l) <= region.y1]
            if not lines:
                continue
            cols = _columns(lines, x0, x1)
            rows, n_head = [], 0
            for a, b, is_head in bands:
                band = [l for l in lines if a <= mid(l) < b]
                if not band:
                    continue
                row = []
                for c0, c1 in cols:
                    cell = sorted((l for l in band if l["bbox"][0] >= c0 - 1 and l["bbox"][2] <= c1 + 1),
                                  key=lambda l: (l["bbox"][1], l["bbox"][0]))
                    row.append(join_lines(l["text"] for l in cell))
                rows.append(row)
                n_head += is_head
            out.append({"type": "tableau", "bbox": [round(v, 1) for v in region],
                        "tableau": make_table(rows, header_rows=n_head)})
    return out


def furniture(lines, kind):
    if not lines:
        return []
    return [{"type": kind, "bbox": union([l["bbox"] for l in lines]),
             "texte": join_lines(l["text"] for l in sorted(lines, key=lambda l: l["bbox"][0]))}]


_TABLES = {}

# Cache sur disque des tableaux repérés par PyMuPDF. `find_tables` fait l'essentiel du temps de
# construction, et son résultat ne dépend que du PDF et de PyMuPDF : une règle du parseur, qui
# travaille après lui, ne l'invalide pas. Clé : SHA-256 du PDF, version de PyMuPDF, version du
# format du cache. Pour s'en passer : LPA38_SANS_CACHE=1.
TABLES_CACHE_VERSION = 1
# Le cache est partagé avec le dépôt principal quand on travaille dans un worktree.
CACHE_DIR = os.environ.get("LPA38_CACHE") or os.path.join(
    main_root(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "dist", "cache", "tables")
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


def generic_page(page, lines, styles):
    """Blocs d'une page sans parseur dédié, dans l'ordre de lecture."""
    h, w = page.rect.height, page.rect.width
    head = [l for l in lines if zone(l, h) == "entete"]
    foot = [l for l in lines if zone(l, h) == "pied"]
    body_lines = [l for l in lines if zone(l, h) == "corps"]
    if is_toc_page(body_lines, w, page.parent.page_count):
        return furniture(head, "entete-page") + toc_items(body_lines, w, styles) + furniture(foot, "pied-page")
    tabs = page_tables(page)
    segments = _thin_segments(page) if tabs else None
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
        b = ln["bbox"]
        centre = pymupdf.Point((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        if any(r.contains(centre) for r in rects):
            continue
        groups.setdefault(ln["block"], []).append(ln)
    body = []
    for grp in groups.values():
        body.extend(_block_items(grp, styles, h))
    body.extend(table_item(t, g, body_lines, segments) for t, g in zip(tabs, grids))
    body.extend(ruled)
    body.sort(key=lambda it: (it["type"] == "note", round(it["bbox"][1] / 3), it["bbox"][0]))
    body = attach_units(merge_within_page(body))
    return furniture(head, "entete-page") + body + furniture(foot, "pied-page")


# ---------------------------------------------------------------- liens dans le document

def page_offset(all_lines, heights):
    """Décalage entre numéro imprimé et numéro de page du PDF, lu dans les en-têtes et pieds de page."""
    votes = collections.Counter()
    for pno, lines in enumerate(all_lines):
        for ln in lines:
            if zone(ln, heights[pno]) != "corps" and re.fullmatch(r"\d{1,4}", ln["text"].strip()):
                votes[pno + 1 - int(ln["text"].strip())] += 1
    return votes.most_common(1)[0][0] if votes else 0


def resolve_links(blocks, offset):
    """Relie les entrées du sommaire à leurs titres, et les appels de note à leurs notes."""
    by_page = collections.defaultdict(list)
    for b in blocks:
        by_page[b["page"]].append(b)
        for s in b.get("suite", []):
            by_page[s["page"]].append(b)
    for b in blocks:
        if b["type"] == "sommaire":
            for e in b["entrees"]:
                target = e["page"] + offset
                key = norm(e["texte"])
                cands = [x for x in by_page.get(target, []) if x["type"] == "titre"]
                hit = next((x for x in cands if norm(x["texte"]) == key), None) or \
                    next((x for x in cands if key and (norm(x["texte"]).startswith(key) or key.startswith(norm(x["texte"])))), None)
                e["page_pdf"] = target
                e["cible"] = hit["id"] if hit else f"page-{target}"
    def notes_at(p, num):
        return [x for x in by_page.get(p, []) if x["type"] == "note" and x.get("numero") == num]

    # Les appels : exposants numériques, et appels « [n] » imprimés à la taille du corps.
    calls = []
    for b in blocks:
        for m in b.get("marques", []):
            if m["type"] != "exposant":
                continue
            num = b["texte"][m["debut"]:m["fin"]].strip()
            if num.isdigit():
                calls.append((b, m, num))
        if b["type"] in ("paragraphe", "liste"):
            taken = [(m["debut"], m["fin"]) for m in b.get("marques", []) if m["type"] == "exposant"]
            for g in BRACKET_CALL.finditer(b["texte"]):
                if any(d < g.end() and g.start() < f for d, f in taken):
                    continue
                if any(notes_at(p, g.group(1)) for p in range(b["page"], b["page"] + NOTE_SEARCH_PAGES)):
                    m = {"type": "exposant", "debut": g.start(), "fin": g.end()}
                    b.setdefault("marques", []).append(m)
                    b["marques"].sort(key=lambda x: (x["debut"], -x["fin"]))
                    calls.append((b, m, g.group(1)))
    # Chaque appel va à la note la plus proche, de préférence à une note pas encore prise :
    # deux séries de notes « [1] [2] » sur une même page (bas de page, puis fin de partie)
    # vont chacune à leurs appels.
    # On ne cherche que sur la page de la note la plus proche : un second appel vers une note
    # déjà prise y reste relié, au lieu d'aller à une note de même numéro plus loin.
    located = []
    for b, m, num in calls:
        p = next((p for p in range(b["page"], b["page"] + NOTE_SEARCH_PAGES) if notes_at(p, num)), None)
        if p is not None:
            located.append((p - b["page"], p, b, m, num))
    claimed = set()
    for _, p, b, m, num in sorted(located, key=lambda c: c[0]):
        cands = notes_at(p, num)
        note = next((x for x in cands if x["id"] not in claimed), cands[0])
        claimed.add(note["id"])
        m["note"] = note["id"]
        note.setdefault("appels", []).append(b["id"])


def continues(prev, cur):
    """Vrai si le paragraphe `cur` est la suite de `prev` (coupé par la mise en page)."""
    if prev["type"] not in ("paragraphe", "liste") or cur["type"] != "paragraphe":
        return False
    a, b = prev["texte"].rstrip(), cur["texte"].lstrip()
    if not b:
        return False
    starts_low = b[:1].islower() or (b[:1] == "(" and b[1:2].islower())
    if not starts_low:
        return False
    return not a.endswith(TERMINAL) or (a.endswith("»") and b[:1] == "(")


def _merge_into(prev, cur):
    shift = len(prev["texte"]) + 1
    prev["texte"] = prev["texte"] + " " + cur["texte"]
    if cur.get("marques"):
        prev.setdefault("marques", []).extend(
            dict(m, debut=m["debut"] + shift, fin=m["fin"] + shift) for m in cur["marques"])


def merge_within_page(body):
    out = []
    for b in body:
        prev = out[-1] if out else None
        if prev is not None and continues(prev, b) and abs(prev["bbox"][0] - b["bbox"][0]) < 6 \
                and 0 <= b["bbox"][1] - prev["bbox"][3] < 12:
            _merge_into(prev, b)
            prev["bbox"] = union([prev["bbox"], b["bbox"]])
            continue
        if prev is not None and continues_heading(prev, b):
            prev["texte"] = prev["texte"].rstrip() + " " + b["texte"].lstrip()
            prev["bbox"] = union([prev["bbox"], b["bbox"]])
            continue
        out.append(b)
    return out


def continues_heading(prev, cur):
    """Vrai si le titre `cur` est la fin du titre `prev`, renvoyée à la ligne avec un retrait
    (« P169 – … avec la » / « Nation ») : même niveau, juste en dessous, plus à droite."""
    if prev["type"] != "titre" or cur["type"] != "titre" or prev.get("niveau") != cur.get("niveau"):
        return False
    if prev["texte"].rstrip().endswith(TERMINAL):
        return False
    gap = cur["bbox"][1] - prev["bbox"][3]
    return -1 <= gap < 4 and cur["bbox"][0] > prev["bbox"][0] + 5 and cur["bbox"][0] < prev["bbox"][2]


def _first_body(items):
    return next((i for i, b in enumerate(items) if b["type"] not in ("entete-page", "pied-page")), None)


def _last_body(items):
    return next((b for b in reversed(items) if b["type"] not in ("entete-page", "pied-page", "note")
                 and not b.get("_drop")), None)


def merge_tables_across_pages(prev_items, items):
    """Recolle un tableau coupé par un changement de page, et rattache une unité restée en bas de page.

    - Un paragraphe d'unité en fin de page précédente va au tableau qui ouvre la page suivante.
    - Un tableau qui ouvre la page continue celui qui finit la page précédente s'il a le même
      nombre de colonnes et pas d'en-tête, ou le même en-tête répété (mêmes libellés de colonnes,
      même si leur découpe en rangées diffère). Une rangée qui suit l'en-tête répété et finit une
      cellule de la page précédente (`is_continuation_row`) est rendue aux lignes.
    - Une légende réimprimée au-dessus du tableau qui ouvre la page (`repeated_caption`) ne
      l'empêche pas d'ouvrir la page : elle sort du corps et va dans `repetes`.
    Le bloc rattaché est marqué `_drop` (page précédente) ou retiré (page courante).
    """
    i = _first_body(items)
    if i is None:
        return items
    prev = _last_body(prev_items)
    if prev is None:
        return items
    caption = None
    if items[i]["type"] == "paragraphe" and i + 1 < len(items) and items[i + 1]["type"] == "tableau" \
            and repeated_caption(prev_items, prev, items[i]):
        caption, i = items[i], i + 1
    cur = items[i]
    if cur["type"] != "tableau":
        return items
    if prev["type"] == "paragraphe" and is_unit(prev["texte"]) and not cur["tableau"]["unite_brut"]:
        set_unit(cur, prev)
        prev["_drop"] = True
        prev = _last_body(prev_items)
        return items
    if prev["type"] != "tableau":
        return items
    pt, ct = prev["tableau"], cur["tableau"]
    width = lambda t: max([len(r) for r in t["en_tetes"] + t["lignes"]] or [0])
    if width(pt) != width(ct):
        return items
    rows = list(ct["lignes"])
    same_head = bool(ct["en_tetes"]) and ct["colonnes"] == pt["colonnes"]
    if ct["en_tetes"] and not same_head:
        # En-tête répété suivi de la fin d'une cellule de la page précédente, prise à tort pour une
        # rangée d'en-tête : on garde l'en-tête répété, la suite retourne aux lignes.
        for k in range(1, len(ct["en_tetes"])):
            if merge_header(ct["en_tetes"][:k], width(ct)) == pt["colonnes"] \
                    and is_continuation_row(ct["en_tetes"][k]):
                rows = ct["en_tetes"][k:] + rows
                ct["en_tetes"] = ct["en_tetes"][:k]
                same_head = True
                break
    if ct["en_tetes"] and not same_head:
        # Un « en-tête » qui commence par la fin d'une cellule de la page précédente n'en est pas un.
        if not is_continuation_row(ct["en_tetes"][0]):
            return items
        rows = ct["en_tetes"] + rows
    # La première rangée peut être le haut de la rangée suivante, coupée en deux : une seule cellule,
    # qui commence par une majuscule, et que la rangée suivante continue par une minuscule.
    if len(rows) > 1 and is_continuation_row(rows[0]) and len(rows[0]) > 1 and starts_split_row(rows[0], rows[1]):
        k = next(n for n, c in enumerate(rows[0]) if c)
        rows[1] = list(rows[1])
        rows[1][k] = join_lines([rows[0][k], rows[1][k]])
        pt["rangees_recollees"] = pt.get("rangees_recollees", 0) + 1
        rows = rows[1:]
    # La première rangée peut finir une cellule de la dernière rangée de la page précédente.
    elif rows and is_continuation_row(rows[0]) and pt["lignes"]:
        last = pt["lignes"][-1]
        for k, c in enumerate(rows[0]):
            if c and k < len(last):
                last[k] = join_lines([last[k], c])
        pt["rangees_recollees"] = pt.get("rangees_recollees", 0) + 1
        rows = rows[1:]
    first_new_row = len(pt["lignes"])
    pt["lignes"].extend(rows)
    pt.setdefault("notes", []).extend(ct.get("notes", []))
    if not pt["notes"]:
        pt.pop("notes")
    set_groups(pt)
    # Ce qui est réimprimé en haut de page (en-tête, unité) sort du tableau, mais reste noté avec sa page.
    rep = {}
    if caption is not None:
        rep["legende"] = caption["texte"]
    if same_head:
        rep["en_tetes"] = ct["en_tetes"]
    if ct.get("unite_brut"):
        rep["unite_brut"] = ct["unite_brut"]
        if not pt.get("unite_brut"):
            pt["unite_brut"], pt["unite"] = ct["unite_brut"], ct["unite"]
    if rep:
        pt.setdefault("repetes", []).append({"page": cur["page"], **rep})
    prev.setdefault("suite", []).append({"page": cur["page"], "bbox": cur["bbox"], "ligne": first_new_row})
    start = i - 1 if caption is not None else i
    return items[:start] + items[i + 1:]


STAR_NOTE = re.compile(r"^(\*+)\s*\S")


def _has_star_mark(t, stars):
    """Vrai si le tableau porte l'appel « * » (exactement ce nombre d'étoiles) dans un titre, une colonne
    ou une cellule : « SOLDE* », « 620* », « Chiffrage pour 2021* »."""
    mark = re.compile(r"(?<!\*)" + re.escape(stars) + r"(?!\*)")
    cells = [t.get("titre") or ""] + (t.get("colonnes") or []) + [c for r in t["en_tetes"] + t["lignes"] for c in r]
    return any(mark.search(c or "") for c in cells)


def attach_table_notes(blocks):
    """Rend à son tableau une note « * … » imprimée juste sous lui, hors de sa grille.

    Le paragraphe suit le tableau (ou une autre note du même tableau), sur la dernière page du tableau,
    et le tableau porte l'appel avec le même nombre d'étoiles (« SOLDE** » pour « ** Un signe… »).
    La note va dans `notes`, et le paragraphe sort du corps. Les identifiants des autres blocs ne
    bougent pas.
    """
    out, table = [], None
    for b in blocks:
        if b["type"] in ("entete-page", "pied-page"):
            out.append(b)
            continue
        if b["type"] == "tableau":
            table = b
            out.append(b)
            continue
        m = STAR_NOTE.match(b.get("texte") or "") if b["type"] == "paragraphe" else None
        if table is not None and m:
            t = table["tableau"]
            last_page = (table.get("suite") or [{"page": table["page"]}])[-1]["page"]
            if b["page"] == last_page and _has_star_mark(t, m.group(1)):
                t.setdefault("notes", []).append(b["texte"])
                continue
        table = None
        out.append(b)
    return out


def starts_split_row(top, nxt):
    """Vrai si `top` (une seule cellule remplie) est le début de la rangée `nxt` : la cellule de `top`
    commence par une majuscule et celle de `nxt`, dans la même colonne, par une minuscule."""
    k = next((n for n, c in enumerate(top) if c), None)
    if k is None or k >= len(nxt) or not nxt[k]:
        return False
    return top[k][:1].isupper() and nxt[k][:1].islower() and sum(1 for c in nxt if c) > 1


def _norm_text(s):
    return " ".join((s or "").replace("\xa0", " ").replace(" ", " ").split())


def repeated_caption(prev_items, prev, para):
    """Vrai si `para` réimprime la légende du tableau `prev` : le paragraphe qui précède `prev` sur sa page.

    Exemple (PLF 2021 à 2024, bilan des mesures) : « Augmentation (+) ou diminution (-) des recettes
    fiscales de l'État en conséquence de la mesure (en M€) » au-dessus du tableau, sur chaque page.
    """
    if prev["type"] != "tableau":
        return False
    k = next((n for n, b in enumerate(prev_items) if b is prev), None)
    before = next((b for b in reversed(prev_items[:k] if k is not None else [])
                   if b["type"] not in ("entete-page", "pied-page")), None)
    return before is not None and before["type"] == "paragraphe" \
        and _norm_text(before["texte"]) == _norm_text(para["texte"])


def merge_across_pages(prev_items, items):
    """Rattache au dernier paragraphe de la page précédente un paragraphe qui le continue.

    Condition : le paragraphe précédent ne finit pas par une ponctuation finale et le
    suivant commence par une minuscule. Renvoie les blocs restants de la nouvelle page.
    """
    prev = _last_body(prev_items)
    first_i = next((i for i, b in enumerate(items) if b["type"] not in ("entete-page", "pied-page")), None)
    if prev is None or first_i is None:
        return items
    cur = items[first_i]
    if not continues(prev, cur):
        return items
    _merge_into(prev, cur)
    prev.setdefault("suite", []).append({"page": cur["page"], "bbox": cur["bbox"]})
    return items[:first_i] + items[first_i + 1:]
