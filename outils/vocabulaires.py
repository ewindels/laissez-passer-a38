"""Lit et vérifie les vocabulaires des tags (`referentiels/vocabulaires/`, voir son README).

Un fichier `<cle>.yaml` par clé de tag. Le contrôle refuse un fichier mal formé, et un `implique` vers une clé ou
une valeur qui n'existe pas.
"""

import pathlib
import re

import yaml

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOSSIER = "referentiels/vocabulaires"
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
CHAMPS_CLE = {"cle", "sens", "absent", "valeurs", "ouvert", "forme", "regles", "rattachement-avec", "exclusif-avec", "avec"}
CHAMPS_VALEUR = {"nom", "alias", "implique"}
CHAMPS_REGLE = {"motif", "implique", "pourquoi", "reciproque", "remplace-par"}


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
    if v.get("cle") != "unite" and (not isinstance(v.get("absent"), str) or not v["absent"].strip()):
        es.append("`absent` dit ce que veut dire l'absence de la clé")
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
            alias = val.get("alias")
            if alias is not None:
                if not isinstance(alias, list) or not all(isinstance(a, str) and a.strip() for a in alias):
                    es.append(f"{vid} : `alias` est une liste de libellés non vides")
    for r in v.get("regles", []) or []:
        if (
            not isinstance(r, dict)
            or not regex_valide(r.get("motif"))
            or not r.get("pourquoi")
            or not (r.get("implique") or r.get("remplace-par"))
        ):
            es.append("une règle a un `motif` valide, un `implique` ou un `remplace-par`, et un `pourquoi`")
        elif set(r) - CHAMPS_REGLE:
            es.append(f"règle {r['motif']} : champ inconnu : {', '.join(sorted(set(r) - CHAMPS_REGLE))}")
        elif "remplace-par" in r:
            es += remplacement(r["motif"], str(r["remplace-par"]), v)
    return es


def remplacement(motif, nouveau, v):
    """Un code remplacé l'est en une fois, par un code de la forme attendue qui n'est pas lui-même remplacé."""
    es = []
    if not v.get("ouvert") or not re.fullmatch(str(v.get("forme") or ""), nouveau):
        es.append(f"règle {motif} : `remplace-par` {nouveau} n'a pas la forme d'un code de la clé")
    if any("remplace-par" in x and regex_valide(x.get("motif")) and re.fullmatch(x["motif"], nouveau)
           for x in v["regles"] if isinstance(x, dict)):
        es.append(f"règle {motif} : {nouveau} est lui-même remplacé ; donne le dernier code")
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
    es = [
        f"rattachement-avec : aucune clé {c}" for c in v.get("rattachement-avec", []) or [] if c not in vocs
    ]
    es += [
        f"exclusif-avec : aucune clé {c}" for c in v.get("exclusif-avec", []) or [] if c not in vocs
    ]
    for cle, vid in (v.get("avec") or {}).items():
        cible = vocs.get(cle)
        if cible is None:
            es.append(f"avec : aucune clé {cle}")
        elif vid is not None and not cible.get("ouvert") and vid not in cible.get("valeurs", {}):
            es.append(f"avec : {cle} n'a pas la valeur {vid}")
    for qui, imp in sources:
        for cle, vid in (imp or {}).items():
            cible = vocs.get(cle)
            if cible is None:
                es.append(f"{qui} implique {cle}:{vid} ; aucune clé {cle}")
            elif not cible.get("ouvert") and vid not in cible.get("valeurs", {}):
                es.append(f"{qui} implique {cle}:{vid} ; {cle} n'a pas cette valeur")
    return es


def verifier():
    """{chemin: [erreurs]} des vocabulaires."""
    textes = {f.name: f.read_text(encoding="utf-8") for f in sorted((RACINE / DOSSIER).glob("*.yaml"))}
    _, erreurs = lire(textes)
    return {f"{DOSSIER}/{n}": es for n, es in erreurs.items()}
