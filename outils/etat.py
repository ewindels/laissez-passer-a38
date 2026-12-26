"""Vérifie la forme de l'état du corpus (`etat/`, voir son README).

L'état est écrit par l'atelier (`a38md.etat`). Le vérificateur ne recalcule pas l'état : il vérifie que chaque
ligne se lit, que les anomalies d'un fichier sont triées et uniques, et qu'un fichier d'anomalies répond à un
document.
"""

import json
import pathlib

RACINE = pathlib.Path(__file__).resolve().parent.parent


def _lignes(f, es):
    for n, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        try:
            x = json.loads(ligne)
        except ValueError:
            es.append(f"ligne {n} : JSON illisible")
            continue
        if not isinstance(x, dict):
            es.append(f"ligne {n} : un objet JSON par ligne")
            continue
        yield n, x


def verifier():
    """{chemin: [erreurs]} des fichiers de l'état."""
    erreurs = {}
    etat = RACINE / "etat"
    for f in sorted((etat / "documents").rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(etat / "documents")
        es = []
        if (
            f.suffix != ".jsonl"
            or not (RACINE / "documents" / rel.with_suffix(".md")).exists()
        ):
            es.append(
                "un fichier d'anomalies répond à un document (même chemin, en .jsonl)"
            )
        cles = []
        for n, a in _lignes(f, es):
            if not all(isinstance(a.get(c), str) for c in ("id", "controle")):
                es.append(f"ligne {n} : il faut id et controle")
            else:
                cles.append((a["controle"], a["id"]))
        if cles != sorted(cles) or len(set(cles)) != len(cles):
            es.append("les anomalies sont triées par contrôle et par id, sans doublon")
        if es:
            erreurs[f"etat/documents/{rel}"] = es
    return erreurs
