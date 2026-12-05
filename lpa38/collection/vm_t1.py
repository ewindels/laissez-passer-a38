"""Évaluation des voies et moyens, tome I : les recettes fiscales que le texte seul imprime.

Le document est lu par le parseur générique : aucune page n'est lue à part (`is_card_page`). Ses tableaux de
recettes fiscales sont lus par le schéma `recettes-fiscales` (`referentiels/schemas/recettes-fiscales.json`,
appliqué par `build` avant les enregistrements) : le tableau récapitulatif en M€ et les tableaux par ligne
budgétaire en k€ (PLF 2006 à 2022), la synthèse en Md€ et les tableaux de détail d'un impôt (depuis le PLF
2023). Ce parseur ne lit que ce qu'aucun tableau n'imprime : depuis le PLF 2023, faute de tableaux par ligne
budgétaire, les sous-sections structurées « <Intitulé> (ligne XXXX) » (RETOUR SUR N-2, LA RÉVISION… POUR N-1,
L'ÉVALUATION PROPOSÉE POUR N), dont il tire un enregistrement `recette-fiscale` par ligne budgétaire (IFI 1406,
donations 1705, successions 1706, etc.), après les corrections (`enregistrements`), jamais du PDF.

Les montants sont ramenés en millions d'euros (`unite: "M€"`) ; `brut` garde la forme imprimée dans le texte.
"""

import re

TYPE = "recette-fiscale"

ANNEE_RE = re.compile(r"\b((?:19|20)\d{2})\b")
LIGNE_TITRE_RE = re.compile(r"\(\s*(?:[^)]*?\s+)?lignes?\s+(\d{4})(?:\s*[-–/]\s*(\d{3,4}))?\s*\)", re.I)
NUM_MILLE_DOT_RE = re.compile(r"^([+-]?)\s*(\d{1,3}(?:\.\d{3})+)$")
NUM_STD_RE = re.compile(r"^([+-]?)\s*(\d+(?:[\s\u00a0\u202f]\d{3})*)(?:,(\d+))?$")
NUM_DOT_DEC_RE = re.compile(r"^([+-]?)\s*(\d+)\.(\d{1,2})$")
MONTANT_TXT_RE = re.compile(
    r"([+-]?\d[\d\s\u00a0\u202f]*(?:,\d+)?)\s*(Md€|M€|milliards?\s+d['’]euros?|millions?\s+d['’]euros?)",
    re.I,
)


def is_card_page(lines):
    return False


def _clean_label(s):
    s = re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ")).strip()
    return re.sub(r"\s*\*+\s*$", "", s).strip()


def _round_me(val):
    r = round(val, 3)
    return int(r) if r == int(r) else r


def montant(brut, facteur=1.0):
    """(valeur en M€, etat) d'un montant imprimé : dans le texte, ou dans une cellule (la série
    `recettes-fiscales` lit ainsi les tableaux, dont `valeurs` ne lit pas les points de milliers des PLF 2006 à
    2008, « 340.289 »)."""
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


def _parse_text_amount(texte):
    """Lit le premier montant (M€ ou Md€) dans une phrase, renvoie (brut, valeur_M€) ou None."""
    m = MONTANT_TXT_RE.search(texte or "")
    if not m:
        return None
    raw_num = m.group(1).strip()
    raw_u = m.group(2).strip()
    facteur = 1000.0 if raw_u.lower().startswith(("md", "milliard")) else 1.0
    val, etat = montant(raw_num, facteur)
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
    """Tire les enregistrements `recette-fiscale` des sous-sections en texte, pour une édition dont aucun
    tableau par ligne budgétaire n'est lu par le schéma (`famille`, posée avant). Avertit si aucun tableau
    récapitulatif ne l'est."""
    formes = {b["tableau"]["famille"]["forme"] for b in blocks
              if b["type"] == "tableau" and (b["tableau"].get("famille") or {}).get("nom") == "recettes-fiscales"}
    if not formes & {"synthese", "synthese-md"}:
        warnings.append(f"{doc_id} : aucun tableau récapitulatif des recettes fiscales trouvé")
    if "ligne" in formes:
        return []
    return _extract_prose_lines_2023(blocks, doc_id, _millesime_from_doc_id(doc_id))
