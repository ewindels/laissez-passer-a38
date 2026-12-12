"""Série `emplois` : les emplois de l'État par programme et par catégorie d'emplois, d'une édition des PAP et
RAP à l'autre (2006 à aujourd'hui).

Lue dans les tableaux que le schéma `emplois-par-categorie` a nommés (`referentiels/schemas/`) :
- le plafond d'emplois en ETPT (`etpt`) : autorisé en LFI et demandé au PLF aux PAP (`prevision`, référence
  `lfi` ou `plf`), réalisé aux RAP (`realisation`, `execution`) ;
- l'évolution des emplois en ETP : `sorties`, `entrees` et `schema-emplois` (le solde, créations moins
  suppressions), prévus aux PAP, réalisés aux RAP.

Un tableau d'emplois ne dit pas son programme : on le lit dans le chemin des titres au-dessus (`nom`), par
son numéro (« PROGRAMME 166 : … », « P140 – … », « E 105 : … »). À défaut (éditions 2006 à 2008, dont les
titres ne nomment pas le programme), c'est le programme du dernier tableau de crédits d'un seul programme qui le
précède dans le document (la justification au premier euro, juste avant) : les deux s'accordent partout où les
deux existent. En dernier recours, l'intitulé d'un titre, comparé aux intitulés de programmes de la série
`credits-budgetaires` (calculée avant, qui donne aussi la mission du programme).

Clés : `emplois:PNNN` (la rangée « Total » du tableau : tout le programme) et `emplois:PNNN:<catégorie>`
(le libellé imprimé, sans son code de catégorie ni sa typographie). Une catégorie renommée change de clé.

Contrôles (`lpa38 series --anomalies`) :
- `programme-introuvable` : tableau d'emplois dont les titres ne disent le programme ni par son numéro ni par
  son intitulé ;
- `somme-categories` : dans une colonne, la somme des catégories diffère du total imprimé de plus d'une
  unité par catégorie (rangées « dont » exclues).
"""

import json
import os
import re
from collections import Counter, defaultdict

from ..parseur.texte import parse_nombre, slug
from .. import schemas, series

SERIE = "emplois"
SCHEMA = "emplois-par-categorie"
REFERENTIEL = os.path.join("referentiels", "entites", "emplois.json")  # écarts reconnus, s'il en faut un
LISTES = ("ecarts_reconnus",)
CREDITS = "credits-budgetaires"

_TITRE = re.compile(r"^\s*(?:programme|pgm|p|e)\s*(?:n\s*°\s*)?(\d{3})\b", re.I)
_CODE = re.compile(r"^\s*(?:\d{3,4}\s*[-–.]\s*|\d{1,2}\s*[.)]\s+)")
_TOTAL = re.compile(r"^\s*tota(?:l|ux)\b", re.I)
_DONT = re.compile(r"^\s*dont\b", re.I)
_EN_TETE = re.compile(r"^categories?( d.?emplois?)?$")  # en slug : un second tableau suit, dans le même cadre


def rangees(f):
    """Les rangées lues d'un tableau, jusqu'à un en-tête répété (« Catégorie », « Catégorie d'emplois ») : au-delà,
    c'est un autre tableau dans le même cadre (crédits par catégorie de dépense aux PAP 2007, mesures de transfert)."""
    out = []
    for i, d in f["rangees"]:
        cat_slug, lib = categorie(d.get("categorie"))
        if _EN_TETE.match(cat_slug):
            break
        if lib:
            out.append((i, cat_slug, lib))
    return out


def _programme(t, intitules):
    """Le programme d'un tableau : le numéro imprimé dans le chemin des titres au-dessus (le plus proche
    d'abord), sinon celui du dernier tableau de crédits d'un seul programme avant lui, sinon l'intitulé d'un
    titre (`intitules` : {intitulé en slug: 'PNNN'} ; un ancien intitulé peut avoir changé de programme)."""
    chemin = list(reversed((t.get("nom") or "").split(" › ")))
    for element in chemin:
        m = _TITRE.match(element)
        if m:
            return f"P{m.group(1)}"
    if t.get("programme_precedent"):
        return t["programme_precedent"]
    for element in chemin:
        p = intitules.get(slug(re.sub(r"^\s*(?:programme|pgm|e|p)\s*\d{3}\s*[:–-]?\s*", "", element, flags=re.I)))
        if p:
            return p
    return None


def charger(cat, doc_dir):
    """Les éditions PAP et RAP dont le schéma a lu au moins un tableau d'emplois : leurs tableaux."""
    def lire(ed, out):
        familles = (SCHEMA, "credits-par-action")
        tabs = series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") in familles)
        precedent = None
        for t in tabs:  # dans l'ordre de lecture du document
            progs = {d.get("programme") for _, d in t["famille"]["rangees"]} - {None}
            if t["famille"]["nom"] == SCHEMA:
                t["programme_precedent"] = precedent
            elif len(progs) == 1:
                precedent = progs.pop()
        tabs = [t for t in tabs if t["famille"]["nom"] == SCHEMA]
        return {"tableaux": tabs} if tabs else None
    return series.editions_pap_rap(cat, doc_dir, lire)


def _intitules_programmes(root):
    """{intitulé de programme en slug: 'PNNN'}, courant et anciens, d'après l'index de la série des crédits."""
    p = os.path.join(root, "series", CREDITS, "serie.json")
    if not os.path.exists(p):
        return {}
    out = {}
    for c in json.load(open(p)).get("cles", ()):
        if c["cle"].startswith("programme:"):
            for lib in [c.get("intitule")] + list(c.get("anciens") or ()):
                if lib:
                    out.setdefault(slug(lib), c["cle"].split(":")[1])
    return out


def _missions(root):
    """{programme:PNNN: mission:<slug>}, lu au début de chaque ligne de programme de la série des crédits."""
    d = os.path.join(root, "series", CREDITS)
    p = os.path.join(d, "entites.octets.json")
    if not os.path.exists(p):
        return {}
    octets, out = json.load(open(p)), {}
    with open(os.path.join(d, "entites.jsonl"), "rb") as f:
        for cle, (debut, _) in octets.items():
            if cle.startswith("programme:"):
                f.seek(debut)
                m = re.search(rb'"mission":"(mission:[^"]+)"', f.read(400))
                if m:
                    out[cle] = m.group(1).decode()
    return out


def categorie(libelle):
    """(slug, libellé) d'une catégorie d'emplois, sans son code (« 1101 – », « 1. ») ; ('', …) pour le total."""
    lib = " ".join(_CODE.sub("", libelle or "").split())
    return ("" if _TOTAL.match(lib) else slug(lib)), lib


def _valeur(brut):
    brut = " ".join((brut or "").split())
    if not brut:
        return None, "vide"
    v = parse_nombre(brut.lstrip("+"))
    return (v, "chiffre") if v is not None else (None, "sans-objet" if brut in ("-", "–", "—") else "autre")


def construire(eds, ref, root=None):
    """(entités, points, états, anomalies, méta) de la série."""
    missions = _missions(root) if root else {}
    intitules = _intitules_programmes(root) if root else {}
    entites, points, anomalies = {}, [], []
    for ed in eds:
        dtype = ed["document_type"]
        for t in ed["tableaux"]:
            src = f"{ed['id']}#{t['id']}"
            prog = _programme(t, intitules)
            if prog is None:
                anomalies.append(series.anomalie(SERIE, "programme-introuvable", "Tableau d'emplois sans programme "
                                                 "lisible (titres au-dessus, tableau de crédits d'un programme avant).", edition=ed["id"], source=src))
                continue
            f, idx = t["famille"], schemas.index(t["famille"])
            sommes, totaux = defaultdict(float), {}
            lues = rangees(f)
            for i, cat_slug, lib in lues:
                cle = f"emplois:{prog}" + (f":{cat_slug}" if cat_slug else "")
                for j, _ in f["colonnes"]:
                    dims = schemas.dimensions(idx, i, j)
                    if dims is None:
                        continue
                    r = t["lignes"][i]
                    brut = " ".join((r[j] if j < len(r) else "").split())
                    v, etat = _valeur(brut)
                    if etat == "vide":
                        continue
                    nature = dims.get("nature") or ("prevision" if dtype == "pap" else "realisation")
                    e = entites.setdefault(cle, {"cle": cle, "niveau": "categorie" if cat_slug else "programme",
                                                 "mission": missions.get(f"programme:{prog}"),
                                                 "programme": f"programme:{prog}", "pap": set(), "rap": set(),
                                                 "intitules": defaultdict(set)})
                    e[dtype].add(ed["millesime"])
                    e["intitules"][lib if cat_slug else f"Total du programme {prog}"].add(ed["millesime"])
                    points.append({"cle": cle, "grandeur": dims["grandeur"], "annee": dims.get("exercice"),
                                   "nature": nature, "reference": dims.get("reference"), "etat": etat, "valeur": v,
                                   "brut": brut, "unite": dims.get("unite"), "document_type": dtype,
                                   "edition": ed["id"], "millesime": ed["millesime"], "source": src,
                                   "cellule": series.cellule(t, i, j)})
                    if v is None or _DONT.match(lib):
                        continue
                    if cat_slug:
                        sommes[j] += v
                    else:
                        totaux[j] = v
            n = sum(1 for _, cat_slug, lib in lues if cat_slug and not _DONT.match(lib))
            for j, total in totaux.items():
                if j in sommes and abs(sommes[j] - total) > max(1, n):
                    anomalies.append(series.anomalie(
                        SERIE, "somme-categories", f"Colonne {j} : les catégories font {sommes[j]:g}, le total imprimé "
                        f"{total:g}.", cle=f"emplois:{prog}", edition=ed["id"], millesime=ed["millesime"], source=src))
    out = []
    for e in sorted(entites.values(), key=lambda e: e["cle"]):
        editions, intitules = series.suivi_pap_rap(e)
        courant = max(intitules, key=lambda x: max(x["millesimes"]))["intitule"]
        out.append({"serie": SERIE, "cle": e["cle"], "niveau": e["niveau"], "mission": e["mission"],
                    "programme": e["programme"], "intitule_courant": courant, "editions": editions,
                    "intitules": intitules})
    meta = {"etats_points": series.etats_points(points),
            "controles": dict(Counter(a["type"] for a in anomalies)),
            "editions": [{"id": ed_id, "millesime": mil}
                         for mil, ed_id in sorted({(p["millesime"], p["edition"]) for p in points})]}
    return out, points, [], anomalies, meta


def reconnaitre(anomalies, ref):
    """Marque `reconnu` les anomalies listées dans `ecarts_reconnus` (type, clé, édition) ; rend celles sans objet."""
    champs = ("type", "cle", "edition")
    return series.reconnaitre(anomalies, ref["ecarts_reconnus"], lambda e: [tuple(e.get(k) for k in champs)],
                              lambda a: [tuple(a.get(k) for k in champs)])


def ecrire(root, entites, points, etats, meta):
    d = os.path.join(root, "series", SERIE)
    doc = {
        "serie": SERIE,
        "description": "Emplois de l'État par programme et catégorie d'emplois : plafond d'emplois en ETPT (autorisé en "
                       "LFI, demandé au PLF, réalisé au RAP) et évolution des emplois en ETP (sorties, entrées, schéma "
                       "d'emplois), lus dans la justification au premier euro des PAP et RAP.",
        "cle": "emplois:PNNN (tout le programme, rangée « Total ») ou emplois:PNNN:<catégorie>.",
        "grandeurs": {
            "etpt": "Équivalents temps plein travaillé (plafond d'emplois, ou réalisation) sur l'année",
            "sorties": "Sorties d'emplois de l'année, en ETP (départs en retraite compris)",
            "entrees": "Entrées de l'année, en ETP",
            "schema-emplois": "Schéma d'emplois : solde des entrées et des sorties de l'année, en ETP (créations s'il "
                              "est positif, suppressions s'il est négatif)",
        },
        "references": {
            "lfi": "Plafond autorisé en loi de finances initiale (au PAP, celui de l'année N-1 ; au RAP, LFI + LFR)",
            "plf": "Plafond demandé au projet de loi de finances",
            "execution": "Réalisation constatée au RAP",
        },
        "schema": SCHEMA,
        "etats_points": meta["etats_points"],
        "controles": meta["controles"],
        "editions": meta["editions"],
    }
    return series.ecrire(d, doc, entites, points)  # la série n'a pas d'états
