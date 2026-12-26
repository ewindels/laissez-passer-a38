"""Vérifie la forme de l'état du corpus (`etat/`, voir son README).

L'état est écrit par l'atelier (`a38md.etat`). Le vérificateur ne le recalcule pas : il vérifie seulement que
chaque ligne se lit, et que les anomalies sont triées et uniques, pour que le diff d'une PR soit fiable.
"""

import json
import pathlib

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOSSIER = "etat"
CHAMPS = {
    "anomalies.jsonl": ("id", "controle"),
    "documents.jsonl": ("doc", "points", "anomalies"),
}


def verifier():
    """{chemin: [erreurs]} des fichiers de l'état."""
    erreurs = {}
    for nom, champs in CHAMPS.items():
        f = RACINE / DOSSIER / nom
        if not f.exists():
            continue
        es, cles = [], []
        for n, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            try:
                x = json.loads(ligne)
            except ValueError:
                es.append(f"ligne {n} : JSON illisible")
                continue
            if not isinstance(x, dict) or any(c not in x for c in champs):
                es.append(f"ligne {n} : il faut {', '.join(champs)}")
                continue
            cles.append(
                (x[champs[1]], x[champs[0]]) if nom == "anomalies.jsonl" else x["doc"]
            )
        if cles != sorted(cles):
            es.append("les lignes ne sont pas triées")
        if len(set(cles)) != len(cles):
            es.append("une ligne revient deux fois")
        if es:
            erreurs[f"{DOSSIER}/{nom}"] = es
    return erreurs
