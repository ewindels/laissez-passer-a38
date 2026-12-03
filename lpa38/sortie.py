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
