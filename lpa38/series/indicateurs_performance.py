"""Série `indicateurs-performance` : suivi des sous-indicateurs de performance (PAP et RAP).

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

from . import agregats

SERIE = "indicateurs-performance"
REFERENTIEL = "referentiels/entites/correspondances-indicateurs-performance.json"
NOMENCLATURE = "referentiels/entites/nomenclature-budgetaire.json"
PARSEUR = "pap-rap@2006"
SEUIL_MOTIF_NON_LU = 5

_ANNEE_MOTIF_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_NUM_MOTIF_RE = re.compile(r"\d+(?:[\s\u00a0\u202f]\d+)*(?:[.,]\d+)?")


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
    """Toutes les éditions construites avec le parseur PAP/RAP, triées par millésime et type."""
    eds = []
    for entry in cat.values():
        if entry.get("parseur") != PARSEUR:
            continue
        out = doc_dir(entry)
        rp = os.path.join(out, "enregistrements.jsonl")
        if not os.path.exists(rp):
            continue
        with open(os.path.join(out, "document.json")) as f:
            meta = json.load(f)
        with open(rp) as f:
            records = [json.loads(l) for l in f if l.strip()]
        coll = entry.get("collection", "")
        dtype = "pap" if ("/pap-" in coll or "-pap-" in entry["id"]) else "rap"
        eds.append({
            "id": entry["id"],
            "collection": coll,
            "millesime": meta["millesime"],
            "document_type": dtype,
            "records": records,
        })
    eds.sort(key=lambda e: (e["millesime"], 0 if e["document_type"] == "pap" else 1, e["id"]))
    return eds


def _slug_court(texte, max_len=80):
    s = agregats.slug(texte)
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

        for r in ed["records"]:
            if r.get("type") != "indicateur-performance":
                continue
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
                meth = r.get("sources", {}).get("methodologie") or []
                ana = r.get("sources", {}).get("analyse") or []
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
                    "methodologie": meth[0] if meth else None,
                    "analyse": ana[0] if ana else None,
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
    os.makedirs(d, exist_ok=True)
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
    with open(os.path.join(d, "serie.json"), "w") as f:
        f.write(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    with open(os.path.join(d, "entites.jsonl"), "w") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in entites)
    with open(os.path.join(d, "points.jsonl"), "w") as f:
        f.writelines(json.dumps(p, ensure_ascii=False) + "\n" for p in points)
    with open(os.path.join(d, "etats.jsonl"), "w") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in etats)
    return d
