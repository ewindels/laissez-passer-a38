"""Série `recettes-fiscales` : recettes fiscales de l'État par grand impôt et par ligne budgétaire,
d'une édition des *Voies et moyens* tome I à l'autre (PLF 2006–2027).

Recalculée à partir des enregistrements (`corpus/plf/voies-et-moyens-t1/*/enregistrements.jsonl`) et du
référentiel `referentiels/entites/correspondances-recettes-fiscales.json`. Quatre fichiers :
- `serie.json` : métadonnées, unités, natures, éditions couvertes et synthèse des contrôles ;
- `entites.jsonl` : une ligne par impôt ou ligne budgétaire suivi (clé, intitulés, éditions, changements de périmètre) ;
- `points.jsonl` : une ligne par point (clé, année, nature, référence, valeur en M€, brut, édition, source) ;
- `etats.jsonl` : une ligne par entité et par édition (intitulé, niveau, catégorie, unité imprimée, source).

Clés :
- `recette:<slug>` pour un agrégat de synthèse (`niveau: "synthese"`), renommages suivis ;
- `recette:ligne-<NNNN>` pour une ligne budgétaire à 4 chiffres (`niveau: "ligne"`).

Contrôles (`lpa38 series --anomalies`) :
- `somme-recettes-fiscales` : cohérence de la somme des grands impôts nets (IR + IS + [TICPE/Accises] + TVA + Autres)
  avec « Recettes fiscales nettes », et de « Recettes fiscales brutes − Remboursements et dégrèvements » avec
  « Recettes fiscales nettes » ;
- `coherence-ligne-synthese` : cohérence entre les lignes détaillées uniques (`1101`, `1501`, `1601`) et la synthèse brute ;
- `aberrant` / `revision-forte` : écart d'un facteur ≥ 10 entre deux éditions pour une même année (au-dessus de 5 M€) ;
- `rupture-intitule` : changement brusque d'intitulé (similarité < 0,5) sur une même ligne budgétaire entre deux éditions
  consécutives, hors `changements_perimetre` déclarés ;
- `etat-autre` : valeur imprimée non reconnue.
"""

import difflib
import json
import os
import statistics
from collections import Counter, defaultdict

from ..collection.vm_t2.coherence import _norm_text

SERIE = "recettes-fiscales"
COLLECTION = "plf/voies-et-moyens-t1"
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-recettes-fiscales.json")
SEUIL_SIM_INTITULE = 0.5


def charger_referentiel(root):
    p = os.path.join(root, REFERENTIEL)
    if not os.path.exists(p):
        return {"renommages": [], "changements_perimetre": [], "ecarts_reconnus": []}
    with open(p) as f:
        ref = json.load(f)
    for k in ("renommages", "changements_perimetre", "ecarts_reconnus"):
        ref.setdefault(k, [])
    return ref


def charger(cat, doc_dir):
    """Les éditions construites de `plf/voies-et-moyens-t1` ayant un `enregistrements.jsonl`, triées par millésime."""
    eds = []
    for e in cat.values():
        if e.get("collection") != COLLECTION or not e.get("millesime"):
            continue
        rp = os.path.join(doc_dir(e), "enregistrements.jsonl")
        if not os.path.exists(rp):
            continue
        with open(rp) as f:
            records = [json.loads(l) for l in f if l.strip()]
        eds.append({"id": e["id"], "millesime": e["millesime"], "records": records})
    return sorted(eds, key=lambda x: x["millesime"])


def _resoudre_fn(ref):
    liens = {r["de"]: r["vers"] for r in ref.get("renommages", [])}

    def resoudre(cle):
        vus = set()
        while cle in liens and cle not in vus:
            vus.add(cle)
            cle = liens[cle]
        return cle

    return resoudre


def _cle_brute(record):
    num = record.get("numero") or ""
    if num.startswith("synthese:"):
        return "recette:" + num.split(":", 1)[1]
    if num.startswith("ligne:"):
        return "recette:ligne-" + num.split(":", 1)[1]
    return "recette:" + num


def _source_record(record):
    src = record.get("sources") or {}
    return src.get("tableau") or src.get("titre")


def _aberrants(points, facteur=10, plancher=5):
    """Détecte les écarts ≥ facteur 10 entre deux points chiffrés positifs d'une même (cle, annee)."""
    groups = defaultdict(list)
    par_fiche = defaultdict(list)
    for p in points:
        if p["etat"] == "chiffre" and isinstance(p["valeur"], (int, float)) and p["valeur"] > 0:
            groups[(p["cle"], p["annee"])].append(p)
            par_fiche[(p["cle"], p["edition"])].append(p)
    out = []
    for (cle, a), ps in sorted(groups.items()):
        if len(ps) < 2:
            continue
        vs = [p["valeur"] for p in ps]
        hi, lo = max(vs), min(vs)
        if not (hi >= plancher and hi / lo >= facteur):
            continue
        isoles = []
        for p in ps:
            autres = [q["valeur"] for q in ps if q is not p]
            meme = [q["valeur"] for q in par_fiche[(cle, p["edition"])] if q is not p]
            med_a = statistics.median(autres)
            r1 = max(p["valeur"], med_a) / min(p["valeur"], med_a)
            r2 = (max(p["valeur"], statistics.median(meme)) / min(p["valeur"], statistics.median(meme))
                  if meme else 0)
            if max(p["valeur"], med_a) >= plancher and r1 >= facteur and r2 >= facteur:
                isoles.append(p)
        out.append({
            "serie": SERIE,
            "type": "aberrant" if isoles else "revision-forte",
            "cle": cle,
            "annee": a,
            "rapport": round(hi / lo, 1),
            "constat": " ; ".join(
                f"{p['millesime']} {p['reference']} {p['valeur']} M€ ({p['brut']})"
                + (" (isolé)" if p in isoles else "")
                for p in ps
            ),
        })
    return out


def _verifier_sommes(eds, points):
    """Vérifie par édition, année et référence :
    1) Somme des grands impôts nets == Recettes fiscales nettes (2009–2027) ;
    2) Recettes fiscales brutes - Remboursements et dégrèvements == Recettes fiscales nettes (2006–2022) ;
    3) Cohérence lignes détaillées 1101/1501/1601 vs synthèse brute (2006–2022).
    """
    anomalies = []
    # Index (edition, annee, reference, cle) -> point
    idx = {}
    ed_refs = defaultdict(set)
    for p in points:
        if p["etat"] == "chiffre" and isinstance(p["valeur"], (int, float)):
            k = (p["edition"], p["annee"], p["reference"], p["cle"])
            idx.setdefault(k, p)
            ed_refs[p["edition"]].add((p["annee"], p["reference"]))

    mil_by_ed = {e["id"]: e["millesime"] for e in eds}
    n_sommes_net, n_sommes_brut, n_lignes = 0, 0, 0

    for ed_id, mil in sorted(mil_by_ed.items(), key=lambda x: x[1]):
        tol_net = 250.0 if mil >= 2023 else 3.0  # Md€ (arrondi au 0,1 Md€ par terme) vs M€
        for annee, ref in sorted(ed_refs.get(ed_id, ())):
            # 1. Somme des grands impôts nets == Recettes fiscales nettes (depuis 2009)
            rfn = idx.get((ed_id, annee, ref, "recette:recettes-fiscales-nettes"))
            if rfn and mil >= 2009:
                composantes = [
                    "recette:impot-net-sur-le-revenu",
                    "recette:impot-net-sur-les-societes",
                    "recette:accises-sur-les-energies-nettes",
                    "recette:taxe-sur-la-valeur-ajoutee-nette",
                    "recette:autres-recettes-fiscales-nettes",
                ]
                presents = [idx[(ed_id, annee, ref, c)] for c in composantes if (ed_id, annee, ref, c) in idx]
                # En 2009, 4 composantes (TICPE incluse dans Autres) ; depuis 2010, 5 composantes
                attendu_min = 4 if mil == 2009 else 5
                if len(presents) >= attendu_min:
                    n_sommes_net += 1
                    s = sum(p["valeur"] for p in presents)
                    ecart = round(s - rfn["valeur"], 3)
                    if abs(ecart) > tol_net:
                        anomalies.append({
                            "serie": SERIE,
                            "type": "somme-recettes-fiscales",
                            "cle": "recette:recettes-fiscales-nettes",
                            "edition": ed_id,
                            "millesime": mil,
                            "annee": annee,
                            "reference": ref,
                            "imprime": rfn["valeur"],
                            "calcule": round(s, 3),
                            "constat": (
                                f"Somme des grands impôts nets ({ref} {annee}) = {round(s, 1)} M€ "
                                f"vs Recettes fiscales nettes = {rfn['valeur']} M€ (écart {ecart:+.1f} M€ ; {rfn['source']})."
                            ),
                        })

            # 2. Brut - R&D == Net (2006–2022)
            rfb = idx.get((ed_id, annee, ref, "recette:recettes-fiscales"))
            rd = (idx.get((ed_id, annee, ref, "recette:remboursements-et-degrevements"))
                  or idx.get((ed_id, annee, ref, "recette:a-deduire-remboursements-et-degrevements-dont")))
            if rfn and rfb and rd and mil <= 2022:
                n_sommes_brut += 1
                calc = round(rfb["valeur"] - abs(rd["valeur"]), 3)
                ecart = round(calc - rfn["valeur"], 3)
                if abs(ecart) > 3.0:
                    anomalies.append({
                        "serie": SERIE,
                        "type": "somme-recettes-fiscales",
                        "cle": "recette:recettes-fiscales",
                        "edition": ed_id,
                        "millesime": mil,
                        "annee": annee,
                        "reference": ref,
                        "imprime": rfn["valeur"],
                        "calcule": calc,
                        "constat": (
                            f"Brut ({rfb['valeur']}) − R&D ({abs(rd['valeur'])}) = {calc} M€ "
                            f"vs Recettes fiscales nettes = {rfn['valeur']} M€ ({ref} {annee} ; {rfn['source']})."
                        ),
                    })

            # 3. Cohérence ligne détaillée unique vs synthèse brute (2006–2022)
            if mil <= 2022:
                paires = [
                    ("recette:ligne-1101", "recette:impot-brut-sur-le-revenu"),
                    ("recette:ligne-1501", "recette:ticpe-brute-etat"),
                    ("recette:ligne-1601", "recette:taxe-sur-la-valeur-ajoutee-brut"),
                ]
                for c_lig, c_syn in paires:
                    pl = idx.get((ed_id, annee, ref, c_lig))
                    ps = idx.get((ed_id, annee, ref, c_syn))
                    if pl and ps:
                        n_lignes += 1
                        ecart = round(pl["valeur"] - ps["valeur"], 3)
                        if abs(ecart) > 3.0:
                            anomalies.append({
                                "serie": SERIE,
                                "type": "coherence-ligne-synthese",
                                "cle": c_lig,
                                "edition": ed_id,
                                "millesime": mil,
                                "annee": annee,
                                "reference": ref,
                                "constat": (
                                    f"{c_lig} = {pl['valeur']} M€ ({pl['source']}) vs "
                                    f"{c_syn} = {ps['valeur']} M€ ({ps['source']}) pour {ref} {annee}."
                                ),
                            })
    return anomalies, {
        "sommes_nettes_verifiees": n_sommes_net,
        "sommes_brut_rd_verifiees": n_sommes_brut,
        "lignes_synthese_verifiees": n_lignes,
    }


def construire(eds, ref):
    """Construit (entites, points, etats, anomalies, meta) pour `series/recettes-fiscales/`."""
    resoudre = _resoudre_fn(ref)
    perimetres_decl = defaultdict(list)
    perimetres_set = set()
    for ch in ref.get("changements_perimetre", []):
        perimetres_decl[ch["cle"]].append(ch)
        perimetres_set.add((ch["cle"], ch["millesime"]))

    entites_map = {}
    points = []
    etats = []
    anomalies = []
    meta_editions = []
    lignes_intitules = defaultdict(list)  # cle -> [(millesime, edition, intitule, source)]

    for ed in eds:
        mil = ed["millesime"]
        ed_id = ed["id"]
        n_syn, n_lig, n_pts = 0, 0, 0

        for r in ed["records"]:
            if r.get("type") != "recette-fiscale":
                continue
            cle = resoudre(_cle_brute(r))
            src_rec = _source_record(r)
            niv = r.get("niveau")
            if niv == "synthese":
                n_syn += 1
            else:
                n_lig += 1

            etats.append({
                "cle": cle,
                "millesime": mil,
                "edition": ed_id,
                "numero": r["numero"],
                "niveau": niv,
                "categorie": r.get("categorie"),
                "code_ligne": r.get("code_ligne"),
                "groupe": r.get("groupe"),
                "intitule": r.get("intitule"),
                "unite_brut": r.get("unite_brut"),
                "extraction": r.get("extraction"),
                "source": src_rec,
            })

            ent = entites_map.get(cle)
            if ent is None:
                ent = {
                    "serie": SERIE,
                    "cle": cle,
                    "niveau": niv,
                    "categorie": r.get("categorie"),
                    "code_ligne": r.get("code_ligne"),
                    "intitule_courant": r.get("intitule"),
                    "editions": set(),
                    "intitules": defaultdict(set),
                }
                entites_map[cle] = ent
            ent["intitule_courant"] = r.get("intitule") or ent["intitule_courant"]
            ent["categorie"] = r.get("categorie") or ent["categorie"]
            ent["editions"].add(mil)
            if r.get("intitule"):
                ent["intitules"][r["intitule"]].add(mil)

            if niv == "ligne" and r.get("intitule"):
                lignes_intitules[cle].append((mil, ed_id, r["intitule"], src_rec))

            for v in r.get("valeurs") or []:
                pt_src = v.get("source") or src_rec
                pt = {
                    "cle": cle,
                    "annee": v.get("annee"),
                    "nature": v.get("nature"),
                    "reference": v.get("reference"),
                    "etat": v.get("etat"),
                    "valeur": v.get("valeur"),
                    "brut": v.get("brut"),
                    "unite": r.get("unite") or "M€",
                    "unite_brut": r.get("unite_brut"),
                    "extraction": r.get("extraction"),
                    "edition": ed_id,
                    "millesime": mil,
                    "numero": r["numero"],
                    "source": pt_src,
                }
                points.append(pt)
                n_pts += 1
                if v.get("etat") == "autre":
                    anomalies.append({
                        "serie": SERIE,
                        "type": "etat-autre",
                        "cle": cle,
                        "edition": ed_id,
                        "millesime": mil,
                        "annee": v.get("annee"),
                        "constat": f"valeur imprimée « {v.get('brut')} » non reconnue ({pt_src})",
                    })

        meta_editions.append({
            "id": ed_id,
            "millesime": mil,
            "synthese": n_syn,
            "lignes": n_lig,
            "points": n_pts,
        })

    # Détection des ruptures d'intitulé sur les lignes budgétaires (même code 4 chiffres)
    for cle, occs in sorted(lignes_intitules.items()):
        occs.sort(key=lambda x: x[0])
        for (ma, _, ta, sa), (mb, edb, tb, sb) in zip(occs, occs[1:]):
            if (cle, mb) in perimetres_set:
                continue
            sim = difflib.SequenceMatcher(None, _norm_text(ta), _norm_text(tb)).ratio()
            if sim < SEUIL_SIM_INTITULE:
                anomalies.append({
                    "serie": SERIE,
                    "type": "rupture-intitule",
                    "cle": cle,
                    "avant": ma,
                    "apres": mb,
                    "edition": edb,
                    "sim": round(sim, 2),
                    "constat": f"« {ta[:65]} » ({ma}) puis « {tb[:65]} » ({mb}) ; sim={sim:.2f}",
                })

    # Finalisation des entités
    entites = []
    for cle in sorted(entites_map):
        e = entites_map[cle]
        pres = sorted(e["editions"])
        item = {
            "serie": SERIE,
            "cle": cle,
            "niveau": e["niveau"],
            "categorie": e["categorie"],
            "code_ligne": e["code_ligne"],
            "intitule_courant": e["intitule_courant"],
            "editions": {"premiere": pres[0], "derniere": pres[-1], "presentes": pres},
            "intitules": [
                {"intitule": k, "editions": sorted(v)}
                for k, v in sorted(e["intitules"].items(), key=lambda kv: min(kv[1]))
            ],
        }
        if cle in perimetres_decl:
            item["changements_perimetre"] = [
                {k: x[k] for k in ("millesime", "source", "pourquoi") if k in x}
                for x in perimetres_decl[cle]
            ]
        entites.append(item)

    points.sort(key=lambda p: (
        p["cle"],
        p["annee"] if isinstance(p["annee"], int) else 0,
        p["millesime"],
        p["reference"] or "",
    ))
    etats.sort(key=lambda e: (e["cle"], e["millesime"]))

    an_sommes, stats_sommes = _verifier_sommes(eds, points)
    anomalies.extend(an_sommes)
    anomalies.extend(_aberrants(points))

    meta = {
        "editions": meta_editions,
        "etats_points": dict(sorted(Counter(p["etat"] for p in points).items())),
        "controles": stats_sommes,
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Marque `reconnu` les anomalies listées dans `ecarts_reconnus` ; renvoie celles sans objet."""
    cles_ref = {}
    for r in ref.get("ecarts_reconnus", []):
        k = (r.get("type"), r.get("cle"), r.get("annee", r.get("millesime")), r.get("edition"))
        cles_ref[k] = r
    vus = set()
    for a in anomalies:
        for k in (
            (a.get("type"), a.get("cle"), a.get("annee", a.get("millesime")), a.get("edition")),
            (a.get("type"), a.get("cle"), a.get("annee", a.get("millesime")), None),
            (a.get("type"), a.get("cle"), a.get("apres"), a.get("edition")),
            (a.get("type"), a.get("cle"), a.get("apres"), None),
        ):
            if k in cles_ref:
                a["reconnu"] = cles_ref[k].get("pourquoi", True)
                vus.add(k)
                break
    return [k for k in cles_ref if k not in vus]


def ecrire(root, entites, points, etats, meta):
    out = os.path.join(root, "series", SERIE)
    os.makedirs(out, exist_ok=True)
    doc = {
        "serie": SERIE,
        "description": (
            "Recettes fiscales de l'État par grand impôt (synthèse) et par ligne budgétaire (4 chiffres), "
            "d'une édition des Voies et moyens tome I à l'autre (PLF 2006–2027). "
            "Recalculée à partir des enregistrements (lpa38 series) ; ne pas modifier à la main."
        ),
        "cle": (
            "recette:<slug> pour un agrégat de synthèse (renommages suivis) ; "
            "recette:ligne-<NNNN> pour une ligne budgétaire à 4 chiffres."
        ),
        "unite": "M€ (toutes les valeurs sont converties en millions d'euros ; `brut` et `unite_brut` conservent la forme imprimée).",
        "natures": {
            "realisation": "Exécution constatée de l'année N-2 (colonnes « Exécution » ou sous-sections « RETOUR SUR N-2 »).",
            "prevision": "Évaluations prévisionnelles : LFI N-1, LFR N-1, révisée N-1 et PLF N (distinguées par `reference`).",
        },
        "references": {
            "execution": "Exécution constatée (année N-2).",
            "lfi": "Évaluation initiale en loi de finances initiale (année N-1).",
            "lfi-lfr": "Évaluation LFI + LFR (année N-1, PLF 2021–2022).",
            "lfr": "Évaluation en loi de finances rectificative (année N-1).",
            "revise": "Évaluation révisée pour l'année N-1.",
            "plf": "Évaluation proposée au projet de loi de finances pour l'année N.",
        },
        "referentiel": REFERENTIEL,
        "etats_points": meta["etats_points"],
        "controles": meta["controles"],
        "editions": meta["editions"],
    }
    with open(os.path.join(out, "serie.json"), "w") as f:
        f.write(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    with open(os.path.join(out, "entites.jsonl"), "w") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in entites)
    with open(os.path.join(out, "points.jsonl"), "w") as f:
        f.writelines(json.dumps(p, ensure_ascii=False) + "\n" for p in points)
    with open(os.path.join(out, "etats.jsonl"), "w") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in etats)
    return out
