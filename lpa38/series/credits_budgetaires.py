"""Série `credits-budgetaires` : crédits budgétaires (AE et CP en €) par mission, programme et action,
d'une édition des PAP (prévision) et RAP (réalisation) à l'autre.

Générique pour toutes les collections utilisant le parseur `pap-rap@2006` (toutes missions, toutes
époques depuis 2006). Recalculée à partir des tableaux que le schéma `credits-par-action` a nommés
(`famille`, dans `tableaux.jsonl` de `corpus/`) et des référentiels `nomenclature-budgetaire.json` et
`correspondances-credits-budgetaires.json`. Quelle forme nourrit quel point : `lignes_credits`. Depuis 2023, les
données chiffrées des PLR (schéma `credits-par-titre`) y ajoutent, programme par programme, la LFI et la
consommation par titre (`lignes_plr`), et contrôlent les RAP (`ecart-plr`).

Écrite par `series.ecrire` dans `series/credits-budgetaires/` : `serie.json` (métadonnées, références,
éditions couvertes, synthèse des contrôles), et une ligne par mission, programme ou action suivi, avec ses
`etats` (un par édition : intitulé, niveau, mission, programme, action, source) et ses `points` (grandeur
`ae`/`cp`, année, nature `prevision`/`realisation`, référence, valeur en €, brut, édition, ancre PDF exacte
`doc-id#pXXX-tYYY`). Un point qui porte `titre` (T2, T3, T4, T5, T6, T7, hors-T2) est le détail par titre budgétaire,
lu dans la présentation du programme par action et titre ; sans `titre`, il vaut tous titres.

Clés (alignées sur `nomenclature-budgetaire.json`, `depenses-fiscales` et `indicateurs-performance`) :
- `mission:<slug>` (niveau `mission`) ;
- `programme:PNNN` (niveau `programme`) ;
- `action:PNNN-NN` (niveau `action`, suffixée `-<millésime>` si le code est réutilisé après une rupture déclarée dans `ruptures`).

Contrôles (`lpa38 series --anomalies`) :
- `somme-actions-programme` : somme des actions = montant du programme (par édition, année, grandeur, référence) ;
- `somme-programmes-mission` : somme des programmes = total de la mission (par édition, année, grandeur, référence) ;
- `point-double` : deux points aux mêmes coordonnées (clé, édition, grandeur, année, nature, référence, titre) ;
- `rupture-intitule` : changement brusque d'intitulé (similarité < 0,5) sur un même code programme ou action
  entre deux éditions consécutives, hors `changements_perimetre` déclarés ;
- `etat-autre` : valeur imprimée non reconnue ;
- `ecart-plr` : le PLR et le PAP ou RAP de la même année ne s'accordent pas sur un programme (`ecarts_plr`).
"""

import os
import re
from collections import Counter, defaultdict

from ..parseur.texte import norm_text, parse_nombre
from .. import schemas, series

SERIE = "credits-budgetaires"
SCHEMA = "credits-par-action"
SCHEMA_PLR = "credits-par-titre"  # les données chiffrées des lois relatives aux résultats (CSV, depuis 2023)
PLR = "plr/donnees-chiffrees"
ORDRE_TYPES = {"pap": 0, "rap": 1, "plr": 2}
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REFERENTIEL = "referentiels/entites/correspondances-credits-budgetaires.json"
LISTES = ("changements_perimetre", "ruptures", "ecarts_reconnus")  # du référentiel (`series.referentiel`)

_ANNOT_LIBELLE_RE = re.compile(
    r"\s*\((?:ancien|nouveau|supprim[ée]|libell[ée]\s+modifi[ée]|cr[ée][ée]e?)\)\s*",
    re.I,
)


def _norm_intitule(texte):
    sans_annot = _ANNOT_LIBELLE_RE.sub(" ", texte or "")
    return norm_text(sans_annot)


def charger(cat, doc_dir):
    """Toutes les éditions construites avec le parseur PAP/RAP dont le schéma `credits-par-action` a lu des
    crédits (`lignes`), puis celles des données chiffrées des PLR que le schéma `credits-par-titre` a lues
    (`lignes_plr`)."""
    schema = schemas.charger(SCHEMA, ROOT)

    def lire(ed, out):
        tabs = series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") == SCHEMA)
        lignes, titres = lignes_credits(tabs, ed["id"], ed["document_type"], schema["phases"])
        return {"lignes": lignes, "titres": titres, "unite": schema["unite"]} if lignes else None
    eds = series.editions_pap_rap(cat, doc_dir, lire)
    for entry in cat.values():
        out = doc_dir(entry)
        if entry.get("collection") != PLR or not os.path.exists(os.path.join(out, "tableaux.jsonl")):
            continue
        tabs = series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") == SCHEMA_PLR)
        lignes = lignes_plr(tabs, entry["id"], schema["phases"])
        if lignes:
            eds.append({"id": entry["id"], "collection": PLR, "millesime": entry["millesime"], "document_type": "plr",
                        "lignes": lignes, "titres": [], "unite": schema["unite"]})
    eds.sort(key=lambda e: (e["millesime"], ORDRE_TYPES[e["document_type"]], e["id"]))
    return eds


def lignes_plr(tabs, doc_id, phases):
    """Les crédits d'une loi relative aux résultats, lus dans ses données chiffrées (schéma `credits-par-titre`) :
    une ligne par programme et par état (AE, CP), ses montants titre par titre (T2, hors-T2), LFI et
    consommation. Le montant est arrondi à l'euro, comme aux RAP ; `brut` garde les centimes."""
    lignes = []
    for t in tabs:
        f = t["famille"]
        idx, entites = schemas.index(f), {}
        for i, d in f["rangees"]:
            if not re.fullmatch(r"P\d{3}", d.get("programme") or "") or d.get("titre") not in ("T2", "hors-T2"):
                continue
            e = entites.setdefault(d["programme"], {"d": d, "valeurs": []})
            for j, _ in f["colonnes"]:
                dims = schemas.dimensions(idx, i, j)
                if dims is None:
                    continue
                val, etat, brut = schemas.cellule(t, i, j)
                if etat == "vide":
                    continue
                e["valeurs"].append({"grandeur": dims["grandeur"], "annee": dims.get("exercice"),
                                     "nature": phases[dims["phase"]]["nature"], "reference": dims["reference"],
                                     "titre": d["titre"], "brut": brut, "etat": "chiffre" if val is not None else "autre",
                                     "valeur": None if val is None else round(val), "cellule": series.cellule(t, i, j)})
        lignes += [_ligne("programme", e["d"].get("mission"), prog, None,
                          re.sub(r"\s+-\s*\d{3}$", "", e["d"].get("intitule") or ""), e["valeurs"],
                          f"{doc_id}#{t['id']}") for prog, e in entites.items() if e["valeurs"]]
    return lignes


def montant(cell):
    """Un montant de crédits en euros : (int | None, etat, brut)."""
    brut = " ".join((cell or "").split())
    if not brut:
        return None, "vide", ""
    if brut in ("-", "–", "—"):
        return None, "sans-objet", brut
    if "," not in brut and not brut.startswith(("−", "–")):
        v = parse_nombre(brut, points=True)
        if v is not None:
            return int(v), "chiffre", brut
    return None, "autre", brut


def _ligne(niveau, mission, prog, action, intitule, valeurs, src):
    return {"niveau": niveau, "mission": mission, "programme": prog, "action": action, "intitule": intitule,
            "valeurs": valeurs, "source": src}


def _valeur(grandeur, annee, nature, reference, t, i, j, texte=None):
    """Le montant de la cellule (i, j) de `t` (ou `texte`, qui y est imprimé), ou None si elle est vide."""
    r = t["lignes"][i]
    val, etat, brut = montant((r[j] if j < len(r) else "") if texte is None else texte)
    return None if etat == "vide" else {"grandeur": grandeur, "annee": annee, "nature": nature,
                                        "reference": reference, "brut": brut, "valeur": val, "etat": etat,
                                        "cellule": series.cellule(t, i, j)}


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
                        t, i, j)
            if v:
                e["valeurs"].append(v)
    return [_ligne(niv, mission, prog, action.split("-")[-1] if action else None,
                   (mission or e["d"]["intitule"]) if niv == "mission" else e["d"]["intitule"], e["valeurs"], src)
            for (niv, prog, action), e in entites.items()]


def _lignes_titres(t, src, phases):
    """Le détail par titre budgétaire d'un tableau lu par action et titre (formes `action-et-titre` et
    `premier-euro`) : une ligne par action, et une pour le total du programme, ses montants titre par titre
    (`titre` : T2, T3, T4, T5, T6, T7, hors-T2). La colonne du total tous titres n'est pas lue : la récapitulation de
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
                        t, i, j)
            if v:
                e["valeurs"].append(dict(v, titre=dims["titre"]))
    return [_ligne(niv, f.get("mission"), prog, action.split("-")[-1] if action else None, e["d"]["intitule"],
                   e["valeurs"], src) for (niv, prog, action), e in entites.items() if e["valeurs"]]


def lignes_credits(tabs, doc_id, dtype, phases):
    """Les crédits d'une édition, une ligne par entité et par tableau : ceux de la récapitulation de la mission
    par programme et action (schéma `credits-par-action`, forme `programme-et-action`). Ce qu'elle n'imprime
    pas vient d'ailleurs : les actions d'un programme (forme `par-action`, PAP 2006), le total de la
    mission (au PAP, la récapitulation par programme et titre ; au RAP, les totaux de la récapitulation des crédits
    et des emplois par programme, forme `total-mission`). À part,
    le détail par titre budgétaire, que seule la présentation de chaque programme par action et titre imprime
    (`_lignes_titres`, forme `action-et-titre`) ; la justification au premier euro la redit (forme
    `premier-euro`, titre 2 et autres titres) : elle ne sert que pour une entité (action ou
    programme), une grandeur, un exercice et une référence qu'aucune présentation de l'édition n'imprime. Rend
    (lignes, lignes du détail par titre)."""
    recap = [t for t in tabs if t["famille"]["forme"] == "programme-et-action"]
    if not recap:
        return [], []
    lignes = [l for t in recap for l in _lignes_famille(t, f"{doc_id}#{t['id']}", phases)]
    progs = {l["programme"] for l in lignes if l["niveau"] == "programme"} \
        - {l["programme"] for l in lignes if l["niveau"] == "action"}
    if progs and dtype == "pap":
        vus = set()
        for t in tabs:
            if t["famille"]["forme"] != "par-action":
                continue
            ls = [l for l in _lignes_famille(t, f"{doc_id}#{t['id']}", phases)
                  if l["niveau"] == "action" and l["programme"] in progs and l["programme"] not in vus and l["valeurs"]]
            if ls:
                lignes += ls
                vus.add(ls[0]["programme"])
    if not any(l["niveau"] == "mission" for l in lignes):
        forme = "total-mission" if dtype == "rap" else "programme-et-titre"
        total = next((l for t in tabs if t["famille"]["forme"] == forme
                      for l in _lignes_famille(t, f"{doc_id}#{t['id']}", phases) if l["valeurs"]), None)
        if total is not None:
            lignes.append(total)
    titres = [l for t in tabs if t["famille"]["forme"] == "action-et-titre"
              for l in _lignes_titres(t, f"{doc_id}#{t['id']}", phases)]
    cle = lambda l, v: (l["niveau"], l["programme"], l["action"], v["grandeur"], v["annee"], v["reference"])
    imprime = {cle(l, v) for l in titres for v in l["valeurs"]}
    for t in tabs:
        if t["famille"]["forme"] != "premier-euro":
            continue
        for l in _lignes_titres(t, f"{doc_id}#{t['id']}", phases):
            l["valeurs"] = [v for v in l["valeurs"] if cle(l, v) not in imprime]
            if l["valeurs"]:
                titres.append(l)
    return [l for l in lignes if l["valeurs"]], titres


def _cle_record(r, m_cle, mil=None, ruptures=None):
    niv = r["niveau"]
    if niv == "mission":
        cle = m_cle or "mission:inconnue"
    elif niv == "programme":
        cle = f"programme:{r['programme']}"
    else:
        cle = f"action:{r['programme']}-{r['action']}"
    if ruptures and cle in ruptures and mil is not None:
        seuils = [m for m in ruptures[cle] if m <= mil]
        if seuils:
            return f"{cle}-{seuils[-1]}"
    return cle


def _sommes(type_, termes, total, imprimes, sommes, debut, cle, ed_id, mil):
    """Un contrôle de somme d'une édition : chaque montant imprimé (`imprimes` : {clé de groupe: (montant,
    source)}) et la somme de ses termes (`sommes` : {clé[debut:]: [somme, nombre]}), à une demi-unité par terme
    près (l'arrondi à l'euro des comptes exécutés en centimes). Rend (sommes comparées, anomalies)."""
    n, out = 0, []
    for k, (v, src) in sorted(imprimes.items()):
        if k[debut:] not in sommes:
            continue
        s, nb = sommes[k[debut:]]
        n += 1
        annee, grandeur, reference = k[-3:]
        diff = s - v
        if abs(diff) > max(1, 0.5 * nb):
            out.append({"serie": SERIE, "type": type_, "cle": cle(k), "edition": ed_id, "millesime": mil,
                        "annee": annee, "grandeur": grandeur, "reference": reference, "somme": s, "imprime": v,
                        "ecart": diff,
                        "constat": (f"{ed_id} {grandeur.upper()} {annee} ({reference}) : somme des {nb} {termes} "
                                    f"= {s:,} € vs {total} = {v:,} € (écart {diff:+,} €, {src}).").replace(",", " ")})
    return n, out


def construire(eds, ref, nomenclature, cle_mission):
    """Construit (entites, points, etats, anomalies, meta) pour la série credits-budgetaires."""
    prog_info = {p["code"]: p for p in nomenclature.get("programmes", [])}
    changements_decl = {
        (c.get("cle"), c.get("millesime")) for c in ref.get("changements_perimetre", [])
    }
    ruptures_decl = defaultdict(list)
    for c in ref.get("ruptures", []):
        if c.get("cle") and c.get("millesime") is not None:
            ruptures_decl[c["cle"]].append(c["millesime"])
    for ms in ruptures_decl.values():
        ms.sort()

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
            m_cle = series.mission_de(r, mil, cle_mission, prog_info)
            prog_code = r.get("programme")
            p_cle = f"programme:{prog_code}" if prog_code else None
            act_code = r.get("action")
            cle = _cle_record(r, m_cle, mil, ruptures_decl)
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

            if niv in ("programme", "action") and dtype != "plr":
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
                    "plr": set(),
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
                    "cellule": v["cellule"],
                }
                if v.get("titre"):
                    pt["titre"] = v["titre"]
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

                if v["etat"] != "chiffre" or v["valeur"] is None or v.get("titre"):
                    continue  # le détail par titre d'un PLR n'entre pas dans les sommes : `ecarts_plr` le compare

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

        # somme des actions = programme ; somme des programmes = mission
        n, an = _sommes("somme-actions-programme", "actions", "programme", prog_vals, act_sums, 1,
                        lambda k: f"programme:{k[1]}", ed_id, mil)
        n_verif_act += n
        anomalies += an
        n, an = _sommes("somme-programmes-mission", "programmes", "mission", mission_vals, prog_sums, 0,
                        lambda k: k[0] or "mission:inconnue", ed_id, mil)
        n_verif_mis += n
        anomalies += an

        for r in ed["titres"]:
            m_cle = series.mission_de(r, mil, cle_mission, prog_info)
            for v in r["valeurs"]:
                pts_titres.append({
                    "cle": _cle_record(r, m_cle, mil, ruptures_decl),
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
                    "cellule": v["cellule"],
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

    n_plr, an = ecarts_plr(points)
    anomalies += an

    # Contrôle 4 : ruptures d'intitulé sur un même code programme ou action
    ruptures_par_cle = defaultdict(list)
    for cle, occs in sorted(hist_intit.items()):
        # Garde un intitulé par millésime (de préférence PAP puis RAP) pour éviter le bruit intra-année
        par_mil = {}
        for mil, dtype, ed_id, intit, src in occs:
            if mil not in par_mil or dtype == "pap":
                par_mil[mil] = (intit, ed_id, src)
        for (m1, t1, ed1, _), (m2, t2, ed2, s2), sim in series.ruptures_intitule(
                [(m, *par_mil[m]) for m in sorted(par_mil)], _norm_intitule):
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
        editions, intitules = series.suivi_pap_rap(e)
        item = {
            "serie": SERIE,
            "cle": cle,
            "niveau": e["niveau"],
            "mission": e["mission"],
            "programme": e["programme"],
            "action": e["action"],
            "intitule_courant": e["intitule_courant"],
            "editions": editions,
            "intitules": intitules,
        }
        if cle in ruptures_par_cle:
            item["ruptures"] = ruptures_par_cle[cle]
        entites.append(item)

    meta = {
        "editions": meta_editions,
        "etats_points": series.etats_points(points),
        "controles": {
            "sommes_actions_verifiees": n_verif_act,
            "sommes_programmes_verifiees": n_verif_mis,
            "points_titres_sans_entite": n_titres_sans_entite,
            "points_doubles": n_doubles,
            "montants_plr_compares": n_plr,
        },
    }
    return entites, points, etats, anomalies, meta


def ecarts_plr(points):
    """Contrôle `ecart-plr` : les crédits d'un programme dans les données chiffrées du PLR (LFI et consommation,
    titre 2 et autres titres) et ceux que lisent les PAP et RAP pour la même année, à un euro par terme près
    (les PLR sont au centime). Seule l'édition de la même année se compare : un PAP ou un RAP suivant redit
    l'année au périmètre de la sienne. Un point par titre se compare au point du même titre ; un point tous titres, à la
    somme des deux titres du PLR. Une seule anomalie par programme, année, grandeur et référence. Rend (montants
    comparés, anomalies)."""
    plr = defaultdict(dict)
    for p in points:
        if p["document_type"] == "plr" and p["etat"] == "chiffre":
            plr[(p["cle"], p["annee"], p["grandeur"], p["reference"])][p["titre"]] = p
    vus, out, n = set(), [], 0
    for p in points:
        if p["document_type"] == "plr" or p["etat"] != "chiffre" or p["niveau"] != "programme" \
                or p["millesime"] != p["annee"]:
            continue
        k = (p["cle"], p["annee"], p["grandeur"], p["reference"])
        titres = plr.get(k)
        if not titres or k in vus:
            continue
        termes = [titres[p["titre"]]] if p.get("titre") in titres else \
            (list(titres.values()) if not p.get("titre") and len(titres) == 2 else [])
        if not termes:
            continue
        s = sum(t["valeur"] for t in termes)
        n += 1
        if abs(p["valeur"] - s) <= len(termes):
            continue
        vus.add(k)
        out.append({"serie": SERIE, "type": "ecart-plr", "cle": p["cle"], "edition": p["edition"],
                    "millesime": p["millesime"], "annee": p["annee"], "grandeur": p["grandeur"],
                    "reference": p["reference"], "titre": p.get("titre"), "imprime": p["valeur"], "plr": s,
                    "ecart": p["valeur"] - s,
                    "constat": (f"{p['grandeur'].upper()} {p['annee']} ({p['reference']}"
                                f"{', ' + p['titre'] if p.get('titre') else ''}) : {p['valeur']:,} € ({p['source']}) "
                                f"vs {s:,} € au PLR ({termes[0]['source']}), écart {p['valeur'] - s:+,} €.").replace(",", " ")})
    return n, out


def reconnaitre(anomalies, ref):
    """Marque `reconnu: True` les anomalies listées dans `ecarts_reconnus` (type, clé, millésime, édition,
    grandeur ; ou sans les deux derniers, ou sans le millésime) ; renvoie celles sans objet."""
    champs = ("type", "cle", "millesime", "edition", "grandeur")
    return series.reconnaitre(
        anomalies, ref["ecarts_reconnus"], lambda e: [tuple(e.get(k) for k in champs)],
        lambda a: [(a.get("type"), a.get("cle"), a.get("millesime"), a.get("edition"), a.get("grandeur")),
                   (a.get("type"), a.get("cle"), a.get("millesime"), None, None),
                   (a.get("type"), a.get("cle"), None, a.get("edition"), a.get("grandeur"))])


def ecrire(root, entites, points, etats, meta):
    d = os.path.join(root, "series", SERIE)
    doc = {
        "serie": SERIE,
        "description": "Crédits budgétaires (AE et CP en €) par mission, programme et action, prévu en PAP et exécuté en RAP.",
        "cle": "mission:<slug>, programme:PNNN ou action:PNNN-NN (suffixée -<millésime> en cas de rupture ; partagées avec nomenclature-budgetaire.json).",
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
            "T2": "Dépenses de personnel", "T3": "Dépenses de fonctionnement", "T4": "Charges de la dette de l'État",
            "T5": "Dépenses d'investissement",
            "T6": "Dépenses d'intervention", "T7": "Dépenses d'opérations financières",
            "hors-T2": "Autres titres (tous sauf le titre 2)",
        },
        "referentiel": REFERENTIEL,
        "nomenclature": series.NOMENCLATURE,
        "etats_points": meta["etats_points"],
        "controles": meta["controles"],
        "editions": meta["editions"],
    }
    return series.ecrire(d, doc, entites, points, etats)
