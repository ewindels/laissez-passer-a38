"""Lire et écrire les tableaux d'un document construit (`corpus/<collection>/<doc-id>/tableaux.jsonl`).

Un tableau par ligne, dans l'ordre des blocs. Sur le site, le CSV se génère côté client depuis le HTML.
"""
import json
import os

TABLES = "tableaux.jsonl"


def load_tables(out):
    """{identifiant: tableau} pour le document construit dans `out`."""
    p = os.path.join(out, TABLES)
    if not os.path.exists(p):
        return {}
    return parse_tables(open(p).read())


def parse_tables(text):
    return {t["id"]: t for t in map(json.loads, text.splitlines()) if t}


def write_tables(out, tables):
    if not tables:
        return
    with open(os.path.join(out, TABLES), "w") as f:
        for t in tables:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
