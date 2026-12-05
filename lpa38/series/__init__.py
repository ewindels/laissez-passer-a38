"""Séries : des données suivies d'un document à l'autre, recalculées à partir des enregistrements.

Une série vit dans `series/<serie>/`, toujours sous la même forme (docs/format.md, section 9) :
- `serie.json` : métadonnées, preuves, contrôles, et `cles` (clé, intitulé courant, anciens intitulés) ;
- `entites.jsonl` : une ligne par entité suivie, avec ses `etats` (si la série en a) et tous ses `points` ;
- `entites.octets.json` : la plage d'octets de chaque ligne, d'où `entites/<clé>.json` (Worker, `lpa38 servir`) ;
- `points.parquet` : tous les points, pour l'analyse (SQL, DuckDB).

Un dossier n'a qu'un type de clé. Rien n'y est saisi à la main : `lpa38 series` réécrit tout à partir
de `corpus/` et des référentiels (`referentiels/entites/`).
"""
import json
import os
import re
import unicodedata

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


def cellule(t, i, j):
    """La clé de l'observation (i, j) du tableau `t` dans son édition (`docs/format.md`, section 7) : ce que le
    point d'une série tiré d'un schéma porte à côté de sa `source`."""
    return {"tableau": t["id"], "rangee": i, "colonne": j}


def tableaux(doc_path, garder, avant=False):
    """Les tableaux d'une édition que `garder` retient (par exemple ceux qu'un schéma de famille a lus, `famille`),
    dans l'ordre de `tableaux.jsonl`. Avec `avant`, [(tableau, blocs qui le précèdent)] : les titres et paragraphes
    imprimés avant lui, le plus proche en dernier (ce qui dit ce que valent ses colonnes, quand ni le tableau ni
    son schéma ne le disent)."""
    with open(os.path.join(doc_path, "tableaux.jsonl")) as f:
        tabs = [t for t in (json.loads(l) for l in f if l.strip()) if garder(t)]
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
