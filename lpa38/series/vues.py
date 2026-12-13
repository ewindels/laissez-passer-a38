"""Deux vues d'une série pour les agents, en Markdown, découpées par plages d'octets comme le texte d'un
document (le Worker sert `<nom>/<id>.md` depuis `<nom>.md` et `<nom>.octets.json`) :

- `cles/<id>.md` : l'index des clés, en morceaux qu'on parcourt d'un mot à la clé (`racine`, puis mission,
  programme, indicateur selon la série), sans télécharger `serie.json` ;
- `resume/<clé>.md` : une entité en bref, une valeur par année et par colonne (celle de la dernière édition
  qui la donne, avec sa source), au lieu de tous ses points (`entites/<clé>.json`).
"""

import difflib
import json
import os
import re
import unicodedata
import urllib.parse
from collections import defaultdict

CLES, RESUME = "cles", "resume"
FICHIERS = (f"{CLES}.md", f"{CLES}.octets.json", f"{RESUME}.md", f"{RESUME}.octets.json")
CREDITS = "credits-budgetaires"  # ses missions et programmes donnent leur titre aux groupes des autres séries
COLONNES_CREDITS = (
    ("cp", "prevision", "lfi"),
    ("cp", "realisation", "execution"),
    ("ae", "realisation", "execution"),
)
_MOTS_VIDES = frozenset({
    "de", "du", "des", "la", "le", "les", "au", "aux", "en", "et", "ou",
    "pour", "sur", "par", "dans", "avec", "sans", "un", "une", "son", "sa",
    "ses", "leur", "leurs", "ce", "ces", "qui", "que", "dont", "est", "sont",
    "sous", "vers", "entre", "tous", "tout", "toute", "toutes",
    "relative", "relatif", "relatives", "relatifs", "concernant", "titre",
})

# Ce qui distingue deux colonnes du résumé, par série ; le reste (référence d'une cible, édition) se
# résout en prenant la dernière édition. Les points par titre (`titre`) des crédits restent dans le JSON.
DIMENSIONS = {
    "credits-budgetaires": ("grandeur", "nature", "reference"),
    "indicateurs-performance": ("nature",),
    "depenses-fiscales": ("grandeur", "nature", "categorie"),
    "recettes-fiscales": ("nature", "reference"),
    "emplois": ("grandeur", "nature", "reference"),
    "exonerations-sociales": ("nature", "reference"),
    "recettes-sociales": ("nature",),
    "composante-carbone": ("nature",),
    "cpf": ("grandeur", "nature", "reference"),
}
DIMENSIONS_DEFAUT = ("grandeur", "nature")
MOTS = {"ae": "AE", "cp": "CP", "cout": "coût", "depense": "dépense", "etpt": "ETPT", "sorties": "sorties", "entrees": "entrées", "schema-emplois": "schéma d'emplois", "beneficiaires": "bénéficiaires", "nombre": "nombre",
        "realisation": "réalisé", "prevision": "prévu", "cible": "cible", "prevision-actualisee": "prévision actualisée",
        "lfi": "LFI", "plf": "PLF", "plfss": "PLFSS", "tendanciel": "tendanciel", "constate": "constaté", "realise": "réalisé", "provisoire": "provisoire",
        "comptes-clos": "comptes clos", "budget-initial": "budget initial", "budget-rectificatif": "budget rectificatif",
        "hypothese-basse": "hyp. basse", "hypothese-haute": "hyp. haute",
        "lfi-yc-fdc": "LFI y.c. fonds de concours", "execution": "",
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
    if serie == "exonerations-sociales":
        p = e.get("perimetre") or "robss"
        noms_p = {"robss": "Champ ROBSS", "hors-robss": "Champ hors ROBSS", "asso": "Total ASSO"}
        return [(f"perimetre:{p}", noms_p.get(p, p))]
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
    suffixe = " ⚠" if p.get("non_verifie") else ""
    if p.get("etat") not in (None, "chiffre"):
        return (p.get("brut") or p["etat"]) + suffixe
    v = p.get("valeur")
    if isinstance(v, float) and v.is_integer() and abs(v) > 999:
        v = int(v)
    if isinstance(v, int):
        return f"{v:,}".replace(",", " ") + suffixe
    return (str(v).replace(".", ",") if v is not None else (p.get("brut") or "")) + suffixe


def _colonne(p, dims):
    mots = (MOTS.get(str(p.get(d)), str(p.get(d))) for d in dims if p.get(d) not in (None, ""))
    return " ".join(m for m in mots if m)


def _nettoyer_intitule(s):
    """Intitulé en minuscules ASCII sans accents, sans mentions entre parenthèses ni ponctuation."""
    s = "".join(c for c in unicodedata.normalize("NFKD", (s or "").casefold()) if not unicodedata.combining(c))
    s = re.sub(r"\([^)]*\)", " ", s)
    return " ".join(re.findall(r"[a-z0-9]+", s))


def _mots_significatifs(s):
    out = set()
    for w in _nettoyer_intitule(s).split():
        if len(w) < 3 or w in _MOTS_VIDES:
            continue
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        out.add(w)
    return out


def detecter_ruptures_intitule(e):
    """Repère les ruptures importantes d'intitulé entre deux périodes d'éditions successives d'une entité :
    changement radical de libellé (faible recouvrement lexical et faible similarité), ou trou pluriannuel
    (≥ 3 ans) avec changement marqué. Rend `[{de, a, periode_avant, periode_apres, avant, apres}]`."""
    par_mil = {}
    for x in e.get("intitules") or e.get("libelles") or ():
        t = " ".join(str(x.get("intitule") or x.get("libelle") or "").split())
        if not t:
            continue
        for m in x.get("millesimes") or x.get("editions") or ():
            par_mil[m] = t
    occs = sorted(par_mil.items())
    if len(occs) < 2:
        return []
    indices = []
    for i in range(len(occs) - 1):
        (m1, t1), (m2, t2) = occs[i], occs[i + 1]
        n1, n2 = _nettoyer_intitule(t1), _nettoyer_intitule(t2)
        if not n1 or not n2 or n1 == n2:
            continue
        ta, tb = _mots_significatifs(t1), _mots_significatifs(t2)
        if not ta or not tb or ta == tb:
            continue
        recouvrement = len(ta & tb) / min(len(ta), len(tb))
        sim = difflib.SequenceMatcher(None, n1, n2).ratio()
        ecart = m2 - m1
        if (recouvrement < 0.25 and sim < 0.5) or (ecart >= 3 and recouvrement < 0.5 and sim < 0.6):
            indices.append(i)
    ruptures = []
    for k, i in enumerate(indices):
        m1, t1 = occs[i]
        m2, t2 = occs[i + 1]
        debut_avant = occs[0][0] if k == 0 else occs[indices[k - 1] + 1][0]
        fin_apres = occs[-1][0] if k + 1 == len(indices) else occs[indices[k + 1]][0]
        ruptures.append({
            "de": m1,
            "a": m2,
            "periode_avant": f"{debut_avant}–{m1}" if debut_avant != m1 else str(m1),
            "periode_apres": f"{m2}–{fin_apres}" if m2 != fin_apres else str(m2),
            "avant": t1,
            "apres": t2,
        })
    return ruptures


def _dernier(ps):
    return max(ps, key=lambda p: (p.get("millesime") or 0, p.get("document_type") == "rap"))


def _tableau_credits(points):
    """Tableau pivoté compact pour `credits-budgetaires` : une ligne par année (`CP prévu LFI`,
    `CP réalisé`, `AE réalisé`, `Source principale`)."""
    par_annee = defaultdict(lambda: defaultdict(list))
    cibles = set(COLONNES_CREDITS)
    for p in points:
        if p.get("titre"):
            continue
        cle_col = (p.get("grandeur"), p.get("nature"), p.get("reference"))
        if cle_col in cibles:
            par_annee[p.get("annee")][cle_col].append(p)
    if not par_annee:
        return ["Aucune valeur LFI ou réalisée."
                + (" Les autres colonnes (PLF, LFI y.c. fonds de concours, AE prévu, détail par titre) sont dans le JSON."
                   if points else "")]
    cp_lfi_k, cp_real_k, ae_real_k = COLONNES_CREDITS
    lignes = [
        "| Année | CP prévu LFI | CP réalisé | AE réalisé | Source principale |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for annee in sorted(par_annee, key=lambda a: a or 0):
        cols = par_annee[annee]
        cp_lfi = _dernier(cols[cp_lfi_k]) if cp_lfi_k in cols else None
        cp_real = _dernier(cols[cp_real_k]) if cp_real_k in cols else None
        ae_real = _dernier(cols[ae_real_k]) if ae_real_k in cols else None
        source = next((p.get("source") for p in (cp_real, ae_real, cp_lfi) if p and p.get("source")), "")
        lignes.append(
            f"| {annee or ''} | {_valeur(cp_lfi) if cp_lfi else '—'} | "
            f"{_valeur(cp_real) if cp_real else '—'} | {_valeur(ae_real) if ae_real else '—'} | {source} |"
        )
    return lignes


def resume(serie, e, points):
    """Une entité en bref : en-tête (avec alerte en cas de rupture d'intitulé), puis tableau pivoté par année
    pour `credits-budgetaires`, ou une ligne par année et colonne pour les autres séries."""
    unites = {p.get("unite") for p in points if p.get("unite")}
    lignes = [f"# {_intitule(e)}", ""]
    ruptures = detecter_ruptures_intitule(e)
    nv_sources = sorted({p["source"] for p in points if p.get("non_verifie") and p.get("source")})
    if ruptures or nv_sources:
        for r in ruptures:
            lignes.append(
                f"> ⚠ Rupture d'intitulé détectée entre {r['de']} et {r['a']} : "
                f"« {r['avant']} » ({r['periode_avant']}) → « {r['apres']} » ({r['periode_apres']})."
            )
        if nv_sources:
            extrait = ", ".join(f"`{s}`" for s in nv_sources[:5]) + ("…" if len(nv_sources) > 5 else "")
            lignes.append(
                f"> ⚠ Données non vérifiées : {len(nv_sources)} tableau(x) source en écart non corrigé "
                f"(`totaux-tableaux` ou `coherence-credits`) : {extrait} — vérifier sur le PDF source."
            )
        lignes.append("")
    lignes.append(f"- Clé : `{e['cle']}` (série {serie}) ; éditions : {_periode(e)}")
    for champ in ("mission", "programme"):
        if e.get(champ):
            lignes.append(f"- {champ.capitalize()} : `{e[champ]}`")
    if _anciens(e):
        lignes.append(f"- Anciens intitulés : {' ; '.join(_anciens(e)[:5])}")
    if len(unites) == 1:
        lignes.append(f"- Unité : {next(iter(unites))}")
    elif serie == CREDITS and unites:
        lignes.append(f"- Unités : {', '.join(sorted(unites))}")
    url_json = f"/series/{serie}/entites/{urllib.parse.quote(e['cle'], safe='')}.json"
    if serie == CREDITS:
        lignes += [
            f"- Tous les points (dont PLF, LFI y.c. fonds de concours, AE prévu et détail par titre), "
            f"avec la cellule de chaque valeur : `{url_json}`",
            "",
        ]
        lignes += _tableau_credits(points)
        return "\n".join(lignes) + "\n\n"
    lignes += [f"- Tous les points, avec la cellule de chaque valeur : `{url_json}`", ""]
    dims = DIMENSIONS.get(serie, DIMENSIONS_DEFAUT)
    groupes = defaultdict(list)
    for p in points:
        if p.get("titre"):
            continue
        groupes[(p.get("annee"), _colonne(p, dims))].append(p)
    if not groupes:
        lignes.append("Aucune valeur." + (" Le détail par titre est dans le JSON." if points else ""))
        return "\n".join(lignes) + "\n\n"
    unite_col = len(unites) != 1
    lignes += ["| Année | Colonne | Valeur |" + (" Unité |" if unite_col else "") + " Source | Éditions |",
               "| --- | --- | ---: |" + (" --- |" if unite_col else "") + " --- | ---: |"]
    for (annee, col), ps in sorted(groupes.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1])):
        der = _dernier(ps)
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
