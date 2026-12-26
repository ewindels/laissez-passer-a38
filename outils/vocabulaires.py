"""Lit et vérifie les vocabulaires des tags (`referentiels/vocabulaires/`, voir son README).

Un fichier `<cle>.yaml` par clé de tag. Le contrôle refuse un fichier mal formé, et, par rapport à une version
antérieure du corpus, une clé ou une valeur retirée, ou un nom canonique changé : un id publié ne bouge plus.
"""

import pathlib
import re
import subprocess

import yaml

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOSSIER = "referentiels/vocabulaires"
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
CHAMPS_CLE = {"cle", "sens", "valeurs", "ouvert", "forme", "regles"}
CHAMPS_VALEUR = {"nom", "motifs", "implique"}


def lire(textes):
    """{cle: vocabulaire} et {fichier: [erreurs]}, depuis {nom de fichier: texte YAML}."""
    vocs, erreurs = {}, {}
    for nom, texte in sorted(textes.items()):
        try:
            v = yaml.safe_load(texte)
        except yaml.YAMLError as e:
            erreurs[nom] = [f"YAML illisible : {e}"]
            continue
        es = forme(nom, v)
        if es:
            erreurs[nom] = es
        else:
            vocs[v["cle"]] = v
    for nom, cle in ((f"{c}.yaml", c) for c in list(vocs)):
        es = impliques(vocs[cle], vocs)
        if es:
            erreurs.setdefault(nom, []).extend(es)
    return vocs, erreurs


def forme(nom, v):
    if not isinstance(v, dict):
        return ["un vocabulaire est un dictionnaire"]
    es = [f"champ inconnu : {k}" for k in v if k not in CHAMPS_CLE]
    if v.get("cle") != nom.removesuffix(".yaml") or not ID.fullmatch(str(v.get("cle"))):
        es.append("`cle` doit être le nom du fichier, en minuscules et tirets")
    if not isinstance(v.get("sens"), str) or not v["sens"].strip():
        es.append("`sens` dit ce que la clé veut dire")
    valeurs = v.get("valeurs")
    if v.get("ouvert"):
        if valeurs is not None:
            es.append("une clé `ouvert` ne liste pas ses valeurs")
        if not regex_valide(v.get("forme")):
            es.append(
                "une clé `ouvert` donne la `forme` de ses ids (expression régulière)"
            )
    elif not isinstance(valeurs, dict) or not valeurs:
        es.append("`valeurs` liste les valeurs de la clé (ou la clé est `ouvert`)")
    else:
        for vid, val in valeurs.items():
            if not ID.fullmatch(str(vid)):
                es.append(f"{vid} : un id est en minuscules, chiffres et tirets")
            if (
                not isinstance(val, dict)
                or not isinstance(val.get("nom"), str)
                or not val["nom"].strip()
            ):
                es.append(f"{vid} : `nom` est le nom canonique")
                continue
            es += [
                f"{vid} : champ inconnu : {k}" for k in val if k not in CHAMPS_VALEUR
            ]
            es += [
                f"{vid} : motif invalide : {m}"
                for m in val.get("motifs", [])
                if not regex_valide(m)
            ]
    for r in v.get("regles", []) or []:
        if (
            not isinstance(r, dict)
            or not regex_valide(r.get("motif"))
            or not r.get("pourquoi")
        ):
            es.append("une règle a un `motif` valide, un `implique` et un `pourquoi`")
    return es


def regex_valide(m):
    if not isinstance(m, str) or not m:
        return False
    try:
        re.compile(m)
    except re.error:
        return False
    return True


def impliques(v, vocs):
    """Ce qu'une valeur ou une règle implique vise une clé et une valeur qui existent."""
    sources = [
        (vid, val.get("implique")) for vid, val in (v.get("valeurs") or {}).items()
    ]
    sources += [
        (f"règle {r.get('motif')}", r.get("implique"))
        for r in v.get("regles", []) or []
    ]
    es = []
    for qui, imp in sources:
        for cle, vid in (imp or {}).items():
            cible = vocs.get(cle)
            if cible is None:
                es.append(f"{qui} implique {cle}:{vid} ; aucune clé {cle}")
            elif not cible.get("ouvert") and vid not in cible.get("valeurs", {}):
                es.append(f"{qui} implique {cle}:{vid} ; {cle} n'a pas cette valeur")
    return es


def stabilite(anciens, nouveaux):
    """Ce qu'une modification retire ou renomme : {fichier: [erreurs]}."""
    erreurs = {}
    for cle, a in anciens.items():
        nom = f"{cle}.yaml"
        n = nouveaux.get(cle)
        if n is None:
            erreurs[nom] = [f"la clé {cle} est publiée : elle ne se retire pas"]
            continue
        es = []
        for vid, val in (a.get("valeurs") or {}).items():
            nv = (n.get("valeurs") or {}).get(vid)
            if nv is None:
                es.append(f"{cle}:{vid} est publiée : elle ne se retire pas")
            elif nv.get("nom") != val.get("nom"):
                es.append(
                    f"{cle}:{vid} : le nom canonique ne change pas ({val.get('nom')!r})"
                )
        if es:
            erreurs[nom] = es
    return erreurs


def textes(ref=None):
    """{nom de fichier: texte} du dossier, dans l'arbre de travail ou à un commit."""
    if ref is None:
        return {
            f.name: f.read_text(encoding="utf-8")
            for f in sorted((RACINE / DOSSIER).glob("*.yaml"))
        }
    noms = subprocess.run(
        ["git", "ls-tree", "--name-only", f"{ref}:{DOSSIER}"],
        cwd=RACINE,
        capture_output=True,
        text=True,
    )
    if noms.returncode:
        return {}
    return {
        n: subprocess.run(
            ["git", "show", f"{ref}:{DOSSIER}/{n}"],
            cwd=RACINE,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        for n in noms.stdout.split()
        if n.endswith(".yaml")
    }


def verifier(depuis=None):
    """{chemin: [erreurs]} des vocabulaires, et leur stabilité depuis `depuis` s'il est donné."""
    vocs, erreurs = lire(textes())
    if depuis:
        anciens, _ = lire(textes(depuis))
        for nom, es in stabilite(anciens, vocs).items():
            erreurs.setdefault(nom, []).extend(es)
    return {f"{DOSSIER}/{n}": es for n, es in erreurs.items()}
