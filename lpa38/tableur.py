"""Extraction d'un tableur officiel (`.xlsx`, `.xls`, `.csv`, ou `.zip` de CSV) dans le format commun : blocs
et tableaux.

Un onglet tient lieu de page (`page` = rang de l'onglet, à partir de 1). Chaque onglet donne un titre (son nom),
des paragraphes (les cellules isolées au-dessus et au-dessous d'un tableau : notes, légendes) et des tableaux.
`bbox` est en cellules : `[colonne de début, rangée de début, colonne de fin, rangée de fin]`, numérotées comme
dans le tableur (colonne A = 1, rangée 1 = 1). Un tableau garde aussi `feuille`, `plage` (« A3:H471 ») et
`rangees_source` (la rangée du tableur de chaque rangée de `lignes`) : la cellule `lignes[i][j]` est
`feuille!<colonne>{rangees_source[i]}`, la colonne étant `plage` décalée de `j`.

Le texte d'une cellule est celui qu'affiche le tableur selon son format de nombre, à la française (« 6 420 »,
« 18,6 », « 040101 » pour le format `000000`, « 295 738 » pour 295 737 741 835 au format `#,##0,,`, qui affiche
des millions ; « - » pour zéro si le format le dit) : c'est ce que lit `structure.table_values`, comme un PDF.
Quand la valeur enregistrée est plus précise que l'affichage, `exactes` la garde, dans l'unité de l'affichage
(`[rangée, colonne, valeur]` : 295 737,741835 ; `affichee`).

Lecture : où s'arrête l'en-tête. Les colonnes « de nombres » sont celles où les nombres (ou les codes faits de
chiffres) l'emportent sur le texte, mesurées sur le bas de la zone. Une rangée est d'en-tête si elle porte une
cellule de texte fusionnée sur plusieurs colonnes (une fusion verticale, ou d'un nombre, est une mise en page
du corps), ou du texte dans une colonne de nombres sans aucun montant dans ces colonnes (« Inexistant en 2020 »
à côté de montants est du corps ; une année n'est pas un montant). Le corps commence à la première de deux rangées d'au moins
deux cellules qui n'en sont pas (les rangées d'une seule cellule entre elles sont des suites de texte et n'y
comptent pas). Au-dessus de l'en-tête, une rangée d'une seule cellule (non fusionnée, ou fusionnée sur toute la
largeur du tableau), ou d'une cellule longue, est une note.

Un CSV est un onglet sans format : le texte d'une cellule est celui du fichier. Un zip de CSV (les « données
chiffrées » des lois relatives aux résultats) est un classeur dont chaque CSV est un onglet, dans l'ordre du zip ;
le catalogue peut en écarter (`ignorer` : `[{"membre": <texte du nom>, "pourquoi": …}]`, repris en provenance).
"""

import csv
import datetime
import io
import os
import re
import sys
import zipfile

from .parseur.modele import Cellule
from .parseur.pipeline import compte

EXTENSIONS = (".xlsx", ".xls", ".csv", ".zip")
MAX_ENTETE = 6        # rangées d'en-tête au plus
NOTE_LONGUE = 100     # une cellule plus longue n'est pas un en-tête : une note
REGISTRE = 5000       # un tableau sans fusion dans le corps, d'au moins autant de rangées : un registre (Parquet seul)
APERCU = 20           # les rangées d'un registre publiées dans le texte
ETATS = {"nc", "nd", "ε", "-", "–", "—", "n.c.", "n.d."}
_NOMBRE = re.compile(r"^-?\d+([,.]\d+)?$")


def est_tableur(fichier):
    return os.path.splitext(fichier)[1].lower() in EXTENSIONS


def lettre(c):
    """Colonne du tableur (1 = A)."""
    s = ""
    while c:
        c, r = divmod(c - 1, 26)
        s = chr(65 + r) + s
    return s


# ---------------------------------------------------------------- affichage d'une valeur selon son format

def _section(fmt, rang=0):
    """La partie `rang` d'un format de nombre (0 : nombre positif, 1 : négatif, 2 : zéro), sans littéraux ni
    espacements ; celle du positif si le format n'en a pas."""
    parts = (fmt or "General").split(";")
    s = parts[rang] if rang < len(parts) else parts[0]
    s = re.sub(r'"[^"]*"|\\.|_.|\*.|\[[^\]]*\]', "", s)
    return s.strip()


_ECHELLE = re.compile(r"[0#?](,+)(?=\.|[^0#?,]*$)")


def affichee(v, fmt):
    """La valeur `v` dans l'unité de son affichage : divisée par mille par virgule finale du format (« #,##0,, » :
    des euros affichés en millions), pour que `exactes` se lise comme le texte."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return v
    m = _ECHELLE.search(_section(fmt))
    return v / 1000 ** len(m.group(1)) if m else v


def _litteral(fmt, rang):
    """Le texte fixe de la partie `rang` d'un format qui n'affiche aucun chiffre (« \\- » pour zéro : « - »),
    ou None."""
    parts = (fmt or "").split(";")
    if rang >= len(parts) or re.search(r"[0#?]", re.sub(r'"[^"]*"|\\.', "", parts[rang])):
        return None
    return "".join(m.group(1) or m.group(2) or "" for m in re.finditer(r'"([^"]*)"|\\(.)|_.|\*.|\[[^\]]*\]|.', parts[rang])) \
        if parts[rang] else None


def _milliers(entier):
    s = str(entier)
    groupes = []
    while len(s) > 3:
        groupes.insert(0, s[-3:])
        s = s[:-3]
    return " ".join([s] + groupes)


def afficher(v, fmt):
    """Le texte qu'affiche un tableur français pour la valeur `v` au format `fmt`."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "VRAI" if v else "FAUX"
    if isinstance(v, datetime.datetime):
        return v.date().isoformat() if v.time() == datetime.time() else v.isoformat(sep=" ")
    if isinstance(v, (datetime.date, datetime.time)):
        return v.isoformat()
    if isinstance(v, datetime.timedelta):
        return str(v)
    if isinstance(v, str):
        return re.sub(r"[ \t]*\r?\n[ \t]*", " ", v).strip()
    if v == 0 and (z := _litteral(fmt, 2)) is not None:
        return z.strip()
    s = _section(fmt)
    if s in ("", "General", "@") or not re.search(r"[0#?]", s):
        if float(v).is_integer():
            return str(int(v))
        return repr(float(v)).replace(".", ",")
    pct = "%" in s
    x = v * 100 if pct else v
    if m := _ECHELLE.search(s):  # « #,##0,, » : l'affichage divise par mille par virgule
        x /= 1000 ** len(m.group(1))
        s = s[:m.start(1)] + s[m.end(1):]
    dec = s.split(".", 1)[1] if "." in s else ""
    d = len(re.match(r"[0#?]*", dec).group())
    neg = x < 0
    x = abs(x)
    txt = f"{x:.{d}f}"
    ent, _, frac = txt.partition(".")
    tete = s.split(".", 1)[0]
    if re.fullmatch(r"0{2,}", tete.replace(",", "")) and "," not in tete:
        ent = ent.zfill(len(tete))
    elif "," in tete:
        ent = _milliers(int(ent))
    txt = ent + ("," + frac if frac else "")
    return ("-" if neg else "") + txt + (" %" if pct else "")


def _exacte(v, texte):
    """La valeur enregistrée, si elle est plus précise que le texte affiché (sinon None)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    t = texte.replace(" ", "").replace(",", ".").rstrip("%").strip()
    try:
        affiche = float(t)
    except ValueError:
        return None
    if texte.endswith("%"):
        affiche /= 100
    return None if abs(affiche - v) < 1e-9 else (int(v) if float(v).is_integer() else v)


# ---------------------------------------------------------------- lecture brute

class Feuille:
    """Un onglet : `cellules` {(rangée, colonne): (texte, valeur)}, numérotées à partir de 1 ; `fusions` :
    [(r0, c0, r1, c1)] inclusives ; `masquees` : rangées et colonnes masquées."""

    def __init__(self, nom, cellules, fusions, masquees):
        self.nom, self.cellules, self.fusions, self.masquees = nom, cellules, fusions, masquees


def _lire_xlsx(src):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(src) if isinstance(src, bytes) else src, data_only=True)
    out = []
    for ws in wb.worksheets:
        cel = {}
        for row in ws.iter_rows():
            for c in row:
                if c.value is None:
                    continue
                t = afficher(c.value, c.number_format)
                if t:
                    cel[(c.row, c.column)] = (t, affichee(c.value, c.number_format))
        fus = [(m.min_row, m.min_col, m.max_row, m.max_col) for m in ws.merged_cells.ranges]
        masq = {"rangees": sorted(r for r, d in ws.row_dimensions.items() if d.hidden),
                "colonnes": sorted(k for k, d in ws.column_dimensions.items() if d.hidden)}
        out.append(Feuille(ws.title, cel, fus, masq))
    return out, f"openpyxl {openpyxl.__version__}"


def _lire_xls(src):
    import xlrd
    wb = (xlrd.open_workbook(file_contents=src, formatting_info=True) if isinstance(src, bytes)
          else xlrd.open_workbook(src, formatting_info=True))
    out = []
    for sh in wb.sheets():
        cel = {}
        for r in range(sh.nrows):
            for c in range(sh.ncols):
                x = sh.cell(r, c)
                if x.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                    continue
                v = x.value
                if x.ctype == xlrd.XL_CELL_DATE:
                    v = xlrd.xldate.xldate_as_datetime(v, wb.datemode)
                elif x.ctype == xlrd.XL_CELL_BOOLEAN:
                    v = bool(v)
                elif x.ctype == xlrd.XL_CELL_ERROR:
                    v = xlrd.error_text_from_code.get(v, "#ERREUR")
                elif x.ctype == xlrd.XL_CELL_NUMBER and float(v).is_integer():
                    v = int(v)
                fmt = wb.format_map[wb.xf_list[x.xf_index].format_key].format_str
                t = afficher(v, fmt)
                if t:
                    cel[(r + 1, c + 1)] = (t, affichee(v, fmt))
        fus = [(r0 + 1, c0 + 1, r1, c1) for r0, r1, c0, c1 in sh.merged_cells]
        masq = {"rangees": sorted(r + 1 for r, i in sh.rowinfo_map.items() if i.hidden),
                "colonnes": sorted(lettre(c + 1) for c, i in sh.colinfo_map.items() if i.hidden)}
        out.append(Feuille(sh.name, cel, fus, masq))
    return out, f"xlrd {xlrd.__version__}"


def _feuille_csv(nom, octets):
    try:
        texte = octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = octets.decode("cp1252")
    tete = texte.split("\n", 1)[0]
    sep = ";" if tete.count(";") >= tete.count(",") else ","
    cel = {}
    for r, rangee in enumerate(csv.reader(io.StringIO(texte, newline=""), delimiter=sep), 1):
        for c, v in enumerate(rangee, 1):
            t = " ".join(v.split())
            if t:
                cel[(r, c)] = (t, t)
    return Feuille(nom, cel, [], {"rangees": [], "colonnes": []})


_OUTIL_CSV = f"csv (Python {sys.version_info.major}.{sys.version_info.minor})"


def _lire_zip(src, ignorer):
    """Les onglets des CSV et des classeurs d'un zip, dans son ordre ; les outils employés ; les membres écartés."""
    out, outils, ignores = [], [], []
    with zipfile.ZipFile(src) as z:
        for m in z.namelist():
            ext = os.path.splitext(m)[1].lower()
            if ext not in (".csv", ".xlsx", ".xls"):
                continue
            regle = next((i for i in ignorer if i["membre"] in m), None)
            if regle:
                ignores.append({"membre": m, "pourquoi": regle["pourquoi"]})
                continue
            if ext == ".csv":
                compte("tableur-csv")
                out.append(_feuille_csv(os.path.splitext(os.path.basename(m))[0], z.read(m)))
                outil = _OUTIL_CSV
            else:
                feuilles, outil = (_lire_xls if ext == ".xls" else _lire_xlsx)(z.read(m))
                out += feuilles
            if outil not in outils:
                outils.append(outil)
    return out, outils, ignores


def lire(src, ignorer=()):
    """(onglets, outils, membres écartés) d'un tableur."""
    ext = os.path.splitext(src)[1].lower()
    if ext == ".zip":
        return _lire_zip(src, ignorer)
    if ext == ".csv":
        compte("tableur-csv")
        with open(src, "rb") as f:
            return [_feuille_csv(os.path.splitext(os.path.basename(src))[0], f.read())], [_OUTIL_CSV], []
    feuilles, outil = (_lire_xls if ext == ".xls" else _lire_xlsx)(src)
    return feuilles, [outil], []


# ---------------------------------------------------------------- découpage d'un onglet

_AN = re.compile(r"(?:19|20)\d{2}")


def _type(t):
    if t in ETATS:
        return None
    return "nombre" if _NOMBRE.match(t.replace(" ", "")) else "texte"


def _texte_sans_montant(cel, nombres):
    """Vrai si la rangée `cel` ({colonne: texte}) porte du texte dans une colonne de nombres, sans y porter de
    montant (une année est un intitulé de colonne) : « Inexistant en 2020 » à côté de montants est du corps."""
    dans = [_type(t) for c, t in cel.items() if c in nombres]
    if "texte" not in dans:
        return False
    if any(c in nombres and _type(t) == "nombre" and not _AN.fullmatch(t.strip()) for c, t in cel.items()):
        compte("tableur-nombre-corps")
        return False
    return True


def _annees_seules(cel):
    """Vrai si la rangée `cel` ne porte que des années, trois au moins : l'en-tête d'une chronique dont les années
    sont des nombres et dont la colonne des libellés n'a pas d'intitulé."""
    return len(cel) >= 3 and all(_AN.fullmatch(t.strip()) for t in cel.values())


def _entetes_annees(zone, par_rangee, nombres, rangs_fus):
    """Les rangées d'années seules que deux rangées de données suivent aussitôt (ni intertitre, ni second rang
    d'intitulés : l'en-tête se couperait mal)."""
    def donnees(r):
        cel = par_rangee[r]
        return not (len(cel) < 2 or r in rangs_fus or _annees_seules(cel) or _texte_sans_montant(cel, nombres))

    out = {r for r, *suite in zip(zone, zone[1:], zone[2:])
           if _annees_seules(par_rangee[r]) and all(map(donnees, suite))}
    compte("tableur-entete-annees", len(out))
    return out


def _sans_unite(cel):
    """Les textes d'une rangée ({colonne: texte}) sans leurs parenthèses (« (en k€) »)."""
    return {c: " ".join(re.sub(r"\([^)]*\)", "", t).split()).lower() for c, t in cel.items()}


def _zones(rangees):
    """Les rangées non vides, coupées en zones par deux rangées vides ou plus."""
    zones, cur, prec = [], [], None
    for r in rangees:
        if prec is not None and r - prec > 2:
            zones.append(cur)
            cur = []
        cur.append(r)
        prec = r
    return zones + ([cur] if cur else [])


def decouper(f):
    """Les éléments d'un onglet, dans l'ordre : ("note", rangée, colonne, texte) et ("tableau", entête, corps),
    `entête` et `corps` étant des listes de rangées du tableur."""
    par_rangee = {}
    for (r, c), (t, _) in f.cellules.items():
        par_rangee.setdefault(r, {})[c] = t
    fusionnee = {}
    for r0, c0, r1, c1 in f.fusions:
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                fusionnee[(r, c)] = (r0, c0, r1, c1)
    intitules = [x for x in f.fusions if x[3] > x[1] and _type(par_rangee.get(x[0], {}).get(x[1], "")) == "texte"]
    compte("tableur-fusion-corps", len(f.fusions) - len(intitules))
    rangs_fus = {r for r0, _c0, r1, _c1 in intitules for r in range(r0, r1 + 1)}  # un intitulé sur plusieurs colonnes
    out, zones = [], _zones(sorted(par_rangee))
    while zones:
        zone = zones.pop(0)
        bas = zone[len(zone) // 5:]
        types = {}
        for r in bas:
            for c, t in par_rangee[r].items():
                k = _type(t)
                if k:
                    types.setdefault(c, {"nombre": 0, "texte": 0})[k] += 1
        nombres = {c for c, n in types.items() if n["nombre"] > n["texte"]}

        annees = _entetes_annees(zone, par_rangee, nombres, rangs_fus)

        def entete(r):  # un intitulé fusionné, ou du texte dans une colonne de nombres sans aucun montant
            return r in rangs_fus or r in annees or _texte_sans_montant(par_rangee[r], nombres)

        def corps(r):
            return len(par_rangee[r]) >= 2 and not entete(r)

        def suivante(k):  # la prochaine rangée d'au moins deux cellules (les rangées de suite d'une seule
            return next((r for r in zone[k + 1:] if len(par_rangee[r]) >= 2), None)  # cellule n'y comptent pas)

        debut = next((k for k, r in enumerate(zone) if corps(r) and (suivante(k) is None or corps(suivante(k)))),
                     None)
        if debut is None:
            out += [("note", r, c, t) for r in zone for c, t in sorted(par_rangee[r].items())]
            continue
        if debut + 1 < len(zone) and len(par_rangee[zone[debut + 1]]) < 2:
            compte("tableur-suite-texte")
        haut = debut
        fin = max(k for k in range(debut, len(zone)) if len(par_rangee[zone[k]]) >= 2)
        cols = [c for r in zone[debut:fin + 1] for c in par_rangee[r]]
        largeur = (min(cols), max(cols))

        def titre(r, c):  # une cellule seule, ou fusionnée sur toute la largeur du tableau : un titre
            fus = fusionnee.get((r, c))
            return fus is None or (fus[1] <= largeur[0] and fus[3] >= largeur[1])

        while haut > 0 and debut - haut < MAX_ENTETE:
            r = zone[haut - 1]
            cel = par_rangee[r]
            seule = len(cel) == 1 and titre(r, next(iter(cel)))
            if seule or max(len(t) for t in cel.values()) > NOTE_LONGUE:
                break
            haut -= 1
        repete = next((k for k in range(debut + 1, fin + 1)  # les mêmes intitulés, unité comprise ou non
                       if haut < debut and _sans_unite(par_rangee[zone[k]]) == _sans_unite(par_rangee[zone[debut - 1]])),
                      None)
        if repete is not None:  # un en-tête redit plus bas ouvre un autre tableau, avec les titres au-dessus de lui
            compte("tableur-entete-repete")
            fin = max(k for k in range(debut, repete - (debut - haut - 1)) if len(par_rangee[zone[k]]) >= 2)
            zones.insert(0, zone[fin + 1:])
            zone = zone[:fin + 1]
        out += [("note", r, c, t) for r in zone[:haut] for c, t in sorted(par_rangee[r].items())]
        out.append(("tableau", zone[haut:debut], zone[debut:fin + 1]))
        out += [("note", r, c, t) for r in zone[fin + 1:] for c, t in sorted(par_rangee[r].items())]
    return out


# ---------------------------------------------------------------- blocs et tableaux

def _tableau(f, page, entete, corps):
    cel = f.cellules
    rangs = entete + corps
    dans = set(rangs)
    cols = sorted({c for (r, c) in cel if r in dans})
    c0, c1 = cols[0], cols[-1]
    largeur = c1 - c0 + 1
    fusion = {(r0, c0_): (r1, c1_) for r0, c0_, r1, c1_ in f.fusions}
    couvertes = {(r, c) for r0, a, r1, b in f.fusions for r in range(r0, r1 + 1) for c in range(a, b + 1)
                 if (r, c) != (r0, a)}

    def rangee(r, en_tete):
        out = []
        for j in range(largeur):
            c = c0 + j
            t = cel.get((r, c), ("", None))[0]
            if (r, c) in couvertes:
                out.append("")
                continue
            r1, cf = fusion.get((r, c), (r, c))
            out.append(Cellule(t, cadre=(j, r, cf - c0 + 1, r1 + 1)) if t or en_tete else Cellule(t, cadre=(j, r, j + 1, r + 1)))
        return out

    exactes = [[i, j, x] for i, r in enumerate(corps) for j in range(largeur)
               if (r, c0 + j) in cel for x in [_exacte(cel[(r, c0 + j)][1], cel[(r, c0 + j)][0])] if x is not None]
    from .parseur.tableaux import merge_header
    head = [rangee(r, True) for r in entete]
    t = {"titre": None, "unite": None, "unite_brut": None,
         "colonnes": merge_header(head, largeur) if head else [], "en_tetes": head,
         "lignes": [rangee(r, False) for r in corps], "pages": [page],
         "feuille": f.nom, "plage": f"{lettre(c0)}{rangs[0]}:{lettre(c1)}{rangs[-1]}",
         "rangees_source": corps}
    if exactes:
        t["exactes"] = exactes
    masq = [r for r in f.masquees["rangees"] if rangs[0] <= r <= rangs[-1]]
    if masq or f.masquees["colonnes"]:
        t["masquees"] = {"rangees": masq, "colonnes": f.masquees["colonnes"]}
    if len(corps) >= REGISTRE and not any(r0 >= corps[0] for r0, *_ in f.fusions):  # long, et plat
        compte("tableur-registre")
        t["registre"] = {"rangees": len(corps), "fichier": f"p{page:03d}-t{rangs[0]:03d}.parquet"}
    return {"id": f"p{page:03d}-t{rangs[0]:03d}", "page": page, "type": "tableau", "tableau": t,
            "bbox": [c0, rangs[0], c1, rangs[-1]]}


# Une note d'unité (« En millions d'euros », « (en M€) », « En Md€ courants ») au-dessus d'un tableau ou dans son en-tête.
UNITE = re.compile(r"^\(?\s*(?:montants?\s+)?en\s+(?:milliers|millions|milliards|md€|m€|k€|€|euros)(?![a-z])[^()]{0,30}\)?$",
                   re.I)


def _unite(page_blocs):
    """L'unité d'un tableau : une cellule de son en-tête, sinon la note juste au-dessus de lui (entre lui et le
    tableau précédent) qui dit une unité monétaire (`UNITE`), comme `parseur.tableaux.attach_units` pour un PDF."""
    from .parseur.tableaux import unit_label
    au_dessus = []
    for b in page_blocs:
        if b["type"] == "paragraphe":
            au_dessus.append(b["texte"])
            continue
        t = b["tableau"]
        texte = next((c for r in t["en_tetes"] for c in r if UNITE.match(str(c).strip())), None) \
            or next((x for x in reversed(au_dessus) if UNITE.match(x.strip())), None)
        if texte:
            t["unite_brut"], t["unite"] = str(texte).strip(), unit_label(str(texte).strip())
            compte("tableur-unite")
        au_dessus = []


def blocs(feuilles):
    """(blocs, couverture par onglet, textes par onglet)."""
    blocks, couverture, textes = [], [], {}
    for page, f in enumerate(feuilles, 1):
        largeur = max((c for (_r, c) in f.cellules), default=1)
        titre = {"id": f"p{page:03d}-y000", "page": page, "type": "titre", "niveau": 1, "texte": f.nom,
                 "bbox": [1, 0, largeur, 0]}
        page_blocs, places, notes = [], set(), {}
        for el in decouper(f):
            if el[0] == "note":
                _, r, c, t = el
                notes.setdefault(r, []).append((c, t))
                places.add((r, c))
                continue
            rangs = set(el[1] + el[2])
            page_blocs.append(_tableau(f, page, el[1], el[2]))
            places |= {(r, c) for (r, c) in f.cellules if r in rangs}
        for r, cs in notes.items():
            for c, t in cs:
                bid = f"p{page:03d}-y{r:03d}" + (f"-x{c:03d}" if len(cs) > 1 else "")
                page_blocs.append({"id": bid, "page": page, "type": "paragraphe", "texte": t, "bbox": [c, r, c, r]})
        page_blocs.sort(key=lambda b: (b["bbox"][1], b["bbox"][0]))
        _unite(page_blocs)
        blocks += [titre] + page_blocs
        n = sum(len(t) for t, _ in f.cellules.values())
        manque = sum(len(t) for k, (t, _) in f.cellules.items() if k not in places)
        couverture.append({"page": page, "caracteres": n, "manquants": manque, "en_trop": 0})
        textes[page] = "\n".join(t for _k, (t, _) in sorted(f.cellules.items()))
    return blocks, couverture, textes


class _Styles:
    def as_dict(self):
        return {}


def extraire(entry, src):
    """Ce que `build.produire` attend d'une extraction (blocs, couverture, textes par onglet…), et les
    renseignements sur la source pour `document.json`."""
    feuilles, outils, ignores = lire(src, entry.get("ignorer") or ())
    blocks, couverture, textes = blocs(feuilles)
    ext = {"blocks": blocks, "records": [], "warnings": [], "coverage": couverture, "page_texts": textes,
           "styles": _Styles(), "offset": 0, "profil_change": None, "lignes": {}}
    infos = {"pages": len(feuilles), "outils": outils, "producteur": None, "date": None,
             "tailles": {}, "onglets": [f.nom for f in feuilles], "ignores": ignores}
    manque = sum(c["manquants"] for c in couverture)
    return ext, (None, manque, 0), infos
