"""Séries d'indicateurs agrégés des dépenses fiscales, lues dans les tableaux récapitulatifs des *Voies et
moyens* tome II, tels que leurs schémas de famille les nomment (`referentiels/schemas/<serie>.json`, appliqués
par `build` : `famille` sur chaque tableau). Une série par type de clé, chacune dans son dossier :

- `depenses-fiscales-par-impot` : `impot:<libellé>` (et `impot:<parent>/<ligne « dont »>`), coût N-2, N-1, N ;
- `depenses-fiscales-par-mission` : `mission:<libellé>`, coût N et nombre de mesures ; depuis le PLF 2023,
  crédits de paiement, ratio, et l'écart entre prévision et exécution de l'année N-2 ;
- `depenses-fiscales-par-fiabilite` : `fiabilite:<libellé>`, nombre de mesures ;
- `depenses-fiscales-plus-couteuses` : `df:<numéro courant>` (la clé de la série `depenses-fiscales`), rang
  et coût N.

Chaque dossier est écrit par `series.ecrire` : `serie.json` (ce que vaut chaque colonne, édition par édition,
avec le bloc qui le prouve), et une ligne par entité avec ses `points`.

**Identité d'une entité.** Son libellé imprimé, sans typographie (`series.slug`). Un changement de libellé
ne relie deux entités que si le référentiel `referentiels/entites/indicateurs-depenses-fiscales.json` le
dit (`renommages`, avec leur source) ; la construction propose les candidats (`renommage-candidat`) quand
les fiches d'une entité qui disparaît passent, d'une édition à l'autre, à une entité qui apparaît.

**Contrôle `somme-impot`.** Pour chaque édition, impôt et année, la somme des chiffrages des fiches de
l'édition rattachées à cet impôt (par leur rubrique) est comparée au coût imprimé. Un écart est une erreur de
lecture (à régler) ou le fond (périmètre, arrondis, « nc ») : il se reconnaît dans le référentiel, jamais en
recopiant une valeur.
"""

import collections
import json
import os
import re

from . import depenses_fiscales as df
from .. import schemas, series
from ..collection.vm_t2 import parse_amount

REFERENTIEL = os.path.join("referentiels", "entites", "indicateurs-depenses-fiscales.json")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SERIES = {
    "depenses-fiscales-par-impot": {
        "prefixe": "impot", "familles": ("par-impot",), "renommages": "impots",
        "description": "Coût des dépenses fiscales par impôt, tel que chaque édition des Voies et moyens tome II "
                       "l'imprime (tableau « Dépenses fiscales par impôt »)."},
    "depenses-fiscales-par-mission": {
        "prefixe": "mission", "familles": ("par-mission", "ecart-mission"), "renommages": "missions",
        "description": "Coût et nombre des dépenses fiscales par mission du budget de l'État, tels que chaque "
                       "édition des Voies et moyens tome II les imprime (tableau « Dépenses fiscales par mission »)."},
    "depenses-fiscales-par-fiabilite": {
        "prefixe": "fiabilite", "familles": ("par-fiabilite",), "renommages": None,
        "description": "Nombre de dépenses fiscales par fiabilité du chiffrage, tel que chaque édition des Voies "
                       "et moyens tome II l'imprime (tableau « Fiabilité »)."},
    "depenses-fiscales-plus-couteuses": {
        "prefixe": "df", "familles": ("plus-couteuses",), "renommages": None,
        "description": "Les dépenses fiscales les plus coûteuses de chaque édition des Voies et moyens tome II : "
                       "rang et coût de l'année du PLF (tableau « Dépenses fiscales les plus coûteuses »)."},
}
MODALITES = "chiffrages-des-mesures-considerees-comme-des-modalites"
LUE_TABLEAU = {
    "grille-des-fiches": "Le tableau n'imprime que « Coût <année> » ; la grille des fiches de la même édition "
                         "imprime la nature de ces années (N-2 réalisation, N-1 et N prévision).",
    "imprimee": "L'en-tête du tableau imprime la nature : « Prévision », « Exécution ».",
}


def charger_referentiel(root):
    path = os.path.join(root, REFERENTIEL)
    ref = {}
    if os.path.exists(path):
        with open(path) as f:
            ref = json.load(f)
    for k in ("impots", "missions"):
        ref.setdefault(k, {})
        ref[k].setdefault("renommages", [])
        ref[k].setdefault("distinctes", [])
    ref["impots"].setdefault("rubriques", [])
    ref["missions"].setdefault("fusions", [])
    ref.setdefault("plus_couteuses", {}).setdefault("numeros", [])
    ref.setdefault("ecarts_reconnus", [])
    return ref


def _lue(millesime):
    lue = df.regime(millesime)[0]
    return "grille-des-fiches" if lue == "imprimee" else lue


def _preuve(doc_id, before, rx):
    for b in reversed(before):
        if re.search(rx, b.get("texte") or "", re.I):
            return f"{doc_id}#{b['id']}", b
    return None, None


def _ratio(brut):
    m = re.fullmatch(r"(-?\d+(?:,\d+)?)\s*%", (brut or "").strip())
    return float(m.group(1).replace(",", ".")) if m else None


def _point(cle, grandeur, annee, cell, ed, t, libelle, nature=None, lue=None, unite="M€", **extra):
    col, brut, v, etat = cell
    p = {"cle": cle, "grandeur": grandeur, "annee": annee, "nature": nature, "nature_lue": lue,
         "etat": etat, "valeur": v, "brut": brut, "unite": unite, "edition": ed["id"],
         "millesime": ed["millesime"], "libelle": libelle, "colonne": col, "source": f"{ed['id']}#{t['id']}"}
    p.update(extra)
    return {k: v for k, v in p.items() if v is not None or k in ("valeur", "nature")}


def tableaux(doc_path):
    """Les tableaux d'une édition qu'un schéma de famille a lus (`famille`), dans l'ordre :
    [(forme, tableau, blocs qui le précèdent)]. `blocs qui le précèdent` : les titres et paragraphes imprimés
    avant lui, le plus proche en dernier (la preuve de ce que valent ses colonnes, quand le tableau ne le dit
    pas)."""
    with open(os.path.join(doc_path, "tableaux.jsonl")) as f:
        tabs = {t["id"]: t for t in (json.loads(l) for l in f if l.strip())}
    out, before = [], []
    with open(os.path.join(doc_path, "blocs.jsonl")) as f:
        for line in f:
            b = json.loads(line)
            if b["type"] == "tableau":
                t = tabs.get(b.get("tableau") or b["id"])
                if t and t.get("famille") and t["famille"]["nom"] in SERIES:
                    out.append((t["famille"]["forme"], t, list(before)))
            elif b["type"] in ("titre", "paragraphe"):
                before.append(b)
    return out


def _cellule(t, i, j):
    """(libellé de la colonne, texte imprimé, valeur, état) de la cellule (i, j)."""
    r = t["lignes"][i]
    brut = (r[j] if j < len(r) else "") or ""
    vals = t.get("valeurs") or []
    v = vals[i][j] if i < len(vals) and j < len(vals[i]) else None
    etat = "vide" if not brut.strip() else ("chiffre" if v is not None else parse_amount(brut).get("etat"))
    return t["colonnes"][j] or "", brut.strip(), v, etat


def lire(ed, fam, t, before):
    """Les occurrences d'un tableau lu par son schéma (`famille` : ses rangées et ses colonnes nommées) :
    [(slug, libellé imprimé, parent, [points sans clé])], et ce que l'édition dit de ses colonnes (pour
    `serie.json`). Ce que le tableau ne dit pas vient d'ailleurs : l'année du tableau d'écart (le paragraphe
    qui le précède), la nature d'un coût que l'en-tête n'imprime pas (la grille des fiches de l'édition)."""
    m, occ = ed["millesime"], []
    info = {"famille": fam, "tableau": f"{ed['id']}#{t['id']}", "unite_brut": t.get("unite_brut")}
    f = t["famille"]
    nom_libelle = next(x["libelle"] for x in schemas.charger(f["nom"], ROOT)["formes"] if x["nom"] == fam)
    if fam == "par-mission":
        if not any(schemas.ANNEE.search(c or "") for c in t["colonnes"][1:]
                   if not (c or "").lower().startswith(("cp", "ratio"))):
            info["preuve_annee"], _ = _preuve(ed["id"], before, rf"\bpour\s+{m}\b|\ben\s+{m}\b")
    if fam == "ecart-mission":
        info["preuve_annee"], b = _preuve(ed["id"], before, r"l.ann[ée]e\s+(19|20)\d{2}")
        y = re.search(r"l.ann[ée]e\s+((?:19|20)\d{2})", b["texte"]).group(1) if b else None
        info["annee"] = int(y) if y else None
    if fam == "plus-couteuses":
        info["annee"] = next((d["exercice"] for _, d in f["colonnes"] if d["grandeur"] == "cout"), m)
    parent = None
    for i, d in f["rangees"]:
        lab = d[nom_libelle]
        s = series.slug(lab)
        cells = [(_cellule(t, i, j), dims) for j, dims in f["colonnes"]]
        if fam == "plus-couteuses" and s == "total":
            info["total"] = {"brut": cells[-1][0][1], "valeur": cells[-1][0][2]}
            continue
        if fam == "plus-couteuses":
            info.setdefault("rangs", 0)
            info["rangs"] += 1
        pts = []
        for c, dims in cells:
            g = dims["grandeur"]
            annee = info["annee"] if fam == "ecart-mission" else dims.get("exercice")
            if "nature" in dims:
                nature, lue = dims["nature"], "imprimee"
            elif g == "cout":
                nature, lue = df.NATURE_PAR_RANG.get(annee - m), _lue(m)
            else:
                nature, lue = None, None
            extra = {}
            if g == "ratio":
                c = (c[0], c[1], _ratio(c[1]), "chiffre" if _ratio(c[1]) is not None else c[3])
            if fam == "ecart-mission" and nature == "prevision":
                extra = {"rappel": c[0]}
            elif fam == "ecart-mission" and nature == "realisation":
                extra = {"commentaire": d.get("commentaire") or None}
            elif fam == "plus-couteuses":
                extra = {"rang": int(lab) if lab.isdigit() else None, "numero": d["numero"], "intitule": d["intitule"]}
            pts.append((g, annee, c, nature, lue, dims.get("unite") or "M€", extra))
        if fam == "par-impot":
            sub = lab.lower().startswith("dont ")
            if not sub:
                parent = s
            occ.append((s, lab, parent if sub else None, pts))
        elif fam == "plus-couteuses":
            occ.append((d["numero"], d["intitule"], None, pts))
        else:
            occ.append((s, lab, None, pts))
    return occ, info


class Renommages:
    """Les renommages du référentiel : un libellé `de` devient `vers` au `millesime`."""

    def __init__(self, entries):
        self.vers = {(e["de"], e["millesime"]): e for e in entries}
        self.par_de = collections.defaultdict(list)
        for e in entries:
            self.par_de[e["de"]].append(e)

    def canon(self, s, millesime):
        """La clé d'un libellé lu au `millesime` : on suit les renommages postérieurs."""
        seen = set()
        while s not in seen:
            seen.add(s)
            nxt = [e for e in self.par_de.get(s, []) if e["millesime"] > millesime]
            if not nxt:
                break
            e = min(nxt, key=lambda e: e["millesime"])
            s, millesime = e["vers"], e["millesime"]
        return s


def cle_mission(ref):
    """La clé d'une mission lue dans une fiche : celle de la série `depenses-fiscales-par-mission` (libellé sans
    typographie, renommages du référentiel suivis jusqu'au dernier libellé)."""
    ren = Renommages(ref[SERIES["depenses-fiscales-par-mission"]["renommages"]]["renommages"])
    return lambda libelle, millesime: "mission:" + ren.canon(series.slug(schemas.libelle(libelle)), millesime)


def lignes_impot_des_etats(etats, eds, ref, entites):
    """Remplit `impot.cle` de chaque état : la ligne de la série `depenses-fiscales-par-impot` qui reçoit la fiche,
    comme `rattacher` (la rubrique la plus fine qui est une ligne, ou la correspondance du référentiel), mais
    pour toutes les éditions, renommages suivis. None si aucune ligne ne convient."""
    ren = Renommages(ref["impots"]["renommages"])
    rub_ref = {e["rubrique"]: e["ligne"] for e in ref["impots"]["rubriques"]}
    cles = {e["cle"] for e in entites}
    fiche = {(ed["id"], r.get("numero")): r for ed in eds for r in ed["records"]}
    for e in etats:
        if not e.get("impot"):
            continue
        rubs = [series.slug(x) for x in fiche[(e["edition"], e["numero"])].get("rubriques") or []]
        e["impot"]["cle"] = next((k for x in reversed(rubs) for y in (x, rub_ref.get(x)) if y
                                  for k in ["impot:" + ren.canon(y, e["millesime"])] if k in cles), None)


def construire(eds, df_points, ref):
    """{serie: (entites, points, anomalies, meta)}. `eds` : les éditions (`depenses_fiscales.charger`, avec
    `path`), `df_points` : les points de la série `depenses-fiscales`."""
    tabs = {e["id"]: tableaux(e["path"]) for e in eds}
    cle_df = {(p["edition"], p["numero"]): p["cle"] for p in df_points}
    # un numéro imprimé qui ne désigne pas la bonne fiche : c'est un code, il ne se corrige pas ; la série suit
    # la fiche que le référentiel désigne (le point garde le numéro imprimé)
    numeros = {(e["edition"], e["imprime"]): e["fiche"] for e in ref["plus_couteuses"]["numeros"]}
    out = {}
    for serie, conf in SERIES.items():
        ren = Renommages(ref[conf["renommages"]]["renommages"]) if conf["renommages"] else Renommages([])
        entites, points, anomalies, editions = {}, [], [], []
        for ed in eds:
            found = [(f, t, b) for f, t, b in tabs[ed["id"]] if f in conf["familles"]]
            meta_ed = {"id": ed["id"], "millesime": ed["millesime"], "tableaux": []}
            if not found:
                meta_ed["trou"] = "aucun tableau de cette famille lu dans l'édition"
                anomalies.append({"serie": serie, "type": "trou-edition", "edition": ed["id"],
                                  "millesime": ed["millesime"],
                                  "constat": f"{ed['id']} : aucun tableau {'/'.join(conf['familles'])} lu."})
            for fam, t, before in found:
                occ, info = lire(ed, fam, t, before)
                meta_ed["tableaux"].append(info)
                if fam in ("par-mission", "ecart-mission") and "preuve_annee" in info and not info["preuve_annee"]:
                    anomalies.append({"serie": serie, "type": "annee-sans-preuve", "edition": ed["id"],
                                      "constat": f"{info['tableau']} : l'année des colonnes n'est pas imprimée, "
                                                 "et aucun titre ou paragraphe qui précède ne la donne."})
                for s, lab, parent, pts in occ:
                    if conf["prefixe"] == "df":
                        cle = cle_df.get((ed["id"], numeros.get((ed["id"], s), s)))
                        if not cle:
                            anomalies.append({"serie": serie, "type": "numero-introuvable", "edition": ed["id"],
                                              "numero": s, "constat": f"{info['tableau']} : le numéro {s} n'est "
                                              "celui d'aucune fiche de l'édition."})
                            cle = f"df:?{s}"
                    else:
                        base = ren.canon(s, ed["millesime"])
                        if parent:
                            base = ren.canon(parent, ed["millesime"]) + "/" + base
                        cle = f"{conf['prefixe']}:{base}"
                    ent = entites.setdefault(cle, {"serie": serie, "cle": cle, "libelles": [], "editions": []})
                    if parent:
                        ent["parent"] = cle.rsplit("/", 1)[0]
                    if ed["millesime"] not in ent["editions"]:
                        ent["editions"].append(ed["millesime"])
                    if not ent["libelles"] or ent["libelles"][-1]["libelle"] != lab:
                        ent["libelles"].append({"libelle": lab, "editions": []})
                    if ed["millesime"] not in ent["libelles"][-1]["editions"]:
                        ent["libelles"][-1]["editions"].append(ed["millesime"])
                    for grandeur, annee, cell, nature, lue, unite, extra in pts:
                        points.append(_point(cle, grandeur, annee, cell, ed, t, lab, nature, lue, unite, **extra))
            editions.append(meta_ed)
        avec = [e["millesime"] for e in editions if e["tableaux"]]
        for ent in entites.values():
            ent["libelle_courant"] = ent["libelles"][-1]["libelle"]
            pres = ent.pop("editions")
            ent["editions"] = {"premiere": pres[0], "derniere": pres[-1], "presentes": pres,
                               "absentes": [m for m in avec if pres[0] < m < pres[-1] and m not in pres]}
            ent["renommages"] = [{k: e[k] for k in ("de", "vers", "millesime")}
                                 for e in ren.vers.values() if f"{conf['prefixe']}:{e['vers']}" == ent["cle"]
                                 or ent["cle"].endswith("/" + e["vers"])]
        if conf["renommages"] == "missions":
            for f in ref["missions"]["fusions"]:
                a, d = entites.get(f"mission:{f['absorbee']}"), entites.get(f"mission:{f['dans']}")
                if a and d:
                    a["fusion"] = {"dans": d["cle"], "millesime": f["millesime"]}
                    d.setdefault("absorbe", []).append({"mission": a["cle"], "millesime": f["millesime"]})
        out[serie] = [sorted(entites.values(), key=lambda e: e["cle"]), points, anomalies,
                      {"serie": serie, "editions": editions, **conf}]
    _controles(out, eds, cle_df, ref)
    for serie, (_, _, anomalies, _) in out.items():
        reconnaitre(serie, anomalies, ref)
    return out


def lignes_impot(points, edition):
    """Les lignes d'impôt du tableau d'une édition : {slug imprimé: clé}, hors « dont » et total."""
    return {series.slug(p["libelle"]): p["cle"] for p in points if p["edition"] == edition and "/" not in p["cle"] and p["cle"] != "impot:total"}


def rattacher(record, lignes, rubriques_ref):
    """La ligne d'impôt d'une fiche : la rubrique la plus fine qui est une ligne du tableau (« Impôts locaux »
    > « Taxe d'habitation »), ou la correspondance du référentiel. None pour une mesure considérée comme une
    modalité de calcul de l'impôt (hors du total), « ? » si aucune ligne ne convient."""
    rubs = [series.slug(r) for r in record.get("rubriques") or []]
    if rubs and rubs[0].startswith(MODALITES):
        return None
    for r in reversed(rubs):
        for x in (r, rubriques_ref.get(r)):
            if x in lignes:
                return lignes[x]
    return "?"


def _controles(out, eds, cle_df, ref):
    imp_ent, imp_pts, imp_an, _ = out["depenses-fiscales-par-impot"]
    rub_ref = {e["rubrique"]: e["ligne"] for e in ref["impots"]["rubriques"]}
    ligne_de = {}  # (édition, numéro) -> clé d'impôt
    controle = {}  # édition -> {fiches-chiffrees, dernier-chiffrage-connu, ecart} : lignes et années comparées
    for ed in eds:
        lignes = lignes_impot(imp_pts, ed["id"])
        if not lignes:
            continue
        imprime = {(p["cle"], p["annee"]): p for p in imp_pts
                   if p["edition"] == ed["id"] and p["grandeur"] == "cout"}
        vide = lambda: {"somme": 0, "dernier_connu": 0, "chiffre": 0, "epsilon": 0, "autres": [], "fiches": 0}
        sommes = collections.defaultdict(vide)
        sans = []
        for r in ed["records"]:
            cle = rattacher(r, lignes, rub_ref)
            if cle is None:
                continue
            if cle == "?":
                sans.append(r)
                continue
            ligne_de[(ed["id"], r["numero"])] = cle
            connu = None
            for c in sorted(r.get("chiffrages") or [], key=lambda c: c.get("annee") or 0):
                s = sommes[(cle, c.get("annee"))]
                s["fiches"] += 1
                if c.get("valeur") is not None:
                    s["somme"] += c["valeur"]
                    s["dernier_connu"] += c["valeur"]
                    s["chiffre"] += 1
                    connu = c["valeur"]
                elif c.get("etat") == "epsilon":
                    s["epsilon"] += 1
                    connu = 0
                elif c.get("etat") not in ("sans-objet",):
                    s["autres"].append(f"{r['numero']} « {c.get('brut')} »")
                    s["dernier_connu"] += connu or 0
                else:
                    connu = None
        for r in sans:
            imp_an.append({"serie": "depenses-fiscales-par-impot", "type": "rubrique-sans-ligne", "edition": ed["id"],
                           "numero": r["numero"], "cle": None,
                           "constat": f"{ed['id']} : la fiche {r['numero']} (rubriques "
                                      f"{' > '.join(r.get('rubriques') or [])}) ne se rattache à aucune ligne du "
                                      "tableau par impôt."})
        bilan = collections.Counter()
        for (cle, annee), p in sorted(imprime.items()):
            if cle not in lignes.values() or p.get("valeur") is None:
                continue
            s = sommes.get((cle, annee)) or vide()
            tol = max(1.0, 0.5 * (s["chiffre"] + s["epsilon"] + len(s["autres"])))
            ecart = p["valeur"] - s["somme"]
            if abs(ecart) <= tol:
                bilan["fiches-chiffrees"] += 1
                continue
            if s["autres"] and abs(p["valeur"] - s["dernier_connu"]) <= tol:
                bilan["dernier-chiffrage-connu"] += 1
                continue
            bilan["ecart"] += 1
            imp_an.append({
                "serie": "depenses-fiscales-par-impot", "type": "somme-impot", "cle": cle, "edition": ed["id"],
                "annee": annee, "imprime": p["valeur"], "somme": round(s["somme"], 1),
                "somme_dernier_connu": round(s["dernier_connu"], 1), "ecart": round(ecart, 1),
                "fiches": s["fiches"], "non_chiffrees": s["autres"][:12], "nb_non_chiffrees": len(s["autres"]),
                "constat": f"{p['source']} imprime {p['brut']} pour {annee} ; les {s['chiffre']} fiche(s) "
                           f"chiffrée(s) rattachées font {round(s['somme'], 1)} (avec le dernier chiffrage connu des "
                           f"{len(s['autres'])} non chiffrée(s) : {round(s['dernier_connu'], 1)} ; tolérance {tol})."})
        controle[ed["id"]] = dict(bilan)
    for e in out["depenses-fiscales-par-impot"][3]["editions"]:
        if e["id"] in controle:
            e["somme_des_fiches"] = controle[e["id"]]
    # le total du tableau par impôt et celui du tableau par mission, pour l'année de l'édition
    _, mis_pts0, mis_an0, _ = out["depenses-fiscales-par-mission"]
    ti = {(p["edition"], p["annee"]): p for p in imp_pts if p["cle"] == "impot:total"}
    for p in mis_pts0:
        if p["cle"] == "mission:total" and p["grandeur"] == "cout" and p["annee"] == p["millesime"]:
            q = ti.get((p["edition"], p["annee"]))
            if q and q.get("valeur") is not None and p.get("valeur") is not None and q["valeur"] != p["valeur"]:
                mis_an0.append({"serie": "depenses-fiscales-par-mission", "type": "total-impot-mission",
                                "cle": "mission:total", "edition": p["edition"], "annee": p["annee"],
                                "constat": f"{p['source']} imprime un total de {p['brut']}, {q['source']} "
                                           f"{q['brut']} pour la même année."})
    # renommages candidats : les fiches d'une entité qui disparaît passent à une entité qui apparaît
    mis_ent, mis_pts, mis_an, _ = out["depenses-fiscales-par-mission"]
    mission_de = {}
    for ed in eds:
        for r in ed["records"]:
            mp = (r.get("mission_programme") or {}).get("mission")
            if mp:
                mission_de[(ed["id"], r["numero"])] = "mission:" + series.slug(schemas.libelle(mp))
    for serie, rattache, fam in (("depenses-fiscales-par-impot", ligne_de, "impots"),
                                 ("depenses-fiscales-par-mission", mission_de, "missions")):
        ents, pts, an, _ = out[serie]
        _candidats(serie, ents, pts, an, eds, rattache, cle_df, ref[fam])
    # plus coûteuses : le coût du tableau et le chiffrage de la fiche
    _, pc_pts, pc_an, _ = out["depenses-fiscales-plus-couteuses"]
    fiche = {}
    for ed in eds:
        for r in ed["records"]:
            for c in r.get("chiffrages") or []:
                fiche[(ed["id"], r["numero"], c.get("annee"))] = c
    numeros = {(e["edition"], e["imprime"]): e["fiche"] for e in ref["plus_couteuses"]["numeros"]}
    for p in pc_pts:
        num = numeros.get((p["edition"], p.get("numero")), p.get("numero"))
        c = fiche.get((p["edition"], num, p["annee"]))
        if c is None or p.get("valeur") is None:
            continue
        if c.get("valeur") is not None and abs(c["valeur"] - p["valeur"]) <= 0.5:
            continue
        if c.get("valeur") is None:
            # « nc » sur la fiche : le tableau retient le dernier chiffrage connu de la fiche
            connus = [(y, fiche[(p["edition"], num, y)]["valeur"]) for y in range(p["annee"] - 1, p["annee"] - 4, -1)
                      if (p["edition"], num, y) in fiche and fiche[(p["edition"], num, y)].get("valeur") is not None]
            if connus and abs(connus[0][1] - p["valeur"]) <= 0.5:
                p["fiche"] = f"{c.get('brut')} ; dernier chiffrage connu de la fiche : {connus[0][0]}"
                continue
        pc_an.append({"serie": "depenses-fiscales-plus-couteuses", "type": "ecart-fiche", "cle": p["cle"],
                      "edition": p["edition"], "annee": p["annee"],
                      "constat": f"{p['source']} imprime {p['brut']} pour la mesure {p['numero']} ; sa fiche "
                                 f"imprime « {c.get('brut')} »."})

def _candidats(serie, ents, pts, an, eds, rattache, cle_df, ref):
    """`renommage-candidat` : entre deux éditions qui impriment le tableau, une entité disparaît et une autre
    apparaît, et la plupart des fiches de la première sont rattachées à la seconde."""
    par_ed = collections.defaultdict(set)
    for p in pts:
        par_ed[p["millesime"]].add(p["cle"])
    ms = sorted(par_ed)
    by_id = {e["millesime"]: e["id"] for e in eds}
    distinctes = {(d["de"], d["vers"]) for d in ref["distinctes"]}
    numero_de = {(e, c): n for (e, n), c in cle_df.items()}
    for a, b in zip(ms, ms[1:]):
        partis, venus = par_ed[a] - par_ed[b], par_ed[b] - par_ed[a]
        if not partis or not venus:
            continue
        flux = collections.Counter()
        total = collections.Counter()
        for (edid, num), cle in rattache.items():
            if edid != by_id[a] or cle not in partis:
                continue
            k = cle_df.get((edid, num))
            total[cle] += 1
            dest = rattache.get((by_id[b], numero_de.get((by_id[b], k))))
            if dest in venus:
                flux[(cle, dest)] += 1
        for (de, vers), n in flux.most_common():
            if n >= 2 and n >= 0.5 * total[de] and (de.split(":")[1], vers.split(":")[1]) not in distinctes:
                an.append({"serie": serie, "type": "renommage-candidat", "cle": vers, "millesime": b,
                           "de": de, "fiches": n, "sur": total[de],
                           "constat": f"{de} disparaît au PLF {b}, {vers} apparaît ; {n} des {total[de]} fiches "
                                      f"rattachées à la première au PLF {a} le sont à la seconde."})


def reconnaitre(serie, anomalies, ref):
    """Marque `reconnu` les anomalies que le référentiel reconnaît (`ecarts_reconnus`, par série, type, clé,
    édition et année), et les renommages candidats que le référentiel a déjà écrits."""
    keys = {}
    for e in ref["ecarts_reconnus"]:
        if e.get("serie") != serie:
            continue
        for ed in e.get("editions") or [e.get("edition")]:
            for y in e.get("annees") or [e.get("annee")]:
                keys[(e["type"], e.get("cle") or e.get("numero"), ed, y)] = e
    ren = {(e["vers"], e["millesime"]) for k in ("impots", "missions") for e in ref[k]["renommages"]}
    fus = {(e["absorbee"], e["dans"], e["millesime"]) for e in ref["missions"]["fusions"]}
    for a in anomalies:
        k = (a["type"], a.get("cle") or a.get("numero"), a.get("edition"), a.get("annee"))
        if k in keys:
            a["reconnu"] = keys[k]["pourquoi"]
            keys[k]["_vu"] = True
        if a["type"] == "renommage-candidat" and (a["cle"].split(":", 1)[1], a["millesime"]) in ren:
            a["reconnu"] = "renommage écrit dans le référentiel"
        if a["type"] == "renommage-candidat" and (a["de"].split(":", 1)[1], a["cle"].split(":", 1)[1],
                                                  a["millesime"]) in fus:
            a["reconnu"] = "fusion écrite dans le référentiel"


def sans_objet(ref):
    out = []
    for e in ref["ecarts_reconnus"]:
        if not e.pop("_vu", False):
            out.append((e.get("serie"), e["type"], e.get("cle"), e.get("edition"), e.get("annee") or e.get("annees")))
    return out


def ecrire(root, serie, entites, points, meta):
    d = os.path.join(root, "series", serie)
    conf = SERIES[serie]
    doc = {
        "serie": serie,
        "description": conf["description"] + " Recalculée par lpa38 series ; ne pas modifier à la main.",
        "cle": {"impot": "impot:<libellé de l'impôt sans typographie>, impot:<impôt>/<ligne « dont »>",
                "mission": "mission:<libellé de la mission sans typographie>",
                "fiabilite": "fiabilite:<libellé>",
                "df": "df:<numéro courant>, la clé de la série depenses-fiscales"}[conf["prefixe"]],
        "familles": list(conf["familles"]),
        "nature_lue": {k: v for k, v in {**LUE_TABLEAU, **{lue: why for _, _, lue, _, why in df.NATURES}}.items()},
        "referentiel": REFERENTIEL if conf["renommages"] else None,
        "editions": meta["editions"],
    }
    if conf["prefixe"] == "impot":
        doc["perimetre"] = ("Les coûts N-2 et N-1 sont calculés au périmètre des dépenses fiscales de l'édition N "
                            "(note sous le tableau, par exemple plf-2016-vm-t2#p016-y597) : ce ne sont pas les totaux "
                            "publiés par les éditions précédentes.")
    if conf["prefixe"] == "impot":
        doc["somme_des_fiches"] = (
            "Contrôle somme-impot : pour chaque ligne et chaque année, le coût imprimé est comparé à la somme des "
            "chiffrages des fiches de l'édition rattachées à cet impôt (rubrique la plus fine qui est une ligne du "
            "tableau ; mesures « modalités de calcul » exclues ; tolérance d'une demi-unité par fiche). Le compte, "
            "par édition (editions[].somme_des_fiches), dit quelle somme retombe sur le total : « fiches-chiffrees » "
            "(les fiches chiffrées seules) ou « dernier-chiffrage-connu » (une fiche « nc » compte pour son dernier "
            "chiffrage connu dans la même fiche). Cette convention n'est écrite qu'aux PLF 2009 et 2010 "
            "(plf-2009-vm-t2#p011-y341 : « lorsqu'une dépense fiscale est non chiffrable, le montant pris en compte "
            "dans le total correspond au dernier chiffrage connu ») ; les tableaux de toutes les éditions la suivent.")
    if conf["prefixe"] == "df":
        doc["dernier_chiffrage_connu"] = (
            "Quand la fiche imprime « nc », le tableau retient le dernier chiffrage connu de la fiche : le point le "
            "dit (champ « fiche »), comme la note du PLF 2021 (« Dernier coût connu retenu… »).")
    if conf["prefixe"] == "mission":
        doc["perimetre"] = ("Jusqu'au PLF 2019, le tableau liste toutes les missions du budget, même sans dépense "
                            "fiscale (coût et nombre nuls) ; depuis le PLF 2021, seulement celles qui en ont. "
                            "Une mission absente d'une édition récente n'a donc pas de dépense fiscale rattachée.")
    return series.ecrire(d, doc, entites, points)
