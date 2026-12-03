"""Série `credits-budgetaires` : crédits budgétaires (AE et CP en €) par mission, programme et action,
d'une édition des PAP (prévision) et RAP (réalisation) à l'autre.

Générique pour toutes les collections utilisant le parseur `pap-rap@2006` (toutes missions, toutes
époques depuis 2006). Recalculée à partir des enregistrements `credit-budgetaire` de `corpus/` et
des référentiels `nomenclature-budgetaire.json` et `correspondances-credits-budgetaires.json`.

Quatre fichiers dans `series/credits-budgetaires/` :
- `serie.json` : métadonnées, références, éditions couvertes et synthèse des contrôles ;
- `entites.jsonl` : une ligne par mission, programme ou action suivi ;
- `points.jsonl` : une ligne par point (clé, grandeur `ae`/`cp`, année, nature `prevision`/`realisation`,
  référence, valeur en €, brut, édition, ancre PDF exacte `doc-id#pXXX-tYYY`) ;
- `etats.jsonl` : une ligne par entité et par édition (intitulé, niveau, mission, programme, action, source).

Clés (alignées sur `nomenclature-budgetaire.json`, `depenses-fiscales` et `indicateurs-performance`) :
- `mission:<slug>` (niveau `mission`) ;
- `programme:PNNN` (niveau `programme`) ;
- `action:PNNN-NN` (niveau `action`).

Contrôles (`lpa38 series --anomalies`) :
- `somme-actions-programme` : somme des actions = montant du programme (par édition, année, grandeur, référence) ;
- `somme-programmes-mission` : somme des programmes = total de la mission (par édition, année, grandeur, référence) ;
- `rupture-intitule` : changement brusque d'intitulé (similarité < 0,5) sur un même code programme ou action
  entre deux éditions consécutives, hors `changements_perimetre` déclarés ;
- `etat-autre` : valeur imprimée non reconnue.
"""

import difflib
import json
import os
import re
from collections import Counter, defaultdict

from ..collection.vm_t2.coherence import _norm_text

SERIE = "credits-budgetaires"
PARSEUR = "pap-rap@2006"
TYPE_ENREGISTREMENT = "credit-budgetaire"
NOMENCLATURE = "referentiels/entites/nomenclature-budgetaire.json"
REFERENTIEL = "referentiels/entites/correspondances-credits-budgetaires.json"
SEUIL_SIM_INTITULE = 0.5

_ANNOT_LIBELLE_RE = re.compile(
    r"\s*\((?:ancien|nouveau|supprim[ée]|libell[ée]\s+modifi[ée]|cr[ée][ée]e?)\)\s*",
    re.I,
)


def _norm_intitule(texte):
    sans_annot = _ANNOT_LIBELLE_RE.sub(" ", texte or "")
    return _norm_text(sans_annot)


def charger_referentiel(root):
    p = os.path.join(root, REFERENTIEL)
    if not os.path.exists(p):
        return {"changements_perimetre": [], "ecarts_reconnus": []}
    with open(p) as f:
        ref = json.load(f)
    for k in ("changements_perimetre", "ecarts_reconnus"):
        ref.setdefault(k, [])
    return ref


def charger_nomenclature(root):
    p = os.path.join(root, NOMENCLATURE)
    if not os.path.exists(p):
        return {"programmes": []}
    with open(p) as f:
        return json.load(f)


def charger(cat, doc_dir):
    """Toutes les éditions construites avec le parseur PAP/RAP ayant des enregistrements `credit-budgetaire`."""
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
            records = [r for l in f if l.strip() and (r := json.loads(l)).get("type") == TYPE_ENREGISTREMENT]
        if not records:
            continue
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


def _cle_record(r, m_cle):
    niv = r["niveau"]
    if niv == "mission":
        return m_cle or "mission:inconnue"
    if niv == "programme":
        return f"programme:{r['programme']}"
    return f"action:{r['programme']}-{r['action']}"


def construire(eds, ref, nomenclature, cle_mission):
    """Construit (entites, points, etats, anomalies, meta) pour la série credits-budgetaires."""
    prog_info = {p["code"]: p for p in nomenclature.get("programmes", [])}
    changements_decl = {
        (c.get("cle"), c.get("millesime")) for c in ref.get("changements_perimetre", [])
    }

    entites_map = {}
    points = []
    etats = []
    meta_editions = []
    anomalies = []

    n_verif_act = 0
    n_verif_mis = 0

    # Pour le suivi des ruptures d'intitulé : cle -> [(millesime, dtype, edition, intitule, source)]
    hist_intit = defaultdict(list)

    for ed in eds:
        mil = ed["millesime"]
        dtype = ed["document_type"]
        ed_id = ed["id"]
        n_m = n_p = n_a = n_pts = 0

        # Accumulateurs pour les contrôles de somme au sein de l'édition
        # mission_vals[(m_cle, annee, grandeur, reference)] = (val, source)
        mission_vals = {}
        # prog_vals[(m_cle, p_code, annee, grandeur, reference)] = (val, source)
        prog_vals = {}
        # prog_sums[(m_cle, annee, grandeur, reference)] = [sum, count]
        prog_sums = defaultdict(lambda: [0, 0])
        # act_sums[(p_code, annee, grandeur, reference)] = [sum, count]
        act_sums = defaultdict(lambda: [0, 0])

        for r in ed["records"]:
            niv = r["niveau"]
            m_cle = cle_mission(r["mission"], mil) if r.get("mission") else None
            prog_code = r.get("programme")
            p_cle = f"programme:{prog_code}" if prog_code else None
            if not m_cle and prog_code and prog_code in prog_info:
                m_cle = prog_info[prog_code]["mission"]
            act_code = r.get("action")
            cle = _cle_record(r, m_cle)
            src = r["sources"]["tableau"]
            intit = r["intitule"]

            if niv == "mission":
                n_m += 1
            elif niv == "programme":
                n_p += 1
            else:
                n_a += 1

            etats.append({
                "cle": cle,
                "millesime": mil,
                "document_type": dtype,
                "edition": ed_id,
                "niveau": niv,
                "mission": m_cle,
                "programme": p_cle,
                "action": act_code,
                "intitule": intit,
                "unite": r.get("unite", "€"),
                "source": src,
            })

            if niv in ("programme", "action"):
                hist_intit[cle].append((mil, dtype, ed_id, intit, src))

            ent = entites_map.get(cle)
            if ent is None:
                ent = {
                    "serie": SERIE,
                    "cle": cle,
                    "niveau": niv,
                    "mission": m_cle,
                    "programme": p_cle,
                    "action": act_code,
                    "intitule_courant": intit,
                    "pap": set(),
                    "rap": set(),
                    "intitules": defaultdict(set),
                }
                entites_map[cle] = ent
            ent["mission"] = m_cle or ent["mission"]
            ent["intitule_courant"] = intit
            ent[dtype].add(mil)
            ent["intitules"][intit].add(mil)

            for v in r.get("valeurs", []):
                if v["etat"] == "vide":
                    continue
                pt = {
                    "cle": cle,
                    "niveau": niv,
                    "mission": m_cle,
                    "programme": p_cle,
                    "action": act_code,
                    "grandeur": v["grandeur"],
                    "annee": v["annee"],
                    "nature": v["nature"],
                    "reference": v["reference"],
                    "etat": v["etat"],
                    "valeur": v["valeur"],
                    "brut": v["brut"],
                    "unite": r.get("unite", "€"),
                    "document_type": dtype,
                    "edition": ed_id,
                    "millesime": mil,
                    "source": src,
                }
                points.append(pt)
                n_pts += 1

                if v["etat"] == "autre":
                    anomalies.append({
                        "serie": SERIE,
                        "type": "etat-autre",
                        "cle": cle,
                        "edition": ed_id,
                        "millesime": mil,
                        "annee": v["annee"],
                        "grandeur": v["grandeur"],
                        "constat": f"Cellule non interprétée « {v['brut']} » ({src}).",
                    })
                    continue

                if v["etat"] != "chiffre" or v["valeur"] is None:
                    continue

                val = v["valeur"]
                k_ag = (v["annee"], v["grandeur"], v["reference"])
                if niv == "mission":
                    mission_vals[(m_cle, *k_ag)] = (val, src)
                elif niv == "programme":
                    prog_vals[(m_cle, prog_code, *k_ag)] = (val, src)
                    prog_sums[(m_cle, *k_ag)][0] += val
                    prog_sums[(m_cle, *k_ag)][1] += 1
                elif niv == "action":
                    act_sums[(prog_code, *k_ag)][0] += val
                    act_sums[(prog_code, *k_ag)][1] += 1

        # Contrôle 1 : somme des actions = programme
        for (m_cle, prog_code, annee, grandeur, reference), (pv, psrc) in sorted(prog_vals.items()):
            ak = (prog_code, annee, grandeur, reference)
            if ak not in act_sums:
                continue
            asum, acnt = act_sums[ak]
            n_verif_act += 1
            tol = max(1, 0.5 * acnt)
            diff = asum - pv
            if abs(diff) > tol:
                anomalies.append({
                    "serie": SERIE,
                    "type": "somme-actions-programme",
                    "cle": f"programme:{prog_code}",
                    "edition": ed_id,
                    "millesime": mil,
                    "annee": annee,
                    "grandeur": grandeur,
                    "reference": reference,
                    "somme": asum,
                    "imprime": pv,
                    "ecart": diff,
                    "constat": (
                        f"{ed_id} {grandeur.upper()} {annee} ({reference}) : somme des {acnt} actions "
                        f"= {asum:,} € vs programme = {pv:,} € (écart {diff:+,} €, {psrc})."
                    ).replace(",", " "),
                })

        # Contrôle 2 : somme des programmes = mission
        for (m_cle, annee, grandeur, reference), (mv, msrc) in sorted(mission_vals.items()):
            pk = (m_cle, annee, grandeur, reference)
            if pk not in prog_sums:
                continue
            psum, pcnt = prog_sums[pk]
            n_verif_mis += 1
            tol = max(1, 0.5 * pcnt)
            diff = psum - mv
            if abs(diff) > tol:
                anomalies.append({
                    "serie": SERIE,
                    "type": "somme-programmes-mission",
                    "cle": m_cle or "mission:inconnue",
                    "edition": ed_id,
                    "millesime": mil,
                    "annee": annee,
                    "grandeur": grandeur,
                    "reference": reference,
                    "somme": psum,
                    "imprime": mv,
                    "ecart": diff,
                    "constat": (
                        f"{ed_id} {grandeur.upper()} {annee} ({reference}) : somme des {pcnt} programmes "
                        f"= {psum:,} € vs mission = {mv:,} € (écart {diff:+,} €, {msrc})."
                    ).replace(",", " "),
                })

        meta_editions.append({
            "id": ed_id,
            "collection": ed["collection"],
            "millesime": mil,
            "document_type": dtype,
            "missions": n_m,
            "programmes": n_p,
            "actions": n_a,
            "points": n_pts,
        })

    # Contrôle 3 : ruptures d'intitulé sur un même code programme ou action
    ruptures_par_cle = defaultdict(list)
    for cle, occs in sorted(hist_intit.items()):
        # Garde un intitulé par millésime (de préférence PAP puis RAP) pour éviter le bruit intra-année
        par_mil = {}
        for mil, dtype, ed_id, intit, src in occs:
            if mil not in par_mil or dtype == "pap":
                par_mil[mil] = (ed_id, intit, src)
        mils = sorted(par_mil)
        for m1, m2 in zip(mils, mils[1:]):
            ed1, t1, _ = par_mil[m1]
            ed2, t2, s2 = par_mil[m2]
            n1, n2 = _norm_intitule(t1), _norm_intitule(t2)
            if not n1 or not n2 or n1 == n2:
                continue
            sim = difflib.SequenceMatcher(None, n1, n2).ratio()
            if sim < SEUIL_SIM_INTITULE:
                ruptures_par_cle[cle].append({"de": m1, "a": m2, "avant": t1, "apres": t2, "similarite": round(sim, 2)})
                if (cle, m2) not in changements_decl:
                    anomalies.append({
                        "serie": SERIE,
                        "type": "rupture-intitule",
                        "cle": cle,
                        "avant": m1,
                        "apres": m2,
                        "millesime": m2,
                        "edition": ed2,
                        "similarite": round(sim, 2),
                        "constat": f"« {t1} » ({ed1}) → « {t2} » ({ed2}, {s2}) ; similarité {sim:.2f}.",
                    })

    # Finalisation des entités
    entites = []
    for cle in sorted(entites_map):
        e = entites_map[cle]
        tous_mil = sorted(e["pap"] | e["rap"])
        item = {
            "serie": SERIE,
            "cle": cle,
            "niveau": e["niveau"],
            "mission": e["mission"],
            "programme": e["programme"],
            "action": e["action"],
            "intitule_courant": e["intitule_courant"],
            "editions": {
                "premiere": tous_mil[0],
                "derniere": tous_mil[-1],
                "pap": sorted(e["pap"]),
                "rap": sorted(e["rap"]),
            },
            "intitules": [{"intitule": k, "millesimes": sorted(v)} for k, v in e["intitules"].items()],
        }
        if cle in ruptures_par_cle:
            item["ruptures"] = ruptures_par_cle[cle]
        entites.append(item)

    etats_pts = dict(sorted(Counter(p["etat"] for p in points).items()))
    meta = {
        "editions": meta_editions,
        "etats_points": etats_pts,
        "controles": {
            "sommes_actions_verifiees": n_verif_act,
            "sommes_programmes_verifiees": n_verif_mis,
        },
    }
    return entites, points, etats, anomalies, meta


def reconnaitre(anomalies, ref):
    """Marque `reconnu: True` les anomalies listées dans `ecarts_reconnus` ; renvoie celles sans objet."""
    cles_ref = {}
    for r in ref.get("ecarts_reconnus", []):
        k = (r.get("type"), r.get("cle"), r.get("millesime"), r.get("edition"), r.get("grandeur"))
        cles_ref[k] = False
    for a in anomalies:
        for cand in (
            (a.get("type"), a.get("cle"), a.get("millesime"), a.get("edition"), a.get("grandeur")),
            (a.get("type"), a.get("cle"), a.get("millesime"), None, None),
            (a.get("type"), a.get("cle"), None, a.get("edition"), a.get("grandeur")),
        ):
            if cand in cles_ref:
                a["reconnu"] = True
                cles_ref[cand] = True
                break
    return [k for k, vu in cles_ref.items() if not vu]


def ecrire(root, entites, points, etats, meta):
    d = os.path.join(root, "series", SERIE)
    os.makedirs(d, exist_ok=True)
    doc = {
        "serie": SERIE,
        "description": "Crédits budgétaires (AE et CP en €) par mission, programme et action, prévu en PAP et exécuté en RAP.",
        "cle": "mission:<slug>, programme:PNNN ou action:PNNN-NN (partagées avec nomenclature-budgetaire.json).",
        "unite": "€",
        "grandeurs": {
            "ae": "Autorisations d'engagement",
            "cp": "Crédits de paiement",
        },
        "references": {
            "plf": "Crédits demandés au PLF (PAP N, hors FdC et AdP)",
            "lfi": "Crédits ouverts en LFI N-1 rappelés au PAP N (hors FdC et AdP)",
            "lfi-yc-fdc": "Prévision LFI y.c. FdC et AdP rappelée au RAP (tableau par programme et action)",
            "prevision-rap": "Prévision totale en gestion (LFI + ouvertures/annulations y.c. FdC et AdP) au RAP (tableau par programme)",
            "execution": "Crédits consommés / exécutés constatés au RAP",
        },
        "referentiel": REFERENTIEL,
        "nomenclature": NOMENCLATURE,
        "etats_points": meta["etats_points"],
        "controles": meta["controles"],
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
