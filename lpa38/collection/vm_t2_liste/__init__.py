"""Parseur des dépenses fiscales, Voies et moyens tome 2, éditions PLF 2009 à 2019.

Avant les fiches (PLF 2020), chaque impôt présente ses dépenses fiscales en liste, sous un
en-tête de colonnes réimprimé sur chaque page : « (en millions d'euros) », la rubrique et les
trois années, « N° de la mesure », « Mesure ». Une mesure se lit ligne à ligne :
- son numéro (six chiffres) à gauche, l'intitulé en gras, sur une ou plusieurs lignes, et le
  chiffrage des trois années sur la première, sous les années de l'en-tête ;
- puis des lignes « Libellé : valeur » (le libellé en italique, sur la même ligne que la valeur
  ou à sa gauche) ; une ligne sans libellé continue la valeur précédente ;
- une ligne en gras sans numéro, entre deux mesures, est un intertitre de la rubrique.

Une mesure coupée par un changement de page finit en haut de la page suivante, sous l'en-tête :
ses champs vont dans l'enregistrement commencé plus haut (`suite_fiche`).
"""

import re

from ...parseur.geometrie import rows_by_y
from ...parseur.regles import compte
from ...parseur.texte import join_lines, union
from ...parseur.titres import push_heading
from ...parseur.zones import furniture, zone
from ..vm_t2 import parse_beneficiaires, parse_year, \
    parse_amount, slug, entity_article, rederiver  # noqa: F401 (rederiver : interface de collection)
from ..vm_t2 import CHAMPS_STABLES, controles, site  # noqa: F401  (contrôles et pages du site de la collection)

# Numéro de la mesure : « 120101 », ou « 12 01 01 » (PLF 2006 à 2008).
NUMERO = re.compile(r"^\s*(\d{6}|\d\d \d\d \d\d)(?:\s+(.*))?$")
YEAR = re.compile(r"^\s*((?:19|20)\d\d)\s*$")
# Les libellés d'une mesure, dans l'ordre où on les essaie (le plus long d'abord).
LABELS = [
    (r"Mission et programme|Mission / programme", "mission_programme"),
    (r"Objectif", "objectif"),
    (r"Nombre de bénéficiaires", "nombre_beneficiaires"),
    (r"Bénéficiaires(?: (?:19|20)\d\d)?", "beneficiaires"),
    (r"Méthode de chiffrage|Chiffrage", "methode_chiffrage"),
    (r"Fiabilité", "fiabilite"),
    (r"Création / modification", "creation_modification"),
    (r"Année de création de la dépense", "creation"),
    (r"Fin du fait générateur", "fin_fait_generateur"),
    (r"Fin d[’']incidence budgétaire", "fin_incidence_budgetaire"),
    (r"PLF de déclassement", "plf_declassement"),
    (r"Changement de méthode de chiffrage", "changement_methode"),
    (r"Observations", "observations"),
    (r"Réf\. [A-Z][\w.]*(?: [A-Z][\w.]*)?", "reference"),
    (r"Code des [Dd]ouanes", "reference"),
]
FIELD = re.compile(r"^\s*(" + "|".join(p for p, _ in LABELS) + r")\s*(:)?\s*(.*)$")
# Libellés imprimés sur deux lignes : (début, fin, clé). La valeur suit l'une ou l'autre.
TWO_LINES = [
    (re.compile(r"^\s*Missions (?:et|/) programmes(?: à)?(?=\s|$)\s*(.*)$"),
     re.compile(r"^\s*(?:à )?titre subsidiaire\s*:\s*(.*)$"), "missions_subsidiaires"),
    (re.compile(r"^\s*Année de dernière modification(?=\s|$)\s*(.*)$"),
     re.compile(r"^\s*substantielle de la dépense\s*:\s*(.*)$"), "derniere_modification"),
]
CARD_LABEL = re.compile(r"^\s*(Fiabilité|Méthode de chiffrage|Chiffrage|Bénéficiaires (?:19|20)\d\d|Réf\. CGI)\s*:")
HEADER_WORDS = re.compile(r"^\s*(\(en millions d[’']euros\)|N° de la mesure|Numéro|de la|mesure|Mesure)\s*$", re.I)
# En-tête des colonnes d'années, sur plusieurs lignes (PLF 2006 à 2008) : « Résultat estimé pour
# 2005 (en M€) », « Evaluation pour 2006 (en M€) ».
YEAR_HEAD = re.compile(r"^\s*(?:(?:Résultat|[EÉ]valuation|Chiffrage|estimé|pour|\(en|M€\)|\(en M€\)|(?:19|20)\d\d)\s*)+$")
# Références : abréviations imprimées dans « Réf. CGI : 81-19° bis »
REF_CODES = {"CGI": "cgi", "LPF": "lpf", "CD": "cdouanes", "CSS": "css"}

# Ce que le parseur a mis dans la pile des titres (rubriques, intertitres) : la profondeur des titres
# du document se mesure sans eux.
_MINE = set()
_INTER = set()
_YEARS = []


def _row_text(r):
    return join_lines(ln["text"] for ln in r)


def _is_number_row(r, page_w):
    return bool(NUMERO.match(r[0]["text"])) and r[0]["bbox"][0] < 0.25 * page_w


def _numero(text):
    return NUMERO.match(text).group(1).replace(" ", "")


def is_card_page(lines):
    """Une page de la liste : des champs de mesure (« Fiabilité : ») sous l'en-tête « Mesure »."""
    if not any(CARD_LABEL.match(ln["text"]) for ln in lines):
        return False
    if any(ln["text"].strip() in ("Mesure", "N° de la mesure") for ln in lines):
        return True
    # en-tête réimprimé sans « Numéro de la mesure » ni « Mesure » : les seules colonnes d'années
    if any(ln["text"].strip() == "Résultat" for ln in lines):
        compte("liste-entete-sans-mesure")
        return True
    return False


def _year_lines(r, page_w):
    return [ln for ln in r if YEAR.match(ln["text"]) and ln["bbox"][0] > 0.6 * page_w]


def _is_head_line(ln, page_w):
    return bool(HEADER_WORDS.match(ln["text"])) or (ln["bbox"][0] > 0.6 * page_w and bool(YEAR_HEAD.match(ln["text"])))


def _is_header_row(r, page_w):
    # Une mesure dont les montants ressemblent à des années (« 11 02 14 … 1860 1970 2000 »)
    # n'est pas un en-tête : il ne commence jamais par un numéro de mesure.
    # Gardée malgré le « ? » de `lpa38 regles` (une seule fiche, PLF 2007, 110214) : aucune
    # correction à la main ne recrée une fiche fondue avec la suivante. Décision de l'humain.
    if _is_number_row(r, page_w):
        if len(_year_lines(r, page_w)) >= 2:
            compte("vm-liste-montants-comme-annees")
        return False
    return len(_year_lines(r, page_w)) >= 2 or all(_is_head_line(ln, page_w) for ln in r)


def _header(rows, page_w):
    """Les rangées d'un en-tête de colonnes : leur nombre, les années, la rubrique.

    Les années sont imprimées seules (« 2017 ») sur la rangée de la rubrique, ou au milieu de
    l'intitulé de leur colonne (« Evaluation pour 2006 (en M€) », PLF 2006 à 2008)."""
    n, years, embedded, rubrique = 0, [], [], None
    for k, r in enumerate(rows[:8]):
        texts = [ln["text"].strip() for ln in r]
        ys = _year_lines(r, page_w)
        if len(ys) >= 2 and not years:
            years = ys
            others = [ln for ln in r if ln not in ys and not HEADER_WORDS.match(ln["text"])]
            if others:
                rubrique = others
            n = k + 1
        elif all(_is_head_line(ln, page_w) for ln in r):
            for ln in r:
                y = re.search(r"(?:19|20)\d\d", ln["text"]) if ln["bbox"][0] > 0.6 * page_w else None
                if y:
                    embedded.append({"bbox": ln["bbox"], "text": y.group()})
            n = k + 1
        elif rubrique and any(HEADER_WORDS.match(t) for t in texts) \
                and all(ln["bold"] for ln in r if not HEADER_WORDS.match(ln["text"])):
            # Rubrique sur deux lignes, à côté de « de la » (« Numéro / de la / mesure »).
            rubrique = rubrique + [ln for ln in r if not HEADER_WORDS.match(ln["text"])]
            compte("vm-liste-rubrique-deux-lignes")
            n = k + 1
        elif n:
            break
    if not years and len(embedded) >= 2:
        years = sorted(embedded, key=lambda y: y["bbox"][0])
        compte("vm-liste-annees-dans-entete")
    return n, years, rubrique


def _base_level(stack):
    return max((i + 1 for i, x in enumerate(stack) if x and (i + 1, x) not in _MINE), default=0)


def _push(stack, level, texte):
    push_heading(stack, level, texte)
    _MINE.add((level, texte))


def _same(a, b):
    return bool(a and b) and re.sub(r"\W+", " ", a).strip().casefold() == re.sub(r"\W+", " ", b).strip().casefold()


def _parse_field(text):
    """(clé, libellé imprimé, valeur) d'une ligne « Libellé : valeur », ou None."""
    m = FIELD.match(text)
    if not m:
        return None
    label = m.group(1)
    key = next(k for p, k in LABELS if re.fullmatch(p, label))
    if not m.group(2) and key != "changement_methode":
        return None
    return key, label + (" :" if m.group(2) else ""), m.group(3).strip()


def parse_mission(raw):
    """« Mission / Intitulé du programme (P134) » ; sans code de programme aux PLF 2006 à 2008."""
    m = re.match(r"^(.*?)\s*/\s*(.*?)\s*\(\s*P\s?(\d+)\s*\)\s*$", raw.strip())
    if m:
        return {"brut": raw.strip(), "mission": m.group(1), "programme": f"P{m.group(3)}",
                "intitule_programme": m.group(2) or None}
    m = re.fullmatch(r"([^/]+?)\s*/\s*([^/]+)", raw.strip())
    if m:
        compte("vm-liste-mission-sans-code-programme")
        return {"brut": raw.strip(), "mission": re.sub(r"\s+", " ", m.group(1)), "programme": None,
                "intitule_programme": re.sub(r"\s+", " ", m.group(2)).strip()}
    return {"brut": raw.strip()}


def parse_missions_subsidiaires(raw):
    """Plusieurs « Mission / programme », séparées par « ; »."""
    out = {"brut": raw}
    parts = [x for x in (p.strip() for p in raw.split(";")) if x]
    lues = [parse_mission(x) for x in parts]
    if lues and all(x.get("mission") for x in lues):
        out["missions"] = [{k: v for k, v in x.items() if k != "brut"} for x in lues]
    return out


def _reference(label, raw):
    m = re.match(r"Réf\. (\S+)", label)
    prefix = REF_CODES.get(m.group(1)) if m else ("cdouanes" if label.startswith("Code des") else None)
    texte = label.rstrip(" :")
    out = {"brut": raw.strip(), "texte": texte, "article": raw.strip()}
    if prefix and raw.strip():
        out["entite"] = f"{prefix}:{entity_article(raw)}"
    return out


def _fill(rec, champs):
    for c in champs:
        key, v = c["cle"], c["valeur"]
        if key == "creation_modification":
            m = re.fullmatch(r"\s*(\d{4})\s*/\s*(\d{4})\s*", v)
            if m:
                rec["creation"], rec["derniere_modification"] = int(m.group(1)), int(m.group(2))
            else:
                rec["creation_modification"] = {"brut": v}
        elif key in ("fin_fait_generateur", "fin_incidence_budgetaire", "creation", "derniere_modification"):
            y = parse_year(v)
            rec[key] = y if y is not None else {"brut": v}
        elif key == "beneficiaires":
            rec["beneficiaires"] = parse_beneficiaires(v)
            y = re.search(r"\d{4}", c["libelle"])
            if y:
                rec["beneficiaires"]["annee"] = int(y.group())
        elif key == "nombre_beneficiaires":
            # « 6.200 » : le point sépare les milliers (PLF 2006 à 2008)
            m = re.fullmatch(r"\s*(\d{1,3}(?:[. \xa0\u202f]\d{3})*|\d+)\s*", v)
            # \u00ab 1,27 Millions \u00bb : la virgule est d\u00e9cimale, l'unit\u00e9 est le million (PLF 2006 \u00e0 2008)
            mm = re.fullmatch(r"\s*(\d+(?:,\d+)?)\s*[Mm]illions?\s*", v)
            if m:
                nombre = int(re.sub(r"\D", "", m.group(1)))
            elif mm:
                compte("vm-liste-beneficiaires-millions")
                nombre = round(float(mm.group(1).replace(",", ".")) * 1_000_000)
            else:
                nombre = None
            rec["nombre_beneficiaires"] = {"brut": v, "nombre": nombre}
        elif key == "fiabilite":
            rec["fiabilite"] = slug(v) or None
        elif key == "methode_chiffrage":
            rec["methode_chiffrage"] = v or None
        elif key == "reference":
            rec.setdefault("references", []).append(_reference(c["libelle"], v))
        elif key == "mission_programme":
            rec["mission_programme"] = parse_mission(v)
        elif key == "missions_subsidiaires":
            rec["missions_subsidiaires"] = parse_missions_subsidiaires(v)
        elif key == "changement_methode":
            rec["changement_methode"] = {"brut": v, "valeur": v.strip().lower() == "x" or None}
        else:
            rec[key] = v


REQUIRED = ("fiabilite", "methode_chiffrage", "beneficiaires")


def _missing_warning(rec):
    """Le nombre de bénéficiaires est imprimé pour toute mesure : son absence vient de la lecture."""
    return f"{rec['numero']} : champs absents : beneficiaires" if "beneficiaires" not in rec else None


def _note_missing(rec):
    """Méthode de chiffrage et fiabilité manquent à quelques mesures du PDF (souvent non chiffrées) :
    une note de l'enregistrement le dit, sans avertissement."""
    rec["notes"] = [n for n in rec.get("notes", []) if not n.startswith("Le PDF n'imprime pas")]
    missing = [k for k in REQUIRED[:2] if k not in rec]
    if missing:
        rec["notes"].append("Le PDF n'imprime pas : " + ", ".join(missing) + ".")
        compte("vm-liste-champ-non-imprime")
    if not rec["notes"]:
        del rec["notes"]


def _warn_missing(rec, warnings):
    _note_missing(rec)
    w = _missing_warning(rec)
    if w:
        warnings.append(w)


def _champs_block(champs, role):
    lines = [ln for c in champs for ln in c["_lines"]]
    return {"type": "champs", "bbox": union([ln["bbox"] for ln in lines]), "_role": role,
            "champs": [{"libelle": c["libelle"], "valeur": c["valeur"]} for c in champs]}


class _Mesure:
    def __init__(self, numero, level, rubriques):
        self.numero, self.level, self.rubriques = numero, level, rubriques
        self.title, self.amounts, self.champs = [], [], []
        self.pending = None  # champ au libellé sur deux lignes, en attente de sa seconde ligne


def _close(m, years, warnings):
    """Les blocs et l'enregistrement d'une mesure (ou de la fin d'une mesure, `m.numero` None)."""
    blocks = []
    if m.numero:
        texte = join_lines(ln["text"] for ln in m.title)
        blocks.append({"type": "titre", "niveau": m.level, "texte": texte,
                       "bbox": union([ln["bbox"] for ln in m.title]), "_role": "titre"})
        cols = [((y["bbox"][0] + y["bbox"][2]) / 2, y["text"].strip()) for y in years]
        cells = [""] * len(cols)
        extra = []
        for a in m.amounts:
            cx = (a["bbox"][0] + a["bbox"][2]) / 2
            j = min(range(len(cols)), key=lambda i: abs(cols[i][0] - cx)) if cols else None
            if j is None or abs(cols[j][0] - cx) > 25:
                extra.append(a)
                continue
            cells[j] = join_lines([cells[j], a["text"]]) if cells[j] else a["text"].strip()
        chiffrages = []
        if cols:
            for (_, y), raw in zip(cols, cells):
                chiffrages.append({"annee": parse_year(y), "nature": None, **parse_amount(raw), "unite": "M€"})
            table = {"titre": None, "unite": "millions d'euros", "unite_brut": None,
                     "colonnes": [y for _, y in cols], "en_tetes": [], "lignes": [cells]}
            blocks.append({"type": "tableau", "tableau": table, "_role": "chiffrages",
                           "bbox": union([a["bbox"] for a in m.amounts] or [m.title[0]["bbox"]])})
        else:
            warnings.append(f"{m.numero} : années de l'en-tête introuvables, chiffrage non lu")
            extra = m.amounts
        if extra:
            warnings.append(f"{m.numero} : {len(extra)} montant(s) hors des colonnes")
            blocks.append({"type": "paragraphe", "texte": join_lines(a["text"] for a in extra),
                           "bbox": union([a["bbox"] for a in extra]), "_role": "autres"})
    role = "champs" if m.numero else "champs_suite"
    if m.champs:
        blocks.append(_champs_block(m.champs, role))
    if not m.numero:
        if not m.champs:
            return blocks, None
        compte("vm-liste-mesure-continuee")
        rec = {"_suite": True, "_champs_liste": m.champs, "_blocks": {b["_role"]: b for b in blocks}}
        return blocks, rec
    rec = {"type": "depense-fiscale", "numero": m.numero,
           "intitule": NUMERO.match(blocks[0]["texte"]).group(2) or "",
           "rubriques": list(m.rubriques), "chiffrages": chiffrages}
    _fill(rec, m.champs)
    _warn_missing(rec, warnings)
    rec["_blocks"] = {b["_role"]: b for b in blocks}
    return blocks, rec


# Tables de correspondance en fin de document : « Articles du Code général des impôts… » |
# « Numéro de la dépense fiscale » (ou « de la mesure considérée comme une modalité… »).
CORRESPONDANCE = re.compile(r"^\s*Articles? du (Code général des impôts|Code des [Dd]ouanes)")
CORRESPONDANCE_CODES = {"code général des impôts": "cgi", "code des douanes": "cdouanes"}


def references_tables(records, blocks, doc_id):
    """Mesure dont la fiche n'imprime aucune référence (PLF 2016, modalités de calcul) : ses articles
    sont lus dans les tables de correspondance du même document. Une ligne par article de la liste,
    la liste tournée à chaque fois : une seule référence par liste, la première lue."""
    sans = {r["numero"]: r for r in records if not r.get("references") and r.get("numero")}
    if not sans:
        return
    vus = {}
    for b in blocks:
        t = b.get("tableau") if b["type"] == "tableau" else None
        m = CORRESPONDANCE.match((t or {}).get("colonnes", [""])[0] or "") if t else None
        if not m:
            continue
        prefix = CORRESPONDANCE_CODES[m.group(1).lower()]
        for row in t["lignes"]:
            art = (row[0] or "").strip()
            if not art:
                continue
            for n in re.findall(r"\b\d{6}\b", " ".join(c or "" for c in row[1:])):
                rec = sans.get(n)
                # même liste tournée : mêmes mots, dans un autre ordre (« et » ou virgule)
                cle = tuple(sorted(w for w in re.findall(r"\w+", art.lower()) if w != "et"))
                if rec is None or cle in vus.setdefault(n, set()):
                    continue
                vus[n].add(cle)
                rec.setdefault("references", []).append(
                    {"brut": art, "texte": t["colonnes"][0], "article": art,
                     "entite": f"{prefix}:{entity_article(art)}"})
                rec.setdefault("sources", {})["references"] = f"{doc_id}#{b['id']}"
                compte("vm-liste-reference-table-correspondance")


def suite_fiche(prev, suite, sources, warnings):
    """Verse la fin d'une mesure, lue en haut de page, dans son enregistrement."""
    before = _missing_warning(prev)
    _fill(prev, suite["_champs_liste"])
    _note_missing(prev)
    prev["sources"].update(sources)
    if before and before in warnings:
        warnings.remove(before)
        _warn_missing(prev, warnings)


def parse_page(page, lines, styles, heading_stack, warnings):
    """Blocs et enregistrements d'une page de la liste des dépenses fiscales."""
    h, w = page.rect.height, page.rect.width
    head = [ln for ln in lines if zone(ln, h) == "entete"]
    foot = [ln for ln in lines if zone(ln, h) == "pied"]
    body = [ln for ln in lines if zone(ln, h) == "corps"]
    rows = rows_by_y(body)
    items, records = [], []
    text_size = min((ln["size"] for ln in body if CARD_LABEL.match(ln["text"])), default=7.0)
    # Fin de l'en-tête courant (intitulé d'impôt sur deux lignes, en petit), restée dans le corps.
    while rows and not _is_header_row(rows[0], w) and all(x["size"] < text_size - 0.5 for x in rows[0]):
        head.extend(rows.pop(0))
        compte("vm-liste-entete-courant-deux-lignes")
    items.extend(furniture(head, "entete-page"))

    years = _YEARS
    amount_x = min((y["bbox"][0] for y in years), default=w * 0.7) - 15

    def deepest():
        return max((k + 1 for k, x in enumerate(heading_stack) if x), default=0)

    def close(m):
        blocks, rec = _close(m, years, warnings)
        items.extend(blocks)
        if rec:
            records.append(rec)
        return _Mesure(None, None, [])

    cur = _Mesure(None, None, [])
    k = 0
    while k < len(rows):
        r = rows[k]
        first = r[0]
        text = _row_text(r)
        if _is_header_row(r, w):
            # En-tête de colonnes, réimprimé sur chaque page et à chaque rubrique.
            cur = close(cur)
            n, ys, rubrique = _header(rows[k:], w)
            head_lines = [ln for rr in rows[k:k + n] for ln in rr]
            if ys:
                years = _YEARS[:] = ys
                amount_x = min(y["bbox"][0] for y in years) - 15
            if rubrique:
                head_lines = [ln for ln in head_lines if ln not in rubrique]
                base = _base_level(heading_stack)
                texte = _row_text(rubrique)
                if _same(texte, heading_stack[base - 1] if base else None) or \
                        (base < 6 and _same(texte, heading_stack[base])):
                    head_lines.extend(rubrique)
                else:
                    items.append({"type": "titre", "niveau": min(6, base + 1), "texte": texte,
                                  "bbox": union([x["bbox"] for x in rubrique])})
                    _push(heading_stack, min(6, base + 1), texte)
            head_lines.sort(key=lambda ln: (ln["bbox"][1], ln["bbox"][0]))
            items.append({"type": "entete-page", "texte": join_lines(ln["text"] for ln in head_lines),
                          "bbox": union([ln["bbox"] for ln in head_lines])})
            k += n
            continue
        k += 1
        if _is_number_row(r, w):
            blocks, rec = _close(cur, years, warnings)
            items.extend(blocks)
            if rec:
                records.append(rec)
            num = _numero(first["text"])
            cur = _Mesure(num, min(6, deepest() + 1), [x for x in heading_stack[1:] if x])
            cur.title = [ln for ln in r if ln["bbox"][0] < amount_x]
            cur.amounts = [ln for ln in r if ln["bbox"][0] >= amount_x]
            continue
        f = _parse_field(text)
        if cur.pending:
            end = cur.pending["_end"].match(text)
            if end:
                c = cur.pending
                c["libelle"] = join_lines([c["libelle"], text[:end.start(1)].strip()])
                if end.group(1):
                    c["valeur"] = join_lines([c["valeur"], end.group(1)])
                c["_lines"].extend(r)
                cur.pending = None
                continue
        start = next(((m, end, key) for st, end, key in TWO_LINES for m in [st.match(first["text"])] if m), None)
        if start and not f:
            m, end, key = start
            fl = first["text"]
            c = {"cle": key, "libelle": fl[:m.start(1)].strip(),
                 "valeur": join_lines([m.group(1)] + [x["text"] for x in r[1:]]), "_lines": list(r), "_end": end}
            cur.champs.append(c)
            cur.pending = c
            compte("vm-liste-libelle-sur-deux-lignes")
            continue
        if f:
            key, label, value = f
            cur.champs.append({"cle": key, "libelle": label, "valeur": value, "_lines": list(r)})
            continue
        bold = all(ln["bold"] for ln in r)
        if cur.numero and not cur.champs and bold and not cur.pending:
            # Suite de l'intitulé (ou de ses montants)
            cur.title.extend(ln for ln in r if ln["bbox"][0] < amount_x)
            cur.amounts.extend(ln for ln in r if ln["bbox"][0] >= amount_x)
            continue
        level = styles.level(first) if all(styles.is_heading_line(x) and x["size"] > text_size + 0.5
                                           for x in r) else None
        larger = all(x["size"] > text_size + 0.5 for x in r)  # intertitre en corps 9 (PLF 2006 à 2008)
        if bold or level or larger:
            blocks, rec = _close(cur, years, warnings)
            items.extend(blocks)
            if rec:
                records.append(rec)
            cur = _Mesure(None, None, [])
            group = list(r)
            if level:
                # Titre sur plusieurs lignes
                while k < len(rows) and all(styles.level(x) == level for x in rows[k]) \
                        and rows[k][0]["bbox"][1] - group[-1]["bbox"][3] < 4:
                    group.extend(rows[k])
                    k += 1
                text = join_lines(x["text"] for x in group)
                if heading_stack[level - 1] == text and not any(
                        it["type"] not in ("entete-page", "pied-page") for it in items):
                    # Titre de la page précédente, réimprimé en haut de celle-ci (PLF 2006 à 2008)
                    items.append({"type": "entete-page", "texte": text, "bbox": union([x["bbox"] for x in group])})
                    compte("vm-liste-titre-reimprime")
                    continue
                push_heading(heading_stack, level, text)
            else:
                d = deepest()
                level = min(6, d if d and (d, heading_stack[d - 1]) in _INTER else d + 1)
                _push(heading_stack, level, text)
                _INTER.add((level, text))
                compte("vm-liste-intertitre")
            items.append({"type": "titre", "niveau": level, "texte": text, "bbox": union([x["bbox"] for x in group])})
            continue
        if cur.champs:
            # Suite de la valeur précédente
            c = cur.champs[-1]
            c["valeur"] = join_lines([c["valeur"], text])
            c["_lines"].extend(r)
            continue
        items.append({"type": "paragraphe", "texte": text, "bbox": union([x["bbox"] for x in r])})
        warnings.append(f"page {page.number + 1} : ligne de la liste non reconnue : {text[:50]}")
    blocks, rec = _close(cur, years, warnings)
    items.extend(blocks)
    if rec:
        records.append(rec)
    items.extend(furniture(foot, "pied-page"))
    return items, records
