"""Vérifie la forme de l'état du corpus (`etat/`, voir son README).

L'état est écrit par l'atelier (`a38md.etat`). Le vérificateur ne recalcule pas l'état : il vérifie que chaque
ligne se lit et ne porte que son détecteur et son lieu, que les anomalies d'un fichier sont triées et uniques,
et qu'un fichier d'anomalies répond à un document.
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
        textes = []
        for n, a in _lignes(f, es):
            lieux = [c for c in ("tableau", "page", "tableaux") if c in a]
            if not isinstance(a.get("controle"), str) or len(lieux) != 1 or set(a) - {"controle", "tag", *lieux}:
                es.append(f"ligne {n} : controle et un seul lieu (tableau, page ou tableaux), rien d'autre que tag")
            textes.append(json.dumps(a, ensure_ascii=False, sort_keys=True))
        if textes != sorted(set(textes)):
            es.append("les anomalies sont triées, sans doublon")
        if es:
            erreurs[f"etat/documents/{rel}"] = es
    return erreurs
