"""Blocs de texte d'une page : titres, paragraphes, listes, notes ; recollement dans la page."""

import re

from .pipeline import compte
from .texte import TERMINAL, join_rich, union
from .titres import ENUMERATED, SECTION_RANKS, MAX_HEADING_CHARS, MAX_HEADING_LINES, MAX_LONG_HEADING_CHARS, MAX_LONG_HEADING_LINES, rows


BULLETS = {"•", "▪", "◦", "", "", "■", "□", "➢", "►"}


# Tiret de liste : un tiret suivi d'une espace en début de ligne (« – la mesure… »). Jamais « -0,6 ».
DASH_ITEM = re.compile(r"^[–-]\s+\S")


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


def text_block(kind, lines, **extra):
    texte, marks = join_rich(lines, with_marks=kind != "titre")
    b = {"type": kind, "texte": texte, "bbox": union([l["bbox"] for l in lines]), **extra}
    if marks:
        b["marques"] = marks
    return b


# Énumération en tête de bloc : « a) », « b. », « iv) »
ENUMERATOR = re.compile(r"^[a-z]{1,4}[).]\s")
# paragraphe énuméré (« a) », « 2. », alinéa numéroté en marge « (123) ») : sa suite peut être en retrait
ENUMERE = re.compile(r"^(?:(?:[a-z]{1,4}|\d{1,2})[).]|\(\d{1,3}\))\s")


NOTE_START = re.compile(r"^\[?(\d{1,3})\]?\s")


# Montants seuls : « 12 000 », « - 780 000 », « 16,8% 14,5% ». Le langage de la regex
# `([-–]?\s*\d[\d\s]*([,.]\d+)?\s*%?\s*)+`, lu par un automate : la regex essayait tous les découpages
# d'une ligne de chiffres qui échoue à la fin (temps doublé par chiffre, placss-2022-repss-financement
# au-delà de LPA38_DUREE_MAX). Équivalence vérifiée sur toutes les chaînes de 7 caractères au plus.
_CLASSES = {"-": "-", "–": "-", ",": ",", ".": ",", "%": "%"}
_AUTOMATE = {
    "debut": {"-": "chiffre", "s": "chiffre", "d": "entier"},
    "chiffre": {"s": "chiffre", "d": "entier"},
    "entier": {"d": "entier", "s": "entier", ",": "virgule", "%": "pourcent", "-": "chiffre"},
    "virgule": {"d": "decimale"},
    "decimale": {"d": "entier", "s": "blanc", "%": "pourcent", "-": "chiffre"},
    "blanc": {"s": "blanc", "d": "entier", "%": "pourcent", "-": "chiffre"},
    "pourcent": {"s": "pourcent", "d": "entier", "-": "chiffre"},
}


def montants_seuls(t):
    etat = "debut"
    for c in t:
        etat = _AUTOMATE[etat].get("d" if c.isdecimal() else "s" if c.isspace() else _CLASSES.get(c))
        if etat is None:
            return False
    return etat not in ("debut", "chiffre", "virgule")


def amount_row(lines):
    """Rangée d'un tableau hors grille : des montants seuls, ou à côté d'un libellé à la même hauteur."""
    texts = [l["text"].strip() for l in lines]
    if all(montants_seuls(t) for t in texts) and not all(re.fullmatch(r"(19|20)\d\d", t) for t in texts):
        return True  # une année seule (« 2021 » en couverture) reste un titre
    voisins = lambda l: [m for m in lines if m is not l and abs(m["bbox"][1] - l["bbox"][1]) <= 2]
    montants = [l for l in lines if montants_seuls(l["text"].strip()) and voisins(l)]
    # Numéro d'intertitre (« 2.1 », « 3.2. ») que PyMuPDF sépare de son libellé à la même hauteur : pas un montant.
    rangs = [l for l in montants if RANG.fullmatch(l["text"].strip())
             and all(m["bbox"][0] > l["bbox"][2] and m["text"].strip()[:1].isalpha() for m in voisins(l))]
    if rangs and len(rangs) == len(montants):
        compte("numero-intertitre-aligne")
        return False
    return bool(montants)


# Numéro d'intertitre sur deux rangs ou plus, seul sur sa ligne (`amount_row`).
RANG = re.compile(r"\d{1,2}(?:\.\d{1,2})+\.?")


# Ligne d'objectif ou d'indicateur des PAP et RAP (« OBJECTIF 1 : … », « INDICATEUR 1.2 : … »).
OBJECTIF_LIGNE = re.compile(r"^(?:OBJECTIF|INDICATEUR) \d+(?:\.\d+)*(?: ?:| [A-ZÀ-Ý])")


# Fin de phrase suivie d'une autre phrase : « … en 2025. Ce coût … ».
SENTENCE_END = re.compile(r"[a-zà-ÿ0-9)»][.!?]\s*[A-ZÀ-Ý]")


def _gras(l):
    return all(sp["b"] for sp in l["spans"] if sp["t"].strip())


def colle(lines, styles):
    """Intertitre fondu sans blanc dans un paragraphe (règle `intertitre-gras-colle`) : en tête de bloc
    ou après une fin de phrase, une à trois lignes entières, pas plus petites que le corps, sans ponctuation finale,
    dont la dernière s'arrête avant la marge droite, suivies à la ligne d'un texte sans gras qui commence
    par une majuscule ; et distinctes de ce texte par la typographie : en gras, en capitales, en retrait
    sur une ligne, ou numérotées sur une ligne (« 4. Aide alimentaire », « II – CONTENU »,
    « b. Commentaire », « Finalité de l'action »). Rend (début, fin) des lignes de l'intertitre, ou None."""
    right = max(l["bbox"][2] for l in lines)
    for i in range(len(lines) - 1):
        if i and (lines[i]["bbox"][1] - lines[i - 1]["bbox"][1] <= 2
                  or not re.search(r"[.:;!?…]$", lines[i - 1]["text"].strip())):
            continue
        for j in range(i + 1, len(lines)):
            head, nxt, last = lines[i:j], lines[j], lines[j - 1]["text"].strip()
            text = " ".join(l["text"].strip() for l in head)
            if rows(head) > MAX_HEADING_LINES or len(text) > 150:
                break
            if (nxt["bbox"][1] - lines[j - 1]["bbox"][1] <= 2 or _gras(nxt)
                    or any(l["size"] < styles.body - 0.5 and not styles.is_heading_line(l) for l in head) or not re.match(r"[A-ZÀ-Ý«]", nxt["text"].strip())
                    or re.search(r"[.;:,!?…]$", last) or lines[j - 1]["bbox"][2] > right - 30
                    or any(l["text"].strip()[:1] in BULLETS | {"–", "-"} for l in head) or amount_row(head)
                    or any(re.search(r"[.:;!?…]$", l["text"].strip()) for l in head[:-1] if l["bbox"][1] < head[-1]["bbox"][1] - 2)
                    or text[:1].islower() and not ENUMERATED.match(text)):
                continue
            letters = [c for c in text if c.isalpha()]
            if (all(_gras(l) for l in head)
                    or len(letters) >= 3 and all(c.isupper() for c in letters)
                    or rows(head) == 1 and (head[0]["bbox"][0] > nxt["bbox"][0] + 5 or ENUMERATED.match(text))):
                return i, j
    return None


def block_items(lines, styles, page_height, corps=False):
    """Transforme les lignes d'un bloc PyMuPDF en titres, paragraphes, puces ou notes (`corps` : texte qui
    précède un intertitre détaché, jamais un titre entier)."""
    # Récapitulatif des objectifs et indicateurs fondu en un bloc : chaque ligne « OBJECTIF n : » ou
    # « INDICATEUR n.m : » ouvre son propre bloc ; ses suites de ligne restent avec elle, et celles du
    # haut du bloc (suite d'un indicateur du bloc précédent) se recollent dans `merge_within_page`.
    cuts = [i for i, l in enumerate(lines) if i and OBJECTIF_LIGNE.match(l["text"].strip())]
    if cuts:
        compte("objectif-indicateur-separes")
        bounds = [0] + cuts + [len(lines)]
        return [b for a, z in zip(bounds, bounds[1:]) for b in block_items(lines[a:z], styles, page_height, corps and not a)]
    # Un titre long (« Article 14 : » puis un intitulé sur trois lignes) : au-delà de
    # MAX_HEADING_LINES, toutes ses lignes au-dessus du corps et la première en gras ; pas une
    # légende de graphique, au corps plus grand mais sans gras (règle `titre-long`).
    # Ni une phrase terminée à l'intérieur : un paragraphe en gras collé à l'intertitre suivant.
    # Un intertitre numéroté compte ses lignes à l'œil (`rows`) : PyMuPDF coupe « 3.2. » et son libellé à la même hauteur ;
    # le numéro en tête (« 3.2. En … ») n'est pas une fin de phrase.
    joint = " ".join(l["text"] for l in lines).strip()
    m = SECTION_RANKS.match(joint)
    n = rows(lines) if m else len(lines)
    long_ok = (n <= MAX_LONG_HEADING_LINES and lines[0]["bold"]
               and all(l["size"] >= styles.body + 0.7 for l in lines)
               and not SENTENCE_END.search(joint[m.end():] if m else joint))
    if (not corps and (n <= MAX_HEADING_LINES or long_ok) and all(styles.is_heading_line(l) for l in lines)
            and not amount_row(lines) and not styles.body_prose(lines)):
        b = text_block("titre", lines, niveau=min(styles.level(l) for l in lines))
        if len(b["texte"]) <= MAX_HEADING_CHARS or long_ok and len(b["texte"]) <= MAX_LONG_HEADING_CHARS:
            if n > MAX_HEADING_LINES or len(b["texte"]) > MAX_HEADING_CHARS:
                compte("titre-long")
            return [b]
    k = next((i for i, l in enumerate(lines) if not styles.is_heading_line(l)), 0)
    if (0 < k < len(lines) and rows(lines[:k]) <= MAX_HEADING_LINES
            and lines[k]["bbox"][1] - lines[k - 1]["bbox"][1] > 2
            and not amount_row(lines[:k])
            and (styles.minor_level(lines[k:]) or styles.minor_prefix(lines[k:]))):
        if lines[k - 1]["text"].rstrip().endswith("."):
            compte("titre-avant-intertitre")
            return [text_block("paragraphe", lines[:k])] + block_items(lines[k:], styles, page_height)
        groups = [[lines[0]]]
        for ln in lines[1:k]:
            if styles.level(ln) != styles.level(groups[-1][0]):
                groups.append([ln])
            else:
                groups[-1].append(ln)
        head = [b for g in groups for b in block_items(g, styles, page_height)]
        if all(b["type"] == "titre" for b in head):
            compte("titre-avant-intertitre")
            return head + block_items(lines[k:], styles, page_height)
    cut = colle(lines, styles)
    if cut:
        i, j = cut
        compte("intertitre-gras-colle")
        head = text_block("titre", lines[i:j], niveau=min((styles.level(l) or len(styles.sizes) + 1 for l in lines[i:j]), default=1))
        before = block_items(lines[:i], styles, page_height, corps=True) if i else []
        return before + [head] + block_items(lines[j:], styles, page_height)
    minor = styles.minor_level(lines)
    if minor:
        b = text_block("titre", lines, niveau=minor)
        if len(b["texte"]) <= MAX_HEADING_CHARS:
            compte("intertitre-souligne-ou-numerote")
            return [b]
    prefix = styles.minor_prefix(lines)
    if prefix:
        k, niveau = prefix
        compte("intertitre-souligne-ou-numerote")
        rest = block_items(lines[k:], styles, page_height) if k < len(lines) else []
        return [text_block("titre", lines[:k], niveau=niveau)] + rest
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
                return [text_block("note", lines, numero=numero)]
            # Notes « [1] … [2] … » d'un même bloc : chaque ligne qui commence par « [n] » ouvre une note.
            groups = []
            for ln in lines:
                if not groups or re.match(r"^\[\d{1,3}\]", ln["text"].strip()):
                    groups.append([ln])
                else:
                    groups[-1].append(ln)
            return [text_block("note", g, numero=re.match(r"^\[(\d{1,3})\]", g[0]["text"].strip()).group(1)) for g in groups]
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
        b = text_block(it["type"], it["_lines"])
        if it["_extra"]:
            b["bbox"] = union([b["bbox"]] + [l["bbox"] for l in it["_extra"]])
        if it["type"] == "liste":
            b["puce"] = it["puce"]
        b["_x0"] = it["_lines"][0]["bbox"][0] if it["_lines"] else b["bbox"][0]  # `merge_within_page`
        out.append(b)
    return out


def continues(prev, cur):
    """Vrai si le paragraphe (ou le titre) `cur` est la suite de `prev` (coupé par la mise en page)."""
    if prev["type"] == "titre":
        # titre coupé par la page ou par PyMuPDF : la suite, en minuscule, est un titre du même niveau,
        # ou un court paragraphe tout en italique ou sans ponctuation finale (fin d'un intertitre) ;
        # jamais « a) … »
        t = (cur.get("texte") or "").rstrip()
        same = cur["type"] == "titre" and prev.get("niveau") == cur.get("niveau")
        tail = cur["type"] == "paragraphe" and len(t) <= MAX_HEADING_CHARS and (not t.endswith(TERMINAL) or
            [(m["type"], m["debut"], m["fin"]) for m in cur.get("marques") or []] == [("italique", 0, len(cur["texte"]))])
        if not (same or tail) or ENUMERATOR.match(cur["texte"].lstrip()):
            return False
    elif prev["type"] not in ("paragraphe", "liste") or cur["type"] != "paragraphe":
        return False
    a, b = prev["texte"].rstrip(), cur["texte"].lstrip()
    if not b:
        return False
    starts_low = b[:1].islower() or (b[:1] == "(" and b[1:2].islower())
    if not starts_low:
        return False
    return not a.endswith(TERMINAL) or (a.endswith("»") and b[:1] == "(")


def merge_into(prev, cur):
    shift = len(prev["texte"]) + 1
    prev["texte"] = prev["texte"] + " " + cur["texte"]
    if cur.get("marques") and prev["type"] != "titre":
        prev.setdefault("marques", []).extend(
            dict(m, debut=m["debut"] + shift, fin=m["fin"] + shift) for m in cur["marques"])


def merge_within_page(body):
    out = []
    for b in body:
        prev = out[-1] if out else None
        # suite d'une puce (ou d'un paragraphe `ENUMERE`) à retrait suspendu (puce à x, suite alignée sur le texte,
        # x + 6 à 20, ou 30 après un numéro), mesurée sur la première ligne de la suite : le même bloc
        # peut revenir ensuite à la marge
        column = b.pop("_haut_de_colonne", False)  # `column_order` : suite possible au bas de la colonne gauche
        x0 = b.pop("_x0", b["bbox"][0])
        hanging = prev is not None and 6 <= x0 - prev["bbox"][0] <= (20 if prev["type"] == "liste" else 30 if (
            prev["type"] == "paragraphe" and ENUMERE.match(prev["texte"].lstrip())) else 0)
        if prev is not None and continues(prev, b) and (column or (abs(prev["bbox"][0] - b["bbox"][0]) < 6 or hanging)
                                                        and -1 <= b["bbox"][1] - prev["bbox"][3] < 12):
            merge_into(prev, b)
            compte("paragraphe-recolle-dans-la-page")
            if not column:  # le bloc garde la place (et l'identifiant) de son début, en bas de colonne
                prev["bbox"] = union([prev["bbox"], b["bbox"]])
            continue
        if prev is not None and continues_heading(prev, b):
            prev["texte"] = prev["texte"].rstrip() + " " + b["texte"].lstrip()
            compte("titre-recolle")
            prev["bbox"] = union([prev["bbox"], b["bbox"]])
            continue
        if (prev is not None and prev["type"] == "paragraphe" and b["type"] == "titre"
                and len(prev["texte"]) <= MAX_HEADING_CHARS
                and not prev["texte"].rstrip().endswith(TERMINAL)):
            m = re.match(r"^(\d{1,2})\.\s+[A-ZÀÂÇÉÈÊÎÔÛ]", prev["texte"])
            if m and re.match(rf"^{m.group(1)}\.1(?:\.|\s)", b["texte"]):
                out[-1] = {"type": "titre", "texte": prev["texte"], "bbox": prev["bbox"],
                           "niveau": max(1, b["niveau"] - 1)}
                compte("intertitre-parent-de-sous-section")
        out.append(b)
    return out


def continues_heading(prev, cur):
    """Vrai si le titre `cur` est la fin du titre `prev`, renvoyée à la ligne avec un retrait
    (« P169 – … avec la » / « Nation ») : même niveau, juste en dessous, plus à droite ; ou, après une
    ligne « INDICATEUR n.m : », sa suite en paragraphe qui commence par une minuscule."""
    if prev["type"] != "titre" or not (cur["type"] == "titre" and prev.get("niveau") == cur.get("niveau") or (
            cur["type"] == "paragraphe" and OBJECTIF_LIGNE.match(prev["texte"]) and cur["texte"][:1].islower())):
        return False
    if prev["texte"].rstrip().endswith(TERMINAL) or OBJECTIF_LIGNE.match(cur["texte"].lstrip()):
        return False
    gap = cur["bbox"][1] - prev["bbox"][3]
    return -1 <= gap < 4 and cur["bbox"][0] > prev["bbox"][0] + 5 and cur["bbox"][0] < prev["bbox"][2]
