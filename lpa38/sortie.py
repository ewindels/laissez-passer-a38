"""Lire et écrire les tableaux d'un document construit (`corpus/<collection>/<doc-id>/tableaux.jsonl`, et un
fichier par tableau dans `tableaux/`).

Un tableau par ligne, dans l'ordre des blocs. Sur le site, le CSV se génère côté client depuis le HTML.
"""
import json
import os

from . import schemas, structure

TABLES = "tableaux.jsonl"
TABLES_DIR = "tableaux"  # un fichier par tableau, lu par un simple GET


def load_tables(out):
    """{identifiant: tableau} pour le document construit dans `out`."""
    p = os.path.join(out, TABLES)
    if not os.path.exists(p):
        return {}
    return parse_tables(open(p).read())


def parse_tables(text):
    return {t["id"]: t for t in map(json.loads, text.splitlines()) if t}


def write_tables(out, tables):
    """Écrit `tableaux.jsonl` et rend les plages d'octets UTF-8 `{id: [debut, fin]}`."""
    offsets = {}
    if not tables:
        return offsets
    pos = 0
    with open(os.path.join(out, TABLES), "wb") as f:
        for t in tables:
            raw = (json.dumps(t, ensure_ascii=False) + "\n").encode("utf-8")
            f.write(raw)
            offsets[t["id"]] = [pos, pos + len(raw)]
            pos += len(raw)
    return offsets


def table_file(tid):
    """Le chemin, dans le dossier du document, du fichier d'un tableau."""
    return f"{TABLES_DIR}/{tid}.json"


def write_table_files(out, doc_id, tables, ecarts):
    """Un fichier JSON par tableau (`tableaux/<id>.json`) : le tableau tel que dans `tableaux.jsonl`, et ses
    observations au format long (`structure.observations`), avec ce qu'en dit le contrôle `totaux-tableaux`.
    Dans une observation, un champ vide (rien, faux, liste vide) est omis."""
    d = os.path.join(out, TABLES_DIR)
    os.makedirs(d, exist_ok=True)
    par = {}
    for e in ecarts:
        par.setdefault(e["tableau"], []).append(e)
    for t in tables:
        with open(os.path.join(out, table_file(t["id"])), "w") as f:
            obs = [{k: v for k, v in o.items() if v is not None and v is not False and v != []}  # 0 reste
                   for o in structure.observations(t, par.get(t["id"], []))]
            json.dump({"doc": doc_id, **t, "observations": obs}, f, ensure_ascii=False, separators=(",", ":"))


# Le schéma des observations (Frictionless Table Schema) : nom, type Table Schema, type Parquet, sens.
CHAMPS_OBSERVATIONS = (
    ("doc", "string", "string", "identifiant du document"),
    ("tableau", "string", "string", "identifiant du tableau dans le document"),
    ("rangee", "integer", "int32", "rang de la rangée dans les lignes du tableau"),
    ("colonne", "integer", "int32", "rang de la colonne"),
    ("page", "integer", "int32", "page du PDF où la rangée est imprimée"),
    ("valeur", "number", "float64", "le nombre ; vide quand la cellule dit qu'il manque"),
    ("etat", "string", "string", "vide pour un nombre ; sinon nc, nd ou neant (« - », « ε »)"),
    ("texte", "string", "string", "la cellule telle qu'imprimée"),
    ("unite", "string", "string", "l'unité du tableau, ou celle de l'en-tête de la colonne"),
    ("rangee_code", "string", "string", "le code en tête du libellé de la rangée (« 06 », « 05-83 »)"),
    ("rangee_libelle", "string", "string", "le libellé complet de la rangée"),
    ("rangee_chemin", "array", "list<string>", "clés de groupe, libellés des parents, puis libellé de la rangée"),
    ("ligne", "integer", "int32", "rang de la ligne d'une rangée imprimée sur plusieurs lignes"),
    ("ligne_nom", "string", "string", "nom de cette ligne quand l'en-tête l'imprime (« Consommation »)"),
    ("colonne_libelle", "string", "string", "le libellé le plus précis de l'en-tête de la colonne"),
    ("colonne_chemin", "array", "list<string>", "libellés de l'en-tête de la colonne, du plus général au plus précis"),
    ("agregat", "boolean", "bool", "total, sous-total ou parent : ne pas l'additionner avec ses termes"),
    ("role", "string", "string", "vide pour une donnée ; dont (partie d'une autre rangée), ecart (une différence)"),
    ("controle", "string", "string", "verifie, ecart-structure, ecart-source, ecart-reconnu, ou vide"),
    ("defaut", "string", "string", "invariant de l'extraction violé par la cellule (deux-montants, hors-colonne)"),
)


def ligne_famille(t, idx, o):
    """La ligne d'une observation `o` du tableau `t` dans la ressource de sa famille (`famille`, d'index
    `idx`), ou None si sa cellule n'est pas dans la famille : ses dimensions nommées, son montant, et la clé
    de l'observation."""
    f = t["famille"]
    dims = schemas.dimensions(idx, o["rangee"], o["colonne"])
    if dims is None:
        return None
    return {"doc": t["doc"], "tableau": t["id"], "rangee": o["rangee"], "colonne": o["colonne"], "forme": f["forme"],
            "mission": f.get("mission"), **dims, "montant": o.get("valeur"), "etat": o.get("etat"),
            "unite": UNITES.get(o.get("unite"), o.get("unite")) or "€"}


UNITES = {"euros": "€", "en euros": "€"}
TYPES_PARQUET = {"string": "string", "integer": "int32", "number": "float64"}


def write_package(root, collection, entries):
    """Le paquet Frictionless d'une collection : `observations.parquet` (les observations de toutes ses
    éditions construites, lues dans leurs fichiers de tableaux), une ressource par famille de tableaux qui
    a un schéma (`<famille>.parquet`, ses observations avec leurs dimensions nommées, `schemas.py`), et
    `datapackage.json` (leurs schémas)."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    cols = {nom: [] for nom, *_ in CHAMPS_OBSERVATIONS}
    familles = {}
    docs = []
    for e in sorted(entries, key=lambda e: (e.get("millesime") or 0, e["id"])):
        d = os.path.join(root, "corpus", collection, e["id"], TABLES_DIR)
        if not os.path.isdir(d):
            continue
        docs.append(e)
        for name in sorted(os.listdir(d)):
            t = json.load(open(os.path.join(d, name)))
            idx = schemas.index(t["famille"]) if t.get("famille") else None
            for o in t["observations"]:
                o = dict(o, doc=t["doc"], tableau=t["id"], valeur=float(o["valeur"]) if "valeur" in o else None)
                for nom, tt, _, _ in CHAMPS_OBSERVATIONS:
                    cols[nom].append(o.get(nom, False if tt == "boolean" else [] if tt == "array" else None))
                if idx and (ligne := ligne_famille(t, idx, o)) is not None:
                    familles.setdefault(t["famille"]["nom"], []).append(ligne)
    if not docs:
        return
    types = {"string": pa.string(), "int32": pa.int32(), "float64": pa.float64(), "bool": pa.bool_(),
             "list<string>": pa.list_(pa.string())}
    schema = pa.schema([(nom, types[pt]) for nom, _, pt, _ in CHAMPS_OBSERVATIONS])
    base = os.path.join(root, "corpus", collection)
    pq.write_table(pa.table(cols, schema=schema), os.path.join(base, "observations.parquet"), compression="zstd")
    ressources = []
    for nom, lignes in sorted(familles.items()):
        sch = schemas.charger(nom, root)
        champs = sch["champs"]
        pq.write_table(pa.table({c: [x.get(c) for x in lignes] for c, *_ in champs},
                                schema=pa.schema([(c, getattr(pa, TYPES_PARQUET[tt])()) for c, tt, _ in champs])),
                       os.path.join(base, f"{nom}.parquet"), compression="zstd")
        cle = ["doc", "tableau", "rangee", "colonne"]
        ressources.append({
            "name": nom, "title": sch["titre"], "path": f"{nom}.parquet", "format": "parquet",
            "mediatype": "application/vnd.apache.parquet",
            "description": f"Les observations des tableaux de la famille {nom}, rangées en dimensions nommées et "
                           f"stables par son schéma (referentiels/schemas/{nom}.json). Chaque ligne renvoie à son "
                           "observation générique (doc, tableau, rangee, colonne).",
            "schema": {"fields": [{"name": c, "type": tt, "description": sens} for c, tt, sens in champs],
                       "primaryKey": cle,
                       "foreignKeys": [{"fields": cle, "reference": {"resource": "observations", "fields": cle}}]},
        })
    paquet = {
        "name": collection.replace("/", "-"),
        "title": f"{docs[0]['titre']} — observations des tableaux",
        "description": "Une observation par nombre des tableaux de la collection, avec ce que mesurent sa rangée "
                       "et sa colonne, son unité, et ce qu'en dit le contrôle des totaux. Chaque observation "
                       "renvoie à sa cellule (doc, tableau, rangee, colonne), donc à sa page du PDF.",
        "licenses": [{"name": "etalab-2.0", "title": "Licence Ouverte / Open Licence 2.0",
                      "path": "https://www.etalab.gouv.fr/licence-ouverte-open-licence/"}],
        "sources": [{"title": e["titre"] + (f" ({e['millesime']})" if e.get("millesime") else ""), "path": e["url_pdf"]}
                    for e in docs if e.get("url_pdf")],
        "resources": [{
            "name": "observations", "path": "observations.parquet", "format": "parquet",
            "mediatype": "application/vnd.apache.parquet",
            "schema": {"fields": [{"name": nom, "type": tt, "description": sens} for nom, tt, _, sens in CHAMPS_OBSERVATIONS],
                       "primaryKey": ["doc", "tableau", "rangee", "colonne"]},
        }] + ressources,
    }
    with open(os.path.join(base, "datapackage.json"), "w") as f:
        json.dump(paquet, f, ensure_ascii=False, indent=1)
