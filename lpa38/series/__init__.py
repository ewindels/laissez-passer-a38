"""Séries : des données suivies d'un document à l'autre, recalculées à partir des enregistrements.

Une série vit dans `series/<serie>/`, toujours sous la même forme (docs/format.md, section 9) :
- `serie.json` : métadonnées, preuves, contrôles, et `cles` (clé, intitulé courant, anciens intitulés) ;
- `entites.jsonl` : une ligne par entité suivie, avec ses `etats` (si la série en a) et tous ses `points` ;
- `entites.octets.json` : la plage d'octets de chaque ligne, d'où `entites/<clé>.json` (Worker, `lpa38 servir`) ;
- `points.parquet` : tous les points, pour l'analyse (SQL, DuckDB).

Un dossier n'a qu'un type de clé. Rien n'y est saisi à la main : `lpa38 series` réécrit tout à partir
de `corpus/` et des référentiels (`referentiels/entites/`).

Ce que font plusieurs constructeurs de la même façon est ici : lire un référentiel (`referentiel`, `liens`) et
reconnaître ses écarts (`reconnaitre`), les éditions des PAP et RAP (`editions_pap_rap`, `mission_de`,
`suivi_pap_rap`), la clé de l'observation d'un point (`cellule`), et les contrôles d'une édition à l'autre
(`ruptures_intitule`, `ecarts_facteur`).
"""
import difflib
import json
import os
import re
import statistics
import unicodedata
from collections import Counter, defaultdict

from ..collection.vm_t2.coherence import _norm_text
from ..parseur.tableaux import deux_montants_lus

ENTITES = "entites.jsonl"
OCTETS = "entites.octets.json"  # {clé: [debut, fin]} : ce que lit le Worker
POINTS = "points.parquet"
ADRESSE = "entites/<clé encodée comme par encodeURIComponent>.json"  # servie, non stockée : la ligne de la clé


def slug(s):
    """Forme de clé d'un libellé : sans accents, ni casse, ni ponctuation, ni marque d'appel (« * »)."""
    s = (s or "").replace("œ", "oe").replace("Œ", "Oe").replace("’", "'")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


SEUIL_INTITULE = 0.5  # en deçà, deux intitulés d'une même clé ne se ressemblent plus
PAP_RAP = "pap-rap@2006"
NOMENCLATURE = os.path.join("referentiels", "entites", "nomenclature-budgetaire.json")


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
    tous = sorted(e["pap"] | e["rap"])
    return ({"premiere": tous[0], "derniere": tous[-1], "pap": sorted(e["pap"]), "rap": sorted(e["rap"])},
            [{"intitule": k, "millesimes": sorted(v)} for k, v in e["intitules"].items()])


def etats_points(points):
    """Le décompte des points par `etat`, dans l'ordre des états."""
    return dict(sorted(Counter(p["etat"] for p in points).items()))


def similarite(a, b, norm=_norm_text):
    """La ressemblance de deux intitulés, de 0 à 1, une fois `norm` appliquée (la typographie s'efface)."""
    return difflib.SequenceMatcher(None, norm(a or ""), norm(b or "")).ratio()


def ruptures_intitule(occs, norm=_norm_text):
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


def tableaux(doc_path, garder, avant=False):
    """Les tableaux d'une édition que `garder` retient (par exemple ceux qu'un schéma de famille a lus, `famille`),
    dans l'ordre de `tableaux.jsonl`. Avec `avant`, [(tableau, blocs qui le précèdent)] : les titres et paragraphes
    imprimés avant lui, le plus proche en dernier (ce qui dit ce que valent ses colonnes, quand ni le tableau ni
    son schéma ne le disent). Deux montants lus comme un seul nombre (`defauts`, « deux-montants » ;
    `deux_montants_lus`) y sont une cellule vide : aucun point n'en vient. Une autre cellule `deux-montants` reste
    lue : un montant coupé sur deux lignes (« 163 788 » / « 024 »), ou suivi d'une précision (« 1,46 actualisation
    7ème PCRD -2012 »), y est juste."""
    with open(os.path.join(doc_path, "tableaux.jsonl")) as f:
        tabs = [t for t in (json.loads(l) for l in f if l.strip()) if garder(t)]
    for t in tabs:
        for i, j, d in t.get("defauts", ()):
            if d == "deux-montants" and deux_montants_lus(t["lignes"][i][j]):
                t["lignes"][i][j] = ""
    if not avant:
        return tabs
    par_id, out, vus = {t["id"]: t for t in tabs}, [], []
    with open(os.path.join(doc_path, "blocs.jsonl")) as f:
        for line in f:
            b = json.loads(line)
            if b["type"] == "tableau":
                t = par_id.get(b.get("tableau") or b["id"])
                if t is not None:
                    out.append((t, list(vus)))
            elif b["type"] in ("titre", "paragraphe"):
                vus.append(b)
    return out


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
    for fn in os.listdir(d):
        if fn not in ("serie.json", ENTITES, OCTETS, POINTS):
            os.remove(os.path.join(d, fn))
    return d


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
