"""Deux vues d'une série pour les agents, en Markdown, découpées par plages d'octets comme le texte d'un
document (le Worker sert `<nom>/<id>.md` depuis `<nom>.md` et `<nom>.octets.json`) :

- `cles/<id>.md` : l'index des clés, en morceaux qu'on parcourt d'un mot à la clé (`racine`, puis mission,
  programme, indicateur selon la série), sans télécharger `serie.json` ;
- `resume/<clé>.md` : une entité en bref, une valeur par année et par colonne (celle de la dernière édition
  qui la donne, avec sa source), au lieu de tous ses points (`entites/<clé>.json`).
"""

import json
import os
import urllib.parse
from collections import defaultdict

CLES, RESUME = "cles", "resume"
FICHIERS = (f"{CLES}.md", f"{CLES}.octets.json", f"{RESUME}.md", f"{RESUME}.octets.json")
CREDITS = "credits-budgetaires"  # ses missions et programmes donnent leur titre aux groupes des autres séries

# Ce qui distingue deux colonnes du résumé, par série ; le reste (référence d'une cible, édition) se
# résout en prenant la dernière édition. Les points par titre (`titre`) des crédits restent dans le JSON.
DIMENSIONS = {
    "credits-budgetaires": ("grandeur", "nature", "reference"),
    "indicateurs-performance": ("nature",),
    "depenses-fiscales": ("grandeur", "nature", "categorie"),
    "recettes-fiscales": ("nature", "reference"),
    "emplois": ("grandeur", "nature", "reference"),
}
DIMENSIONS_DEFAUT = ("grandeur", "nature")
MOTS = {"ae": "AE", "cp": "CP", "cout": "coût", "etpt": "ETPT", "sorties": "sorties", "entrees": "entrées", "schema-emplois": "schéma d'emplois", "beneficiaires": "bénéficiaires", "nombre": "nombre",
        "realisation": "réalisé", "prevision": "prévu", "cible": "cible", "prevision-actualisee": "prévision actualisée",
        "lfi": "LFI", "plf": "PLF", "lfi-yc-fdc": "LFI y.c. fonds de concours", "execution": "",
        "revise": "révisé", "lfr": "LFR", "menages": "ménages", "entreprises-et-menages": "entreprises et ménages"}


def _titre_cle(cle, titres):
    if cle in titres:
        return titres[cle]
    reste = cle.split(":", 1)[-1]
    return reste.replace("-", " ").capitalize() if not reste.startswith("P") else reste


def _groupes(serie, e, titres):
    """Le chemin de groupes `[(id, titre)]` d'une entité dans l'index de sa série (vide : à la racine)."""
    if serie == "emplois":
        return [(e["mission"] or "mission:inconnue", _titre_cle(e["mission"] or "mission:inconnue", titres))]
    if serie == "credits-budgetaires":
        return [] if e.get("niveau") == "mission" else [(e["mission"], _titre_cle(e["mission"], titres))]
    if serie == "indicateurs-performance":
        prog = e.get("programme")
        g2 = (prog, f"{prog.split(':')[1]} – {_titre_cle(prog, titres)}") if prog else \
            (f"{e['mission']}:mission", "Indicateurs de mission")
        ind = e.get("indicateur_courant") or {}
        num = ind.get("numero") or "sans-numero"
        return [(e["mission"], _titre_cle(e["mission"], titres)), g2,
                (f"{g2[0]}:{num}", " ".join(x for x in (ind.get("numero"), ind.get("intitule")) if x) or "Sans numéro")]
    if serie == "depenses-fiscales":
        r = (e.get("rubrique") or "Sans rubrique").strip()
        return [(f"rubrique:{r.casefold()}", r[0].upper() + r[1:].lower())]
    return []


def _intitule(e):
    for champ in ("intitule_courant", "libelle_courant"):
        if e.get(champ):
            return " ".join(str(e[champ]).split())
    return e["cle"]


def _forme(t):
    """Un intitulé sans ce qui ne le change pas pour un lecteur (apostrophe typographique, casse, espaces)."""
    return " ".join(t.replace("’", "'").casefold().split())


def _anciens(e):
    vus, formes = [], {_forme(_intitule(e))}
    for x in e.get("intitules") or e.get("libelles") or ():
        t = " ".join(str(x.get("intitule") or x.get("libelle") or "").split())
        if t and _forme(t) not in formes:
            vus.append(t)
            formes.add(_forme(t))
    return vus


def _periode(e):
    ed = e.get("editions") or {}
    a, z = ed.get("premiere"), ed.get("derniere")
    return f"{a}–{z}" if a and z and a != z else str(a or z or "")


def _decouper(morceaux):
    """`[(id, texte)]` → (texte entier, `{id: [debut, fin]}`)."""
    out, octets, pos = [], {}, 0
    for mid, texte in morceaux:
        b = texte.encode("utf-8")
        octets[mid] = [pos, pos + len(b)]
        out.append(b)
        pos += len(b)
    return b"".join(out), octets


def index(serie, entites, titres):
    """Les morceaux de l'index des clés : `racine` (les groupes du premier rang et les entités hors groupe),
    puis un morceau par groupe (ses sous-groupes, puis ses entités : intitulé, clé, éditions, anciens
    intitulés)."""
    base = f"/series/{serie}"
    arbre = {"id": "racine", "titre": f"Série {serie}", "enfants": {}, "entites": []}
    for e in entites:
        n = arbre
        for gid, gtitre in _groupes(serie, e, titres):
            n = n["enfants"].setdefault(gid, {"id": gid, "titre": gtitre, "enfants": {}, "entites": []})
        n["entites"].append(e)

    def compte(n):
        return len(n["entites"]) + sum(compte(c) for c in n["enfants"].values())

    morceaux, a_lire = [], [arbre]
    while a_lire:
        n = a_lire.pop(0)
        lignes = [f"# {n['titre']}", ""]
        if n is arbre:
            lignes += [f"Index des clés de la série. Un groupe se lit à `{base}/cles/<id>.md` ; une entité en bref à "
                       f"`{base}/resume/<clé>.md`, en entier (tous ses points) à `{base}/entites/<clé>.json`. La clé "
                       "s'écrit encodée comme par `encodeURIComponent` (`:` → `%3A`).", ""]
        for c in sorted(n["enfants"].values(), key=lambda c: c["titre"].casefold()):
            lignes.append(f"- {c['titre']} · `{c['id']}` · {compte(c)} clé{'s' if compte(c) > 1 else ''}")
            a_lire.append(c)
        if n["enfants"] and n["entites"]:
            lignes.append("")
        rang = {"mission": 0, "programme": 1, "action": 2}  # crédits : chaque programme, puis ses actions
        for e in sorted(n["entites"], key=lambda e: (e.get("programme") or "", rang.get(e.get("niveau"), 3),
                                                     _intitule(e).casefold())):
            anciens = _anciens(e)
            ex = f" · avant : {' ; '.join(anciens[:2])}{' …' if len(anciens) > 2 else ''}" if anciens else ""
            lignes.append(f"- {_intitule(e)} · `{e['cle']}` · {_periode(e)}{ex}")
        morceaux.append((n["id"], "\n".join(lignes) + "\n\n"))
    return _decouper(morceaux)


def _valeur(p):
    if p.get("etat") not in (None, "chiffre"):
        return p.get("brut") or p["etat"]
    v = p.get("valeur")
    if isinstance(v, float) and v.is_integer() and abs(v) > 999:
        v = int(v)
    if isinstance(v, int):
        return f"{v:,}".replace(",", " ")
    return str(v).replace(".", ",") if v is not None else (p.get("brut") or "")


def _colonne(p, dims):
    mots = (MOTS.get(str(p.get(d)), str(p.get(d))) for d in dims if p.get(d) not in (None, ""))
    return " ".join(m for m in mots if m)


def resume(serie, e, points):
    """Une entité en bref : en-tête, puis une ligne par année et colonne, avec la valeur de la dernière
    édition qui la donne, sa source et, si les éditions ne s'accordent pas, le nombre de valeurs lues."""
    dims = DIMENSIONS.get(serie, DIMENSIONS_DEFAUT)
    groupes = defaultdict(list)
    for p in points:
        if p.get("titre"):
            continue
        groupes[(p.get("annee"), _colonne(p, dims))].append(p)
    unites = {p.get("unite") for p in points if p.get("unite")}
    lignes = [f"# {_intitule(e)}", "", f"- Clé : `{e['cle']}` (série {serie}) ; éditions : {_periode(e)}"]
    for champ in ("mission", "programme"):
        if e.get(champ):
            lignes.append(f"- {champ.capitalize()} : `{e[champ]}`")
    if _anciens(e):
        lignes.append(f"- Anciens intitulés : {' ; '.join(_anciens(e)[:5])}")
    if len(unites) == 1:
        lignes.append(f"- Unité : {next(iter(unites))}")
    lignes += [f"- Tous les points, avec la cellule de chaque valeur : "
               f"`/series/{serie}/entites/{urllib.parse.quote(e['cle'], safe='')}.json`", ""]
    if not groupes:
        lignes.append("Aucune valeur." + (" Le détail par titre est dans le JSON." if points else ""))
        return "\n".join(lignes) + "\n\n"
    unite_col = len(unites) != 1
    lignes += ["| Année | Colonne | Valeur |" + (" Unité |" if unite_col else "") + " Source | Éditions |",
               "| --- | --- | ---: |" + (" --- |" if unite_col else "") + " --- | ---: |"]
    for (annee, col), ps in sorted(groupes.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1])):
        der = max(ps, key=lambda p: (p.get("millesime") or 0, p.get("document_type") == "rap"))
        valeurs = {(p.get("valeur"), p.get("etat")) for p in ps}
        eds = len({p.get("edition") for p in ps})
        accord = f"{eds}" + (f" (≠ {len(valeurs)} valeurs)" if len(valeurs) > 1 else "")
        lignes.append(f"| {annee or ''} | {col} | {_valeur(der)} |" + (f" {der.get('unite') or ''} |" if unite_col else "")
                      + f" {der.get('source') or ''} | {accord} |")
    return "\n".join(lignes) + "\n\n"


def _titres(d):
    """Intitulés des missions et programmes, lus dans l'index des crédits budgétaires s'il est écrit."""
    p = os.path.join(os.path.dirname(d), CREDITS, "serie.json")
    if not os.path.exists(p):
        return {}
    return {c["cle"]: c["intitule"] for c in json.load(open(p)).get("cles", ()) if c.get("intitule")}


def ecrire(d, entites, par_cle):
    """Écrit `cles.md` et `resume.md` (et leurs octets) dans le dossier de la série `d`. `par_cle` : les
    points de chaque entité."""
    serie = os.path.basename(os.path.normpath(d))
    titres = {**_titres(d), **{e["cle"]: _intitule(e) for e in entites}}
    for nom, (texte, octets) in ((CLES, index(serie, entites, titres)),
                                 (RESUME, _decouper([(e["cle"], resume(serie, e, par_cle.get(e["cle"], [])))
                                                     for e in entites]))):
        with open(os.path.join(d, f"{nom}.md"), "wb") as f:
            f.write(texte)
        with open(os.path.join(d, f"{nom}.octets.json"), "w") as f:
            json.dump(octets, f, ensure_ascii=False, separators=(",", ":"))
