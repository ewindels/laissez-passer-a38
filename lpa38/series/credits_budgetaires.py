"""Série `credits-budgetaires` : crédits budgétaires (AE et CP en €) par mission, programme et action,
d'une édition des PAP (prévision) et RAP (réalisation) à l'autre.

Générique pour toutes les collections utilisant le parseur `pap-rap@2006` (toutes missions, toutes
époques depuis 2006). Recalculée à partir des tableaux que le schéma `credits-par-action` a nommés
(`famille`, dans `tableaux.jsonl` de `corpus/`) et des référentiels `nomenclature-budgetaire.json` et
`correspondances-credits-budgetaires.json`. Quelle forme nourrit quel point : `lignes_credits`.

Écrite par `series.ecrire` dans `series/credits-budgetaires/` : `serie.json` (métadonnées, références,
éditions couvertes, synthèse des contrôles), et une ligne par mission, programme ou action suivi, avec ses
`etats` (un par édition : intitulé, niveau, mission, programme, action, source) et ses `points` (grandeur
`ae`/`cp`, année, nature `prevision`/`realisation`, référence, valeur en €, brut, édition, ancre PDF exacte
`doc-id#pXXX-tYYY`). Un point qui porte `titre` (T2, T3, T5, T6, T7, hors-T2) est le détail par titre budgétaire,
lu dans la présentation du programme par action et titre ; sans `titre`, il vaut tous titres.

Clés (alignées sur `nomenclature-budgetaire.json`, `depenses-fiscales` et `indicateurs-performance`) :
- `mission:<slug>` (niveau `mission`) ;
- `programme:PNNN` (niveau `programme`) ;
- `action:PNNN-NN` (niveau `action`).

Contrôles (`lpa38 series --anomalies`) :
- `somme-actions-programme` : somme des actions = montant du programme (par édition, année, grandeur, référence) ;
- `somme-programmes-mission` : somme des programmes = total de la mission (par édition, année, grandeur, référence) ;
- `point-double` : deux points aux mêmes coordonnées (clé, édition, grandeur, année, nature, référence, titre) ;
- `rupture-intitule` : changement brusque d'intitulé (similarité < 0,5) sur un même code programme ou action
  entre deux éditions consécutives, hors `changements_perimetre` déclarés ;
- `etat-autre` : valeur imprimée non reconnue.
"""

import difflib
import json
import os
import re
from collections import Counter, defaultdict

from ..collection import pap_rap
from ..collection.vm_t2.coherence import _norm_text
from .. import schemas, series

SERIE = "credits-budgetaires"
PARSEUR = "pap-rap@2006"
SCHEMA = "credits-par-action"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOMENCLATURE = "referentiels/entites/nomenclature-budgetaire.json"
REFERENTIEL = "referentiels/entites/correspondances-credits-budgetaires.json"
SEUIL_SIM_INTITULE = 0.5
_INT_RE = re.compile(r"^([+-]?)\s*(\d{1,3}(?:[\s\u00a0\u202f]\d{3})*|\d+)$")
_POINTS_RE = re.compile(r"^([+-]?)\s*(\d{1,3}(?:\.\d{3})+)$")
_MONTANT_FIN_RE = re.compile(r"^(.*\S)\s+(\d{1,3}(?:\.\d{3})+|\d{1,3}(?:[\s\u00a0\u202f]\d{3})+)$")
_CODE_ACTION_RE = re.compile(r"^(\d{2})\s*(?:[–\-:]\s*|\s+)(.+)$")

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
    """Toutes les éditions construites avec le parseur PAP/RAP dont le schéma `credits-par-action` a lu des
    crédits (`lignes`)."""
    schema = schemas.charger(SCHEMA, ROOT)
    eds = []
    for entry in cat.values():
        if entry.get("parseur") != PARSEUR:
            continue
        out = doc_dir(entry)
        if not os.path.exists(os.path.join(out, "tableaux.jsonl")):
            continue
        with open(os.path.join(out, "document.json")) as f:
            meta = json.load(f)
        coll = entry.get("collection", "")
        dtype = "pap" if ("/pap-" in coll or "-pap-" in entry["id"]) else "rap"
        lignes, titres = lignes_credits(series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") in (None, SCHEMA), True),
                                entry["id"], dtype, schema["phases"])
        if not lignes:
            continue
        eds.append({
            "id": entry["id"],
            "collection": coll,
            "millesime": meta["millesime"],
            "document_type": dtype,
            "lignes": lignes,
            "titres": titres,
            "unite": schema["unite"],
        })
    eds.sort(key=lambda e: (e["millesime"], 0 if e["document_type"] == "pap" else 1, e["id"]))
    return eds


def montant(cell):
    """Un montant de crédits en euros : (int | None, etat, brut)."""
    brut = " ".join((cell or "").split())
    if not brut:
        return None, "vide", ""
    if brut in ("-", "–", "—"):
        return None, "sans-objet", brut
    m = _INT_RE.match(brut)
    if m:
        return int(m.group(1) + re.sub(r"[\s\u00a0\u202f]", "", m.group(2))), "chiffre", brut
    m = _POINTS_RE.match(brut)
    if m:
        return int(m.group(1) + m.group(2).replace(".", "")), "chiffre", brut
    return None, "autre", brut


def _ligne(niveau, mission, prog, action, intitule, valeurs, src):
    return {"niveau": niveau, "mission": mission, "programme": prog, "action": action, "intitule": intitule,
            "valeurs": valeurs, "source": src}


def _valeur(grandeur, annee, nature, reference, cell):
    val, etat, brut = montant(cell)
    return None if etat == "vide" else {"grandeur": grandeur, "annee": annee, "nature": nature,
                                        "reference": reference, "brut": brut, "valeur": val, "etat": etat}


def _lignes_famille(t, src, phases):
    """Les crédits (mission, programme, action) d'un tableau que le schéma a lu : une ligne par entité nommée
    dans ses rangées, ses montants dans les cellules de la famille, rangée par rangée. Les sous-actions ne sont
    pas retenues."""
    f = t["famille"]
    idx, mission, entites = schemas.index(f), f.get("mission"), {}
    for i, d in f["rangees"]:
        if d["niveau"] == "sous_action":
            continue
        e = entites.setdefault((d["niveau"], d.get("programme"), d.get("action")), {"d": d, "valeurs": []})
        for j, _ in f["colonnes"]:
            dims = schemas.dimensions(idx, i, j)
            if dims is None:
                continue
            v = _valeur(dims["grandeur"], dims.get("exercice"), phases[dims["phase"]]["nature"], dims["reference"],
                        t["lignes"][i][j] if j < len(t["lignes"][i]) else "")
            if v:
                e["valeurs"].append(v)
    return [_ligne(niv, mission, prog, action.split("-")[-1] if action else None,
                   (mission or e["d"]["intitule"]) if niv == "mission" else e["d"]["intitule"], e["valeurs"], src)
            for (niv, prog, action), e in entites.items()]


def _secours_actions(tabs, doc_id, mission, annee, progs):
    """Secours (PAP 2006) : les actions des programmes `progs`, absentes de la récapitulation, lues dans la
    première « Présentation par action des crédits demandés » de chaque programme. Ces tableaux sortent mal de
    l'extraction (en-tête fondu dans les libellés, montants hors de leur colonne) : aucun schéma ne les lit."""
    out, vus = [], set()
    for t, avant in tabs:
        titres = [" ".join(b.get("texte", "").split()) for b in avant if b["type"] == "titre"]
        prog = next((f"P{m.group(1)}" for x in reversed(titres) if (m := pap_rap.PROG_RE.match(x)) and len(x) < 200),
                    None)
        if prog not in progs or prog in vus or not titres \
                or "presentation par action des credits demandes" not in schemas.norm(titres[-1]):
            continue
        cols = [schemas.norm(c) for c in t.get("colonnes", [])]
        ae = next((i for i, h in enumerate(cols) if "autorisations" in h), None)
        cp = next((i for i, h in enumerate(cols) if "credits" in h or "paiement" in h), None)
        lib = next((i for i, h in enumerate(cols) if "action" in h), 0)
        if ae is None or cp is None:
            continue
        lu = False
        for row in t.get("lignes", []):
            m = _CODE_ACTION_RE.match(" ".join(row[lib].split()) if lib < len(row) else "")
            if not m:
                continue
            intitule, ae_cell = m.group(2).strip(), row[ae] if ae < len(row) else ""
            if ae == lib:  # l'en-tête des AE fondu dans celui des libellés : le montant finit le libellé
                m_fin = _MONTANT_FIN_RE.match(intitule)
                intitule, ae_cell = (m_fin.group(1).strip(), m_fin.group(2).strip()) if m_fin else (intitule, "")
            valeurs = [v for cell, g in ((ae_cell, "ae"), (row[cp] if cp < len(row) else "", "cp"))
                       if (v := _valeur(g, annee, "prevision", "plf", cell))]
            if valeurs:
                lu = True
                out.append(_ligne("action", mission, prog, m.group(1), intitule, valeurs, f"{doc_id}#{t['id']}"))
        if lu:
            vus.add(prog)
    return out


def _secours_total_rap(tabs, doc_id, mission, annee):
    """Secours (RAP) : le total de la mission, absent de la récapitulation par action, lu dans « Total
    Exécution » et « Total Prévision » de la récapitulation des crédits et des emplois par programme. Aucun
    schéma ne lit encore ce tableau."""
    ae = cp = None
    for t, avant in tabs:
        titres = [b for b in avant if b["type"] == "titre"]
        if not titres or "emplois par programme" not in schemas.norm(" ".join(titres[-1].get("texte", "").split())):
            continue
        cols = [schemas.norm(c) for c in t.get("colonnes", [])]
        a = next((i for i, h in enumerate(cols)
                  if "autorisations d'engagement" in h and "loi de reglement" not in h and "ecart" not in h), None)
        c = next((i for i, h in enumerate(cols) if "credits de paiement" in h), None)
        if a is not None and c is not None:
            ae, cp = a, c
        if ae is None or cp is None:
            continue
        valeurs = []
        for row in t.get("lignes", []):
            r0 = schemas.norm(" ".join(row[:2]))
            if re.match(r"^(?:total|totaux)\s+(?:d['’])?execution\b", r0):
                nature, ref = "realisation", "execution"
            elif re.match(r"^(?:total|totaux)\s+(?:de\s+)?prevision\b", r0):
                nature, ref = "prevision", "prevision-rap"
            else:
                continue
            valeurs += [v for ci, g in ((ae, "ae"), (cp, "cp"))
                        if (v := _valeur(g, annee, nature, ref, row[ci] if ci < len(row) else ""))]
        if valeurs:
            return _ligne("mission", mission, None, None, mission or "Mission", valeurs, f"{doc_id}#{t['id']}")
    return None


def _lignes_titres(t, src, phases):
    """Le détail par titre budgétaire d'un tableau lu par action et titre (formes `action-et-titre` et
    `premier-euro`) : une ligne par action, et une pour le total du programme, ses montants titre par titre
    (`titre` : T2, T3, T5, T6, T7, hors-T2). La colonne du total tous titres n'est pas lue : la récapitulation de
    la mission le donne déjà."""
    f = t["famille"]
    idx, entites = schemas.index(f), {}
    for i, d in f["rangees"]:
        if d["niveau"] not in ("action", "programme"):
            continue
        e = entites.setdefault((d["niveau"], d["programme"], d.get("action")), {"d": d, "valeurs": []})
        for j, _ in f["colonnes"]:
            dims = schemas.dimensions(idx, i, j)
            if dims is None or dims["titre"] == "total":
                continue
            v = _valeur(dims["grandeur"], dims.get("exercice"), phases[dims["phase"]]["nature"], dims["reference"],
                        t["lignes"][i][j] if j < len(t["lignes"][i]) else "")
            if v:
                e["valeurs"].append(dict(v, titre=dims["titre"]))
    return [_ligne(niv, f.get("mission"), prog, action.split("-")[-1] if action else None, e["d"]["intitule"],
                   e["valeurs"], src) for (niv, prog, action), e in entites.items() if e["valeurs"]]


def lignes_credits(tabs, doc_id, dtype, phases):
    """Les crédits d'une édition, une ligne par entité et par tableau : ceux de la récapitulation de la mission
    par programme et action (schéma `credits-par-action`, forme `programme-et-action`). Ce qu'elle n'imprime
    pas vient d'ailleurs : les actions d'un programme (secours PAP 2006), le total de la mission (au PAP, la
    récapitulation par programme et titre ; au RAP, celle des crédits et des emplois par programme). À part,
    le détail par titre budgétaire, que seule la présentation de chaque programme par action et titre imprime
    (`_lignes_titres`, forme `action-et-titre`) ; la justification au premier euro la redit (forme
    `premier-euro`, titre 2 et autres titres) : elle ne sert que pour une entité (action ou
    programme), une grandeur, un exercice et une référence qu'aucune présentation de l'édition n'imprime. Rend
    (lignes, lignes du détail par titre)."""
    lus = [(t, a) for t, a in tabs if t.get("famille")]
    recap = [t for t, _ in lus if t["famille"]["forme"] == "programme-et-action"]
    if not recap:
        return [], []
    mission = recap[0]["famille"].get("mission")
    annee = int(schemas.ANNEE.search(doc_id).group(1))
    lignes = [l for t in recap for l in _lignes_famille(t, f"{doc_id}#{t['id']}", phases)]
    progs = {l["programme"] for l in lignes if l["niveau"] == "programme"} \
        - {l["programme"] for l in lignes if l["niveau"] == "action"}
    if progs and dtype == "pap":
        lignes += _secours_actions(tabs, doc_id, mission, annee, progs)
    if not any(l["niveau"] == "mission" for l in lignes):
        total = None
        if dtype == "rap":
            total = _secours_total_rap(tabs, doc_id, mission, annee)
        else:
            total = next((l for t, _ in lus if t["famille"]["forme"] == "programme-et-titre"
                          for l in _lignes_famille(t, f"{doc_id}#{t['id']}", phases) if l["valeurs"]), None)
        if total is not None:
            lignes.append(total)
    titres = [l for t, _ in lus if t["famille"]["forme"] == "action-et-titre"
              for l in _lignes_titres(t, f"{doc_id}#{t['id']}", phases)]
    cle = lambda l, v: (l["niveau"], l["programme"], l["action"], v["grandeur"], v["annee"], v["reference"])
    imprime = {cle(l, v) for l in titres for v in l["valeurs"]}
    for t, _ in lus:
        if t["famille"]["forme"] != "premier-euro":
            continue
        for l in _lignes_titres(t, f"{doc_id}#{t['id']}", phases):
            l["valeurs"] = [v for v in l["valeurs"] if cle(l, v) not in imprime]
            if l["valeurs"]:
                titres.append(l)
    return [l for l in lignes if l["valeurs"]], titres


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
    pts_titres = []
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

        for r in ed["lignes"]:
            niv = r["niveau"]
            m_cle = cle_mission(r["mission"], mil) if r.get("mission") else None
            prog_code = r.get("programme")
            p_cle = f"programme:{prog_code}" if prog_code else None
            if not m_cle and prog_code and prog_code in prog_info:
                m_cle = prog_info[prog_code]["mission"]
            act_code = r.get("action")
            cle = _cle_record(r, m_cle)
            src = r["source"]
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
                "unite": ed["unite"],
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
                    "unite": ed["unite"],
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

        for r in ed["titres"]:
            m_cle = cle_mission(r["mission"], mil) if r.get("mission") else None
            if not m_cle and r["programme"] in prog_info:
                m_cle = prog_info[r["programme"]]["mission"]
            for v in r["valeurs"]:
                pts_titres.append({
                    "cle": _cle_record(r, m_cle),
                    "niveau": r["niveau"],
                    "mission": m_cle,
                    "programme": f"programme:{r['programme']}",
                    "action": r["action"],
                    "grandeur": v["grandeur"],
                    "annee": v["annee"],
                    "nature": v["nature"],
                    "reference": v["reference"],
                    "titre": v["titre"],
                    "etat": v["etat"],
                    "valeur": v["valeur"],
                    "brut": v["brut"],
                    "unite": ed["unite"],
                    "document_type": dtype,
                    "edition": ed_id,
                    "millesime": mil,
                    "source": r["source"],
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

    # le détail par titre ne s'ajoute qu'aux entités que la récapitulation suit : il ne crée ni entité ni état.
    suivis = [p for p in pts_titres if p["cle"] in entites_map]
    par_ed = Counter(p["edition"] for p in suivis)
    for m in meta_editions:
        m["points_titres"] = par_ed.get(m["id"], 0)
    points += suivis
    n_titres_sans_entite = len(pts_titres) - len(suivis)

    # Contrôle 3 : deux points aux mêmes coordonnées (une cellule lue deux fois, ou deux cellules pour un montant)
    memes = defaultdict(list)
    for p in points:
        k = (p["cle"], p["edition"], p["grandeur"], p["annee"], p["nature"], p["reference"], p.get("titre"))
        memes[k].append(p)
    n_doubles = 0
    for (cle, ed_id, grandeur, annee, _, reference, titre), pts in memes.items():
        if len(pts) < 2:
            continue
        n_doubles += 1
        anomalies.append({
            "serie": SERIE,
            "type": "point-double",
            "cle": cle,
            "edition": ed_id,
            "millesime": pts[0]["millesime"],
            "annee": annee,
            "grandeur": grandeur,
            "reference": reference,
            "titre": titre,
            "constat": f"{len(pts)} points pour {grandeur.upper()} {annee} ({reference}"
                       f"{', ' + titre if titre else ''}) : "
                       + ", ".join(f"{p['brut']} ({p['source']})" for p in pts) + ".",
        })

    # Contrôle 4 : ruptures d'intitulé sur un même code programme ou action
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
            "points_titres_sans_entite": n_titres_sans_entite,
            "points_doubles": n_doubles,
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
        "titres": {
            "sens": "Un point qui porte `titre` est le détail par titre budgétaire d'une action ou d'un programme, lu dans "
                    "la présentation du programme par action et titre ; un point sans `titre` vaut tous titres "
                    "(récapitulation de la mission). Ne pas additionner les deux.",
            "T2": "Dépenses de personnel", "T3": "Dépenses de fonctionnement", "T5": "Dépenses d'investissement",
            "T6": "Dépenses d'intervention", "T7": "Dépenses d'opérations financières",
            "hors-T2": "Autres titres (tous sauf le titre 2)",
        },
        "referentiel": REFERENTIEL,
        "nomenclature": NOMENCLATURE,
        "etats_points": meta["etats_points"],
        "controles": meta["controles"],
        "editions": meta["editions"],
    }
    return series.ecrire(d, doc, entites, points, etats)
