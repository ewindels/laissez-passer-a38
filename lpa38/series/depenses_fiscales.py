"""Série `depenses-fiscales` : le coût de chaque mesure, et son nombre de bénéficiaires, d'une édition des *Voies et moyens* tome II à l'autre.

Recalculée à partir des enregistrements (`corpus/plf/voies-et-moyens-t2/*/enregistrements.jsonl`) et du
référentiel `referentiels/entites/correspondances-depenses-fiscales.json`. Quatre fichiers :
- `serie.json` : ce que vaut chaque colonne de chiffrage, édition par édition, et la preuve dans le PDF ;
- `mesures.jsonl` : une ligne par mesure (clé, numéros, intitulés, éditions, trous, ruptures) ;
- `points.jsonl` : une ligne par point (clé, grandeur, année, nature, valeur, édition, source) ;
- `etats.jsonl` : une ligne par mesure et par édition (ses attributs, sous une forme commune).

**Un numéro n'est pas une identité.** Une mesure est une suite d'occurrences d'un numéro, d'une édition à
l'autre. La suite se coupe (rupture) quand, entre deux occurrences :
- les intitulés normalisés (`_norm_text`, la typographie seule s'efface) se ressemblent à moins de 50 % ;
- les références n'ont aucune `entite` commune ;
- et le numéro a sauté au moins une édition, ou l'année de création imprimée diffère.
Sans trou ni création différente, l'intitulé et les références peuvent changer ensemble pour une simple
recodification (TICPE en 2019, accises en 2023) : la suite continue, et le cas est listé à vérifier.
Le référentiel ajoute les ruptures qu'aucune règle ne voit, annule les fausses (`continuites`), et
relie les renumérotations (`renumerotations`), chacune avec sa source.

**Clé** : `df:<numéro courant>` (le dernier numéro de la mesure), suffixée du millésime où la mesure prend
ce numéro (`df:920301-2020`) si une autre mesure l'a porté avant elle.

**Nature d'un point.** Depuis le PLF 2020, la grille de chaque fiche imprime la nature. Avant, elle
n'imprime que les années ; la série applique la table `NATURES`, prouvée édition par édition (`serie.json`).
"""

import difflib
import json
import os
import re
import statistics
import unicodedata

from ..collection.vm_t2.coherence import _norm_text
from ..rapprochements import declassed_codes

SERIE = "depenses-fiscales"
COLLECTION = "plf/voies-et-moyens-t2"
COLLECTION_EP = "plf/evaluations-prealables"
REFERENTIEL = os.path.join("referentiels", "entites", "correspondances-depenses-fiscales.json")
SEUIL_INTITULE = 0.5
SEUIL_ARTICLE_PARTAGE = 5

# Ce que vaut une colonne quand la grille n'imprime pas la nature : (premier millésime, dernier,
# nature_lue, motif de la preuve dans le document, explication).
NATURES = [
    (2006, 2008, "en-tete", r"R[ée]sultat\b.*\bestim[ée]\b.*\bpour\b",
     "L'en-tête de colonnes imprime « Résultat estimé pour N-2 », puis « Évaluation » (PLF 2008 : "
     "« Chiffrage ») « pour N-1 » et « pour N »."),
    (2009, 2017, "interpretee", r"soit des r[ée]sultats constat[ée]s, soit des estimations",
     "L'en-tête n'imprime que les années ; le texte dit seulement « Les montants indiqués sont soit des "
     "résultats constatés, soit des estimations ». N-2 est lu comme une réalisation, par analogie avec les "
     "PLF 2006 à 2008 (en-tête) et 2018 à 2026 (texte, grille) : c'est une interprétation."),
    (2018, 2019, "texte", r"montant d[ée]finitif",
     "L'en-tête n'imprime que les années ; les chiffres-clés disent du total de l'année N-2 qu'il est "
     "le « montant définitif »."),
]
NATURE_PAR_RANG = {-2: "realisation", -1: "prevision", 0: "prevision"}

# L'année du nombre de bénéficiaires : (premier millésime, dernier, annee_lue, motif de la preuve, explication).
BENEFICIAIRES = [
    (2006, 2008, "non-imprimee", r"^Nombre de b[ée]n[ée]ficiaires\W*$",
     "Le libellé « Nombre de bénéficiaires » n'imprime pas d'année, et le texte ne la dit pas : `annee` vaut "
     "null. La catégorie (ménages, entreprises) est imprimée dans un champ à part, « Bénéficiaires »."),
    (2009, 2019, "libelle", r"B[ée]n[ée]ficiaires (?:19|20)\d\d",
     "Le libellé du champ imprime l'année (« Bénéficiaires 2017 : ») : toujours N-2."),
    (2020, 9999, "texte", r"premi[èe]re ann[ée]e chiffr[ée]e",
     "Le libellé n'imprime pas l'année ; la méthodologie dit « Ce nombre concerne la dépense fiscale pour la "
     "première année chiffrée », c'est-à-dire N-2."),
]


def regime_beneficiaires(millesime):
    return next((lue, motif, pourquoi) for a, z, lue, motif, pourquoi in BENEFICIAIRES if a <= millesime <= z)


def categorie(unite):
    """Catégorie de bénéficiaires, sans typographie : « Entreprises, Ménages » → entreprises-et-menages."""
    if not unite:
        return None
    t = "".join(c for c in unicodedata.normalize("NFD", unite) if not unicodedata.combining(c)).lower()
    t = re.sub(r"\s*(?:,|\bet\b)\s*", " et ", t.replace("\xa0", " "))
    return re.sub(r"\W+", "-", t).strip("-") or None


def point_beneficiaires(r, m, lue):
    """(annee, etat, valeur, brut, unite) du nombre de bénéficiaires d'une fiche, ou None sans champ."""
    if "nombre_beneficiaires" in r or m <= 2008:  # PLF 2006 à 2008 : deux champs, nombre et catégorie
        nb = r.get("nombre_beneficiaires")
        cat = (r.get("beneficiaires") or {}).get("brut") or None
        if nb is None:
            return None, "absent", None, None, cat
        brut, valeur = nb.get("brut"), nb.get("nombre")
        unite = cat
    else:
        b = r.get("beneficiaires")
        if b is None:
            return None
        brut, valeur, unite = b.get("brut"), b.get("nombre"), b.get("unite")
        if valeur is None and brut:
            # « (nombre non déterminé) entreprises » : la catégorie suit la mention
            mc = re.fullmatch(r"\(?\s*(?:nombre\s+)?non\s+d[ée]termin[ée]\s*\)?\s*(.*)", brut, re.I)
            unite = (mc.group(1) if mc else brut) or None
    annee = r.get("beneficiaires", {}).get("annee") if lue == "libelle" else None
    if lue == "texte":
        annee = m - 2
    if valeur is not None:
        etat = "chiffre"
    elif not (brut or "").strip():
        etat = "vide"
    elif re.search(r"(?i)^\(?\s*(?:nd|(?:nombre\s+)?non\s+d[ée]termin[ée])\b", brut):
        etat = "non-determine"
    elif re.fullmatch(r"(?i)[^\d]+", brut):
        etat = "sans-nombre"
    else:
        etat = "autre"
    return annee, etat, valeur, brut, unite


def regime(millesime):
    for a, z, lue, motif, pourquoi in NATURES:
        if a <= millesime <= z:
            return lue, motif, pourquoi
    return "imprimee", None, "La grille de chaque fiche imprime la nature de chaque année."


def _preuve(doc_id, blocks, motif):
    if not motif:
        return None
    rx = re.compile(motif, re.I)
    for b in blocks:
        textes = [b.get("texte") or ""] + [c.get("libelle") or "" for c in b.get("champs") or []]
        if any(rx.search(t) for t in textes):
            return f"{doc_id}#{b['id']}"
    return None


def _refs(r):
    return {x["entite"] for x in r.get("references") or [] if x.get("entite")}


def _creation(r):
    c = r.get("creation")
    return c if isinstance(c, int) else None


def _sim(a, b):
    return difflib.SequenceMatcher(None, _norm_text(a.get("intitule") or ""),
                                   _norm_text(b.get("intitule") or "")).ratio()


def diverge(a, b):
    """Intitulé normalisé et références divergent tous les deux."""
    return _sim(a, b) < SEUIL_INTITULE and not (_refs(a) & _refs(b))


def rupture_regle(a, ma, b, mb, millesimes):
    """La règle de rupture entre deux occurrences d'un même numéro (a en ma, b en mb)."""
    if not diverge(a, b):
        return None
    trou = any(ma < m < mb for m in millesimes)
    ca, cb = _creation(a), _creation(b)
    if trou:
        return "intitulé et références divergent, après un trou"
    if ca and cb and ca != cb:
        return f"intitulé et références divergent, création {ca} puis {cb}"
    return None


FIABILITE = {"bon": "bonne", "tres-bon": "tres-bonne"}  # PLF 2006 à 2008 : au masculin


# L'annexe des PLF 2009 à 2019 : « Chiffrages des mesures considérées comme des modalités de calcul de l'impôt »
MODALITES = re.compile(r"(?i)^chiffrages? des mesures consid[ée]r[ée]es comme des modalit[ée]s")


def modalite(r):
    """La fiche est celle d'une modalité de calcul de l'impôt (annexe des PLF 2009 à 2019), pas d'une dépense
    fiscale. Ailleurs, les modalités ne sont pas des fiches (tableaux en 2006 à 2008, table de correspondance
    depuis 2020)."""
    return bool(MODALITES.match((r.get("rubriques") or [""])[0]))


def _rubrique(r):
    if modalite(r):
        return None  # l'annexe n'imprime que la sous-rubrique (« PLUS-VALUES DES PARTICULIERS »), pas l'impôt
    return next((x for x in r.get("rubriques") or [] if not re.match(r"(?i)d[ée]penses fiscales", x)), None)


def _fin(v):
    """Fin du fait générateur ou de l'incidence budgétaire : {annee, bornee} (et `brut` s'il n'est pas lu)."""
    if v is None:
        return None
    if isinstance(v, int):
        return {"annee": v, "bornee": True}
    brut = (v.get("brut") or "").strip()
    if re.search(r"(?i)\bnon[- ]born[ée]e?\b", brut):
        return {"annee": None, "bornee": False}
    return {"annee": None, "bornee": None, "brut": brut}


def _annee(v):
    return v if isinstance(v, int) else None


def _mission(x, cle_mission, m):
    if not x or not x.get("mission"):
        return None
    out = {"cle": cle_mission(x["mission"], m) if cle_mission else None, "libelle": x["mission"],
           "programme": x.get("programme"), "intitule_programme": x.get("intitule_programme")}
    return out


def _changement_methode(r, m):
    """Signalé depuis le PLF 2008 : « Oui » / « Non » (2008), le libellé seul (2009 à 2019), « x » (depuis 2020).
    Une fiche qui ne l'imprime pas n'a pas changé de méthode."""
    if m < 2008:
        return None
    c = r.get("changement_methode")
    if c is None:
        return False
    brut = (c.get("brut") or "").strip().lower()
    if m == 2008:
        return {"oui": True, "non": False}.get(brut)
    return True if brut in ("", "x") else None


def etat(r, m, ed, cle, cle_mission=None):
    """L'état d'une mesure dans une édition : ses attributs imprimés, sous une forme commune."""
    fin = r.get("finalite") or r.get("objectif")
    ms = (r.get("missions_subsidiaires") or {}).get("missions") or []
    return {
        "cle": cle, "millesime": m, "edition": ed, "numero": r["numero"],
        "perimetre": "modalite-calcul" if modalite(r) else "depense-fiscale",
        "intitule": r.get("intitule"),
        "impot": {"cle": None, "libelle": _rubrique(r)} if _rubrique(r) else None,  # cle : `indicateurs`
        "rubriques": r.get("rubriques") or [],
        "finalite": ({"texte": fin, "libelle": "finalite" if r.get("finalite") else "objectif"} if fin else None),
        "mission": _mission(r.get("mission_programme"), cle_mission, m),
        "missions_subsidiaires": [_mission(x, cle_mission, m) for x in ms],
        "fiabilite": FIABILITE.get(r.get("fiabilite"), r.get("fiabilite")),
        "methode_chiffrage": r.get("methode_chiffrage"),
        "changement_methode": _changement_methode(r, m),
        "norme_reference": r.get("norme_reference"),
        "creation": _annee(r.get("creation")),
        "derniere_modification": _annee(r.get("derniere_modification")),
        "fin_fait_generateur": _fin(r.get("fin_fait_generateur")),
        "fin_incidence_budgetaire": _fin(r.get("fin_incidence_budgetaire")),
        "references": [{k: x.get(k) for k in ("entite", "texte", "article")} for x in r.get("references") or []],
        "categorie_beneficiaires": None,  # rempli plus bas, depuis le point `beneficiaires`
        "observations": r.get("observations") or None,
        "source": (r.get("sources") or {}).get("titre"),
    }


def charger_referentiel(root):
    path = os.path.join(root, REFERENTIEL)
    if not os.path.exists(path):
        return {"renumerotations": [], "ruptures": [], "continuites": [], "fusions": [], "scissions": [],
                "ecarts_reconnus": []}
    with open(path) as f:
        ref = json.load(f)
    for k in ("renumerotations", "ruptures", "continuites", "fusions", "scissions", "ecarts_reconnus"):
        ref.setdefault(k, [])
    return ref


def charger(cat, doc_dir, load_output):
    """Les éditions de la collection construites, dans l'ordre : {id, millesime, records, declassees, preuve}."""
    eds = []
    for e in cat.values():
        if e.get("collection") != COLLECTION or not e.get("millesime"):
            continue
        if not os.path.exists(os.path.join(doc_dir(e), "enregistrements.jsonl")):
            continue
        blocks, records = load_output(e)
        lue, motif, _ = regime(e["millesime"])
        blue, bmotif, _ = regime_beneficiaires(e["millesime"])
        eds.append({"id": e["id"], "millesime": e["millesime"], "records": records,
                    "declassees": declassed_codes(blocks), "nature_lue": lue,
                    "preuve": _preuve(e["id"], blocks, motif),
                    "beneficiaires_lue": blue, "preuve_beneficiaires": _preuve(e["id"], blocks, bmotif)})
    return sorted(eds, key=lambda x: x["millesime"])


def construire(eds, ref, cle_mission=None):
    """(mesures, points, etats, anomalies). Une mesure : liste ordonnée d'occurrences (millesime, édition,
    fiche). `cle_mission(libellé, millésime)` : la clé de la mission dans `depenses-fiscales-par-mission` ; la
    clé de l'impôt est remplie après la série par impôt (`indicateurs.lignes_impot_des_etats`)."""
    millesimes = [e["millesime"] for e in eds]
    by_m = {e["millesime"]: e for e in eds}
    anomalies = []

    occ = {}
    for e in eds:
        seen = set()
        for r in e["records"]:
            n = r.get("numero")
            if not n:
                continue
            if n in seen:
                anomalies.append({"type": "doublon", "numero": n, "edition": e["id"],
                                  "constat": "deux fiches sous le même numéro dans l'édition"})
                continue
            seen.add(n)
            occ.setdefault(n, []).append((e["millesime"], e["id"], r))

    forcees = {(x["numero"], x["avant"], x["apres"]): x for x in ref["ruptures"]}
    annulees = {(x["numero"], x["avant"], x["apres"]): x for x in ref["continuites"]}

    # 1. Segments : les occurrences d'un numéro, coupées aux ruptures.
    segments = []  # {"occ": [...], "ruptures": [...]}
    for n, lst in sorted(occ.items()):
        cur = {"occ": [lst[0]], "ruptures": []}
        for (ma, _, a), (mb, idb, b) in zip(lst, lst[1:]):
            k = (n, ma, mb)
            motif = rupture_regle(a, ma, b, mb, millesimes)
            coupe, origine = False, None
            if k in forcees:
                coupe, origine, motif = True, "referentiel", forcees[k]["pourquoi"]
            elif motif and k not in annulees:
                coupe, origine = True, "regle"
            elif motif:
                anomalies.append({"type": "rupture-annulee", "numero": n, "avant": ma, "apres": mb,
                                  "constat": f"règle « {motif} », annulée par le référentiel"})
            elif diverge(a, b) and k not in annulees and not (_creation(a) and _creation(a) == _creation(b)):
                # même année de création imprimée des deux côtés : la même mesure, réécrite (recodification)
                anomalies.append({"type": "rupture-a-verifier", "numero": n, "avant": ma, "apres": mb,
                                  "sim": round(_sim(a, b), 2),
                                  "constat": f"« {a.get('intitule', '')[:70]} » puis « {b.get('intitule', '')[:70]} »"})
            if coupe:
                segments.append(cur)
                cur = {"occ": [], "ruptures": [{"millesime": mb, "numero": n, "origine": origine,
                                                 "pourquoi": motif}]}
                if origine == "regle":
                    anomalies.append({"type": "rupture-regle", "numero": n, "avant": ma, "apres": mb,
                                      "constat": f"{motif} : « {a.get('intitule', '')[:60]} » puis "
                                                 f"« {b.get('intitule', '')[:60]} »"})
            cur["occ"].append((mb, idb, b))
        segments.append(cur)

    # 2. Renumérotations : le segment du nouveau numéro, qui commence à `millesime`, prolonge celui de
    #    l'ancien, qui finit avant.
    def find(num, pred, pos):
        c = [s for s in segments if s["occ"] and s["occ"][pos][2]["numero"] == num and pred(s)]
        return c[-1] if c else None

    for x in sorted(ref["renumerotations"], key=lambda x: x["millesime"]):
        old = find(x["ancien"], lambda s: s["occ"][-1][0] < x["millesime"], -1)
        new = find(x["nouveau"], lambda s: s["occ"][0][0] == x["millesime"], 0)
        if not old or not new:
            anomalies.append({"type": "referentiel-introuvable", "numero": x["nouveau"],
                              "constat": f"renumérotation {x['ancien']} → {x['nouveau']} en {x['millesime']} : "
                                         "segment introuvable"})
            continue
        old["occ"] += new["occ"]
        old["ruptures"] += new["ruptures"]
        old.setdefault("renumerotations", []).append(x)
        new["occ"] = []
    segments = [s for s in segments if s["occ"]]

    # 3. Clés.
    def first_use(s, n):
        return next(m for m, _, r in s["occ"] if r["numero"] == n)

    users = {}
    for s in segments:
        for n in {r["numero"] for _, _, r in s["occ"]}:
            users.setdefault(n, []).append(s)
    for s in segments:
        n = s["occ"][-1][2]["numero"]
        fu = first_use(s, n)
        before = any(first_use(o, n) < fu for o in users[n] if o is not s)
        s["cle"] = f"df:{n}" + (f"-{fu}" if before else "")

    # 4. Mesures et points.
    mesures, points, etats = [], [], []
    for s in sorted(segments, key=lambda s: s["cle"]):
        cle, o = s["cle"], s["occ"]
        presentes = [m for m, _, _ in o]
        trous = []
        for m in millesimes:
            if presentes[0] < m < presentes[-1] and m not in presentes:
                num = next(r["numero"] for mm, _, r in reversed(o) if mm < m)
                dec = num in by_m[m]["declassees"]
                trous.append({"millesime": m, "declassee": dec})
                if not dec:
                    anomalies.append({"type": "trou", "cle": cle, "numero": num, "millesime": m,
                                      "constat": f"absente de {by_m[m]['id']}, présente avant et après"})
        numeros = []
        for m, _, r in o:
            if numeros and numeros[-1]["numero"] == r["numero"]:
                numeros[-1]["a"] = m
            else:
                numeros.append({"numero": r["numero"], "de": m, "a": m})
        groupes = {}
        for m, _, r in o:
            k = _norm_text(r.get("intitule") or "")
            g = groupes.setdefault(k, {"intitule": r.get("intitule"), "editions": []})
            g["intitule"] = r.get("intitule")
            g["editions"].append(m)
        last = o[-1][2]
        rub = next((_rubrique(r) for _, _, r in reversed(o) if not modalite(r)), None)
        modalites = [mm for mm, _, r in o if modalite(r)]
        mesure = {"serie": SERIE, "cle": cle,
                  "intitule_courant": last.get("intitule"),
                  "rubrique": rub,
                  "numeros": numeros,
                  "anciens_numeros": sorted({x["numero"] for x in numeros} - {last["numero"]}),
                  "editions": {"premiere": presentes[0], "derniere": presentes[-1],
                               "presentes": presentes, "trous": trous},
                  "intitules": sorted(groupes.values(), key=lambda g: g["editions"][0])}
        if modalites:
            mesure["modalite_calcul"] = modalites  # éditions où la fiche est dans l'annexe des modalités de calcul
        if s["ruptures"]:
            mesure["ruptures"] = s["ruptures"]
        if s.get("renumerotations"):
            mesure["renumerotations"] = [{k: x[k] for k in ("ancien", "nouveau", "millesime", "source", "pourquoi")
                                          if k in x} for x in s["renumerotations"]]
        nums = {x["numero"] for x in numeros}
        for x in ref["fusions"]:
            if x["absorbee"] in nums and presentes[-1] < x["millesime"]:
                mesure.setdefault("fusions", []).append(dict(_annot(x), role="absorbee"))
            elif x["dans"] in nums and presentes[0] < x["millesime"] <= presentes[-1]:
                mesure.setdefault("fusions", []).append(dict(_annot(x), role="absorbante"))
        for x in ref["scissions"]:
            if x["numero"] in nums and presentes[0] < x["millesime"] <= presentes[-1]:
                mesure.setdefault("scissions", []).append(dict(_annot(x), role="d-origine"))
            elif set(x["nouveaux"]) & nums and presentes[0] == x["millesime"]:
                mesure.setdefault("scissions", []).append(dict(_annot(x), role="issue"))
        mesures.append(mesure)
        for m, ed, r in o:
            etats.append(etat(r, m, ed, cle, cle_mission))
            src = (r.get("sources") or {}).get("chiffrages")
            for c in r.get("chiffrages") or []:
                a = c.get("annee")
                nature, lue = c.get("nature"), "imprimee"
                if nature is None:
                    lue = by_m[m]["nature_lue"]
                    nature = NATURE_PAR_RANG.get(a - m) if isinstance(a, int) else None
                p = {"cle": cle, "grandeur": "cout", "annee": a, "nature": nature, "nature_lue": lue,
                     "etat": c.get("etat"), "valeur": c.get("valeur"), "brut": c.get("brut"),
                     "unite": c.get("unite"), "edition": ed, "millesime": m, "numero": r["numero"],
                     "source": src}
                if modalite(r):
                    p["perimetre"] = "modalite-calcul"
                points.append(p)
                if c.get("etat") == "autre":
                    anomalies.append({"type": "etat-autre", "cle": cle, "numero": r["numero"], "edition": ed,
                                      "annee": a, "constat": f"valeur imprimée « {c.get('brut')} » non reconnue"})
            b = point_beneficiaires(r, m, by_m[m]["beneficiaires_lue"])
            if b is not None:
                a, etat_b, valeur, brut, unite = b
                points.append({"cle": cle, "grandeur": "beneficiaires", "annee": a, "nature": None,
                               "annee_lue": by_m[m]["beneficiaires_lue"], "etat": etat_b, "valeur": valeur,
                               "brut": brut, "unite": unite, "categorie": categorie(unite), "edition": ed,
                               "millesime": m, "numero": r["numero"],
                               "source": (r.get("sources") or {}).get("champs")})
                if modalite(r):
                    points[-1]["perimetre"] = "modalite-calcul"
                etats[-1]["categorie_beneficiaires"] = categorie(unite)
                if etat_b == "autre":
                    anomalies.append({"type": "etat-autre", "cle": cle, "numero": r["numero"], "edition": ed,
                                      "annee": a, "constat": f"bénéficiaires « {brut} » non reconnus"})
    points.sort(key=lambda p: (p["cle"], p["grandeur"] != "cout", p["annee"] if isinstance(p["annee"], int) else 0,
                               p["millesime"]))

    anomalies += aberrants([p for p in points if p["grandeur"] == "cout"])
    anomalies += renumerotations_candidates(mesures, by_m, millesimes, ref, occ)
    etats.sort(key=lambda e: (e["cle"], e["millesime"]))
    return mesures, points, etats, anomalies


def aberrants(points, facteur=10, plancher=5):
    """Une année d'une mesure dont les points chiffrés s'écartent d'un facteur 10 ou plus (au-dessus de
    `plancher` M€).

    - `aberrant` : le point s'écarte aussi, du même facteur, des autres années de sa propre fiche. C'est
      la forme d'un chiffre mal lu (colonne décalée, chiffres collés, virgule perdue) : à vérifier sur le PDF.
    - `revision-forte` : la fiche est cohérente avec elle-même ; c'est l'édition qui révise toute son
      estimation (vérifié sur le PDF pour toutes celles des PLF 2006 à 2026). Le fond : pour information.
    """
    groups, par_fiche = {}, {}
    for p in points:
        if p["etat"] == "chiffre" and isinstance(p["valeur"], (int, float)) and p["valeur"] > 0:
            groups.setdefault((p["cle"], p["annee"]), []).append(p)
            par_fiche.setdefault((p["cle"], p["edition"]), []).append(p)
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
            r1 = max(p["valeur"], statistics.median(autres)) / min(p["valeur"], statistics.median(autres))
            r2 = (max(p["valeur"], statistics.median(meme)) / min(p["valeur"], statistics.median(meme))
                  if meme else 0)
            if max(p["valeur"], statistics.median(autres)) >= plancher and r1 >= facteur and r2 >= facteur:
                isoles.append(p)
        out.append({"type": "aberrant" if isoles else "revision-forte", "cle": cle, "annee": a,
                    "rapport": round(hi / lo, 1),
                    "points": [{"edition": p["edition"], "nature": p["nature"], "brut": p["brut"],
                                "source": p["source"], "isole": p in isoles} for p in ps],
                    "constat": " ; ".join(f"{p['millesime']} {p['nature'] or '?'} {p['brut']}"
                                          + (" (isolé)" if p in isoles else "") for p in ps)})
    return out


def renumerotations_candidates(mesures, by_m, millesimes, ref, occ):
    """Une mesure qui s'arrête juste avant une édition où une autre commence, avec le même intitulé normalisé,
    ou les mêmes références et un intitulé proche : une renumérotation possible, à vérifier dans le PDF."""
    declarees = {(x["ancien"], x["nouveau"]) for x in ref["renumerotations"]}
    last_rec = {}
    for m in mesures:
        n = m["numeros"][-1]["numero"]
        last_rec[m["cle"]] = next(r for mm, _, r in occ[n] if mm == m["editions"]["derniere"])
    first_rec = {}
    for m in mesures:
        n = m["numeros"][0]["numero"]
        first_rec[m["cle"]] = next(r for mm, _, r in occ[n] if mm == m["editions"]["premiere"])
    fins = {}
    for m in mesures:
        d = m["editions"]["derniere"]
        if d != millesimes[-1]:
            fins.setdefault(d, []).append(m)
    out = []
    for m in mesures:
        p = m["editions"]["premiere"]
        if p == millesimes[0]:
            continue
        prev = max(x for x in millesimes if x < p)
        b = first_rec[m["cle"]]
        for o in fins.get(prev, []):
            a = last_rec[o["cle"]]
            if (a["numero"], b["numero"]) in declarees or a["numero"] == b["numero"]:
                continue
            same_title = _norm_text(a.get("intitule") or "") == _norm_text(b.get("intitule") or "")
            sim = _sim(a, b)
            if same_title or (_refs(a) & _refs(b) and _refs(a) == _refs(b) and sim >= 0.6):
                out.append({"type": "renumerotation-candidate", "ancien": a["numero"], "nouveau": b["numero"],
                            "millesime": p, "sim": round(sim, 2),
                            "declassee": a["numero"] in by_m[p]["declassees"],
                            "constat": f"{o['cle']} finit en {prev}, {m['cle']} commence en {p} : "
                                       f"« {(b.get('intitule') or '')[:70]} »"})
    return out


def _annot(x):
    return {k: v for k, v in x.items() if k not in ("auteur", "date")}


def reconnaitre(anomalies, ref):
    """Marque `reconnu` les anomalies que le référentiel reconnaît (`ecarts_reconnus` : le fond, vérifié sur
    le PDF), par type, clé et année (`annee` pour un point, `millesime` pour un trou)."""
    keys = {}
    for e in ref["ecarts_reconnus"]:
        for a in e.get("annees") or [e.get("annee")]:
            keys[(e["type"], e["cle"], a)] = e
    vus = set()
    for a in anomalies:
        k = (a["type"], a.get("cle"), a.get("annee", a.get("millesime")))
        if k in keys:
            a["reconnu"] = keys[k]["pourquoi"]
            vus.add(k)
    return [k for k in keys if k not in vus]


# --- Liens avec les évaluations préalables -------------------------------------------------------

_ADVERBES_LATINS = re.compile(
    r"^(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies|"
    r"undecies|duodecies|terdecies|quaterdecies|quindecies|sexdecies|septdecies|octodecies|novodecies|"
    r"vicies|unvicies|duovicies|tervicies|quatervicies|quinvicies|sexvicies|septvicies|octovicies|novovicies|tricies)$",
    re.I,
)
_ART_I_CGI = {150, 199, 200, 220, 223, 244, 990, 1383, 1384, 1466}


def entite_article_base(ent):
    """(prefixe, article_base, a_subdivision) d'une `entite` de fiche (`cgi:`, `cibs:`, `cdouanes:`), ou None."""
    if not ent or ":" not in ent:
        return None
    prefix, rest = ent.split(":", 1)
    if prefix not in ("cgi", "cibs", "cdouanes"):
        return None
    r = re.sub(r"^Article-", "", rest)
    if prefix == "cibs":
        m = re.match(r"^(L\.?-\d+-\d+(?:-\d+)?)(.*)$", r)
        if not m:
            return None
        return prefix, re.sub(r"^L\.?-", "L.-", m.group(1)), bool(m.group(2).strip("-"))
    toks = r.split("-")
    if not toks or not re.fullmatch(r"\d{1,4}", toks[0]):
        return None
    art = [toks[0]]
    i = 1
    while i < len(toks):
        t = toks[i]
        if t in ("0", "00"):
            art.append(t)
        elif _ADVERBES_LATINS.fullmatch(t):
            art.append(t.lower())
        elif re.fullmatch(r"[A-Z]{1,2}", t):
            if t in ("II", "III", "IV", "VI", "VII", "VIII", "IX"):
                break
            if t in ("I", "V", "X") and i + 1 < len(toks) and not _ADVERBES_LATINS.fullmatch(toks[i + 1]):
                break
            if t == "I" and len(art) >= 2 and re.fullmatch(r"[A-Z]{1,2}", art[-1]):
                break
            if t == "I" and int(art[0]) not in _ART_I_CGI:
                break
            art.append(t)
        else:
            break
        i += 1
    return prefix, "-".join(art), bool("-".join(toks[i:]))


def charger_evaluations(cat, doc_dir):
    """Les éditions construites de `plf/evaluations-prealables` : [{id, millesime, records}]."""
    eds = []
    for e in cat.values():
        if e.get("collection") != COLLECTION_EP or not e.get("millesime"):
            continue
        rp = os.path.join(doc_dir(e), "enregistrements.jsonl")
        if not os.path.exists(rp):
            continue
        with open(rp) as f:
            records = [json.loads(l) for l in f]
        eds.append({"id": e["id"], "millesime": e["millesime"], "records": records})
    return sorted(eds, key=lambda x: x["millesime"])


def lier_evaluations(mesures, etats, eval_eds):
    """Relie chaque dépense fiscale (`cle`) aux articles d'évaluations préalables qui la créent ou la modifient.

    Deux motifs déterministes :
    - une référence juridique (`cgi:`, `cibs:`, `cdouanes:`) modifiée/créée/abrogée dans le dispositif ou la
      section 3.2 : correspondance sur l'article entier si ≤ `SEUIL_ARTICLE_PARTAGE` mesures le citent (ou sur
      un article subdivisé quand une seule mesure du corpus le cite), ce qui exclut les articles-conteneurs
      (`cgi:81`, `cgi:223-O`, `cgi:157`, `cgi:261`, …) ;
    - un numéro de dépense fiscale (6 chiffres) explicitement cité dans les sections 3.2, 4.2.1 ou 4.3.
    """
    exact_par_ent, tous_par_ent = {}, {}
    for e in etats:
        for ref in e.get("references") or []:
            p = entite_article_base(ref.get("entite"))
            if not p:
                continue
            k = f"{p[0]}:{p[1]}"
            tous_par_ent.setdefault(k, set()).add(e["cle"])
            if not p[2]:
                exact_par_ent.setdefault(k, set()).add(e["cle"])

    num_vers_mesures = {}
    for m in mesures:
        for n in m["numeros"]:
            num_vers_mesures.setdefault(n["numero"], []).append((n["de"], n["a"], m["cle"]))

    def cle_du_numero(num, millesime):
        cands = num_vers_mesures.get(num)
        if not cands:
            return None
        return min(cands, key=lambda t: 0 if t[0] <= millesime <= t[1]
                   else min(abs(millesime - t[0]), abs(millesime - t[1])))[2]

    liens = []
    for ed in eval_eds:
        doc_id, mil = ed["id"], ed["millesime"]
        for r in ed["records"]:
            par_cle = {}
            for ref in r.get("references") or []:
                ent = ref.get("entite")
                tous = tous_par_ent.get(ent)
                if not tous:
                    continue
                if len(tous) == 1:
                    cands = tous
                elif len(tous) <= SEUIL_ARTICLE_PARTAGE:
                    cands = exact_par_ent.get(ent, set())
                else:
                    cands = set()
                for cle in cands:
                    par_cle.setdefault(cle, []).append({
                        "type": "reference", "entite": ent,
                        "zones": ref.get("zones") or [], "source": ref.get("source"),
                    })
            for df_ref in r.get("depenses_fiscales") or []:
                cle = cle_du_numero(df_ref.get("numero"), mil)
                if cle:
                    par_cle.setdefault(cle, []).append({
                        "type": "numero", "numero": df_ref["numero"],
                        "section": df_ref.get("section") or "", "source": df_ref.get("source"),
                    })
            if not par_cle:
                continue
            src = r.get("sources") or {}
            sources = {"titre": src.get("titre")}
            if src.get("dispositif"):
                sources["dispositif"] = src["dispositif"]
            if src.get("incidences_budgetaires"):
                sources["incidences_budgetaires"] = src["incidences_budgetaires"]
            tableaux = [f"{doc_id}#{tid}" for tid in (r.get("incidences_budgetaires") or [])]
            if tableaux:
                sources["tableaux_incidences"] = tableaux
            for cle, motifs in par_cle.items():
                liens.append({
                    "cle": cle,
                    "millesime": mil,
                    "edition": doc_id,
                    "numero": r["numero"],
                    "article": r.get("article"),
                    "intitule": r.get("intitule"),
                    "motifs": motifs,
                    "sources": sources,
                })
    liens.sort(key=lambda x: (x["cle"], x["millesime"], int(re.match(r"\d+", str(x["numero"])).group()), str(x["numero"])))
    return liens


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False)


def ecrire(root, eds, mesures, points, etats, evaluations=None, eval_eds=None):
    out = os.path.join(root, "series", SERIE)
    os.makedirs(out, exist_ok=True)
    meta = {
        "serie": SERIE,
        "description": "Coût de chaque dépense fiscale, d'une édition des Voies et moyens tome II à l'autre. "
                       "Recalculée à partir des enregistrements (lpa38 series) ; ne pas modifier à la main.",
        "cle": "df:<numéro courant>, suffixée du millésime où la mesure prend ce numéro si une autre l'a porté avant",
        "grandeurs": {"cout": "coût de la mesure pour l'année, en M€, tel que l'édition le chiffre",
                      "beneficiaires": "nombre de bénéficiaires de la mesure, dans la catégorie imprimée "
                                       "(`unite`, `categorie`) ; `annee` : voir `annee_lue`"},
        "etats_beneficiaires": {"chiffre": "un nombre imprimé", "non-determine": "« nd », « non déterminé »",
                                "sans-nombre": "la catégorie seule", "vide": "libellé imprimé sans valeur",
                                "absent": "pas de champ « Nombre de bénéficiaires » (PLF 2006 à 2008)"},
        "annee_lue": {lue: pourquoi for _, _, lue, _, pourquoi in BENEFICIAIRES},
        "natures": {"realisation": "année N-2 de l'édition", "prevision": "années N-1 (prévision révisée) et N"},
        "nature_lue": {"imprimee": "imprimée dans la grille de la fiche",
                       **{lue: pourquoi for _, _, lue, _, pourquoi in NATURES}},
        "referentiel": REFERENTIEL,
        "editions": [{"id": e["id"], "millesime": e["millesime"], "nature_lue": e["nature_lue"],
                      "preuve": e["preuve"], "beneficiaires_lue": e["beneficiaires_lue"],
                      "preuve_beneficiaires": e["preuve_beneficiaires"]} for e in eds],
    }
    if eval_eds is not None:
        meta["evaluations_prealables"] = [{"id": e["id"], "millesime": e["millesime"]} for e in eval_eds]
    with open(os.path.join(out, "serie.json"), "w") as f:
        f.write(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    with open(os.path.join(out, "mesures.jsonl"), "w") as f:
        f.writelines(_dump(m) + "\n" for m in mesures)
    with open(os.path.join(out, "points.jsonl"), "w") as f:
        f.writelines(_dump(p) + "\n" for p in points)
    with open(os.path.join(out, "etats.jsonl"), "w") as f:
        f.writelines(_dump(e) + "\n" for e in etats)
    if evaluations is not None:
        with open(os.path.join(out, "evaluations.jsonl"), "w") as f:
            f.writelines(_dump(ev) + "\n" for ev in evaluations)
    return out
