"""Évaluation des voies et moyens, tome I : un enregistrement par ligne ou agrégat de recette fiscale.

Le document est lu par le parseur générique : aucune page n'est lue à part (`is_card_page`). Les
enregistrements sont tirés des blocs et tableaux, après les corrections (`enregistrements`), jamais du PDF.

Un seul parseur couvre les 22 éditions (PLF 2006 à 2027) et leurs générations de mise en page :
- 2006–2008 : tableau récapitulatif en M€ (LFI N-1, révisé N-1, PLF N ; sans exécution N-2) et tableaux
  détaillés par ligne budgétaire (4 chiffres, en k€) ;
- 2009–2022 : tableau récapitulatif en M€ avec Exécution N-2, LFI/LFR N-1, Révisé N-1 et PLF N (en 2021–2022,
  LFI et LFI+LFR sont empilés sur plusieurs rangées), et tableaux détaillés par ligne budgétaire en k€ ;
- 2023–2027 : tableau de synthèse en Md€ (recettes fiscales nettes par grand impôt), sous-tableaux en Md€/M€
  (IR, TICPE/accises, TVA) pour le brut et les remboursements, et sous-sections structurées « (ligne XXXX) »
  (RETOUR SUR N-2, LA RÉVISION… POUR N-1, L'ÉVALUATION PROPOSÉE POUR N) pour les lignes individuelles (IFI 1406,
  donations 1705, successions 1706, etc.).

Toutes les valeurs numériques sont ramenées en millions d'euros (`unite: "M€"`), tandis que `brut` et
`unite_brut` conservent exactement la forme imprimée dans le PDF.
"""

import re
import unicodedata

TYPE = "recette-fiscale"

ANNEE_RE = re.compile(r"\b((?:19|20)\d{2})\b")
CODE_LIGNE_RE = re.compile(r"^(1\d{3})\b(?:\s*[–\-:]\s*|\s+)?(.*)$")
LIGNE_TITRE_RE = re.compile(r"\(\s*(?:[^)]*?\s+)?lignes?\s+(\d{4})(?:\s*[-–/]\s*(\d{3,4}))?\s*\)", re.I)
NUM_MILLE_DOT_RE = re.compile(r"^([+-]?)\s*(\d{1,3}(?:\.\d{3})+)$")
NUM_STD_RE = re.compile(r"^([+-]?)\s*(\d+(?:[\s\u00a0\u202f]\d{3})*)(?:,(\d+))?$")
NUM_DOT_DEC_RE = re.compile(r"^([+-]?)\s*(\d+)\.(\d{1,2})$")
TWO_NUMS_RE = re.compile(
    r"^([+-]?\d{1,3}(?:[\s\u00a0\u202f]\d{3})*)\s+([+-]?\d{1,3}(?:[\s\u00a0\u202f]\d{3})*)$"
)
MONTANT_TXT_RE = re.compile(
    r"([+-]?\d[\d\s\u00a0\u202f]*(?:,\d+)?)\s*(Md€|M€|milliards?\s+d['’]euros?|millions?\s+d['’]euros?)",
    re.I,
)


def is_card_page(lines):
    return False


def _slug(s):
    s = (s or "").replace("œ", "oe").replace("Œ", "Oe").replace("’", "'")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def _clean_label(s):
    s = re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ")).strip()
    return re.sub(r"\s*\*+\s*$", "", s).strip()


def _unit_factor(unite_str):
    low = (unite_str or "").lower()
    if "millier" in low or "k€" in low:
        return 0.001
    if "milliard" in low or "md€" in low:
        return 1000.0
    return 1.0


def _round_me(val):
    r = round(val, 3)
    return int(r) if r == int(r) else r


def _parse_number(brut, facteur=1.0):
    """Renvoie (valeur_en_M€, etat) pour une cellule numérique."""
    s = (brut or "").strip()
    if not s:
        return None, "vide"
    low = s.lower().strip()
    if low in ("-", "–", "—", "−", "_"):
        return None, "sans-objet"
    if low in ("nc", "n.c.", "nd", "n.d."):
        return None, "non-chiffre" if "c" in low else "non-disponible"
    if low in ("ε", "epsilon"):
        return None, "epsilon"
    # Retire une étoile ou note éventuelle en fin de nombre
    s_clean = re.sub(r"\s*\*+$", "", s).strip()
    s_clean = s_clean.replace("−", "-")
    m = NUM_MILLE_DOT_RE.match(s_clean)
    if m:
        num = int(m.group(2).replace(".", ""))
        if m.group(1) == "-":
            num = -num
        return _round_me(num * facteur), "chiffre"
    m = NUM_STD_RE.match(s_clean)
    if m:
        ent = re.sub(r"[\s\u00a0\u202f]", "", m.group(2))
        dec = m.group(3)
        num = float(f"{ent}.{dec}") if dec is not None else float(ent)
        if m.group(1) == "-":
            num = -num
        return _round_me(num * facteur), "chiffre"
    m = NUM_DOT_DEC_RE.match(s_clean)
    if m:
        num = float(f"{m.group(2)}.{m.group(3)}")
        if m.group(1) == "-":
            num = -num
        return _round_me(num * facteur), "chiffre"
    return None, "autre"


def _millesime_from_doc_id(doc_id):
    m = ANNEE_RE.search(doc_id or "")
    return int(m.group(1)) if m else None


def _col_specs(cols, millesime):
    """Identifie les colonnes de niveaux (exécution / LFI / LFR / révisé / PLF) d'un tableau.

    Renvoie une liste de dicts : {idx, annee, nature, reference, stacked}.
    Les colonnes d'écarts, variations et mesures sont ignorées (y compris quand un en-tête
    fusionné « Écarts entre les évaluations révisées pour N-1… » déborde sur la colonne suivante).
    """
    specs = []
    seen_keys = set()
    for j, raw in enumerate(cols or []):
        c = re.sub(r"\s+", " ", (raw or "").replace("\u00a0", " ")).strip()
        low = c.lower()
        if not low:
            continue
        if any(k in low for k in (
            "écart", "ecart", "variation", "spontan", "mesure", "aménagement",
            "amenagement", "autres facteurs", "désignation", "designation",
            "numéro", "numero", "intitulé", "intitule", "groupe",
        )):
            continue
        if j == 0 and ("md€" in low or "m€" in low or "en €" in low):
            continue
        m = ANNEE_RE.search(c)
        annee = int(m.group(1)) if m else None
        spec = None
        if "exécution" in low or "execution" in low or low.startswith("exec"):
            if annee:
                spec = {"idx": j, "annee": annee, "nature": "realisation", "reference": "execution", "stacked": False}
        elif "lfi+lfr" in low or ("lfi" in low and "lfr" in low):
            if annee:
                spec = {"idx": j, "annee": annee, "nature": "prevision", "reference": "lfi", "stacked": True}
        elif "initiale" in low or re.match(r"^lfi\b", low):
            if annee:
                spec = {"idx": j, "annee": annee, "nature": "prevision", "reference": "lfi", "stacked": False}
        elif "lfr" in low:
            # Ex. « LFR 1 » sans année en 2022 -> N-1
            if not annee and millesime:
                annee = millesime - 1
            if annee:
                spec = {"idx": j, "annee": annee, "nature": "prevision", "reference": "lfr", "stacked": False}
        elif "révisé" in low or "revise" in low:
            if annee:
                spec = {"idx": j, "annee": annee, "nature": "prevision", "reference": "revise", "stacked": False}
        elif "proposé" in low or "propose" in low or re.match(r"^plf\b", low):
            if annee:
                spec = {"idx": j, "annee": annee, "nature": "prevision", "reference": "plf", "stacked": False}
        elif "prévision" in low or "prevision" in low:
            if annee:
                ref = "revise" if (millesime and annee == millesime - 1) else "plf"
                spec = {"idx": j, "annee": annee, "nature": "prevision", "reference": ref, "stacked": False}
        if spec:
            key = (spec["annee"], spec["reference"])
            if key not in seen_keys:
                seen_keys.add(key)
                specs.append(spec)
    return specs


def _row_has_any_number(row, data_cols):
    for j in data_cols:
        if j < len(row) and (row[j] or "").strip():
            return True
    return False


def _merge_logical_rows(table, specs):
    """Regroupe les rangées physiques d'un tableau (notamment les rangées empilées LFI/LFI+LFR de 2021–2022
    et les libellés coupés sur deux lignes) en rangées logiques.

    Renvoie une liste de dicts : {label_cols, values_by_col, lfr_by_col}.
    """
    cols = table.get("colonnes") or []
    lignes = table.get("lignes") or []
    data_cols = [s["idx"] for s in specs]
    stacked_cols = {s["idx"] for s in specs if s["stacked"]}
    exec_col = next((s["idx"] for s in specs if s["reference"] == "execution"), None)
    first_data = min(data_cols) if data_cols else len(cols)
    label_idxs = list(range(first_data))

    def _label_text(r):
        return " ".join((r[i] or "").strip() for i in label_idxs if i < len(r) and (r[i] or "").strip()).strip()

    def _code_and_label(r):
        parts = [(r[i] or "").strip() for i in label_idxs if i < len(r) and (r[i] or "").strip()]
        if not parts:
            return None, ""
        if len(parts) >= 2 and re.fullmatch(r"1\d{3}", parts[0]):
            return parts[0], " ".join(parts[1:])
        m = CODE_LIGNE_RE.match(parts[0])
        if m:
            rest = " ".join([m.group(2)] + parts[1:]).strip()
            return m.group(1), rest
        return None, " ".join(parts)

    if not stacked_cols:
        # Cas standard (2006–2020 et 2023–2027) : recoller seulement les lignes de suite de libellé sans chiffre
        out = []
        for r in lignes:
            lbl = _label_text(r)
            has_num = _row_has_any_number(r, data_cols)
            if not has_num and lbl and out:
                # Ligne de continuation de libellé (ex. « commerce » sous « 1702 Mutations... fonds de »)
                if not re.match(r"^(?:1\d{3}|[A-F][\.'’]?\s|\d+[a-z]*\s)", lbl):
                    out[-1]["label"] = (out[-1]["label"] + " " + lbl).strip()
                    continue
            code, text = _code_and_label(r)
            vals = {j: (r[j] if j < len(r) else "").strip() for j in data_cols}
            out.append({"code": code, "label": text, "vals": vals, "lfr": {}})
        return out

    # Cas 2021–2022 : colonne empilée LFI / LFI+LFR
    sc = next(iter(stacked_cols))
    other_data = [j for j in data_cols if j != sc]
    out = []
    i = 0
    n = len(lignes)
    while i < n:
        r = lignes[i]
        code, text = _code_and_label(r)
        lbl = _label_text(r)
        sc_val = (r[sc] if sc < len(r) else "").strip()
        has_other = _row_has_any_number(r, other_data)

        # Motif 3 lignes : r0=[label, '', LFI, ''], r1=['', exec, '', rev, ..., plf], r2=[label_suite|'', '', LFI+LFR, '']
        if lbl and sc_val and not has_other and i + 1 < n:
            r1 = lignes[i + 1]
            lbl1 = _label_text(r1)
            sc1 = (r1[sc] if sc < len(r1) else "").strip()
            if not lbl1 and not sc1 and _row_has_any_number(r1, other_data):
                vals = {j: (r1[j] if j < len(r1) else "").strip() for j in data_cols}
                vals[sc] = sc_val
                lfr = {}
                step = 2
                if i + 2 < n:
                    r2 = lignes[i + 2]
                    lbl2 = _label_text(r2)
                    sc2 = (r2[sc] if sc < len(r2) else "").strip()
                    if not _row_has_any_number(r2, other_data) and (sc2 or (lbl2 and not re.match(r"^(?:1\d{3}|[A-F]\s|\d+\s)", lbl2))):
                        if sc2:
                            lfr[sc] = sc2
                        if lbl2:
                            text = (text + " " + lbl2).strip()
                        step = 3
                out.append({"code": code, "label": text, "vals": vals, "lfr": lfr})
                i += step
                continue

        # Motif ligne principale avec chiffres (+ éventuelle fusion exec+LFI dans la colonne sc) + suite LFI+LFR sur r1
        vals = {j: (r[j] if j < len(r) else "").strip() for j in data_cols}
        if exec_col is not None and not vals.get(exec_col) and vals.get(sc) and _parse_number(vals[sc])[1] != "chiffre":
            m2 = TWO_NUMS_RE.match(vals[sc])
            if m2:
                vals[exec_col] = m2.group(1)
                vals[sc] = m2.group(2)
        lfr = {}
        step = 1
        # Absorber d'éventuelles lignes de suite (LFI+LFR seul ou fin de libellé)
        while i + step < n:
            rn = lignes[i + step]
            lbln = _label_text(rn)
            scn = (rn[sc] if sc < len(rn) else "").strip()
            if _row_has_any_number(rn, other_data):
                break
            if re.match(r"^(?:1\d{3}\b|[A-F]\s|\d+(?:bis|ter)?\s|Recettes\b)", lbln):
                break
            if scn and not lfr.get(sc):
                lfr[sc] = scn
            if lbln:
                text = (text + " " + lbln).strip()
            step += 1
        if lbl or any(vals.values()):
            out.append({"code": code, "label": text, "vals": vals, "lfr": lfr})
        i += step
    return out


def _build_valeurs(row, specs, facteur):
    """Construit la liste `valeurs` d'un enregistrement depuis une rangée logique."""
    valeurs = []
    for s in specs:
        j = s["idx"]
        brut = row["vals"].get(j, "")
        val, etat = _parse_number(brut, facteur)
        if etat != "vide":
            valeurs.append({
                "annee": s["annee"],
                "nature": s["nature"],
                "reference": s["reference"],
                "brut": brut,
                "valeur": val,
                "etat": etat,
            })
        if s["stacked"] and j in row["lfr"]:
            brut_lfr = row["lfr"][j]
            val_lfr, etat_lfr = _parse_number(brut_lfr, facteur)
            if etat_lfr != "vide":
                valeurs.append({
                    "annee": s["annee"],
                    "nature": "prevision",
                    "reference": "lfi-lfr",
                    "brut": brut_lfr,
                    "valeur": val_lfr,
                    "etat": etat_lfr,
                })
    return valeurs


def _strip_prefix(label):
    """Retire le préfixe hiérarchique d'une ligne de synthèse (« A. », « 1. », « 3bis », « - ») et la formule finale."""
    s = _clean_label(label)
    s = re.sub(r"^(?:[A-F]['’]?\s*\.?\s+|(?:\d+(?:bis|ter)?\s*\.?\s+)|-\s*)", "", s)
    s = re.sub(r"\s*\((?:[A-F]\d?[^)]*)\)\s*$", "", s)
    return s.strip()


def _is_recap_me(t):
    cols = " ".join((c or "") for c in (t.get("colonnes") or [])).lower()
    u = (t.get("unite") or "").lower()
    return "désignation des recettes" in cols and "millions" in u


def _is_recap_mde(t):
    cols = t.get("colonnes") or []
    if not cols or "md€" not in (cols[0] or "").lower():
        return False
    txt = " ".join((r[0] if r else "") for r in t.get("lignes") or []).lower()
    return "recettes fiscales nettes" in txt


def _is_detail_ke(t):
    u = (t.get("unite") or "").lower()
    if "milliers" not in u:
        return False
    cols = " ".join((c or "") for c in (t.get("colonnes") or [])).lower()
    if "identifiant" in cols or "catégorie juridique" in cols or "secteur" in cols or "mission / programme" in cols:
        return False
    if not any(k in cols for k in ("désignation des recettes", "évaluation", "evaluation")):
        return False
    # Vérifier la présence d'au moins une ligne 1xxx (ou en-tête fiscal connu)
    for r in t.get("lignes") or []:
        for cell in r[:3]:
            if re.match(r"^1\d{3}\b", (cell or "").strip()):
                return True
    return False


def _extract_recap_me(block, doc_id, millesime):
    """Extrait les enregistrements `synthese` du tableau récapitulatif en M€ (PLF 2006–2022)."""
    t = block["tableau"]
    specs = _col_specs(t.get("colonnes"), millesime)
    if not specs:
        return []
    facteur = _unit_factor(t.get("unite") or "millions d'euros")
    rows = _merge_logical_rows(t, specs)
    records = []
    section = "brut"
    seen = set()

    for r in rows:
        raw_lbl = _clean_label(r["label"])
        if not raw_lbl:
            continue
        low = raw_lbl.lower()
        # Détecter la section courante (A=brut, B/A déduire=remboursements-degrevements, C/A'=net, D/E/F=autre)
        if re.match(r"^a['’]\.?\s", low) or re.match(r"^c\.?\s+recettes fiscales nettes", low):
            section = "net"
        elif re.match(r"^a\.?\s+recettes fiscales", low):
            section = "brut"
        elif "remboursements et dégrèvements" in low and (re.match(r"^b\.?\s", low) or low.startswith("a déduire")):
            section = "remboursements-degrevements"
        elif re.match(r"^(?:d|b['’]?)\.?\s+recettes non fiscales", low):
            section = "non-fiscal"
        elif re.match(r"^(?:e|c)\.?\s+prélèvements", low):
            section = "prelevement"
        elif re.match(r"^(?:f|d)\.?\s+fonds de concours", low) or low.startswith("recettes totales") or low.startswith("recettes nettes totales"):
            section = "autre"

        # Ne garder que les lignes fiscales (brut, remboursements-degrevements, net) + recettes non fiscales / totales
        cat = section
        # En 2006–2008, IS net et TVA nette sont imbriqués dans la section A
        if section == "brut" and ("net des restitutions" in low or "nette des remboursements" in low):
            cat = "net"
        # En 2021, la source imprime par erreur « 1 Impôt net sur le revenu » / « 3 Impôt net sur les sociétés » dans la section A (brut)
        intitule = _strip_prefix(raw_lbl)
        if not intitule:
            continue

        valeurs = _build_valeurs(r, specs, facteur)
        if not valeurs:
            continue

        # Identifiant unique dans le document
        base_slug = _slug(intitule)
        if cat == "remboursements-degrevements" and not base_slug.startswith(("remboursements", "restitutions", "autres-remboursements")):
            num_slug = f"rd-{base_slug}"
        elif cat == "brut" and base_slug in ("impot-net-sur-le-revenu", "impot-net-sur-les-societes"):
            # PLF 2021 : le tableau imprime « Impôt net » en section A (montants bruts)
            num_slug = base_slug.replace("-net-", "-brut-")
        elif cat == "brut" and not any(k in base_slug for k in ("brut", "recettes-fiscales")):
            num_slug = f"{base_slug}-brut" if base_slug in (
                "impot-sur-le-revenu", "impot-sur-les-societes", "impot-sur-les-societes-et-csb",
                "taxe-sur-la-valeur-ajoutee", "taxe-interieure-sur-les-produits-petroliers",
                "taxe-interieure-de-consommation-sur-les-produits-energetiques",
            ) else base_slug
        else:
            num_slug = base_slug

        numero = f"synthese:{num_slug}"
        if numero in seen:
            idx = 2
            while f"{numero}-{idx}" in seen:
                idx += 1
            numero = f"{numero}-{idx}"
        seen.add(numero)

        records.append({
            "type": TYPE,
            "numero": numero,
            "niveau": "synthese",
            "categorie": cat,
            "code_ligne": None,
            "intitule": intitule,
            "libelle_brut": raw_lbl,
            "unite": "M€",
            "unite_brut": t.get("unite_brut") or t.get("unite") or "millions d'euros",
            "extraction": "tableau",
            "valeurs": valeurs,
            "sources": {"tableau": f"{doc_id}#{block['id']}"},
            "page": block["page"],
        })
    return records


def _extract_recap_mde(block, doc_id, millesime):
    """Extrait les enregistrements `synthese` du tableau de synthèse en Md€ (PLF 2023–2027)."""
    t = block["tableau"]
    specs = _col_specs(t.get("colonnes"), millesime)
    if not specs:
        return []
    facteur = _unit_factor(t["colonnes"][0] if t.get("colonnes") else "Md€")
    rows = _merge_logical_rows(t, specs)
    records = []
    seen = set()

    for r in rows:
        raw_lbl = _clean_label(r["label"])
        if not raw_lbl:
            continue
        low = raw_lbl.lower()
        if "non fiscales" in low:
            cat = "non-fiscal"
        elif low.startswith("recettes de l") or low.startswith("recettes totales"):
            cat = "autre"
        else:
            cat = "net"
        valeurs = _build_valeurs(r, specs, facteur)
        if not valeurs:
            continue
        numero = f"synthese:{_slug(raw_lbl)}"
        if numero in seen:
            continue
        seen.add(numero)
        records.append({
            "type": TYPE,
            "numero": numero,
            "niveau": "synthese",
            "categorie": cat,
            "code_ligne": None,
            "intitule": raw_lbl,
            "libelle_brut": raw_lbl,
            "unite": "M€",
            "unite_brut": (t["colonnes"][0] or "En Md€").strip(),
            "extraction": "tableau",
            "valeurs": valeurs,
            "sources": {"tableau": f"{doc_id}#{block['id']}"},
            "page": block["page"],
        })
    return records


def _extract_subtables_2023(blocks, doc_id, millesime, seen_nums):
    """En 2023–2027, complète la synthèse avec les lignes brutes et R&D des sous-tableaux IR, TICPE/Accises, TVA."""
    out = []
    # Lignes brutes / R&D à extraire : (motif sur libellé, numero, categorie)
    CIBLES = [
        (r"^imp[ôo]t brut sur le revenu$", "synthese:impot-brut-sur-le-revenu", "brut"),
        (r"^r&d ir$", "synthese:rd-impot-sur-le-revenu", "remboursements-degrevements"),
        (r"^(?:ticpe brute [ée]tat|accise brute sur les carburants\s*[-–]\s*part [ée]tat|accise sur les produits [ée]nerg[ée]tiques \(ex-ticpe\) brute [ée]tat)$",
         "synthese:ticpe-brute-etat", "brut"),
        (r"^remboursements et d[ée]gr[èe]vements (?:de ticpe|de l['’]ex-ticpe|d['’]accise sur les carburants)$",
         "synthese:rd-ticpe", "remboursements-degrevements"),
        (r"^tva brute totale", "synthese:tva-brute-totale", "brut"),
        (r"^tva nette totale", "synthese:tva-nette-totale", "net"),
    ]
    for b in blocks:
        if b["type"] != "tableau" or b["page"] > 50:
            continue
        t = b["tableau"]
        cols = t.get("colonnes") or []
        if not cols or not any(k in (cols[0] or "").lower() for k in ("md€", "m€")):
            continue
        if _is_recap_mde(t):
            continue
        specs = _col_specs(cols, millesime)
        if not specs:
            continue
        facteur = _unit_factor(cols[0])
        rows = _merge_logical_rows(t, specs)
        is_tva_table = any("tva brute totale" in (r["label"] or "").lower() for r in rows)
        for r in rows:
            lbl = _clean_label(r["label"])
            low = lbl.lower()
            matched = None
            for rx, num, cat in CIBLES:
                if re.search(rx, low):
                    matched = (num, cat)
                    break
            if not matched and is_tva_table and low == "remboursements et dégrèvements":
                matched = ("synthese:rd-taxe-sur-la-valeur-ajoutee", "remboursements-degrevements")
            if not matched:
                continue
            num, cat = matched
            if num in seen_nums:
                continue
            valeurs = _build_valeurs(r, specs, facteur)
            if not valeurs:
                continue
            seen_nums.add(num)
            out.append({
                "type": TYPE,
                "numero": num,
                "niveau": "synthese",
                "categorie": cat,
                "code_ligne": None,
                "intitule": lbl,
                "libelle_brut": lbl,
                "unite": "M€",
                "unite_brut": (cols[0] or "").strip(),
                "extraction": "tableau",
                "valeurs": valeurs,
                "sources": {"tableau": f"{doc_id}#{b['id']}"},
                "page": b["page"],
            })
    return out


def _extract_detail_ke(blocks, doc_id, millesime):
    """Extrait les enregistrements `ligne` (codes 4 chiffres 1xxx) des tableaux détaillés en k€ (2006–2022)."""
    records = []
    seen = set()
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = b["tableau"]
        if not _is_detail_ke(t):
            continue
        specs = _col_specs(t.get("colonnes"), millesime)
        if not specs:
            continue
        facteur = _unit_factor(t.get("unite") or "milliers d'euros")
        rows = _merge_logical_rows(t, specs)
        groupe = None
        for r in rows:
            code = r["code"]
            lbl = _clean_label(r["label"])
            if not code:
                if lbl and not groupe:
                    groupe = lbl
                continue
            # PLF 2012–2015 : la cellule des lignes uniques (1101, 1301, 1601) colle « Remboursements et dégrèvements… »
            lbl = re.sub(r"\s+Remboursements\s+et\s+d[ée]gr[èe]vements\b.*$", "", lbl, flags=re.I).strip()
            lbl = re.sub(r"\s+Remboursements\s+de\s+prime\b.*$", "", lbl, flags=re.I).strip()
            numero = f"ligne:{code}"
            if numero in seen:
                continue
            valeurs = _build_valeurs(r, specs, facteur)
            if not valeurs:
                continue
            seen.add(numero)
            records.append({
                "type": TYPE,
                "numero": numero,
                "niveau": "ligne",
                "categorie": "brut",
                "code_ligne": code,
                "groupe": groupe,
                "intitule": lbl,
                "unite": "M€",
                "unite_brut": t.get("unite_brut") or t.get("unite") or "milliers d'euros",
                "extraction": "tableau",
                "valeurs": valeurs,
                "sources": {"tableau": f"{doc_id}#{b['id']}"},
                "page": b["page"],
            })
    return records


def _parse_text_amount(texte):
    """Lit le premier montant (M€ ou Md€) dans une phrase, renvoie (brut, valeur_M€) ou None."""
    m = MONTANT_TXT_RE.search(texte or "")
    if not m:
        return None
    raw_num = m.group(1).strip()
    raw_u = m.group(2).strip()
    facteur = 1000.0 if raw_u.lower().startswith(("md", "milliard")) else 1.0
    val, etat = _parse_number(raw_num, facteur)
    if etat != "chiffre":
        return None
    return f"{raw_num} {raw_u}", val


def _extract_prose_lines_2023(blocks, doc_id, millesime):
    """En 2023–2027 (en l'absence de tableaux détaillés en k€), extrait les montants des sous-sections
    structurées « <Intitulé> (ligne XXXX) » (RETOUR SUR N-2, LA RÉVISION… POUR N-1, L'ÉVALUATION PROPOSÉE POUR N).
    """
    records = []
    seen = set()
    in_rf = False
    groupe = None
    n = len(blocks)
    i = 0

    while i < n:
        b = blocks[i]
        txt = (b.get("texte") or "").strip()
        if b["type"] == "titre":
            low = txt.lower()
            if low == "recettes fiscales":
                in_rf = True
                i += 1
                continue
            if in_rf and low.startswith("recettes non fiscales"):
                break
            if in_rf and not LIGNE_TITRE_RE.search(txt) and not re.match(
                r"^(?:retour sur|la r[ée]vision|l['’][ée]valuation)", low
            ):
                if b.get("niveau", 9) <= 2:
                    groupe = txt
        if not in_rf or b["type"] != "titre":
            i += 1
            continue

        m = LIGNE_TITRE_RE.search(txt)
        if not m:
            i += 1
            continue

        code1, code2 = m.group(1), m.group(2)
        if not code1.startswith("1"):
            i += 1
            continue
        # Corriger la coquille imprimée « lignes 1705-106 » (PLF 2026) -> 1706
        if code2 and len(code2) == 3 and code1 == "1705" and code2 == "106":
            code2 = "1706"

        # Collecter les blocs de cette sous-section jusqu'au prochain titre hors RETOUR/RÉVISION/ÉVALUATION
        sub_blocks = []
        j = i + 1
        while j < n:
            nb = blocks[j]
            nt = (nb.get("texte") or "").strip()
            if nb["type"] == "titre":
                if not re.match(r"^(?:retour sur|la r[ée]vision|l['’][ée]valuation)", nt, re.I):
                    break
            if nb["type"] in ("titre", "paragraphe", "liste"):
                sub_blocks.append(nb)
            j += 1

        intitule_base = _clean_label(LIGNE_TITRE_RE.sub("", txt))

        if not code2:
            # Sous-section d'une seule ligne budgétaire (ex. « Impôt sur la fortune immobilière (ligne 1406) »)
            valeurs = []
            cur_phase = None  # (annee, nature, reference)
            last_val = None
            for sb in sub_blocks:
                st = (sb.get("texte") or "").strip()
                if sb["type"] == "titre":
                    ma = ANNEE_RE.search(st)
                    an = int(ma.group(1)) if ma else None
                    low_st = st.lower()
                    if low_st.startswith("retour sur") and an:
                        cur_phase = (an, "realisation", "execution")
                    elif "révision" in low_st and an:
                        cur_phase = (an, "prevision", "revise")
                    elif "évaluation proposée" in low_st and an:
                        cur_phase = (an, "prevision", "plf")
                    else:
                        cur_phase = None
                    continue
                if cur_phase is None:
                    continue
                # On ne lit que la première phrase donnant le montant de la phase courante
                if any(v["annee"] == cur_phase[0] and v["reference"] == cur_phase[2] for v in valeurs):
                    continue
                # Écarter les phrases qui ne donnent que le niveau de la LFI précédente sans le montant courant
                parsed = _parse_text_amount(st)
                if parsed:
                    brut, val = parsed
                    valeurs.append({
                        "annee": cur_phase[0],
                        "nature": cur_phase[1],
                        "reference": cur_phase[2],
                        "brut": brut,
                        "valeur": val,
                        "etat": "chiffre",
                        "source": f"{doc_id}#{sb['id']}",
                    })
                    last_val = (brut, val)
                elif last_val and re.search(r"(?:au m[êe]me niveau|stable par rapport|reconduit)", st, re.I):
                    valeurs.append({
                        "annee": cur_phase[0],
                        "nature": cur_phase[1],
                        "reference": cur_phase[2],
                        "brut": f"={last_val[0]}",
                        "valeur": last_val[1],
                        "etat": "chiffre",
                        "source": f"{doc_id}#{sb['id']}",
                    })
            numero = f"ligne:{code1}"
            if valeurs and numero not in seen:
                seen.add(numero)
                records.append({
                    "type": TYPE,
                    "numero": numero,
                    "niveau": "ligne",
                    "categorie": "brut",
                    "code_ligne": code1,
                    "groupe": groupe,
                    "intitule": intitule_base,
                    "unite": "M€",
                    "unite_brut": "texte",
                    "extraction": "texte",
                    "valeurs": valeurs,
                    "sources": {"titre": f"{doc_id}#{b['id']}"},
                    "page": b["page"],
                })
        elif code1 == "1705" and code2 == "1706":
            # Sous-section groupée Donations (1705) et Successions (1706) en 2024–2027
            per_code = {
                "1705": {"intitule": "Mutations à titre gratuit entre vifs (donations)", "valeurs": []},
                "1706": {"intitule": "Mutations à titre gratuit par décès", "valeurs": []},
            }
            cur_phase = None
            for sb in sub_blocks:
                st = (sb.get("texte") or "").strip()
                if sb["type"] == "titre":
                    ma = ANNEE_RE.search(st)
                    an = int(ma.group(1)) if ma else None
                    low_st = st.lower()
                    if low_st.startswith("retour sur") and an:
                        cur_phase = (an, "realisation", "execution")
                    elif "révision" in low_st and an:
                        cur_phase = (an, "prevision", "revise")
                    elif "évaluation proposée" in low_st and an:
                        cur_phase = (an, "prevision", "plf")
                    else:
                        cur_phase = None
                    continue
                if cur_phase is None:
                    continue
                # Cas 1 : puce/paragraphe dédié à 1705 ou 1706 (« ... (donations - ligne 1705) : 4,9 Md€ ... »)
                has_1705 = "1705" in st
                has_1706 = "1706" in st
                if has_1705 and not has_1706:
                    parsed = _parse_text_amount(st)
                    if parsed and not any(v["annee"] == cur_phase[0] and v["reference"] == cur_phase[2] for v in per_code["1705"]["valeurs"]):
                        per_code["1705"]["valeurs"].append({
                            "annee": cur_phase[0], "nature": cur_phase[1], "reference": cur_phase[2],
                            "brut": parsed[0], "valeur": parsed[1], "etat": "chiffre",
                            "source": f"{doc_id}#{sb['id']}",
                        })
                elif has_1706 and not has_1705:
                    parsed = _parse_text_amount(st)
                    if parsed and not any(v["annee"] == cur_phase[0] and v["reference"] == cur_phase[2] for v in per_code["1706"]["valeurs"]):
                        per_code["1706"]["valeurs"].append({
                            "annee": cur_phase[0], "nature": cur_phase[1], "reference": cur_phase[2],
                            "brut": parsed[0], "valeur": parsed[1], "etat": "chiffre",
                            "source": f"{doc_id}#{sb['id']}",
                        })
                elif has_1705 and has_1706:
                    # Cas 2 : phrase unique « La prévision s'établirait à 20,8 Md€ pour 2025, dont 4,5 Md€ pour ... (ligne 1705) et 16,2 Md€ pour ... (ligne 1706) »
                    for c_code in ("1705", "1706"):
                        if any(v["annee"] == cur_phase[0] and v["reference"] == cur_phase[2] for v in per_code[c_code]["valeurs"]):
                            continue
                        # Chercher le dernier montant précédant la mention du code c_code
                        idx_c = st.find(c_code)
                        if idx_c > 0:
                            ms = list(MONTANT_TXT_RE.finditer(st[:idx_c]))
                            if ms:
                                last_m = ms[-1]
                                parsed = _parse_text_amount(last_m.group(0))
                                if parsed:
                                    per_code[c_code]["valeurs"].append({
                                        "annee": cur_phase[0], "nature": cur_phase[1], "reference": cur_phase[2],
                                        "brut": parsed[0], "valeur": parsed[1], "etat": "chiffre",
                                        "source": f"{doc_id}#{sb['id']}",
                                    })
            for c_code, info in per_code.items():
                numero = f"ligne:{c_code}"
                if info["valeurs"] and numero not in seen:
                    seen.add(numero)
                    records.append({
                        "type": TYPE,
                        "numero": numero,
                        "niveau": "ligne",
                        "categorie": "brut",
                        "code_ligne": c_code,
                        "groupe": groupe,
                        "intitule": info["intitule"],
                        "unite": "M€",
                        "unite_brut": "texte",
                        "extraction": "texte",
                        "valeurs": info["valeurs"],
                        "sources": {"titre": f"{doc_id}#{b['id']}"},
                        "page": b["page"],
                    })
        i = j
    return records


def enregistrements(blocks, doc_id, warnings):
    """Tire les enregistrements `recette-fiscale` des blocs et tableaux du VM tome I."""
    millesime = _millesime_from_doc_id(doc_id)
    records = []

    # 1. Tableau récapitulatif de synthèse (M€ en 2006–2022, Md€ en 2023–2027)
    recap_me = next((b for b in blocks if b["type"] == "tableau" and _is_recap_me(b["tableau"])), None)
    if recap_me is not None:
        records.extend(_extract_recap_me(recap_me, doc_id, millesime))
    else:
        recap_mde = next((b for b in blocks if b["type"] == "tableau" and _is_recap_mde(b["tableau"])), None)
        if recap_mde is not None:
            records.extend(_extract_recap_mde(recap_mde, doc_id, millesime))
            seen_nums = {r["numero"] for r in records}
            records.extend(_extract_subtables_2023(blocks, doc_id, millesime, seen_nums))
        else:
            warnings.append(f"{doc_id} : aucun tableau récapitulatif des recettes fiscales trouvé")

    # 2. Détail par ligne budgétaire (tableaux k€ en 2006–2022, sous-sections structurées en 2023–2027)
    lignes_ke = _extract_detail_ke(blocks, doc_id, millesime)
    if lignes_ke:
        records.extend(lignes_ke)
    else:
        records.extend(_extract_prose_lines_2023(blocks, doc_id, millesime))

    return records
