"""Analyse des champs, montants et références juridiques d'une fiche de dépense fiscale (VM t. 2)."""

import re

from ...parseur.pipeline import compte
from ...parseur.texte import parse_nombre, slug

CODES = [
    (r"code général des impôts", "cgi"),
    (r"livre des procédures fiscales", "lpf"),
    (r"code des douanes", "cdouanes"),
    (r"code des impositions sur les biens et (?:les )?services", "cibs"),
    (r"code de la sécurité sociale", "css"),
]

REQUIRED = ("fiabilite", "methode_chiffrage", "beneficiaires")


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
        v = parse_nombre(r) if not r.startswith(("+", "−", "–")) and "." not in r else None
        if v is not None:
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


def missing_warning(rec):
    missing = [k for k in REQUIRED if k not in rec]
    return f"{rec['numero']} : champs absents : {', '.join(missing)}" if missing else None


def warn_missing(rec, warnings):
    w = missing_warning(rec)
    if w:
        warnings.append(w)


def fill_record(rec, f):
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
