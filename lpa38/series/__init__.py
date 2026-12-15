"""Séries : des données suivies d'un document à l'autre, recalculées à partir des enregistrements.

Une série vit dans `series/<serie>/`, toujours sous la même forme (docs/format.md, section 9) :
- `serie.json` : métadonnées, preuves, contrôles, et `cles` (clé, intitulé courant, anciens intitulés) ;
- `entites.jsonl` : une ligne par entité suivie, avec ses `etats` (si la série en a) et tous ses `points` ;
- `entites.octets.json` : la plage d'octets de chaque ligne, d'où `entites/<clé>.json` (Worker, `lpa38 servir`) ;
- `points.parquet` : tous les points, pour l'analyse (SQL, DuckDB) ;
- `cles.md` et `resume.md` (avec leurs octets) : l'index des clés et chaque entité en bref, pour les agents
  (`series/vues.py`).

Un dossier n'a qu'un type de clé. Rien n'y est saisi à la main : `lpa38 series` réécrit tout à partir
de `corpus/` et des référentiels (`referentiels/entites/`).

Ce que font plusieurs constructeurs de la même façon est ici : lire un référentiel (`referentiel`, `liens`) et
reconnaître ses écarts (`reconnaitre`), vérifier les codes d'un point contre le catalogue des composants
(`composants`, `codes_inconnus`), les éditions des PAP et RAP (`editions_pap_rap`, `mission_de`,
`suivi_pap_rap`), la clé de l'observation d'un point (`cellule`), et les contrôles d'une édition à l'autre
(`ruptures_intitule`, `ecarts_facteur`).
"""
import difflib
import json
import os
import statistics
from collections import Counter, defaultdict

from ..parseur.texte import deux_montants_lus, norm_text, parse_nombre, slug  # noqa: F401 (réexportés pour les constructeurs de séries)

ENTITES = "entites.jsonl"
OCTETS = "entites.octets.json"  # {clé: [debut, fin]} : ce que lit le Worker
POINTS = "points.parquet"
ADRESSE = "entites/<clé encodée comme par encodeURIComponent>.json"  # servie, non stockée : la ligne de la clé

SEUIL_INTITULE = 0.5  # en deçà, deux intitulés d'une même clé ne se ressemblent plus
PAP_RAP = "pap-rap@2006"
NOMENCLATURE = os.path.join("referentiels", "entites", "nomenclature-budgetaire.json")
COMPOSANTS = os.path.join(os.path.dirname(__file__), "..", "..", "referentiels", "composants.json")
# Ce qui garde son vocabulaire imprimé : tout pour les indicateurs, l'unité des bénéficiaires d'une dépense fiscale.
SANS_CATALOGUE = {"indicateurs-performance": None, "depenses-fiscales": ("unite",)}
SERIES = (
    "depenses-fiscales",
    "depenses-fiscales-par-impot",
    "depenses-fiscales-par-mission",
    "depenses-fiscales-par-fiabilite",
    "depenses-fiscales-plus-couteuses",
    "indicateurs-performance",
    "credits-budgetaires",
    "recettes-fiscales",
    "emplois",
)
# Les chroniques : les lecteurs du schéma `montants` qui déclarent leur série (`series/chroniques.py`).
with open(os.path.join(os.path.dirname(__file__), "..", "..", "referentiels", "schemas", "montants.json")) as _f:
    SERIES += tuple(lc["nom"] for lc in json.load(_f)["lecteurs"] if "serie" in lc)


_COMPOSANTS = []


def composants():
    """Le catalogue des composants (`referentiels/composants.json`) : nom -> {role, type, sens, codes…}."""
    if not _COMPOSANTS:
        with open(COMPOSANTS) as f:
            _COMPOSANTS.append(json.load(f)["composants"])
    return _COMPOSANTS[0]


def mots():
    """Le libellé court de chaque code du catalogue (le code lui-même s'il n'en a pas)."""
    return {code: c.get("court", code) for comp in composants().values() for code, c in (comp.get("codes") or {}).items()}


def codes_inconnus(serie, points):
    """Une anomalie `code-inconnu` par champ et code d'un point absent de la liste de codes de son composant."""
    sans = SANS_CATALOGUE.get(serie, ())
    if sans is None:
        return []
    listes = {n: c["codes"] for n, c in composants().items() if c.get("codes") and n not in sans}
    vus = Counter((n, p[n]) for p in points for n in listes.keys() & p.keys() if p[n] is not None and p[n] not in listes[n])
    return [anomalie(serie, "code-inconnu", f"{n} = « {code} » ({k} point(s)) n'est pas dans referentiels/composants.json.",
                     champ=n, code=code, points=k) for (n, code), k in sorted(vus.items(), key=str)]


def anomalie(serie, type_, constat, **champs):
    """Forme commune d'une anomalie de série (`serie`, `type`, champs de localisation, `constat`)."""
    return {"serie": serie, "type": type_, **champs, "constat": constat}


def editions_collection(cat, doc_dir, collection, fichier, lire):
    """Les éditions construites d'une collection qui portent `fichier`, triées par millésime :
    [{id, millesime, …}] complété par `lire(entry, out)` (None écarte l'édition)."""
    eds = []
    for e in cat.values():
        if e.get("collection") != collection or not e.get("millesime"):
            continue
        out = doc_dir(e)
        if not os.path.exists(os.path.join(out, fichier)):
            continue
        lu = lire(e, out)
        if lu is not None:
            eds.append({"id": e["id"], "millesime": e["millesime"], **lu})
    return sorted(eds, key=lambda x: (x["millesime"], x["id"]))


def referentiel(root, chemin, listes=()):
    """Un référentiel écrit à la main (`referentiels/entites/…`), {} s'il n'existe pas ; chaque clé de `listes`
    y vaut au moins []."""
    p, ref = os.path.join(root, chemin), {}
    if os.path.exists(p):
        with open(p) as f:
            ref = json.load(f)
    for k in listes:
        ref.setdefault(k, [])
    return ref


def liens(paires):
    """La clé finale d'une clé : les liens `de` → `vers` de `paires` (renommages, migrations), suivis de proche
    en proche ; le dernier écrit l'emporte."""
    vers = {r["de"]: r["vers"] for r in paires}

    def resoudre(cle):
        vus = set()
        while cle in vers and cle not in vus:
            vus.add(cle)
            cle = vers[cle]
        return cle
    return resoudre


def reconnaitre(anomalies, ecarts, cles, candidates, marque=lambda e: True):
    """Marque `reconnu` (`marque(e)`) les anomalies qu'un écart du référentiel reconnaît : `cles(e)`, les clés
    d'un écart `e` de `ecarts` (`ecarts_reconnus`) ; `candidates(a)`, celles d'une anomalie, essayées dans
    l'ordre. Rend les clés d'écart qu'aucune anomalie n'a vues (à retirer du référentiel)."""
    par, vues = {}, set()
    for e in ecarts:
        for k in cles(e):
            par[k] = e
    for a in anomalies:
        k = next((k for k in candidates(a) if k in par), None)
        if k is not None:
            a["reconnu"] = marque(par[k])
            vues.add(k)
    return [k for k in par if k not in vues]


def cellule(t, i, j):
    """La clé de l'observation (i, j) du tableau `t` dans son édition (`docs/format.md`, section 7) : ce que le
    point d'une série tiré d'un schéma porte à côté de sa `source`."""
    return {"tableau": t["id"], "rangee": i, "colonne": j}


def editions_pap_rap(cat, doc_dir, lire):
    """Les éditions construites du parseur des PAP et RAP, dans l'ordre (millésime, PAP puis RAP, id) : {id,
    collection, millesime, document_type} et ce que `lire(édition, dossier)` en tire (None l'écarte)."""
    eds = []
    for entry in cat.values():
        if entry.get("parseur") != PAP_RAP:
            continue
        out = doc_dir(entry)
        if not os.path.exists(os.path.join(out, "tableaux.jsonl")):
            continue
        with open(os.path.join(out, "document.json")) as f:
            millesime = json.load(f)["millesime"]
        coll = entry.get("collection", "")
        ed = {"id": entry["id"], "collection": coll, "millesime": millesime,
              "document_type": "pap" if ("/pap-" in coll or "-pap-" in entry["id"]) else "rap"}
        lu = lire(ed, out)
        if lu is not None:
            eds.append({**ed, **lu})
    eds.sort(key=lambda e: (e["millesime"], 0 if e["document_type"] == "pap" else 1, e["id"]))
    return eds


def mission_de(r, millesime, cle_mission, programmes):
    """La clé de la mission d'une ligne des PAP et RAP : celle de son libellé (`cle_mission`), sinon celle que la
    nomenclature donne à son programme."""
    m = cle_mission(r["mission"], millesime) if r.get("mission") else None
    return m or (programmes.get(r.get("programme")) or {}).get("mission")


def suivi_pap_rap(e):
    """(éditions, intitulés) d'une entité suivie dans les PAP et RAP (`pap`, `rap` : ses millésimes ;
    `intitules` : {intitulé: millésimes})."""
    tous = sorted(e["pap"] | e["rap"] | e.get("plr", set()))
    return ({"premiere": tous[0], "derniere": tous[-1], "pap": sorted(e["pap"]), "rap": sorted(e["rap"]),
             **({"plr": sorted(e["plr"])} if e.get("plr") else {})},
            [{"intitule": k, "millesimes": sorted(v)} for k, v in e["intitules"].items()])


def etats_points(points):
    """Le décompte des points par `etat`, dans l'ordre des états."""
    return dict(sorted(Counter(p["etat"] for p in points).items()))


def similarite(a, b, norm=norm_text):
    """La ressemblance de deux intitulés, de 0 à 1, une fois `norm` appliquée (la typographie s'efface)."""
    return difflib.SequenceMatcher(None, norm(a or ""), norm(b or "")).ratio()


def ruptures_intitule(occs, norm=norm_text):
    """Les changements brusques d'intitulé d'une clé : [(a, b, similarité)] pour deux occurrences consécutives de
    `occs` ([(millésime, intitulé, …)], dans l'ordre) dont les intitulés, `norm` appliquée, diffèrent et se
    ressemblent à moins de `SEUIL_INTITULE`."""
    return [(a, b, s) for a, b in zip(occs, occs[1:]) if norm(a[1]) and norm(b[1]) and norm(a[1]) != norm(b[1])
            and (s := similarite(a[1], b[1], norm)) < SEUIL_INTITULE]


def ecarts_facteur(points, facteur=10, plancher=5):
    """Les années d'une clé dont les points chiffrés positifs s'écartent d'un facteur `facteur` ou plus, au-dessus
    de `plancher` : [(clé, année, points, isolés, rapport)]. Un point isolé s'écarte aussi, du même facteur, des
    autres points de l'année et des autres années de sa propre édition : la forme d'un chiffre mal lu ; sans
    point isolé, c'est l'édition qui révise toute son estimation."""
    groupes, par_edition = defaultdict(list), defaultdict(list)
    for p in points:
        if p["etat"] == "chiffre" and isinstance(p["valeur"], (int, float)) and p["valeur"] > 0:
            groupes[(p["cle"], p["annee"])].append(p)
            par_edition[(p["cle"], p["edition"])].append(p)
    out = []
    for (cle, a), ps in sorted(groupes.items()):
        vs = [p["valeur"] for p in ps]
        hi, lo = max(vs), min(vs)
        if len(ps) < 2 or not (hi >= plancher and hi / lo >= facteur):
            continue
        isoles = []
        for p in ps:
            v, med = p["valeur"], statistics.median([q["valeur"] for q in ps if q is not p])
            meme = [q["valeur"] for q in par_edition[(cle, p["edition"])] if q is not p]
            r2 = max(v, statistics.median(meme)) / min(v, statistics.median(meme)) if meme else 0
            if max(v, med) >= plancher and max(v, med) / min(v, med) >= facteur and r2 >= facteur:
                isoles.append(p)
        out.append((cle, a, ps, isoles, round(hi / lo, 1)))
    return out


def tableaux(doc_path, garder):
    """Les tableaux d'une édition que `garder` retient (par exemple ceux qu'un schéma de famille a lus, `famille`),
    dans l'ordre de `tableaux.jsonl`. Deux montants lus comme un seul nombre (`defauts`, « deux-montants » ;
    `deux_montants_lus`) y sont une cellule vide : aucun point n'en vient. Une autre cellule `deux-montants` reste
    lue : un montant coupé sur deux lignes (« 163 788 » / « 024 »), ou suivi d'une précision (« 1,46 actualisation
    7ème PCRD -2012 »), y est juste."""
    with open(os.path.join(doc_path, "tableaux.jsonl")) as f:
        tabs = [t for t in (json.loads(l) for l in f if l.strip()) if garder(t)]
    for t in tabs:
        for i, j, d in t.get("defauts", ()):
            raw = t["lignes"][i][j]
            if d == "deux-montants" and (deux_montants_lus(raw)
                    or t.get("valeurs") and t["valeurs"][i][j] is None and parse_nombre(raw) is not None):
                t["lignes"][i][j] = ""
    return tabs


def _rang(v):
    return (v is not None, v if v is not None else 0)


def ordre_point(p):
    """Ordre stable des points d'une entité : année, grandeur, nature, référence, édition."""
    return tuple(_rang(p.get(k)) for k in ("annee", "grandeur", "nature", "reference", "millesime", "edition"))


def _intitules(e):
    """(intitulé courant, anciens intitulés) d'une entité, quelle que soit la série."""
    for champ, liste in (("intitule", "intitules"), ("libelle", "libelles")):
        if f"{champ}_courant" in e:
            cour = e[f"{champ}_courant"]
            return cour, list(dict.fromkeys(x[champ] for x in e.get(liste) or () if x[champ] != cour))
    return None, []


META_DEFAUT = {
    "depenses-fiscales": {"domaine": "fiscalite", "unites": {"cout": "M€"}},
    "depenses-fiscales-par-impot": {"schema": "depenses-fiscales-par-impot", "domaine": "fiscalite"},
    "depenses-fiscales-par-mission": {"schema": "depenses-fiscales-par-mission", "domaine": "fiscalite"},
    "depenses-fiscales-par-fiabilite": {"schema": "depenses-fiscales-par-fiabilite", "domaine": "fiscalite"},
    "depenses-fiscales-plus-couteuses": {"schema": "depenses-fiscales-plus-couteuses", "domaine": "fiscalite"},
    "indicateurs-performance": {"schema": "indicateurs-performance", "domaine": "budget-de-l-etat"},
    "credits-budgetaires": {"schema": "credits-par-action", "domaine": "budget-de-l-etat", "unites": {"ae": "€", "cp": "€"}},
    "recettes-fiscales": {"schema": "recettes-fiscales", "domaine": "fiscalite", "unites": {"recette": "M€"}},
    "emplois": {"schema": "emplois-par-categorie", "domaine": "budget-de-l-etat",
                "unites": {"etpt": "ETPT", "entrees": "ETP", "sorties": "ETP", "schema-emplois": "ETP"}},
}


def ecrire(d, meta, entites, points, etats=None, liens=None):
    """Écrit la série dans `d`. Chaque ligne d'`entites.jsonl` est l'entité, puis ses `etats` (si `etats`
    est donné), ses `evaluations` (si `liens` est donné) et ses `points`, sans leur `cle` : la ligne la
    porte. Retire du dossier tout autre fichier. Rend `d`."""
    os.makedirs(d, exist_ok=True)
    par = {}
    for nom, lignes in (("etats", etats), ("evaluations", liens), ("points", points)):
        if lignes is not None:
            par[nom] = {}
            for x in lignes:
                par[nom].setdefault(x["cle"], []).append({k: v for k, v in x.items() if k != "cle"})
    cles = []
    for e in entites:
        cour, anciens = _intitules(e)
        cles.append({"cle": e["cle"], "intitule": cour, **({"anciens": anciens} if anciens else {})})
    meta = {**META_DEFAUT.get(meta.get("serie"), {}), **meta}
    meta.setdefault("etats_points", etats_points(points))
    if "unites" not in meta:
        par_g = defaultdict(set)
        for p in points:
            if p.get("grandeur") and p.get("unite"):
                par_g[p["grandeur"]].add(p["unite"])
        unites = {g: next(iter(us)) for g, us in sorted(par_g.items()) if len(us) == 1}
        if unites:
            meta["unites"] = unites
    tete = json.dumps({k: v for k, v in meta.items() if k != "cles"}, ensure_ascii=False, indent=1)
    with open(os.path.join(d, "serie.json"), "w") as f:  # une clé par ligne : la liste reste légère
        f.write(tete[:-2] + f',\n "adresse_entite": {json.dumps(ADRESSE, ensure_ascii=False)},\n "cles": [\n'
                + ",\n".join("  " + json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in cles)
                + "\n ]\n}\n")
    octets, pos = {}, 0
    with open(os.path.join(d, ENTITES), "wb") as f:
        for e in entites:
            ligne = {**e, **{nom: groupes.get(e["cle"], []) for nom, groupes in par.items()}}
            ligne["points"].sort(key=ordre_point)
            raw = (json.dumps(ligne, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
            f.write(raw)
            octets[e["cle"]] = [pos, pos + len(raw)]
            pos += len(raw)
    with open(os.path.join(d, OCTETS), "w") as f:
        json.dump(octets, f, ensure_ascii=False, separators=(",", ":"))
    _parquet(os.path.join(d, POINTS), points)
    from . import vues
    vues.ecrire(d, entites, par.get("points", {}))
    for fn in os.listdir(d):
        if fn not in ("serie.json", ENTITES, OCTETS, POINTS) + vues.FICHIERS:
            os.remove(os.path.join(d, fn))
    return d


def constructeurs():
    """Les modules constructeurs des séries principales, indexés par nom de série."""
    from . import chroniques, credits_budgetaires, depenses_fiscales, emplois, indicateurs_performance, recettes_fiscales
    return {
        emplois.SERIE: emplois,
        depenses_fiscales.SERIE: depenses_fiscales,
        indicateurs_performance.SERIE: indicateurs_performance,
        credits_budgetaires.SERIE: credits_budgetaires,
        recettes_fiscales.SERIE: recettes_fiscales,
        **chroniques.flux(),
    }


def ecarts_tableaux_doc(out_dir):
    """Ensemble des `tableau_id` d'un document ayant au moins un écart non reconnu dans `totaux-tableaux`
    ou `coherence-credits` (`controles.json`)."""
    p = os.path.join(out_dir, "controles.json")
    if not os.path.isfile(p):
        return set()
    with open(p) as f:
        ctrl = json.load(f)
    bad = {e["tableau"] for e in ctrl.get("totaux") or () if not e.get("reconnu") and e.get("tableau")}
    bad |= {e["id"] for e in ctrl.get("coherence-credits") or () if not e.get("reconnu") and e.get("id")}
    return bad


def tableaux_en_ecart(cat, doc_dir):
    """Ensemble `{(doc_id, tableau_id)}` des tableaux en écart non corrigé dans le corpus."""
    out = set()
    for doc_id, entry in cat.items():
        for tid in ecarts_tableaux_doc(doc_dir(entry)):
            out.add((doc_id, tid))
    return out


def marquer_non_verifies(points, ecarts):
    """Marque `non_verifie: True` tout point issu d'un tableau présent dans `ecarts` (`{(edition, tableau_id)}`).
    Rend le nombre de points marqués."""
    if not ecarts:
        return 0
    n = 0
    for p in points:
        ed = p.get("edition")
        tid = (p.get("cellule") or {}).get("tableau")
        if not tid and isinstance(p.get("source"), str) and "#" in p["source"]:
            tid = p["source"].split("#", 1)[1]
        if ed and tid and (ed, tid) in ecarts:
            p["non_verifie"] = True
            n += 1
    return n


def construire_toutes(root, cat, doc_dir, load_output, serie=None):
    """Recalcule toutes les séries dans `series/`, ou seulement `serie` (et son groupe pour les dépenses
    fiscales). Rend `(messages, anomalies)`."""
    if serie is not None and serie not in SERIES:
        raise ValueError(f"série inconnue : {serie} (connues : {', '.join(SERIES)})")
    from . import chroniques
    from . import credits_budgetaires as cb
    from . import depenses_fiscales as df
    from . import depenses_fiscales_ep as df_ep
    from . import indicateurs as ind
    from . import indicateurs_performance as ip
    from . import emplois as em
    from . import recettes_fiscales as rf

    messages, anomalies = [], []
    ecarts_tabs = tableaux_en_ecart(cat, doc_dir)
    iref = ind.charger_referentiel(root)
    cle_mission = ind.cle_mission(iref)
    if serie is None or serie in SERIES[:5]:
        eds = df.charger(cat, doc_dir, load_output)
        ref = referentiel(root, df.REFERENTIEL, df.LISTES)
        mesures, points, etats, anomalies = df.construire(eds, ref, cle_mission)
        anomalies += codes_inconnus(df.SERIE, points)
        marquer_non_verifies(points, ecarts_tabs)
        sans_objet = df.reconnaitre(anomalies, ref)
        for e in eds:
            e["path"] = doc_dir(cat[e["id"]])
        aggr = ind.construire(eds, points, iref)
        ind.lignes_impot_des_etats(etats, eds, iref, aggr["depenses-fiscales-par-impot"][0])
        eval_eds = df_ep.charger_evaluations(cat, doc_dir)
        evaluations = df_ep.lier_evaluations(mesures, etats, eval_eds)
        out = df.ecrire(root, eds, mesures, points, etats, evaluations, eval_eds)
        sans_preuve = [e["id"] for e in eds if e["nature_lue"] != "imprimee" and not e["preuve"]]
        messages.append(
            f"{os.path.relpath(out, root)} : {len(mesures)} mesure(s), {len(points)} point(s), "
            f"{len(etats)} état(s), {len(evaluations)} lien(s) d'évaluation ({len(eval_eds)} EP), {len(eds)} édition(s)"
        )
        if sans_preuve:
            messages.append("  nature sans preuve trouvée dans : " + ", ".join(sans_preuve))
        if sans_objet:
            messages.append("  écarts reconnus sans objet (à retirer du référentiel) : "
                            + ", ".join(" ".join(str(x) for x in k) for k in sans_objet))
        for nom_s, (ents, pts, an, meta) in aggr.items():
            marquer_non_verifies(pts, ecarts_tabs)
            an = an + codes_inconnus(nom_s, pts)
            d = ind.ecrire(root, nom_s, ents, pts, meta)
            ouv = Counter(a["type"] for a in an if not a.get("reconnu"))
            messages.append(
                f"{os.path.relpath(d, root)} : {len(ents)} entité(s), {len(pts)} point(s) ; anomalies : "
                + (", ".join(f"{k} {v}" for k, v in sorted(ouv.items())) or "aucune")
                + f" ; reconnues {sum(1 for a in an if a.get('reconnu'))}"
            )
            anomalies = anomalies + an
        isans = ind.sans_objet(iref)
        if isans:
            messages.append("  écarts reconnus sans objet (indicateurs, à retirer du référentiel) : "
                            + "; ".join(" ".join(str(x) for x in k if x) for k in isans))
    autres = [(ip, lambda e, r: ip.construire(e, r, nom, cle_mission)),
              (cb, lambda e, r: cb.construire(e, r, nom, cle_mission)),
              (rf, rf.construire),
              (em, lambda e, r: em.construire(e, r, root))]  # après les crédits : leurs missions
    autres += [(f, f.construire) for f in chroniques.flux().values()]
    autres = [(m, fn) for m, fn in autres if serie is None or serie == m.SERIE]
    if not autres:
        return messages, anomalies
    nom = referentiel(root, NOMENCLATURE, ("programmes",))
    for mod, construire in autres:
        s_eds = mod.charger(cat, doc_dir)
        if not s_eds:
            continue
        s_ref = referentiel(root, mod.REFERENTIEL, mod.LISTES)
        s_ents, s_pts, s_etats, s_an, s_meta = construire(s_eds, s_ref)
        s_an += codes_inconnus(mod.SERIE, s_pts)
        marquer_non_verifies(s_pts, ecarts_tabs)
        s_sans = mod.reconnaitre(s_an, s_ref)
        s_out = mod.ecrire(root, s_ents, s_pts, s_etats, s_meta)
        ouv = Counter(x["type"] for x in s_an if not x.get("reconnu") and x["type"] != "revision-forte")
        messages.append(
            f"{os.path.relpath(s_out, root)} : {len(s_ents)} entité(s), {len(s_pts)} point(s), "
            f"{len(s_etats)} état(s), {len(s_eds)} édition(s) ; anomalies : "
            + (", ".join(f"{k} {v}" for k, v in sorted(ouv.items())) or "aucune")
            + f" ; reconnues {sum(1 for x in s_an if x.get('reconnu'))}"
        )
        if s_sans:
            messages.append(f"  écarts reconnus sans objet ({mod.SERIE}) : "
                            + "; ".join(" ".join(str(x) for x in k if x) for k in s_sans))
        anomalies = anomalies + s_an
    ecrire_index(root)
    return messages, anomalies


def ecrire_index(root):
    """Écrit `series/index.json` : le catalogue machine de toutes les séries construites dans `series/`."""
    base = os.path.join(root, "series")
    if not os.path.isdir(base):
        return None
    noms = list(SERIES) + sorted(d for d in os.listdir(base) if d not in SERIES and os.path.isdir(os.path.join(base, d)))
    entrees = []
    for nom in noms:
        p = os.path.join(base, nom, "serie.json")
        if not os.path.isfile(p):
            continue
        with open(p) as f:
            s = json.load(f)
        entrees.append({
            "serie": s.get("serie", nom),
            "domaine": s.get("domaine"),
            "schema": s.get("schema"),
            "description": s.get("description"),
            "cle": s.get("cle"),
            "unites": s.get("unites"),
            "etats_points": s.get("etats_points"),
            "nb_cles": len(s.get("cles") or ()),
            "nb_editions": len(s.get("editions") or ()),
        })
    out = os.path.join(base, "index.json")
    with open(out, "w") as f:
        json.dump({"series": entrees}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return out


def _parquet(path, points):
    """Tous les points, une colonne par champ (dans l'ordre où ils apparaissent), typée par ses valeurs."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    cols, types = {}, []
    for n in dict.fromkeys(k for p in points for k in p):
        vals = [p.get(n) for p in points]
        vus = {type(v) for v in vals if v is not None}
        if vus <= {bool}:
            t = pa.bool_()
        elif vus <= {int}:
            t = pa.int64()
        elif vus <= {int, float}:
            t, vals = pa.float64(), [None if v is None else float(v) for v in vals]
        elif vus <= {str}:
            t = pa.string()
        elif vus <= {dict}:  # `cellule` : {tableau, rangee, colonne}, typés par leurs valeurs
            champs = {k: x for v in vals if v for k, x in v.items()}
            t = pa.struct([(k, pa.int64() if isinstance(x, int) else pa.string()) for k, x in champs.items()])
        else:
            raise ValueError(f"{path} : champ {n} de types mêlés {sorted(x.__name__ for x in vus)}")
        cols[n] = vals
        types.append((n, t))
    pq.write_table(pa.table(cols, schema=pa.schema(types)), path, compression="zstd")
