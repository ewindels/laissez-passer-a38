"""Série `indicateurs-performance` : suivi des sous-indicateurs de performance (PAP et RAP).

Recalculée à partir des tableaux que le schéma `indicateurs-performance` a nommés (`famille`, dans
`tableaux.jsonl` de `corpus/`) : ses rangées (sous-indicateur, unité, atteinte de la cible ; une rangée sur
plusieurs lignes, `ligne`), ses colonnes (année, nature, référence), et ce qui entoure le tableau
(`famille.contexte`, lu par le schéma dans les blocs de l'édition : niveau, programme, objectif, indicateur et
son numéro, point de vue, blocs de précisions méthodologiques et d'analyse ; `suite` pour un tableau qui
continue le précédent) ; la mission, sur le tableau (`famille.mission`, ajoutée par le parseur `pap_rap`). Ce
que vaut une cellule se lit ici (`_parse_valeur`) : un nombre, une durée, un état (« nd », « sans objet »… :
les `etats` du schéma), une précision imprimée autour du nombre.

Chaque sous-indicateur reçoit une clé stable (`ind:<programme|mission>:<slug>`) qui permet de
suivre ses prévisions/cibles (PAP) et ses réalisations (RAP) d'une édition à l'autre, sur les
mêmes clés de mission (`mission:<slug>`) et de programme (`programme:PNNN`) que les dépenses
fiscales (`referentiels/entites/nomenclature-budgetaire.json`).

Contrôles :
- `rapprochement-pap-rap` : pour un millésime N présent en PAP et en RAP, la prévision/cible N
  imprimée dans le PAP N est comparée à celle rappelée dans le RAP N.
- `migration-candidate` : même sous-indicateur repéré au niveau programme et au niveau mission
  sur des éditions adjacentes, sans entrée dans `correspondances-indicateurs-performance.json`.
- `valeurs-non-lues` : motifs récurrents (>= 5 points) de cellules en état `autre` contenant au
  moins un chiffre, signe d'une forme numérique ou d'un en-tête non reconnu par le parseur.
"""

import hashlib
import json
import os
import re
from collections import Counter, defaultdict

from .. import schemas, series

SERIE = "indicateurs-performance"
SCHEMA = "indicateurs-performance"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REFERENTIEL = "referentiels/entites/correspondances-indicateurs-performance.json"
NOMENCLATURE = "referentiels/entites/nomenclature-budgetaire.json"
PARSEUR = "pap-rap@2006"
SEUIL_MOTIF_NON_LU = 5

_ANNEE_MOTIF_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_NUM_MOTIF_RE = re.compile(r"\d+(?:[\s\u00a0\u202f]\d+)*(?:[.,]\d+)?")
REPRIS_PROG_RE = re.compile(r"^(?:P)?(\d{3})[.\-](\d+(?:\.\d+)*)$", re.I)

# Valeurs
NUM_RE = re.compile(r"^([+-]?)\s*(\d[\d\s\u00a0\u202f]*(?:,\s*\d+|\.\d+)?)\s*%?$")
NUM_MILLE_POINTS_RE = re.compile(r"^([+-]?)\s*(\d{1,3}(?:\.\d{3}){2,})\s*%?$")
DUREE_RE = re.compile(r"^(\d+)\s*[hH]\s*(\d{2})$")
SEUIL_RE = re.compile(
    r"^(?:>=|<=|≥|≤|⩾|⩽|>|<|>\s*ou\s*=|<\s*ou\s*=)\s*[+-]?\s*\d[\d\s\u00a0]*(?:[.,]\d+)?\s*%?$",
    re.I,
)
INTERVALLE_RE = re.compile(
    r"^(?:entre\s+)?\d[\d\s\u00a0]*(?:[.,]\d+)?\s*(?:-|–|—|à|et)\s*\d[\d\s\u00a0]*(?:[.,]\d+)?\s*%?$",
    re.I,
)
ANNOT_DEBUT_RE = re.compile(r"^\(([^)]+)\)\s+(.+)$")
ANNOT_PREFIXE_COLON_RE = re.compile(r"^([^:]{1,40}):\s*(.+)$")
ANNOT_FIN_PAREN_RE = re.compile(r"^(.*?)\s*(\([^)]*\)\)?|\([^)]+)$")
ANNOT_FIN_ETOILE_TXT_RE = re.compile(r"^(.*\d\s*%?)\s*(\*+\s*\S.*)$")
ANNOT_FIN_ETOILE_RE = re.compile(r"^(.*?)\s*(\*+)$")
ANNOT_FIN_PCRD_RE = re.compile(r"^(.*?)\s+((?:actualisation\s+)?\d+[èe]me\s+PCRD\b.*)$", re.I)
ANNOT_FIN_P_RE = re.compile(r"^(.*\d)\s*([pP])$")
RENVOI_ANNOT_RE = re.compile(r"^(?:[\s()*]+|\(\s*\d+\s*\))$")
SEMI_DEF_RE = re.compile(r"\b(?:semi|quasi)[\s-]+definiti")

ETATS_EXACTS = schemas.charger(SCHEMA, ROOT)["etats"]  # « nd », « sans objet »… : les états que déclare le schéma

ATTEINTE_MAP = {
    "cible atteinte": "cible-atteinte",
    "amelioration": "amelioration",
    "absence amelioration": "absence-amelioration",
    "donnee non renseignee": "non-renseignee",
    "donnee non retenue": "non-retenue",
}


def _extraire_annotations(brut):
    """Sépare une cellule en (corps, liste d'annotations structurées)."""
    corps = brut
    annots = []
    m = ANNOT_DEBUT_RE.match(corps)
    if m:
        annots.append(f"({m.group(1).strip()})")
        corps = m.group(2).strip()
    m = ANNOT_PREFIXE_COLON_RE.match(corps)
    if m and any(ch.isalpha() for ch in m.group(1)):
        annots.append(m.group(1).strip())
        corps = m.group(2).strip()
    fin = []
    while corps:
        m = ANNOT_FIN_PAREN_RE.match(corps)
        if m and m.group(1).strip():
            fin.append(m.group(2).strip())
            corps = m.group(1).strip()
            continue
        m = ANNOT_FIN_ETOILE_TXT_RE.match(corps)
        if m and m.group(1).strip():
            fin.append(m.group(2).strip())
            corps = m.group(1).strip()
            continue
        m = ANNOT_FIN_ETOILE_RE.match(corps)
        if m and m.group(1).strip():
            fin.append(m.group(2).strip())
            corps = m.group(1).strip()
            continue
        m = ANNOT_FIN_PCRD_RE.match(corps)
        if m and m.group(1).strip():
            fin.append(m.group(2).strip())
            corps = m.group(1).strip()
            continue
        m = ANNOT_FIN_P_RE.match(corps)
        if m and m.group(1).strip():
            fin.append("p")
            corps = m.group(1).strip()
            continue
        break
    annots.extend(reversed(fin))
    return corps, annots


def _classifier_precision(annots):
    """Classe une ou plusieurs annotations de cellule dans le vocabulaire fermé `precision`."""
    if not annots:
        return None
    norm = " ".join(schemas.norm(a) for a in annots)
    if "simulation" in norm:
        return "simulation"
    if "projection" in norm or "prevision" in norm:
        return "prevision"
    if "estim" in norm:
        return "estime"
    if "provisoire" in norm or any(schemas.norm(a) in ("p", "(p)") for a in annots):
        return "provisoire"
    if SEMI_DEF_RE.search(norm):
        return "semi-definitif"
    if all(RENVOI_ANNOT_RE.match(a.strip()) for a in annots):
        return "renvoi"
    return "autre"


def _parse_corps_valeur(texte):
    """Interprète un corps de valeur sans annotation : (valeur numérique ou None, état ou None)."""
    m = NUM_RE.match(texte)
    if m:
        signe, corps = m.group(1), m.group(2)
        num_s = re.sub(r"[\s\u00a0\u202f]", "", corps).replace(",", ".")
        f = float(signe + num_s)
        val = int(f) if "." not in num_s and f.is_integer() else f
        return val, "chiffre"
    m = NUM_MILLE_POINTS_RE.match(texte)
    if m:
        signe, corps = m.group(1), m.group(2)
        return int(signe + corps.replace(".", "")), "chiffre"
    m = DUREE_RE.match(texte)
    if m:
        h, mn = int(m.group(1)), int(m.group(2))
        if mn < 60:
            return (h if mn == 0 else round(h + mn / 60, 4)), "chiffre"
    norm = schemas.norm(texte)
    if norm in ETATS_EXACTS:
        return None, ETATS_EXACTS[norm]
    if SEUIL_RE.match(texte):
        return None, "seuil"
    if INTERVALLE_RE.match(texte):
        return None, "intervalle"
    return None, None


def _parse_valeur(cell):
    """Interprète une cellule de valeur : (valeur numérique ou None, état, brut, precision)."""
    brut = " ".join(cell.split())
    if not brut:
        return None, "vide", "", None
    val, etat = _parse_corps_valeur(brut)
    if etat is not None:
        return val, etat, brut, None
    corps, annots = _extraire_annotations(brut)
    if annots:
        val, etat = _parse_corps_valeur(corps)
        if etat is not None:
            return val, etat, brut, _classifier_precision(annots)
    return None, "autre", brut, None


def _parse_atteinte(cell):
    brut = " ".join(cell.split())
    if not brut:
        return None
    statut = ATTEINTE_MAP.get(schemas.norm(brut), "autre")
    return {"brut": brut, "statut": statut}

def _lu(t):
    """Vrai si le schéma `indicateurs-performance` a lu le tableau `t`."""
    return (t.get("famille") or {}).get("nom") == SCHEMA


def _sous_indicateurs(t, titre):
    """Les sous-indicateurs d'un tableau que le schéma a lu : une rangée par sous-indicateur (son libellé, ou
    `titre`, celui de l'indicateur, quand le tableau n'en imprime pas), ses valeurs dans les colonnes nommées. Une
    rangée sur plusieurs lignes (le schéma donne aux suivantes leur rang, `ligne`) joint leurs libellés et,
    colonne par colonne, le texte de leurs cellules ; la `cellule` d'une valeur est la ligne qui imprime son
    nombre, sinon la première qui imprime quelque chose."""
    f, lignes = t["famille"], t.get("lignes") or []
    sous = []
    for i, d in f["rangees"]:
        row = lignes[i]
        cells = [" ".join((row[j] if j < len(row) else "").split()) for j, _ in f["colonnes"]]
        intit = " ".join(d.get("intitule", "").split())
        if d.get("ligne"):
            prev = sous[-1]
            if intit:
                prev["intitule"] = f"{prev['intitule']} {intit}".strip()
            for c, pv, (j, _) in zip(cells, prev["valeurs"], f["colonnes"]):
                if c:
                    val, etat, brut, precision = _parse_valeur(f"{pv['brut']} {c}".strip() if pv["brut"] else c)
                    ici = not pv["brut"] or val is not None and pv["valeur"] is None and _parse_valeur(c)[0] == val
                    pv.update(brut=brut, valeur=val, etat=etat, precision=precision,
                              cellule=series.cellule(t, i, j) if ici else pv["cellule"])
            continue
        valeurs = []
        for c, (j, dc) in zip(cells, f["colonnes"]):
            val, etat, brut, precision = _parse_valeur(c)
            valeurs.append({"annee": dc.get("exercice"), "nature": dc.get("nature"), "reference": dc.get("reference"),
                            "brut": brut, "valeur": val, "etat": etat, "precision": precision,
                            "cellule": series.cellule(t, i, j)})
        sous.append({
            "intitule": intit or titre,
            "unite": " ".join(d.get("unite", "").split()),
            "atteinte_cible": _parse_atteinte(d["atteinte_cible"]) if "atteinte_cible" in d else None,
            "valeurs": valeurs,
        })
    return sous


def _repris_de(niveau, num_imprime):
    if niveau != "mission" or not num_imprime:
        return None
    m = REPRIS_PROG_RE.match(num_imprime)
    if m:
        return f"P{m.group(1)}:{m.group(2)}"
    return None


def indicateurs(tabs, doc_id):
    """Les indicateurs d'une édition, tirés des tableaux que le schéma a lus, dans l'ordre : un tableau dont le
    contexte nomme un indicateur (`famille.contexte`) l'ouvre ; un tableau qui le continue (`suite`) y ajoute
    ses sous-indicateurs ; un tableau sans l'un ni l'autre n'est rattaché à rien."""
    records, vus = [], {}
    for t in tabs:
        c = t["famille"].get("contexte") or {}
        if "indicateur" in c:
            niveau, prog, num_imp, intit = c.get("niveau"), c.get("programme"), c.get("indicateur_numero"), c["indicateur"]
            page = t["pages"][0]
            prefix = prog if niveau == "programme" else "mission"
            base_num = f"{prefix}:{num_imp}" if num_imp else f"{prefix}:p{page}-{t['id']}"
            numero = f"{base_num}-p{page}" if base_num in vus else base_num
            vus[numero] = page
            records.append({
                "numero": numero,
                "numero_imprime": num_imp,
                "niveau": niveau,
                "programme": prog,
                "objectif": {"numero": c.get("objectif_numero"), "intitule": c["objectif"]} if "objectif" in c else None,
                "intitule": intit,
                "point_de_vue": c.get("point_de_vue"),
                "repris_de": _repris_de(niveau, num_imp),
                "sous_indicateurs": _sous_indicateurs(t, intit),
                "sources": {"tableau": f"{doc_id}#{t['id']}",
                            **{k: f"{doc_id}#{c[k]}" if k in c else None for k in ("methodologie", "analyse")}},
                "tableaux": [t["id"]],
            })
        elif c.get("suite") and records:
            records[-1]["sous_indicateurs"].extend(_sous_indicateurs(t, records[-1]["intitule"]))
            records[-1]["tableaux"].append(t["id"])
    return records


def _motif_brut(brut):
    """Forme structurelle d'une cellule non lue : années -> <AAAA>, nombres -> <N>."""
    s = _ANNEE_MOTIF_RE.sub("<AAAA>", brut)
    s = _NUM_MOTIF_RE.sub("<N>", s)
    return " ".join(s.split())


def charger_referentiel(root):
    p = os.path.join(root, REFERENTIEL)
    if not os.path.exists(p):
        return {"renommages": [], "migrations": [], "ruptures": [], "ecarts_reconnus": []}
    with open(p) as f:
        return json.load(f)


def charger_nomenclature(root):
    p = os.path.join(root, NOMENCLATURE)
    if not os.path.exists(p):
        return {"programmes": []}
    with open(p) as f:
        return json.load(f)

def charger(cat, doc_dir):
    """Toutes les éditions construites avec le parseur PAP/RAP, triées par millésime et type : leurs indicateurs
    (`indicateurs`), tirés des tableaux que le schéma a nommés."""
    eds = []
    for entry in cat.values():
        if entry.get("parseur") != PARSEUR:
            continue
        out = doc_dir(entry)
        if not os.path.exists(os.path.join(out, "tableaux.jsonl")):
            continue
        with open(os.path.join(out, "document.json")) as f:
            meta = json.load(f)
        tabs = series.tableaux(out, _lu)
        mission = next((t["famille"].get("mission") for t in tabs), None)
        inds = indicateurs(tabs, entry["id"])
        for r in inds:
            r["mission"] = mission
        coll = entry.get("collection", "")
        dtype = "pap" if ("/pap-" in coll or "-pap-" in entry["id"]) else "rap"
        eds.append({
            "id": entry["id"],
            "collection": coll,
            "millesime": meta["millesime"],
            "document_type": dtype,
            "indicateurs": inds,
        })
    eds.sort(key=lambda e: (e["millesime"], 0 if e["document_type"] == "pap" else 1, e["id"]))
    return eds


def _slug_court(texte, max_len=80):
    s = series.slug(texte)
    if len(s) <= max_len:
        return s
    h = hashlib.sha1(s.encode()).hexdigest()[:6]
    return f"{s[:max_len - 7].rstrip('-')}-{h}"


def _table_liens(ref):
    """Dictionnaire clé -> clé finale (renommages + migrations chaînés)."""
    liens = {}
    for k in ("renommages", "migrations"):
        for r in ref.get(k, []):
            liens[r["de"]] = r["vers"]

    def resoudre(cle):
        vus = set()
        while cle in liens and cle not in vus:
            vus.add(cle)
            cle = liens[cle]
        return cle

    return resoudre


def construire(eds, ref, nomenclature, cle_mission):
    """Construit (entites, points, etats, anomalies, meta) pour la série indicateurs-performance."""
    resoudre = _table_liens(ref)
    prog_info = {p["code"]: p for p in nomenclature.get("programmes", [])}

    entites_map = {}
    points = []
    etats = []
    meta_editions = []
    # Index pour contrôles : (cle, millesime) -> {"pap": [...], "rap": [...]}
    par_cle_mil = defaultdict(lambda: {"pap": [], "rap": []})
    # Index pour migrations candidates : slug_si -> {(niveau, scope, cle, millesime)}
    par_slug_si = defaultdict(list)

    for ed in eds:
        mil = ed["millesime"]
        dtype = ed["document_type"]
        ed_id = ed["id"]
        n_ind = 0
        n_pts = 0
        n_interp = 0

        for r in ed["indicateurs"]:
            n_ind += 1
            m_cle = cle_mission(r["mission"], mil) if r.get("mission") else None
            prog_code = r.get("programme")
            p_cle = f"programme:{prog_code}" if prog_code else None
            if not m_cle and prog_code and prog_code in prog_info:
                m_cle = prog_info[prog_code]["mission"]

            m_slug = m_cle.split(":", 1)[1] if m_cle else "inconnu"
            scope = prog_code.lower() if prog_code else m_slug

            occ_in_rec = defaultdict(int)
            for si in r.get("sous_indicateurs", []):
                intit_si = si["intitule"]
                slug_base = _slug_court(intit_si)
                occ_in_rec[slug_base] += 1
                slug_si = slug_base if occ_in_rec[slug_base] == 1 else f"{slug_base}-{occ_in_rec[slug_base]}"
                cle_brute = f"ind:{scope}:{slug_si}"
                cle = resoudre(cle_brute)

                par_slug_si[slug_si].append((r["niveau"], scope, cle, mil, ed_id))

                # État par édition
                etats.append({
                    "cle": cle,
                    "millesime": mil,
                    "document_type": dtype,
                    "edition": ed_id,
                    "mission": m_cle,
                    "programme": p_cle,
                    "niveau": r["niveau"],
                    "numero": r["numero"],
                    "numero_imprime": r["numero_imprime"],
                    "repris_de": r.get("repris_de"),
                    "objectif": r.get("objectif"),
                    "indicateur": r["intitule"],
                    "intitule": intit_si,
                    "unite": si["unite"],
                    "point_de_vue": r.get("point_de_vue"),
                    "atteinte_cible": si.get("atteinte_cible"),
                    "source": r["sources"]["tableau"],
                    "methodologie": r["sources"]["methodologie"],
                    "analyse": r["sources"]["analyse"],
                })

                # Entité
                ent = entites_map.get(cle)
                if ent is None:
                    ent = {
                        "serie": SERIE,
                        "cle": cle,
                        "mission": m_cle,
                        "programme": p_cle,
                        "niveau": r["niveau"],
                        "intitule_courant": intit_si,
                        "indicateur_courant": {"numero": r["numero_imprime"], "intitule": r["intitule"]},
                        "objectif_courant": r.get("objectif"),
                        "unite_courante": si["unite"],
                        "point_de_vue": r.get("point_de_vue"),
                        "repris_de": r.get("repris_de"),
                        "programmes": set(),
                        "pap": set(),
                        "rap": set(),
                        "intitules": defaultdict(set),
                    }
                    entites_map[cle] = ent
                ent["mission"] = m_cle or ent["mission"]
                ent["programme"] = p_cle
                ent["niveau"] = r["niveau"]
                ent["intitule_courant"] = intit_si
                ent["indicateur_courant"] = {"numero": r["numero_imprime"], "intitule": r["intitule"]}
                ent["objectif_courant"] = r.get("objectif")
                ent["unite_courante"] = si["unite"] or ent["unite_courante"]
                ent["point_de_vue"] = r.get("point_de_vue") or ent["point_de_vue"]
                ent["repris_de"] = r.get("repris_de")
                if p_cle:
                    ent["programmes"].add(p_cle)
                ent[dtype].add(mil)
                ent["intitules"][intit_si].add(mil)

                # Points
                for v in si.get("valeurs", []):
                    if v["etat"] == "vide":
                        continue
                    nature = v["nature"]
                    if nature is not None:
                        nature_lue = "imprimee"
                    elif v["annee"] is not None and v["annee"] < mil:
                        nature = "realisation"
                        nature_lue = "interpretee"
                        n_interp += 1
                    else:
                        nature_lue = "non-imprimee"
                    pt = {
                        "cle": cle,
                        "annee": v["annee"],
                        "nature": nature,
                        "nature_lue": nature_lue,
                        "reference": v["reference"],
                        "etat": v["etat"],
                        "valeur": v["valeur"],
                        "precision": v.get("precision"),
                        "brut": v["brut"],
                        "unite": si["unite"],
                        "atteinte_cible": si["atteinte_cible"]["statut"] if si.get("atteinte_cible") and v["annee"] == mil and nature == "realisation" else None,
                        "document_type": dtype,
                        "edition": ed_id,
                        "millesime": mil,
                        "mission": m_cle,
                        "programme": p_cle,
                        "niveau": r["niveau"],
                        "numero_imprime": r["numero_imprime"],
                        "source": r["sources"]["tableau"],
                        "cellule": v["cellule"],
                    }
                    points.append(pt)
                    n_pts += 1
                    if v["annee"] == mil and nature in ("prevision", "cible"):
                        par_cle_mil[(cle, mil)][dtype].append(pt)

        meta_editions.append({
            "id": ed_id,
            "millesime": mil,
            "document_type": dtype,
            "indicateurs": n_ind,
            "points": n_pts,
            "points_nature_interpretee": n_interp,
        })

    # Finalisation des entités
    entites = []
    for cle in sorted(entites_map):
        e = entites_map[cle]
        tous_mil = sorted(e["pap"] | e["rap"])
        entites.append({
            "serie": SERIE,
            "cle": cle,
            "mission": e["mission"],
            "programme": e["programme"],
            "programmes": sorted(e["programmes"]),
            "niveau": e["niveau"],
            "intitule_courant": e["intitule_courant"],
            "indicateur_courant": e["indicateur_courant"],
            "objectif_courant": e["objectif_courant"],
            "unite_courante": e["unite_courante"],
            "point_de_vue": e["point_de_vue"],
            "repris_de": e["repris_de"],
            "editions": {
                "premiere": tous_mil[0],
                "derniere": tous_mil[-1],
                "pap": sorted(e["pap"]),
                "rap": sorted(e["rap"]),
            },
            "intitules": [{"intitule": k, "millesimes": sorted(v)} for k, v in e["intitules"].items()],
        })

    # Contrôles
    anomalies = []
    n_compares = 0
    for (cle, mil), pair in sorted(par_cle_mil.items()):
        if not pair["pap"] or not pair["rap"]:
            continue
        # Prévision/cible PAP N vs colonne Prévision PAP N / Cible N rappelée dans le RAP N
        p_pap = next((p for p in pair["pap"] if p["etat"] == "chiffre"), None)
        p_rap = next((p for p in pair["rap"] if p["etat"] == "chiffre" and p.get("reference") and "pap" in p["reference"].lower()), None)
        if p_rap is None:
            p_rap = next((p for p in pair["rap"] if p["etat"] == "chiffre"), None)
        if not p_pap or not p_rap:
            continue
        n_compares += 1
        vp, vr = p_pap["valeur"], p_rap["valeur"]
        tol = max(0.05, 0.01 * abs(vp))
        if abs(vp - vr) > tol:
            anomalies.append({
                "serie": SERIE,
                "type": "rapprochement-pap-rap",
                "cle": cle,
                "millesime": mil,
                "annee": mil,
                "pap": vp,
                "rap": vr,
                "constat": f"PAP {mil} imprime {p_pap['brut']} ({p_pap['source']}), RAP {mil} rappelle {p_rap['brut']} ({p_rap['source']}).",
            })

    # Migrations candidates : même slug de sous-indicateur vu au niveau programme et au niveau mission
    for slug_si, occs in sorted(par_slug_si.items()):
        cles_prog = {c for niv, _, c, _, _ in occs if niv == "programme"}
        cles_miss = {c for niv, _, c, _, _ in occs if niv == "mission"}
        if cles_prog and cles_miss and not (cles_prog & cles_miss):
            cp = sorted(cles_prog)[0]
            cm = sorted(cles_miss)[0]
            anomalies.append({
                "serie": SERIE,
                "type": "migration-candidate",
                "cle": cp,
                "vers": cm,
                "constat": f"Même libellé de sous-indicateur sous programme ({cp}) et sous mission ({cm}).",
            })

    # Valeurs non lues : motifs récurrents en état `autre` contenant au moins un chiffre
    par_motif = defaultdict(list)
    for pt in points:
        if pt["etat"] == "autre" and any(ch.isdigit() for ch in (pt.get("brut") or "")):
            par_motif[_motif_brut(pt["brut"])].append(pt)
    for motif, pts_m in sorted(par_motif.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        if len(pts_m) < SEUIL_MOTIF_NON_LU:
            continue
        eds_m = {p["edition"] for p in pts_m}
        ex = ", ".join(f"« {k} »" for k, _ in Counter(p["brut"] for p in pts_m).most_common(3))
        anomalies.append({
            "serie": SERIE,
            "type": "valeurs-non-lues",
            "cle": motif,
            "occurrences": len(pts_m),
            "editions": len(eds_m),
            "constat": f"{len(pts_m)} point(s) dans {len(eds_m)} édition(s) en état « autre » avec chiffres ; ex. {ex}.",
        })

    etats_pts = dict(sorted(Counter(p["etat"] for p in points).items()))
    meta = {
        "editions": meta_editions,
        "etats_points": etats_pts,
        "rapprochement_pap_rap": {"compares": n_compares},
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Marque `reconnu: True` les anomalies listées dans `ecarts_reconnus` ; renvoie celles sans objet."""
    cles_ref = {}
    for r in ref.get("ecarts_reconnus", []):
        k = (r.get("type"), r.get("cle"), r.get("millesime"))
        cles_ref[k] = False
    for a in anomalies:
        k = (a.get("type"), a.get("cle"), a.get("millesime"))
        if k in cles_ref:
            a["reconnu"] = True
            cles_ref[k] = True
    return [k for k, vu in cles_ref.items() if not vu]


def ecrire(root, entites, points, etats, meta):
    d = os.path.join(root, "series", SERIE)
    doc = {
        "serie": SERIE,
        "description": "Indicateurs et sous-indicateurs de performance des PAP et RAP, suivis d'une édition à l'autre.",
        "cle": "ind:<programme|mission>:<slug>, un sous-indicateur suivi ; programme:PNNN et mission:<slug> partagés avec depenses-fiscales.",
        "nature_lue": {
            "imprimee": "La nature (Réalisation, Prévision, Cible…) est imprimée dans l'en-tête de colonne.",
            "interpretee": "L'en-tête n'imprime que l'année (PAP récents) : toute année antérieure au millésime vaut réalisation.",
            "non-imprimee": "L'en-tête n'imprime pas de nature et l'année ne permet pas de la déduire.",
        },
        "precision": {
            "provisoire": "Valeur provisoire (« (valeur provisoire) », « (p) », « 20p »…).",
            "semi-definitif": "Valeur semi-définitive ou quasi-définitive.",
            "estime": "Valeur estimée (« (estimation) », « (valeur estimée) »…).",
            "prevision": "Projection ou valeur prévisionnelle imprimée dans la cellule.",
            "simulation": "Simulation (ex. simulation d'impact d'une réforme).",
            "renvoi": "Appel de note ou astérisque (« * », « (*) », « (1) »…).",
            "autre": "Autre précision imprimée avec la valeur (périmètre, marge d'erreur, décomposition…).",
        },
        "referentiel": REFERENTIEL,
        "nomenclature": NOMENCLATURE,
        "etats_points": meta["etats_points"],
        "rapprochement_pap_rap": meta["rapprochement_pap_rap"],
        "editions": meta["editions"],
    }
    return series.ecrire(d, doc, entites, points, etats)
