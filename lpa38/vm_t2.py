"""Parseur des fiches de dépenses fiscales, Voies et moyens tome 2, éditions PLF 2021 et suivantes.

Une fiche se lit par la position de ses lignes :
- titre en gras : « 110256 – Intitulé », sur une ou plusieurs lignes ;
- « Finalité : … » (depuis 2021) ;
- à gauche (x < 295) : la grille du coût, en trois rangées (nature, année, valeur) ;
- à droite : Création, Modification, Fin du fait générateur, Fin d'incidence budgétaire ;
- puis des couples libellé (x < 195) / valeur (x ≥ 195).
"""

import re
import unicodedata

from .pdf import join_lines, union, zone

TITLE = re.compile(r"^(\d{6})\s*[–-]\s*(.*)$")
LEFT_LABELS = {
    "Bénéficiaires": "beneficiaires",
    "Fiabilité du réalisé": "fiabilite",
    "Norme fiscale de référence": "norme_reference",
    "Méthode de chiffrage": "methode_chiffrage",
    "Référence": "reference",
    "Mission et programme": "mission_programme",
}
RIGHT_LABELS = {
    "Création": "creation",
    "Modification": "derniere_modification",
    "Fin du fait générateur": "fin_fait_generateur",
    "Fin d'incidence budgétaire": "fin_incidence_budgetaire",
}
CHANGE_LABEL = "Changement de méthode de chiffrage"
VALUE_X = 195.0
RIGHT_X = 295.0
RIGHT_VALUE_X = 400.0
ROW_TOL = 3.0

CODES = [
    (r"code général des impôts", "cgi"),
    (r"livre des procédures fiscales", "lpf"),
    (r"code des douanes", "cdouanes"),
    (r"code des impositions sur les biens et (?:les )?services", "cibs"),
    (r"code de la sécurité sociale", "css"),
]


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def is_card_page(lines):
    return any(ln["bold"] and TITLE.match(ln["text"].strip()) for ln in lines)


def parse_amount(raw):
    r = raw.replace(" ", " ").replace("\xa0", " ").strip()
    low = r.lower()
    out = {"brut": raw.strip(), "valeur": None}
    if r in ("ε", "-ε"):
        out["etat"] = "epsilon"
    elif low in ("nc", "-nc", "n.c."):
        out["etat"] = "non-chiffre"
    elif low in ("nd", "n.d.", "-nd"):
        out["etat"] = "non-disponible"
    elif r in ("-", "–", "—", ""):
        out["etat"] = "sans-objet"
    else:
        m = re.fullmatch(r"(-?)\s*(\d{1,3}(?: \d{3})*|\d+)(?:,(\d+))?", r)
        if m:
            v = float(m.group(2).replace(" ", "") + ("." + m.group(3) if m.group(3) else ""))
            v = -v if m.group(1) else v
            out["valeur"] = int(v) if v.is_integer() else v
            out["etat"] = "chiffre"
        else:
            out["etat"] = "autre"
    return out


def parse_year(raw):
    m = re.fullmatch(r"\s*(\d{4})\s*", raw or "")
    return int(m.group(1)) if m else None


def parse_beneficiaires(raw):
    m = re.fullmatch(r"([\d \xa0 ]+)\s+(.+)", raw.strip())
    if m:
        return {"brut": raw.strip(), "nombre": int(re.sub(r"\D", "", m.group(1))), "unite": m.group(2).strip()}
    return {"brut": raw.strip(), "nombre": None, "unite": None}


def entity_article(art):
    """Forme normalisée d'un article pour son identifiant d'entité, sans toucher au texte imprimé.

    Les éditions et les fiches écrivent le même article de plusieurs façons : « 31-I-1°o » et
    « 31-I-1°-o », « et; 223 » et « et ; 223 », « 278-0 bis - M ». Un tiret sépare « 1° » de la
    lettre qui suit, un point-virgule vaut une virgule (qui sépare deux articles et reste), et
    espaces et tirets deviennent un seul tiret.
    """
    a = re.sub(r"\s*[;,]", ",", art.strip())
    a = re.sub(r"°(?=[A-Za-z])", "°-", a)
    return re.sub(r"[\s\-]+", "-", a).strip("-")


def parse_reference(raw):
    """Une référence de fiche : le code cité et l'article. Les espaces insécables (« code\xa0général
    \xa0des\xa0impôts », PLF 2024) comptent comme des espaces ; `brut` garde le texte imprimé."""
    flat = re.sub(r"[\xa0\u202f]", " ", raw.strip())
    for pat, prefix in CODES:
        m = re.match(rf"({pat})\s+(.+)$", flat, re.I)
        if m:
            art = m.group(2).strip()
            return [{"brut": raw.strip(), "texte": m.group(1), "article": art,
                     "entite": f"{prefix}:{entity_article(art)}"}]
    return [{"brut": raw.strip()}]


def parse_mission(raw):
    m = re.match(r"^(.*?)\s*/\s*P\s?(\d+)\s*(.*)$", raw.strip())
    if m:
        return {"brut": raw.strip(), "mission": m.group(1).strip(), "programme": f"P{m.group(2)}",
                "intitule_programme": m.group(3).strip() or None}
    return {"brut": raw.strip()}


def _rows(lines):
    """Regroupe les lignes en rangées visuelles, triées de haut en bas puis de gauche à droite."""
    rows = []
    for ln in sorted(lines, key=lambda l: (l["bbox"][1], l["bbox"][0])):
        if rows and abs(ln["bbox"][1] - rows[-1][0]["bbox"][1]) <= ROW_TOL:
            rows[-1].append(ln)
        else:
            rows.append([ln])
    for r in rows:
        r.sort(key=lambda l: l["bbox"][0])
    return rows


def _parse_card(title_rows, rows, level, rubriques, warnings):
    """Transforme les rangées d'une fiche en blocs et en enregistrement."""
    title_lines = [ln for r in title_rows for ln in r]
    title_text = join_lines(ln["text"] for ln in title_lines)
    m = TITLE.match(title_text)
    numero, intitule = m.group(1), m.group(2).strip()
    blocks = [{"type": "titre", "niveau": level, "texte": title_text,
               "bbox": union([ln["bbox"] for ln in title_lines]), "_role": "titre"}]

    # Colonnes de la fiche, repérées sur ses propres libellés : la mise en page
    # n'est pas au même endroit sur les pages paires et impaires.
    value_x, right_x, right_value_x = VALUE_X, RIGHT_X, RIGHT_VALUE_X
    vx, rx, rvx = [], [], []
    for r in rows:
        for i, ln in enumerate(r):
            t = ln["text"].strip()
            if t in LEFT_LABELS and i + 1 < len(r):
                vx.append(r[i + 1]["bbox"][0])
            if t in RIGHT_LABELS:
                rx.append(ln["bbox"][0])
                if i + 1 < len(r):
                    rvx.append(r[i + 1]["bbox"][0])
    if vx:
        value_x = min(vx) - 3
    if rx:
        right_x = min(rx) - 3
    if rvx:
        right_value_x = min(rvx) - 3

    finalite, grid_head, grid, champs, autres = [], None, [], [], []
    mode = None
    last_left = None
    for r in rows:
        texts = [ln["text"].strip() for ln in r]
        if any(t.startswith("Impact budgétaire") for t in texts):
            mode = "grille"
        if mode in (None, "finalite"):
            # Tout ce qui précède la grille du coût est la finalité, même quand
            # le PDF omet le libellé « Finalité : » (cas de quelques fiches).
            mode = "finalite"
            finalite.extend(r)
            continue
        consumed = set()
        for i, ln in enumerate(r):
            t = texts[i]
            if t.startswith(CHANGE_LABEL) and ln["bbox"][0] < value_x:
                vals = [x for x in r if x is not ln and x["bbox"][0] >= value_x]
                rest_txt = t[len(CHANGE_LABEL):].strip()
                valeur = join_lines([rest_txt] + [v["text"] for v in vals])
                champs.append({"cle": "changement_methode", "libelle": CHANGE_LABEL, "valeur": valeur,
                               "_lines": [ln] + vals})
                consumed.update(id(x) for x in [ln] + vals)
                mode = "champs"
                last_left = None
                continue
            if t in RIGHT_LABELS and right_x <= ln["bbox"][0] < right_value_x:
                vals = [x for x in r if x["bbox"][0] >= right_value_x]
                champs.append({"cle": RIGHT_LABELS[t], "libelle": t, "valeur": join_lines(v["text"] for v in vals),
                               "_lines": [ln] + vals})
                consumed.update(id(x) for x in [ln] + vals)
            elif t in LEFT_LABELS and ln["bbox"][0] < value_x:
                vals = [x for x in r if x["bbox"][0] >= value_x]
                last_left = {"cle": LEFT_LABELS[t], "libelle": t, "valeur": join_lines(v["text"] for v in vals),
                             "_lines": [ln] + vals}
                champs.append(last_left)
                consumed.update(id(x) for x in [ln] + vals)
                mode = "champs"
        rest = [ln for ln in r if id(ln) not in consumed]
        if not rest:
            continue
        if mode == "grille":
            for ln in rest:
                if ln["text"].strip().startswith("Impact budgétaire"):
                    grid_head = ln
                elif ln["bbox"][0] < right_x:
                    grid.append(ln)
                else:
                    autres.append(ln)
        elif mode == "champs" and last_left and all(ln["bbox"][0] >= value_x for ln in rest):
            last_left["valeur"] = join_lines([last_left["valeur"]] + [ln["text"] for ln in rest])
            last_left["_lines"].extend(rest)
        else:
            autres.extend(rest)

    if finalite:
        blocks.append({"type": "paragraphe", "texte": join_lines(ln["text"] for ln in finalite),
                       "bbox": union([ln["bbox"] for ln in finalite]), "_role": "finalite"})

    # Grille du coût : trois rangées alignées en colonnes (nature, année, valeur).
    grid_rows = _rows(grid)
    chiffrages = []
    table = None
    if len(grid_rows) >= 3:
        natures, years, values = grid_rows[0], grid_rows[1], grid_rows[2]
        extra = grid_rows[3:]
        cols = [((y["bbox"][0] + y["bbox"][2]) / 2, y) for y in years]

        def col_of(ln):
            cx = (ln["bbox"][0] + ln["bbox"][2]) / 2
            return min(range(len(cols)), key=lambda i: abs(cols[i][0] - cx))

        nat_by_col = {col_of(n): n["text"].strip() for n in natures}
        val_by_col = {}
        for v in values + [x for r in extra for x in r]:
            val_by_col.setdefault(col_of(v), []).append(v["text"].strip())
        head = []
        cells = []
        for i, (_, y) in enumerate(cols):
            nature = nat_by_col.get(i, "")
            year = y["text"].strip()
            raw = " ".join(val_by_col.get(i, []))
            head.append(f"{nature} {year}".strip())
            cells.append(raw)
            amt = parse_amount(raw)
            chiffrages.append({"annee": parse_year(year), "nature": slug(nature) or None, **amt, "unite": "M€"})
        titre = grid_head["text"].strip() if grid_head else None
        unite = re.search(r"\((en [^)]+)\)", titre or "")
        table = {"titre": titre, "unite": unite.group(1)[3:] if unite else None, "unite_brut": None,
                 "colonnes": head,
                 "en_tetes": [[nat_by_col.get(i, "") for i in range(len(cols))], [y["text"].strip() for _, y in cols]],
                 "lignes": [cells]}
        bb = [ln["bbox"] for ln in grid] + ([grid_head["bbox"]] if grid_head else [])
        blocks.append({"type": "tableau", "tableau": table, "bbox": union(bb), "_role": "chiffrages"})
    else:
        warnings.append(f"{numero} : grille de coût illisible ({len(grid_rows)} rangées)")
        autres.extend(grid + ([grid_head] if grid_head else []))

    if champs:
        lines = [ln for c in champs for ln in c["_lines"]]
        blocks.append({"type": "champs", "bbox": union([ln["bbox"] for ln in lines]), "_role": "champs",
                       "champs": [{"libelle": c["libelle"], "valeur": c["valeur"]} for c in champs]})
    if autres:
        warnings.append(f"{numero} : {len(autres)} ligne(s) non reconnue(s) : "
                        + " | ".join(ln["text"].strip()[:40] for ln in autres[:3]))
        blocks.append({"type": "paragraphe", "texte": join_lines(ln["text"] for ln in autres),
                       "bbox": union([ln["bbox"] for ln in autres]), "_role": "autres"})

    # Enregistrement typé
    f = {c["cle"]: c["valeur"] for c in champs}
    rec = {"type": "depense-fiscale", "numero": numero, "intitule": intitule, "rubriques": list(rubriques)}
    if finalite:
        fin = join_lines(ln["text"] for ln in finalite)
        rec["finalite"] = re.sub(r"^Finalité\s*:\s*", "", fin)
    rec["chiffrages"] = chiffrages
    for key in ("creation", "derniere_modification", "fin_fait_generateur", "fin_incidence_budgetaire"):
        if key in f:
            y = parse_year(f[key])
            rec[key] = y if y is not None else {"brut": f[key]}
    if "beneficiaires" in f:
        rec["beneficiaires"] = parse_beneficiaires(f["beneficiaires"])
    if "fiabilite" in f:
        rec["fiabilite"] = slug(f["fiabilite"]) or None
    if "norme_reference" in f:
        rec["norme_reference"] = f["norme_reference"] or None
    if "methode_chiffrage" in f:
        rec["methode_chiffrage"] = f["methode_chiffrage"] or None
    if "reference" in f:
        rec["references"] = parse_reference(f["reference"]) if f["reference"] else []
    if "mission_programme" in f:
        rec["mission_programme"] = parse_mission(f["mission_programme"])
    if "changement_methode" in f:
        rec["changement_methode"] = {"brut": f["changement_methode"],
                                     "valeur": f["changement_methode"].strip().lower() == "x"}
    if finalite and not finalite[0]["text"].strip().startswith("Finalité"):
        rec.setdefault("notes", []).append("Le PDF n'imprime pas le libellé « Finalité » pour cette fiche.")
    missing = [k for k in ("fiabilite", "methode_chiffrage", "beneficiaires") if k not in f]
    if missing:
        warnings.append(f"{numero} : champs absents : {', '.join(missing)}")
    rec["_blocks"] = {b["_role"]: b for b in blocks}
    return blocks, rec


def push_heading(stack, level, texte):
    """Met à jour la pile des titres en cours (index 0 = niveau 1)."""
    while len(stack) < 6:
        stack.append(None)
    lv = min(level, 6)
    stack[lv - 1] = texte
    for n in range(lv, 6):
        stack[n] = None


def parse_page(page, lines, styles, heading_stack, warnings):
    """Blocs et enregistrements d'une page de fiches."""
    h = page.rect.height
    head = [ln for ln in lines if zone(ln, h) == "entete"]
    foot = [ln for ln in lines if zone(ln, h) == "pied"]
    body = [ln for ln in lines if zone(ln, h) == "corps"]
    rows = _rows(body)

    items, records = [], []
    if head:
        items.append({"type": "entete-page", "bbox": union([l["bbox"] for l in head]),
                      "texte": join_lines(l["text"] for l in sorted(head, key=lambda l: l["bbox"][0]))})

    i = 0
    while i < len(rows):
        r = rows[i]
        first = r[0]
        level = styles.level(first) if all(styles.is_heading_line(x) for x in r) else None
        if len(r) == 1 and first["bold"] and TITLE.match(first["text"].strip()):
            title_rows = [r]
            j = i + 1
            while (j < len(rows) and len(rows[j]) == 1 and rows[j][0]["bold"]
                   and rows[j][0]["size"] == first["size"] and not TITLE.match(rows[j][0]["text"].strip())
                   and styles.level(rows[j][0]) is None):
                title_rows.append(rows[j])
                j += 1
            k = j
            while k < len(rows):
                f = rows[k][0]
                if (len(rows[k]) == 1 and f["bold"] and TITLE.match(f["text"].strip())) or \
                        all(styles.is_heading_line(x) for x in rows[k]):
                    break
                k += 1
            deepest = max((n + 1 for n, x in enumerate(heading_stack) if x), default=0)
            card_level = min(6, deepest + 1)
            blocks, rec = _parse_card(title_rows, rows[j:k], card_level,
                                      [x for x in heading_stack[1:] if x], warnings)
            items.extend(blocks)
            records.append(rec)
            i = k
        elif level:
            j = i + 1
            group = list(r)
            while j < len(rows) and all(styles.level(x) == level for x in rows[j]) \
                    and rows[j][0]["bbox"][1] - group[-1]["bbox"][3] < 4:
                group.extend(rows[j])
                j += 1
            texte = join_lines(x["text"] for x in group)
            items.append({"type": "titre", "niveau": level, "texte": texte,
                          "bbox": union([x["bbox"] for x in group])})
            push_heading(heading_stack, level, texte)
            i = j
        else:
            items.append({"type": "paragraphe", "texte": join_lines(x["text"] for x in r),
                          "bbox": union([x["bbox"] for x in r])})
            i += 1
    if foot:
        items.append({"type": "pied-page", "bbox": union([l["bbox"] for l in foot]),
                      "texte": join_lines(l["text"] for l in foot)})
    return items, records
