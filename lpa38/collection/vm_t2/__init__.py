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

from ...parseur.geometrie import rows_by_y
from ...parseur.pipeline import compte
from ...parseur.texte import join_lines, union
from ...parseur.titres import push_heading
from ...parseur.zones import furniture, zone
from .coherence import CHAMPS_STABLES, controles  # noqa: F401  (contrôles de la collection)

TITLE = re.compile(r"^(\d{6})\s*[–-]\s*(.*)$")
# Titre « latéral » (PLF 2022) : le numéro seul à gauche, l'intitulé en colonne à sa droite.
NUMERO = re.compile(r"^\d{6}$")
TITLE_SIDE = re.compile(r"^(\d{6})\s+(.*)$")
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


def is_title(ln):
    """Une ligne de titre de fiche : « 110256 – Intitulé », ou un titre latéral recollé."""
    if not ln["bold"]:
        return False
    pat = TITLE_SIDE if ln.get("titre_lateral") else TITLE
    return bool(pat.match(ln["text"].strip()))


def side_titles(lines, compter=True):
    """Recolle les titres latéraux (PLF 2022) : le numéro, seul en gras à gauche, est centré
    verticalement sur un intitulé en gras de une ou plusieurs lignes, aligné à sa droite, et la
    grille « Impact budgétaire » suit (ce qui écarte les rangées de tableau numéro | intitulé).
    Le numéro et l'intitulé deviennent une seule ligne « 110265 Intitulé », sans tiret ajouté."""
    used = set()
    merged = {}
    for ln in lines:
        if not (ln["bold"] and NUMERO.match(ln["text"].strip())):
            continue
        x1 = ln["bbox"][2]
        cy = (ln["bbox"][1] + ln["bbox"][3]) / 2
        cand = [x for x in lines if x is not ln and id(x) not in used and x["bold"]
                and abs(x["size"] - ln["size"]) < 0.3 and x1 < x["bbox"][0] < x1 + 80
                and not NUMERO.match(x["text"].strip())]
        if not cand:
            continue
        near = min(cand, key=lambda x: abs((x["bbox"][1] + x["bbox"][3]) / 2 - cy))
        if abs((near["bbox"][1] + near["bbox"][3]) / 2 - cy) > 12:
            continue
        col = sorted([x for x in cand if abs(x["bbox"][0] - near["bbox"][0]) <= 1.5],
                     key=lambda x: x["bbox"][1])
        k = col.index(near)
        lo = hi = k
        while lo > 0 and col[lo]["bbox"][1] - col[lo - 1]["bbox"][3] < 3:
            lo -= 1
        while hi + 1 < len(col) and col[hi + 1]["bbox"][1] - col[hi]["bbox"][3] < 3:
            hi += 1
        chain = col[lo:hi + 1]
        mid = (chain[0]["bbox"][1] + chain[-1]["bbox"][3]) / 2
        if abs(mid - cy) > 3:
            # Numéro aligné en haut sur un intitulé de plusieurs lignes (PLF 2020) : la chaîne
            # part de la ligne du numéro.
            if len(chain) > 1 and abs(chain[k - lo]["bbox"][1] - ln["bbox"][1]) <= 1.5:
                chain = chain[k - lo:]
                if compter:
                    compte("vm-titre-lateral-aligne-en-haut")
            else:
                continue
        # Une fiche, pas une rangée de tableau : la grille du coût suit, avant tout autre gras.
        bottom = chain[-1]["bbox"][3]
        below = sorted((x for x in lines if bottom - 1 < x["bbox"][1] < bottom + 120),
                       key=lambda x: x["bbox"][1])
        grille = False
        for x in below:
            if x["text"].strip().startswith("Impact budgétaire"):
                grille = True
                break
            if x["bold"]:
                break
        if not grille:
            continue
        new = dict(chain[0])
        new["text"] = ln["text"].strip() + " " + join_lines(x["text"] for x in chain)
        new["spans"] = list(ln["spans"]) + [s for x in chain for s in x["spans"]]
        new["bbox"] = union([ln["bbox"]] + [x["bbox"] for x in chain])
        new["titre_lateral"] = True
        used.add(id(ln))
        used.update(id(x) for x in chain)
        merged[id(chain[0])] = new
    if not used:
        return lines
    out = []
    for ln in lines:
        if id(ln) in merged:
            out.append(merged[id(ln)])
        elif id(ln) not in used:
            out.append(ln)
    return out


def is_card_page(lines):
    return any(is_title(ln) for ln in side_titles(lines, compter=False))


def parse_amount(raw):
    r = raw.replace(" ", " ").replace("\xa0", " ").strip()
    low = r.lower()
    out = {"brut": raw.strip(), "valeur": None}
    if r == "đ":
        # PLF 2006 : le PDF dessine « ε » avec une police mal encodée (« đ » dans le texte brut),
        # comme dans sa légende. La coquille `epsilon` le corrige dans la cellule ; la fiche suit.
        compte("epsilon-mal-encode")
        out["brut"], out["etat"] = "ε", "epsilon"
    elif r in ("ε", "-ε"):
        out["etat"] = "epsilon"
    elif low in ("nc", "-nc", "n.c."):
        out["etat"] = "non-chiffre"
    elif low in ("nd", "n.d.", "-nd"):
        out["etat"] = "non-disponible"
    elif r in ("-", "–", "—", ""):
        out["etat"] = "sans-objet"
    elif r == "_":
        # PLF 2006 à 2008 : un trait bas tient la place du « - » des éditions suivantes (mesure pas encore
        # créée, ou supprimée) ; la légende ne le définit pas, celle du PLF 2009 définit « - ».
        compte("trait-bas-sans-objet")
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
    if re.fullmatch(r"\d+", raw.strip()):
        # « 0 » sans catégorie (PLF 2013, 2016, 2017)
        compte("vm-beneficiaires-sans-categorie")
        return {"brut": raw.strip(), "nombre": int(raw.strip()), "unite": None}
    return {"brut": raw.strip(), "nombre": None, "unite": None}


# « 150-0 A (I,§3) », « 150-0 D (§8) », « 200 A (6) » (PLF 2006 et 2007) : la subdivision entre
# parenthèses, que les autres éditions écrivent « 150-0 A-I-3 ».
_SUBDIVISION_ENTRE_PARENTHESES = re.compile(r"\s*\(\s*((?:[IVX]+\s*,\s*)?§\s*[^()]+|\d+)\s*\)")


def _subdivision(m):
    compte("vm-reference-subdivision-entre-parentheses")
    return "-" + re.sub(r"\s*,\s*", "-", m.group(1).replace("§", "")).strip()


def entity_article(art):
    """Forme normalisée d'un article pour son identifiant d'entité, sans toucher au texte imprimé.

    Les éditions et les fiches écrivent le même article de plusieurs façons : « 31-I-1°o » et
    « 31-I-1°-o », « et; 223 » et « et ; 223 », « 278-0 bis - M ». Un tiret sépare « 1° » de la
    lettre qui suit, un point-virgule vaut une virgule (qui sépare deux articles et reste), et
    espaces et tirets deviennent un seul tiret. La mention « "Non codifié" » entre guillemets, laissée
    par le gabarit devant un vrai numéro d'article (PLF 2020, code des douanes), ne compte pas. Une
    espace absente après une virgule ou « n° » (« alinéa,156 », « n°2009 »), que le texte garde telle
    qu'imprimée, compte comme présente.
    """
    a = re.sub(r'^["“«]\s*Non[\s-]+codifié\s*["”»]\s*(?=\S)', "", art.strip())
    a = re.sub(r"(?<=[a-zà-ÿ]{2}),(?=[0-9]|[A-Za-zÀ-ÿ]{2})", ", ", a)
    a = re.sub(r"n°(?=\d)", "n° ", a)
    a = _SUBDIVISION_ENTRE_PARENTHESES.sub(_subdivision, a)
    a = re.sub(r"\s*[;,]", ",", a)
    a = re.sub(r"°(?=[A-Za-z])", "°-", a)
    return re.sub(r"[\s\-]+", "-", a).strip("-")


def rederiver(rec):
    """Après la correction d'un champ (`corrections.apply`) : l'`entite` de chaque référence suit son
    `article` corrigé. Le code (« cgi: ») ne change pas."""
    for ref in rec.get("references") or []:
        if ref.get("article") and ref.get("entite") and ":" in ref["entite"]:
            ref["entite"] = ref["entite"].split(":", 1)[0] + ":" + entity_article(ref["article"])


_NON_CODIFIE_DEBUT = re.compile(r"^(?:Loi\b|C du IV|III et C|IV de l|Taux de )", re.I)
_SEP_ARTICLES = re.compile(r"(?:\s*[,;]\s*(?:et\s+)?|\s+et\s*[,;]?\s+)")
_DEBUT_ART_CODE_L = re.compile(r"^(?:(?:Article|article|art\.?)\s+)?[LRDA]\.?\s*\d+")
_DEBUT_ART_NUM = re.compile(r"^(?:(?:Article|article|art\.?)\s+)?(\d+)(?![°.]|(?:er|e|è|ème)\b)")


def split_articles(art, prefix):
    """Découpe une liste d'articles d'un même code (« 244 quater B, 199 ter B, 220 B »,
    « L. 312-48 et L. 312-54 ») en une chaîne par article, sans couper les subdivisions
    (« 150 VJ-1°, 2° et 3° », « 81-4° (a, b, c, d et e) », « 278 sexies-I-2, 3 et 4 »)."""
    s = art.strip()
    if not s or _NON_CODIFIE_DEBUT.match(s):
        return [s]
    if re.search(r"\bde la loi\b", s, re.I) and not re.match(r"^\d+", s):
        return [s]
    next_art = _DEBUT_ART_CODE_L if prefix in ("cibs", "lpf", "css") else _DEBUT_ART_NUM
    depth = []
    d = 0
    for ch in s:
        if ch == "(":
            d += 1
        depth.append(d)
        if ch == ")" and d > 0:
            d -= 1
    cuts = []
    for m in _SEP_ARTICLES.finditer(s):
        if depth[m.start()] > 0:
            continue
        left, rest = s[:m.start()], s[m.end():]
        if re.search(r"\(abrog[ée]s?\)", left, re.I):
            continue
        nm = next_art.match(rest)
        if not nm:
            continue
        if next_art is _DEBUT_ART_NUM and int(nm.group(1)) < 14:
            continue
        if re.search(r"Loi\s+n°", left, re.I):
            continue
        cuts.append((m.start(), m.end()))
    if not cuts:
        return [s]
    parts, prev = [], 0
    for a, b in cuts:
        part = s[prev:a].strip()
        if part:
            parts.append(part)
        prev = b
    last = s[prev:].strip()
    if last:
        parts.append(last)
    if len(parts) > 1:
        compte("vm-reference-multi-articles")
    return parts


def parse_reference(raw):
    """Une référence de fiche : le code cité et un ou plusieurs articles. Les espaces insécables
    (« code\xa0général\xa0des\xa0impôts », PLF 2024) comptent comme des espaces ; `brut` garde
    le texte imprimé."""
    raw = raw.strip()
    flat = re.sub(r"[\xa0\u202f]", " ", raw)
    for pat, prefix in CODES:
        m = re.match(rf"({pat})\s+(.+)$", flat, re.I)
        if m:
            texte = m.group(1)
            return [{"brut": raw, "texte": texte, "article": a,
                     "entite": f"{prefix}:{entity_article(a)}"}
                    for a in split_articles(m.group(2), prefix)]
    return [{"brut": raw}]


def parse_mission(raw):
    m = re.match(r"^(.*?)\s*/\s*P\s?(\d+)\s*(.*)$", raw.strip())
    if m:
        return {"brut": raw.strip(), "mission": m.group(1).strip(), "programme": f"P{m.group(2)}",
                "intitule_programme": m.group(3).strip() or None}
    return {"brut": raw.strip()}


def _rows(lines):
    """Regroupe les lignes en rangées visuelles, triées de haut en bas puis de gauche à droite."""
    return rows_by_y(lines, ROW_TOL)


def _blocks_by_gap(lines, gap=1.5):
    """Lignes d'une même colonne regroupées en paquets jointifs (interligne d'un même texte)."""
    out = []
    for ln in sorted(lines, key=lambda l: (l["bbox"][1], l["bbox"][0])):
        if out and ln["bbox"][1] - max(x["bbox"][3] for x in out[-1]) < gap:
            out[-1].append(ln)
        else:
            out.append([ln])
    return out


def _left_fields(lines, value_x):
    """Couples libellé / valeur sous la grille du coût.

    Un libellé (x < value_x) et sa valeur peuvent tenir sur plusieurs lignes. La valeur est
    alignée en haut sur son libellé (PLF 2023 et suivants) ou centrée verticalement sur lui
    (PLF 2022). Chaque paquet de valeur va au libellé le plus proche, par le haut ou par le centre.
    Renvoie les champs reconnus et les lignes restées sans libellé connu."""
    labels = _blocks_by_gap([ln for ln in lines if ln["bbox"][0] < value_x])
    values = _blocks_by_gap([ln for ln in lines if ln["bbox"][0] >= value_x])

    def span(b):
        return min(x["bbox"][1] for x in b), max(x["bbox"][3] for x in b)

    assigned = [[] for _ in labels]
    unknown = []
    for vb in values:
        if not labels:
            unknown.extend(vb)
            continue
        v0, v1 = span(vb)

        def dist(lb):
            l0, l1 = span(lb)
            return min(abs(l0 - v0), abs((l0 + l1) - (v0 + v1)) / 2)

        k = min(range(len(labels)), key=lambda i: dist(labels[i]))
        assigned[k].extend(vb)
    fields = []
    for lb, vals in zip(labels, assigned):
        vals = sorted(vals, key=lambda l: (l["bbox"][1], l["bbox"][0]))
        t = join_lines(x["text"] for x in lb)
        if t.startswith(CHANGE_LABEL):
            valeur = join_lines([t[len(CHANGE_LABEL):]] + [v["text"] for v in vals])
            fields.append({"cle": "changement_methode", "libelle": CHANGE_LABEL, "valeur": valeur,
                           "_lines": lb + vals})
        elif t in LEFT_LABELS:
            fields.append({"cle": LEFT_LABELS[t], "libelle": t, "valeur": join_lines(v["text"] for v in vals),
                           "_lines": lb + vals})
        else:
            unknown.extend(lb + vals)
    return fields, unknown


def _parse_card(title_rows, rows, level, rubriques, warnings):
    """Transforme les rangées d'une fiche en blocs et en enregistrement."""
    title_lines = [ln for r in title_rows for ln in r]
    title_text = join_lines(ln["text"] for ln in title_lines)
    m = TITLE.match(title_text) or TITLE_SIDE.match(title_text)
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
    pool = []
    mode = None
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
        if any((t in LEFT_LABELS or t.startswith(CHANGE_LABEL)) and ln["bbox"][0] < value_x
               for t, ln in zip(texts, r)):
            mode = "champs"
        consumed = set()
        for i, ln in enumerate(r):
            t = texts[i]
            if t in RIGHT_LABELS and right_x <= ln["bbox"][0] < right_value_x:
                vals = [x for x in r if x["bbox"][0] >= right_value_x]
                champs.append({"cle": RIGHT_LABELS[t], "libelle": t, "valeur": join_lines(v["text"] for v in vals),
                               "_lines": [ln] + vals})
                consumed.update(id(x) for x in [ln] + vals)
        rest = [ln for ln in r if id(ln) not in consumed]
        if mode == "champs":
            pool.extend(rest)
            continue
        for ln in rest:
            if ln["text"].strip().startswith("Impact budgétaire"):
                grid_head = ln
            elif ln["bbox"][0] < right_x:
                grid.append(ln)
            else:
                autres.append(ln)
    left, unknown = _left_fields(pool, value_x)
    champs.extend(left)
    autres.extend(unknown)

    if finalite:
        blocks.append({"type": "paragraphe", "texte": join_lines(ln["text"] for ln in finalite),
                       "bbox": union([ln["bbox"] for ln in finalite]), "_role": "finalite"})

    # Grille du coût : trois rangées alignées en colonnes (nature, année, valeur).
    grid_rows = _rows(grid)
    chiffrages = []
    table = None
    if len(grid_rows) == 2 and all(parse_year(y["text"]) for y in grid_rows[1]):
        # Natures et années, sans rangée de valeurs : le PDF laisse les cellules vides (PLF 2020).
        grid_rows = grid_rows + [[]]
        compte("vm-grille-sans-valeurs")
    if len(grid_rows) >= 3:
        natures, years, values = grid_rows[0], grid_rows[1], grid_rows[2]
        extra = grid_rows[3:]
        cols = [((y["bbox"][0] + y["bbox"][2]) / 2, y) for y in years]

        def col_of(ln):
            cx = (ln["bbox"][0] + ln["bbox"][2]) / 2
            return min(range(len(cols)), key=lambda i: abs(cols[i][0] - cx))

        nat_by_col = {col_of(n): n["text"].strip() for n in natures}
        nat_printed = dict(nat_by_col)  # `en_tetes` garde l'en-tête tel qu'imprimé
        # Nature imprimée dans une cellule fusionnée sur deux années (PLF 2020 : « Prévision »
        # au-dessus de 2019 et 2020) : son centre tombe entre les deux colonnes, et la colonne
        # restée sans nature la reçoit aussi, dans `colonnes` et `chiffrages`.
        for i in range(len(cols)):
            if i in nat_by_col:
                continue
            for j in (i - 1, i + 1):
                if not 0 <= j < len(cols) or j not in nat_by_col:
                    continue
                lo, hi = sorted((cols[i][0], cols[j][0]))
                if any(lo < (n["bbox"][0] + n["bbox"][2]) / 2 < hi and col_of(n) == j
                       and n["text"].strip() == nat_by_col[j] for n in natures):
                    nat_by_col[i] = nat_by_col[j]
                    compte("vm-nature-sur-deux-annees")
                    break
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
                 "en_tetes": [[nat_printed.get(i, "") for i in range(len(cols))], [y["text"].strip() for _, y in cols]],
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
    _fill(rec, f)
    if finalite and not finalite[0]["text"].strip().startswith("Finalité"):
        rec.setdefault("notes", []).append("Le PDF n'imprime pas le libellé « Finalité » pour cette fiche.")
    _warn_missing(rec, warnings)
    rec["_blocks"] = {b["_role"]: b for b in blocks}
    return blocks, rec


REQUIRED = ("fiabilite", "methode_chiffrage", "beneficiaires")


def _missing_warning(rec):
    missing = [k for k in REQUIRED if k not in rec]
    return f"{rec['numero']} : champs absents : {', '.join(missing)}" if missing else None


def _warn_missing(rec, warnings):
    w = _missing_warning(rec)
    if w:
        warnings.append(w)


def _fill(rec, f):
    """Les champs libellé / valeur d'une fiche, interprétés, dans son enregistrement."""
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


def _is_field_label(t):
    return t in LEFT_LABELS or t.startswith(CHANGE_LABEL) or CHANGE_LABEL.startswith(t) and len(t) > 10


def _card_continuation(rows, warnings):
    """Haut d'une page de fiches : la fin d'une fiche commencée à la page précédente (PLF 2020).

    Ce sont des couples libellé / valeur, avant le premier titre de la page. Ils deviennent un bloc
    `champs` sur cette page, et un enregistrement « suite » que `suite_fiche` verse dans la fiche
    précédente. Renvoie (blocs, enregistrement) ou (None, None) si la page ne commence pas ainsi."""
    lines = [ln for r in rows for ln in r]
    if not lines or not any(_is_field_label(ln["text"].strip()) and ln["bbox"][0] < VALUE_X
                            for ln in lines):
        return None, None
    value_x = VALUE_X
    vx = [r[i + 1]["bbox"][0] for r in rows for i, ln in enumerate(r)
          if ln["text"].strip() in LEFT_LABELS and i + 1 < len(r)]
    if vx:
        value_x = min(vx) - 3
    fields, unknown = _left_fields(lines, value_x)
    blocks = []
    rec = {"_suite": True, "_champs": {c["cle"]: c["valeur"] for c in fields}}
    if fields:
        ls = [ln for c in fields for ln in c["_lines"]]
        blocks.append({"type": "champs", "bbox": union([ln["bbox"] for ln in ls]), "_role": "champs_suite",
                       "champs": [{"libelle": c["libelle"], "valeur": c["valeur"]} for c in fields]})
    if unknown:
        warnings.append(f"suite de fiche : {len(unknown)} ligne(s) non reconnue(s) : "
                        + " | ".join(ln["text"].strip()[:40] for ln in unknown[:3]))
        blocks.append({"type": "paragraphe", "texte": join_lines(ln["text"] for ln in unknown),
                       "bbox": union([ln["bbox"] for ln in unknown]), "_role": "autres_suite"})
    compte("vm-fiche-continuee-page-suivante")
    rec["_blocks"] = {b["_role"]: b for b in blocks}
    return blocks, rec


def suite_fiche(prev, suite, sources, warnings):
    """Verse la fin d'une fiche, lue en haut de page (`_card_continuation`), dans son enregistrement."""
    before = _missing_warning(prev)
    _fill(prev, suite["_champs"])
    prev["sources"].update(sources)
    if before and before in warnings:
        warnings.remove(before)
        _warn_missing(prev, warnings)


def parse_page(page, lines, styles, heading_stack, warnings, etat=None):
    """Blocs et enregistrements d'une page de fiches."""
    h = page.rect.height
    lines = side_titles(lines)
    head = [ln for ln in lines if zone(ln, h) == "entete"]
    foot = [ln for ln in lines if zone(ln, h) == "pied"]
    body = [ln for ln in lines if zone(ln, h) == "corps"]
    rows = _rows(body)

    items, records = [], []
    items.extend(furniture(head, "entete-page"))

    i = 0
    while i < len(rows) and not (len(rows[i]) == 1 and is_title(rows[i][0])) \
            and not all(styles.is_heading_line(x) for x in rows[i]):
        i += 1
    blocks, rec = _card_continuation(rows[:i], warnings)
    if rec:
        items.extend(blocks)
        records.append(rec)
    else:
        i = 0
    while i < len(rows):
        r = rows[i]
        first = r[0]
        level = styles.level(first) if all(styles.is_heading_line(x) for x in r) else None
        if len(r) == 1 and is_title(first):
            title_rows = [r]
            j = i + 1
            while (j < len(rows) and len(rows[j]) == 1 and rows[j][0]["bold"]
                   and rows[j][0]["size"] == first["size"] and not is_title(rows[j][0])
                   and styles.level(rows[j][0]) is None):
                title_rows.append(rows[j])
                j += 1
            k = j
            while k < len(rows):
                f = rows[k][0]
                if (len(rows[k]) == 1 and is_title(f)) or \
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
    items.extend(furniture(foot, "pied-page"))
    return items, records


def site(d, meta, records):
    """Pages du site de la collection : le tableau des fiches et son CSV (`pages.py`)."""
    from .pages import site as write  # import tardif : `pages` importe `lpa38.site`
    write(d, meta, records)
