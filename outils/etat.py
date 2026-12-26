"""Vérifie la forme de l'état du corpus (`etat/`, voir son README).

L'état est écrit par l'atelier (`a38md.etat`), sauf `decisions.jsonl`, écrit à la main. Le vérificateur ne
recalcule pas l'état : il vérifie que chaque ligne se lit, que les anomalies d'un fichier sont triées et uniques,
qu'un fichier d'anomalies répond à un document, et que chaque décision a une cause connue et une raison.
"""

import json
import pathlib

RACINE = pathlib.Path(__file__).resolve().parent.parent
CAUSES_CALCULEES = {"document", "source", "atelier", "a-qualifier"}
CAUSES_DECIDEES = {"document", "source", "atelier"}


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
            if not all(isinstance(a.get(c), str) for c in ("id", "controle", "cause")):
                es.append(f"ligne {n} : il faut id, controle et cause")
            elif a["cause"] not in CAUSES_CALCULEES:
                es.append(f"ligne {n} : cause inconnue : {a['cause']}")
            else:
                cles.append((a["controle"], a["id"]))
        if cles != sorted(cles) or len(set(cles)) != len(cles):
            es.append("les anomalies sont triées par contrôle et par id, sans doublon")
        if es:
            erreurs[f"etat/documents/{rel}"] = es
    f = etat / "decisions.jsonl"
    if f.exists():
        es, ids = [], []
        for n, d in _lignes(f, es):
            if (
                not isinstance(d.get("id"), str)
                or not str(d.get("raison") or "").strip()
            ):
                es.append(f"ligne {n} : une décision a un id et une raison")
            elif d.get("cause") not in CAUSES_DECIDEES:
                es.append(f"ligne {n} : la cause est document, source ou atelier")
            else:
                ids.append(d["id"])
        if len(set(ids)) != len(ids):
            es.append("une anomalie a une seule décision")
        if es:
            erreurs["etat/decisions.jsonl"] = es
    return erreurs
