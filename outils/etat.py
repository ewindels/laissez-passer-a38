"""Calcule et vérifie l'état du corpus (`etat/`, voir `etat/README.md`).

    python3 -m outils.etat --depuis origin/main     # incrémental (~5 s) : texte modifié + tous les .tsv + effet
    python3 -m outils.etat                          # recalcul complet (tous les Markdown + tous les .tsv)
    python3 -m outils.etat <doc-id>…                # inspecter quelques documents sans écrire etat/

L'état suit les problèmes que les détecteurs trouvent, document par document :
`etat/documents/<chemin du document>.jsonl` tient les anomalies d'un document, `etat/resume.md` la vue d'ensemble.
Les contrôles sur les points (`hors-vocabulaire`, `cellules-indiscernables`, `contradiction`, `somme-des-actions`)
ne lisent que les fichiers `.tsv` de `points/`.
"""

import argparse
import collections
import json
import multiprocessing
import os
import pathlib
import re
import subprocess
import sys

from outils import points as op

RACINE = pathlib.Path(__file__).resolve().parent.parent

CONTROLES_POINTS = frozenset({
    "hors-vocabulaire",
    "cellules-indiscernables",
    "contradiction",
    "somme-des-actions",
})
# Ceux dont l'anomalie peut venir de la source elle-même : un erratum sans `correct` l'explique.
CONTROLES_SOURCE = frozenset({"contradiction", "somme-des-actions"})


# ---------------------------------------------------------------------------
# Vérification de forme de `etat/` (appelée par `outils/verifier.py`)
# ---------------------------------------------------------------------------

def _lignes(f, es):
    for n, ligne_txt in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        try:
            x = json.loads(ligne_txt)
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
    etat_dir = RACINE / "etat"
    for f in sorted((etat_dir / "documents").rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(etat_dir / "documents")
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
            if not isinstance(a.get("controle"), str) or len(lieux) != 1 or set(a) - {"controle", "tag", "source", *lieux}:
                es.append(f"ligne {n} : controle et un seul lieu (tableau, page ou tableaux), rien d'autre que tag et source")
            if "source" in a and (a["source"] is not True or a.get("controle") not in CONTROLES_SOURCE):
                es.append(f"ligne {n} : source vaut true, et seulement pour {', '.join(sorted(CONTROLES_SOURCE))}")
            textes.append(json.dumps(a, ensure_ascii=False, sort_keys=True))
        if textes != sorted(set(textes)):
            es.append("les anomalies sont triées, sans doublon")
        if es:
            erreurs[f"etat/documents/{rel}"] = es
    return erreurs


# ---------------------------------------------------------------------------
# Lecture rapide des points depuis les `.tsv` seuls (sans relire les Markdown)
# ---------------------------------------------------------------------------

def _tolerance_tsv(valeur, facteur):
    """Moitié du dernier chiffre significatif imprimé, déduite de `(valeur, facteur)` du `.tsv`."""
    brut = valeur / facteur if facteur != 1.0 else valeur
    s = f"{brut:.6f}".rstrip("0").rstrip(".")
    dec = len(s.split(".")[1]) if "." in s else 0
    return 0.5 * (10 ** -dec) * facteur


def compiler_tsv(doc_id, tsv_texte, vocs):
    """Compile les points d'un `.tsv` sans lire le Markdown. Rend `(points, erreurs)`."""
    bruts, errs = op.lire(tsv_texte)
    if errs:
        return [], errs
    out = []
    for p in bruts:
        tags = op._remplacer(dict(p["tags"]), vocs)
        if "ligne-recette" in tags:
            for k, v in op._regles("ligne-recette", tags["ligne-recette"], vocs).items():
                tags.setdefault(k, v)
        tags = op._reciproques(op._impliques(tags, vocs), vocs)
        hors = op._rattachement(tags, vocs)
        sens = {a: b for a, b in tags.items() if a not in hors}
        out.append({
            "id": op.empreinte(sens),
            "sens": sens,
            "valeur": round(p["valeur"], 6),
            "tolerance": _tolerance_tsv(p["valeur"], p["facteur"]),
            "doc": doc_id,
            "tableau": p["tableau"],
            "rangee": p["rangee"],
            "colonne": p["colonne"],
        })
    return out, []


def lire_points_corpus(racine=None, vocs=None, docs_filtre=None):
    """Lit tous les `.tsv` sous `points/` (ou seulement `docs_filtre`). Rend `({doc: [points]}, {doc: erreur})`."""
    racine = pathlib.Path(racine or RACINE)
    vocs = vocs if vocs is not None else op.charger_vocabulaires(racine)
    pts_dir = racine / "points"
    par_doc, erreurs = {}, {}
    if not pts_dir.exists():
        return par_doc, erreurs
    for f in sorted(pts_dir.rglob("*.tsv")):
        doc_id = f.stem
        if docs_filtre is not None and doc_id not in docs_filtre:
            continue
        pts, errs = compiler_tsv(doc_id, f.read_text(encoding="utf-8"), vocs)
        if errs:
            erreurs[doc_id] = "; ".join(errs[:5])
        else:
            par_doc[doc_id] = pts
    return par_doc, erreurs


def marquer_ecarts(par_doc, chemins):
    """Pose `ecart` sur les points dont la cellule porte un erratum sans `correct` (`docs/format.md`, § 3.2)."""
    for doc, pts in par_doc.items():
        if not pts or doc not in chemins:
            continue
        texte = pathlib.Path(chemins[doc]).read_text(encoding="utf-8")
        if "\nerrata:\n" not in texte.split("\n---\n", 1)[0] + "\n":
            continue
        if all("correct" in er for er in op.fmt.lire_entete(texte).get("errata") or ()):
            continue
        cellules = op.ecarts_sans_correction(*op.fmt.lire(texte))
        for p in pts:
            if (p["tableau"], p["rangee"], p["colonne"]) in cellules:
                p["ecart"] = True


# ---------------------------------------------------------------------------
# Détecteurs sur les points
# ---------------------------------------------------------------------------

def _anomalie(controle, docs, **lieu):
    return {"controle": controle, **lieu, "_docs": sorted(docs)}


def hors_vocabulaire(pts, vocs):
    vus = set()
    for p in pts:
        for k, v in p["sens"].items():
            c = vocs.get(k)
            ok = c is not None and (
                re.fullmatch(c["forme"], str(v))
                if c.get("ouvert")
                else v in (c.get("valeurs") or {})
            )
            if not ok:
                vus.add((p["doc"], p["tableau"], f"{k}:{v}"))
    return [_anomalie("hors-vocabulaire", [d], tableau=t, tag=g) for d, t, g in vus]


def indiscernables(pts):
    par = collections.Counter((p["doc"], p["tableau"], p["id"]) for p in pts)
    return [
        _anomalie("cellules-indiscernables", [d], tableau=t)
        for d, t in {(d, t) for (d, t, _), n in par.items() if n > 1}
    ]


def _de_fond(controle, vus):
    """Les anomalies de `vus` ({lieu: expliquée}, le lieu étant `(docs, tableau ou tableaux)`)."""
    return [
        _anomalie(controle, docs, **{"tableaux" if isinstance(t, tuple) else "tableau": list(t) if isinstance(t, tuple) else t},
                  **({"source": True} if expliquee else {}))
        for (docs, t), expliquee in vus.items()
    ]


def _se_contredisent(ps):
    if len({(p["doc"], p["tableau"]) for p in ps}) < 2:
        return False
    hi, lo = max(ps, key=lambda p: p["valeur"]), min(ps, key=lambda p: p["valeur"])
    return hi["valeur"] - lo["valeur"] > hi["tolerance"] + lo["tolerance"] + 1e-9


def contradictions(pts):
    """Elle vient de la source si les valeurs s'accordent une fois mis à part les écarts reconnus. Une seule autre
    contradiction entre les mêmes tableaux la laisse à examiner."""
    par = collections.defaultdict(list)
    for p in pts:
        par[p["id"]].append(p)
    vus = {}
    for ps in par.values():
        if _se_contredisent(ps):
            lieu = (frozenset(p["doc"] for p in ps), tuple(sorted({f"{p['doc']}#{p['tableau']}" for p in ps})))
            expliquee = not _se_contredisent([p for p in ps if not p.get("ecart")])
            vus[lieu] = vus.get(lieu, True) and expliquee
    return _de_fond("contradiction", vus)


def somme_des_actions(pts):
    """Dans un tableau, le total d'un programme (point sans action) contre la somme de ses actions (mêmes tags,
    plus `action`), quand le tableau en donne au moins deux. Une sous-action n'entre pas dans la somme.
    L'anomalie vient de la source si chaque total faux du tableau est un écart reconnu."""
    cle_f = lambda p, sans: (p["doc"], p["tableau"], tuple(sorted((k, v) for k, v in p["sens"].items() if k not in sans)))
    totaux, actions = collections.defaultdict(list), collections.defaultdict(dict)
    for p in pts:
        s = p["sens"]
        if "sous-action" in s or "programme" not in s:
            continue
        if "action" in s:
            actions[cle_f(p, ("action",))].setdefault(s["action"], p)
        else:
            totaux[cle_f(p, ())].append(p)
    vus = {}
    for k, ts in totaux.items():
        termes = actions.get(k, {})
        if len(termes) < 2:
            continue
        somme = sum(p["valeur"] for p in termes.values())
        tol = sum(p["tolerance"] for p in termes.values())
        for t in ts:
            if abs(t["valeur"] - somme) > tol + t["tolerance"] + 1e-6:
                lieu = (frozenset([t["doc"]]), t["tableau"])
                vus[lieu] = vus.get(lieu, True) and bool(t.get("ecart"))
    return _de_fond("somme-des-actions", vus)


def controler(pts, vocs):
    return hors_vocabulaire(pts, vocs) + indiscernables(pts) + contradictions(pts) + somme_des_actions(pts)


# ---------------------------------------------------------------------------
# Détecteurs sur le texte Markdown
# ---------------------------------------------------------------------------

PRIVE = re.compile("[\ue000-\uf8ff]")
MINISTRE = re.compile(r"^#{1,6} .*\S MINISTRE CONCERN[ÉE]")
_MONTANT_DBL = r"[-−]?\d{1,3}(?:[\u202f\xa0 .]\d{3})*(?:,\d+)?(?: ?%)?"
DOUBLE = re.compile(rf"^({_MONTANT_DBL}) \1$")
UN_MONTANT = re.compile(rf"^{_MONTANT_DBL}$")


def montant_en_double(cellule):
    if " " not in cellule or not DOUBLE.match(cellule) or not re.search(r"\d{2}", cellule):
        return False
    return not UN_MONTANT.match(cellule) or len(re.findall(r"\d+", cellule.split(",")[0])) >= 6


JETON_NOMBRE = re.compile(r"^[-–−]?\d+(?:,\d+)?%?$")
JETON_VIDE = re.compile(r"^(?:[-–−]|ε|nc|n\.?[cd]\.?)$", re.I)


def montant_illisible(cellule):
    t = cellule.split()
    if len(t) < 3 or not all(JETON_NOMBRE.match(x) or JETON_VIDE.match(x) for x in t):
        return False
    vides = sum(bool(JETON_VIDE.match(x)) for x in t)
    if not vides or len(t) - vides < 2 or (len(t) == 3 and JETON_VIDE.match(t[1])):
        return False
    return op.nombre(cellule) is None


SUITE = re.compile(r"(?<![\d,.])\d{1,3}(?:[\u202f\xa0 ]\d{3}){5,}(?!\d)")
DECIMAUX = re.compile(
    r"^[-−]?\d{1,3}(?:[\u202f\xa0 ]\d{3})*,\d+(?: ?%)?"
    r"(?:[\u202f\xa0 ][-−]?\d{1,3}(?:[\u202f\xa0 ]\d{3})*,\d+(?: ?%)?)+$"
)
NOMBRE = re.compile(r"(?<![\d,])[-−]?\d{1,3}(?:[\u202f\xa0 ]\d{3})+(?:,\d+)?(?![\d,])")
TITRE_NUMERO = re.compile(r"^#{1,6} \d{1,3}$")
SEPARATEUR = re.compile(r"^\|\s*:?-{3,}")
NOMBRE_SEUL = re.compile(r"^[-−+]?\d{1,3}(?:[.\u202f\xa0 ]\d{3})*(?:,\d+)?\s?(?:%|€|M€|k€|Md€)?$")
CODE_FORMULAIRE = re.compile(r"\(\d{1,2}\)(?: = .*)?")
SUIVI_CP = re.compile(r"suivi des cr[ée]dits de paiement", re.I)
BANDEAU = re.compile(r"AUTORISATIONS D.ENGAGEMENT AE ouvertes")
PAGE = re.compile(r"<!-- p\. (\d+) -->")
TABLEAU = re.compile(r'<!-- tableau id=(?:"([^"]+)"|(\S+))')
CHAMP_TABLEAU = re.compile(r"^- \*\*(?:Titre|Unité|Champ|Lecture|Note|Source)\*\* :(?: .*)?$")
PIED_TABLEAU_DEHORS = re.compile(
    r"^(?:Sources?|Champs?|Lecture|Notes?|Note de lecture)\s*[:>]|^\(\+\s*:\s*excédent\s*;\s*-\s*:\s*charge\)$", re.I
)
UN_NOMBRE = r"[-−+]?\d{1,3}(?:[\u202f\xa0 ]\d{3})*(?:,\d+)?(?: ?%)?"
TOTAL_EN_TEXTE = re.compile(rf"^Tota(?:l|ux)(?: général)?(?: {UN_NOMBRE}){{2,}}$")
ACTION_EN_TEXTE = re.compile(r"^ACTION N° ?\d+ \d{1,3}(?:,\d+)? ?%$")
_AE, _CP = r"autorisations? d.engagements?", r"crédits? de paiements?"
LEGENDE_EN_TETE = re.compile(rf"{_AE}(?: | › ){_CP}|{_CP}(?: | › ){_AE}", re.I)
TITRE_COURANT = re.compile(r"^<!-- entete-page: (.*) -->$")
FOLIO = re.compile(r"^(\d{1,4}) (?=\D)|(?<=\D) (\d{1,4})$")
NOTE_DEF = re.compile(r"^\[\^([^\]]+)\]: ")
TITRE_MD = re.compile(r"^(#{1,6}) ")

ESPACE = re.compile(r"[\u202f\xa0 ]")
NB = re.compile(r"^[-−]?\d{1,3}(?:[\u202f\xa0 ]\d{3})*(?:,\d+)?$")
QUATRE_GROUPES = re.compile(r"\d[\u202f\xa0 ]\d{3}[\u202f\xa0 ]\d{3}[\u202f\xa0 ]\d{3}")
MOTS_DE_LIAISON = {
    "de", "du", "des", "la", "le", "les", "au", "aux", "à", "et", "en", "pour", "sur", "par",
    "d'", "l'", "d’", "l’",
}
CODE_ACTION = re.compile(r"^(›*)\s*(\d{2})(?:[.\-](\d{2}))?(?=\s|$)")


def _valeur(c):
    return float(ESPACE.sub("", c.replace("−", "-")).replace(",", ".")) if NB.match(c) else None


def _coupes(c):
    if "," in c:
        return []
    g = ESPACE.split(c)
    return [
        (_valeur(" ".join(g[:k])), _valeur(" ".join(g[k:])))
        for k in range(1, len(g))
        if not (g[k].startswith("0") and g[k] != "0")
    ]


def _sans(xs, x):
    xs = sorted(xs, reverse=True)[:2]
    return (xs[1] if len(xs) > 1 else None) if xs and xs[0] == x else (xs[0] if xs else None)


def montants_colles(corps):
    if not QUATRE_GROUPES.search("|".join("|".join(c) for _, c in corps)):
        return
    colonnes = {}

    def colonne(j):
        if j not in colonnes:
            xs = [(abs(_valeur(c[j])), len(ESPACE.split(c[j]))) for _, c in corps if j < len(c) and NB.match(c[j])]
            colonnes[j] = ([v for v, _ in xs], [g for _, g in xs])
        return colonnes[j]

    for n, c in corps:
        for j, x in enumerate(c):
            if not (QUATRE_GROUPES.search(x) and NB.match(x)) or "" not in c[1:]:
                continue
            valeurs_col, groupes = colonne(j)
            g = len(ESPACE.split(x))
            g_autres = _sans(groupes, g)
            dernier = not any(c[j + 1:])
            if g_autres is None or (g <= g_autres and not dernier):
                continue
            cp = _coupes(x)
            v = [_valeur(y) for y in c]
            nombres = [y for y in v if y is not None]
            somme = sum(nombres) - v[j]
            if dernier and len(nombres) >= 3 and abs(v[j] - somme) > 0.5 and any(
                a != b and abs(a) >= 1000 and abs(b) >= 1000 and abs(b - somme) < 0.5 for a, b in cp
            ):
                yield n, x
            elif len(valeurs_col) >= 4 and abs(v[j]) >= 1e10 and g >= g_autres + 2 and any(
                max(abs(a), abs(b)) <= 10 * _sans(valeurs_col, abs(v[j])) for a, b in cp
            ):
                yield n, x


def _niveau(c):
    return len(c) - len(c.lstrip("›"))


def rangees_coupees(corps):
    for i, ((n, a), (_, b)) in enumerate(zip(corps, corps[1:])):
        if len(a) < 2 or len(a) != len(b) or not a[0] or a[0] == "+" or _niveau(a[0]) != _niveau(b[0]):
            continue
        if any(re.search(r"\d", x) for x in a[1:]) or not any(NB.match(x) for x in b[1:]):
            continue
        libelle, suite = a[0].lstrip("› ").strip(), b[0].lstrip("› ").strip()
        if not libelle or libelle.endswith(":") or re.match(r"^[a-z] ?[:.)]", suite):
            continue
        apres = corps[i + 2][1][0].lstrip("› ").strip() if i + 2 < len(corps) and corps[i + 2][1] else ""
        if (
            suite[:1].islower()
            and not re.match(r"^(dont|soit|total|sous-total|y compris|hors)\b", suite)
            and not apres[:1].islower()
            and not re.match(r"^[A-ZÉ0-9.]{2,}$", libelle.split()[-1])
            and not re.match(r"^\w+ \d+$", suite)
        ):
            yield n, libelle
        elif libelle.split()[-1].lower() in MOTS_DE_LIAISON:
            yield n, libelle


def sous_codes_sans_niveau(corps):
    actions = {}
    for n, c in corps:
        m = CODE_ACTION.match(c[0]) if c else None
        if not m:
            continue
        niveau, action, sous = len(m.group(1)), m.group(2), m.group(3)
        if sous is None:
            actions[niveau] = action
        elif actions.get(niveau) == action:
            yield n, c[0]


MONTANT = re.compile(r"^[-−+]?\d{1,3}(?:[\u202f\xa0 ]\d{3})*(?:,\d+)?\s?(?:%|€|M€|Md€|k€)?$")
UN_EURO = r"\d{1,3}(?:[\u202f\xa0 ]\d{3})*(?:,\d+)?\s?(?:M€|Md€|k€|€)"
SUITE_EUROS = re.compile(rf"(?<![\d,]){UN_EURO}(?:\s+{UN_EURO}){{2,}}")
FIN_DE_PHRASE = re.compile(r"[.;:!?»)]$")


def montant(x):
    x = x.strip()
    if not MONTANT.match(x) or re.fullmatch(r"(?:19|20)\d\d|(?:1[\u202f\xa0 ]9|2[\u202f\xa0 ]0)\d\d", x):
        return False
    return bool(re.search(r",\d|\d[\u202f\xa0 ]\d{3}|€|%", x)) or len(re.sub(r"\D", "", x)) >= 4


def donnee_en_tete(tete, corps):
    k = 0
    for j, cellule in enumerate(tete):
        if any(montant(x) for x in cellule.split("›")) and any(j < len(c) and montant(c[j]) for _, c in corps):
            k += 1
            if k >= 2:
                return True
    return any(SUITE_EUROS.search(cellule) for cellule in tete)


def cascade_de_niveaux(corps):
    suite, avant = 0, None
    for n, c in corps:
        if not c or not c[0]:
            suite, avant = 0, None
            continue
        niveau = len(c[0]) - len(c[0].lstrip("›"))
        if not any(montant(x) for x in c[1:]):
            suite, avant = 0, None
            continue
        suite = suite + 1 if avant is not None and niveau == avant + 1 else 1
        avant = niveau
        if suite == 4:
            yield n, c[0]
            return


def rangees_coupees_texte(corps):
    sans_montant = None
    for (n, a), (_, b) in zip(corps, corps[1:]):
        if len(a) != len(b) or len(a) < 2 or any(bool(x) != bool(y) for x, y in zip(a, b)):
            continue
        paires = [(x, y) for x, y in zip(a, b) if x]
        if len(paires) >= 2 and all(
            x != "+" and not FIN_DE_PHRASE.search(x) and y[:1].islower() and len(re.findall(r"[^\W\d_]{2,}", x)) >= 3
            for x, y in paires
        ):
            if sans_montant is None:
                sans_montant = not any(montant(x) for _, c in corps for x in c)
            if not sans_montant:
                return
            yield n, a[0]


def sommaire_en_tableau(grille, page):
    rangs = [c for _, c in grille if any(c) and not SEPARATEUR.match("|" + "|".join(c))]
    if len(rangs) < 3 or any(len(c) != 2 for c in rangs) or page is None:
        return False
    if not all(re.fullmatch(r"\d{1,4}", c[1]) and re.search(r"[^\W\d_]{4}", c[0]) for c in rangs):
        return False
    pages = [int(c[1]) for c in rangs]
    return pages[0] > page and all(a < b for a, b in zip(pages, pages[1:]))


def titre_courant_en_texte(lignes):
    vus = collections.defaultdict(list)
    for n, ligne_txt in enumerate(lignes):
        if not (ligne_txt.startswith("<!--") and (m := PAGE.match(ligne_txt))):
            continue
        page, par, k = int(m.group(1)), [], n + 1
        while k < len(lignes) and len(par) < 2 and not PAGE.match(lignes[k]):
            x = lignes[k].strip()
            if x and not x.startswith("<!--"):
                par.append(x)
            k += 1
        if len(par) < 2 or par[0].startswith(("|", "#", "-", ">")):
            continue
        for titre, numero in (par, par[::-1]):
            if re.fullmatch(r"\d{1,4}", numero) and len(titre) >= 8 and abs(int(numero) - page) <= 60:
                vus[(titre, page - int(numero))].append(page)
                break
    pages = [ps[0] for ps in vus.values() if len(ps) >= 3]
    return min(pages) if pages else None


def folio_en_entete(lignes):
    """La première page dont le titre courant (`entete-page`) porte le numéro imprimé : un nombre à un bout,
    au même écart du numéro de page sur trois pages au moins (« Programme 178 » ne suit pas les pages)."""
    ecarts, page = collections.defaultdict(set), None
    for ligne_txt in lignes:
        if not ligne_txt.startswith("<!--"):
            continue
        if m := PAGE.match(ligne_txt):
            page = int(m.group(1))
        elif page is not None and (m := TITRE_COURANT.match(ligne_txt)):
            for x in FOLIO.finditer(m.group(1)):
                ecarts[page - int(x.group(1) or x.group(2))].add(page)
    return min((min(ps) for ps in ecarts.values() if len(ps) >= 3), default=None)


def couverture_en_titres(lignes):
    """La page 1 n'a que des titres `#`, trois au moins, dont un redit le titre de l'en-tête YAML."""
    if "---" not in lignes[1:]:
        return False
    fin = lignes.index("---", 1)
    yaml_titres = [x.split(":", 1)[1] for x in lignes[:fin] if x.startswith(("titre:", "sous_titre:"))]
    mots = lambda x: {y for y in re.findall(r"\w+", x.lower()) if len(y) > 3}
    connus, page, titres = mots(" ".join(yaml_titres)), None, []
    for ligne_txt in lignes[fin + 1:]:
        if m := PAGE.match(ligne_txt):
            if page is not None:
                break
            page = int(m.group(1))
        elif ligne_txt.strip() and not TITRE_COURANT.match(ligne_txt):
            if not TITRE_MD.match(ligne_txt):
                return False
            titres.append(mots(ligne_txt))
    return page == 1 and len(titres) >= 3 and any(len(x) >= 2 and x <= connus for x in titres)


def _detecter(a):
    doc, chemin = a
    with open(chemin, encoding="utf-8") as f:
        return detecteurs_document({doc: f.read()})


def detecteurs_texte(chemins):
    """`detecteurs_document` sur `{doc: chemin}` (en parallèle si >= 32 documents)."""
    if len(chemins) < 32:
        return [a for item in chemins.items() for a in _detecter(item)]
    with multiprocessing.Pool(4) as pool:
        return [a for x in pool.imap(_detecter, chemins.items(), 8) for a in x]


def detecteurs_document(textes):
    out = []
    for doc, texte in textes.items():
        vus, tableau, grille = collections.Counter(), None, []
        lignes = texte.splitlines()
        page, region, suivi = None, False, False
        dernier_tableau = None
        apres_tableau = False
        notes_page = set()
        niveau_titre = 0
        isoles = collections.defaultdict(list)

        def ajouter(nom, **lieu):
            if (nom, *lieu.values()) not in vus:
                vus[(nom, *lieu.values())] += 1
                out.append(_anomalie(nom, [doc], **lieu))

        def fin_de_grille():
            if not grille:
                return
            cas = collections.defaultdict(list)
            tete = grille[0][1] if len(grille) > 1 and SEPARATEUR.match("|" + "|".join(grille[1][1])) else []
            repetes = [c for c, k in collections.Counter(x for x in tete if x).items() if k > 1]
            if repetes:
                cas["en-tete-repete"].append((grille[0][0], repetes[0]))
            if max(len(c) for _, c in grille) == 1 and sum(len(NOMBRE.findall(c[0])) >= 3 for _, c in grille[2:]) >= 2:
                cas["tableau-une-colonne"].append((grille[0][0], grille[2][1][0] if len(grille) > 2 else ""))
            for k, (n, cellules) in enumerate(grille):
                if tete and k == 1:
                    continue
                if (k >= 2 or not tete) and cellules and cellules[0] and not cellules[0].strip("›"):
                    cas["chevron-seul"].append((n, " | ".join(cellules)[:200]))
                if suivi and sum(bool(CODE_FORMULAIRE.fullmatch(c)) for c in cellules) >= 3:
                    cas["suivi-cp-en-grille"].append((n, " | ".join(cellules)[:200]))
                if any(BANDEAU.match(c) for c in cellules):
                    cas["suivi-cp-bandeau-fondu"].append((n, " | ".join(cellules)[:200]))
                for j, c in enumerate(cellules):
                    if montant_en_double(c):
                        cas["montant-en-double"].append((n, c))
                    elif (len(c) >= 21 and SUITE.search(c) and not DOUBLE.match(c)) or ("," in c and DECIMAUX.match(c)):
                        cas["plusieurs-montants"].append((n, c[:200]))
                    elif j and montant_illisible(c):
                        cas["montant-illisible"].append((n, c[:200]))
            corps = grille[2:] if tete else grille
            if sommaire_en_tableau(grille, page):
                cas["sommaire-en-tableau"].append(None)
            if any(LEGENDE_EN_TETE.search(c) for c in tete):
                cas["legende-dans-en-tete"].append(None)
            if tete and corps and donnee_en_tete(tete, corps):
                cas["donnee-en-tete"].append(None)
            for nom, regle in (
                ("plusieurs-montants", montants_colles),
                ("rangee-coupee", rangees_coupees),
                ("sous-code-sans-niveau", sous_codes_sans_niveau),
                ("rangee-coupee", rangees_coupees_texte),
                ("cascade-de-niveaux", cascade_de_niveaux),
            ):
                if nom not in cas and next(regle(corps), None):
                    cas[nom].append(None)
            for nom in cas:
                ajouter(nom, tableau=tableau)
            grille.clear()

        for n, ligne_txt in enumerate(lignes, 1):
            if ligne_txt.startswith("<!--") and (m := PAGE.match(ligne_txt)):
                page = int(m.group(1))
                notes_page = set()
                apres_tableau = False
                continue
            if ligne_txt.startswith("<!--") and (m := TABLEAU.match(ligne_txt)):
                tableau, region, suivi = m.group(1) or m.group(2), True, False
                apres_tableau = False
                continue
            elif ligne_txt.startswith("<!-- /tableau"):
                fin_de_grille()
                dernier_tableau = tableau
                region, apres_tableau = False, True
                continue
            elif region and not ligne_txt.startswith("|"):
                if SUIVI_CP.search(ligne_txt):
                    suivi = True
                if ligne_txt.strip() and not CHAMP_TABLEAU.match(ligne_txt):
                    ajouter("tableau-texte-non-type", tableau=tableau)
            nu = ligne_txt.strip()
            if apres_tableau and nu:
                if not nu.startswith(("<!--", "#", "|", "- ")) and PIED_TABLEAU_DEHORS.match(nu):
                    ajouter("pied-de-tableau-hors-bloc", tableau=dernier_tableau)
                apres_tableau = False
            if (
                not region
                and nu
                and not (n > 1 and lignes[n - 2].strip())
                and not (n < len(lignes) and lignes[n].strip())
            ):
                if NOMBRE_SEUL.match(nu):
                    isoles[page].append(n)
                elif TOTAL_EN_TEXTE.match(nu):
                    ajouter("total-hors-tableau", page=page or 0)
                elif ACTION_EN_TEXTE.match(nu):
                    ajouter("action-en-texte", page=page or 0)
            if not region and nu.startswith("Socle") and re.match(r"^Socle [Ee]xécution", nu):
                ajouter("masse-salariale-en-texte", page=page)
            if not region and (m := NOTE_DEF.match(ligne_txt)):
                num = m.group(1)
                if num in notes_page:
                    ajouter("note-en-double-page", page=page or 0)
                notes_page.add(num)
            if not region and (m := TITRE_MD.match(ligne_txt)):
                lvl = len(m.group(1))
                if niveau_titre and lvl > niveau_titre + 1:
                    ajouter("saut-niveau-titre", page=page or 0)
                niveau_titre = lvl
            if ligne_txt.startswith("|") and region and tableau:
                grille.append((n, [c.strip() for c in ligne_txt.strip().strip("|").split("|")]))
            elif grille:
                fin_de_grille()
            if PRIVE.search(ligne_txt):
                ajouter("caractere-prive", page=page)
            if MINISTRE.match(ligne_txt):
                ajouter("titre-ministre-colle", page=page)
            if doc.startswith("assemblee-nationale-") and TITRE_NUMERO.match(ligne_txt):
                ajouter("titre-numero", page=page)
        fin_de_grille()
        if (p := titre_courant_en_texte(lignes)) is not None:
            ajouter("titre-courant-en-texte", page=p)
        if (p := folio_en_entete(lignes)) is not None:
            ajouter("folio-en-entete", page=p)
        if couverture_en_titres(lignes):
            ajouter("couverture-en-titres", page=1)
        for p, ns in isoles.items():
            if len(ns) >= 3:
                ajouter("nombres-isoles", page=p)
    return out


# ---------------------------------------------------------------------------
# Sérialisation, incrémental et diff d'effet
# ---------------------------------------------------------------------------

def ligne(a):
    return json.dumps({k: v for k, v in a.items() if not k.startswith("_")}, ensure_ascii=False, sort_keys=True)


def cle(doc, texte):
    """Ce qui fait qu'une anomalie est la même d'un état à l'autre : tout, sauf qu'elle vienne ou non de la source."""
    texte = texte.replace('"source": true, ', "")
    return texte if '"tableaux"' in texte else (doc, texte)


def cles(anomalies):
    return {cle(d, ligne(a)): (d, a) for a in anomalies for d in a["_docs"]}


def ecrire(chemins, anomalies, racine=None):
    """Écrit `etat/documents/` (un fichier par document qui a une anomalie) ; retire les fichiers périmés."""
    racine = pathlib.Path(racine or RACINE)
    etat_docs = racine / "etat" / "documents"
    docs_dir = racine / "documents"
    par = collections.defaultdict(set)
    for a in anomalies:
        for d in a["_docs"]:
            if d in chemins:
                par[d].add(ligne(a))
    voulus = set()
    for doc, lignes_doc in par.items():
        rel = pathlib.Path(chemins[doc]).relative_to(docs_dir).with_suffix(".jsonl")
        f = etat_docs / rel
        voulus.add(f.resolve())
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(x + "\n" for x in sorted(lignes_doc)), encoding="utf-8")
    if etat_docs.exists():
        for d, _, fs in os.walk(etat_docs, topdown=False):
            for x in fs:
                p = (pathlib.Path(d) / x).resolve()
                if p not in voulus:
                    p.unlink()
            if pathlib.Path(d) != etat_docs and not os.listdir(d):
                os.rmdir(d)


def resume(par_doc, anomalies, erreurs):
    pts = [p for ps in par_doc.values() for p in ps]
    ids = collections.Counter(p["id"] for p in pts)
    ctrl = collections.Counter(a["controle"] for a in anomalies)
    source = collections.Counter(a["controle"] for a in anomalies if a.get("source"))
    docs = {d for a in anomalies for d in a["_docs"]}
    tags = collections.Counter(a["tag"].split(":")[0] for a in anomalies if a["controle"] == "hors-vocabulaire")
    lignes = [
        "# État du corpus", "",
        "*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*", "",
        "## Points", "",
        f"- {len(pts)} points dans {sum(1 for ps in par_doc.values() if ps)} documents ; {len(ids)} valeurs "
        f"distinctes, dont {sum(1 for n in ids.values() if n > 1)} imprimées plus d'une fois.",
        f"- Documents lus sans aucun point : {sum(1 for ps in par_doc.values() if not ps)} ; en échec : {len(erreurs)}.",
        "",
        "## Anomalies", "",
        f"{len(anomalies)} anomalies dans {len(docs)} documents : {len(anomalies) - source.total()} à examiner, "
        f"{source.total()} venant de la source (`errata` sans `correct`).", "",
        "| Détecteur | À examiner | Venant de la source | Documents |", "| --- | --- | --- | --- |",
        *(
            f"| `{k}` | {ctrl[k] - source[k]} | {source[k]} | {len({d for a in anomalies if a['controle'] == k for d in a['_docs']})} |"
            for k in sorted(ctrl)
        ),
        "",
    ]
    if tags:
        lignes += ["Clés des tags hors vocabulaire : " + ", ".join(f"`{k}` ({n})" for k, n in tags.most_common()), ""]
    return "\n".join(lignes)


def _git(*args, racine=None):
    r = subprocess.run(["git", *args], cwd=str(racine or RACINE), capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def fichiers_a(ref, chemins, racine=None):
    """{chemin: texte} des fichiers du corpus au commit `ref` en un seul appel `git cat-file --batch`."""
    if not chemins:
        return {}
    r = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=str(racine or RACINE),
        capture_output=True,
        input="".join(f"{ref}:{c}\n" for c in chemins).encode(),
    )
    out, flux, i = {}, r.stdout, 0
    for c in chemins:
        j = flux.index(b"\n", i)
        entete, i = flux[i:j].split(), j + 1
        if entete[-1] == b"missing":
            continue
        taille = int(entete[2])
        out[c] = flux[i:i + taille].decode()
        i += taille + 1
    return out


def anomalies_a(ref, racine=None):
    fichiers = (_git("ls-tree", "-r", "--name-only", ref, "etat/documents", racine=racine) or "").split()
    if not fichiers:
        return None
    out = {}
    for f, contenu in fichiers_a(ref, fichiers, racine=racine).items():
        doc = os.path.basename(f)[:-6]
        for texte in contenu.splitlines():
            if texte:
                out[cle(doc, texte)] = (doc, json.loads(texte))
    return out


def anomalies_texte_existantes(tous, exclus, racine=None):
    """Lit les anomalies de texte déjà écrites dans `etat/documents/` pour les documents non modifiés."""
    racine = pathlib.Path(racine or RACINE)
    etat_docs = racine / "etat" / "documents"
    out = []
    if not etat_docs.exists():
        return out
    for f in sorted(etat_docs.rglob("*.jsonl")):
        doc = f.stem
        if doc in exclus or doc not in tous:
            continue
        for texte in f.read_text(encoding="utf-8").splitlines():
            if not texte:
                continue
            a = json.loads(texte)
            if a.get("controle") in CONTROLES_POINTS:
                continue
            out.append({**a, "_docs": [doc]})
    return out


def valeurs(pts):
    out = collections.defaultdict(set)
    for p in pts:
        out[p["id"]].add(p["valeur"])
    return dict(out)


def decrire(doc, a):
    if "tableaux" in a:
        lieu = " / ".join(f"`{t}`" for t in a["tableaux"])
    elif "tableau" in a:
        lieu = f"`{doc}#{a['tableau']}`"
    else:
        lieu = f"`{doc}` p. {a['page']}"
    return f"`{a['controle']}` {lieu}" + (f" `{a['tag']}`" if "tag" in a else "")


def effet(ref, par_doc, anomalies, vocs, racine=None):
    """Ce que le changement depuis `ref` fait aux points des documents touchés et aux anomalies."""
    out = [f"## Effet sur les points et les anomalies (depuis `{ref}`)", ""]
    changes_md = [l for l in (_git("diff", "--name-only", ref, "--", "documents", racine=racine) or "").split() if l.endswith(".md")]
    changes_tsv = [l for l in (_git("diff", "--name-only", ref, "--", "points", racine=racine) or "").split() if l.endswith(".tsv")]
    chemins_tsv = sorted({
        *(f"points/{c[len('documents/'):-3]}.tsv" for c in changes_md),
        *changes_tsv,
    })
    anciens_tsv_bruts = fichiers_a(ref, chemins_tsv, racine=racine)
    anciens = {}
    for c, texte in anciens_tsv_bruts.items():
        doc_id = os.path.basename(c)[:-4]
        pts, errs = compiler_tsv(doc_id, texte, vocs)
        if not errs:
            anciens[doc_id] = valeurs(pts)
    docs_touches = sorted(
        {os.path.basename(c)[:-3] for c in changes_md}
        | {os.path.basename(c)[:-4] for c in changes_tsv}
    )
    lignes = []
    for doc in docs_touches:
        if doc not in par_doc and doc not in anciens:
            continue
        a, n = anciens.get(doc, {}), par_doc.get(doc, {})
        plus, moins = set(n) - set(a), set(a) - set(n)
        change = {i for i in set(a) & set(n) if a[i] != n[i]}
        if plus or moins or change:
            lignes.append(f"| `{doc}` | {len(plus)} | {len(moins)} | {len(change)} |")
    if docs_touches:
        out += [f"{len(docs_touches)} document(s) modifié(s).", ""]
        if lignes:
            out += ["| Document | Valeurs ajoutées | Valeurs retirées | Valeurs changées |", "| --- | --- | --- | --- |", *lignes, ""]
        else:
            out += ["Aucun point ne change.", ""]
    avant, apres = anomalies_a(ref, racine=racine), cles(anomalies)
    if avant is None:
        out += [f"`{ref}` n'a pas d'état : toutes les anomalies sont nouvelles ({len(apres)}).", ""]
        return "\n".join(out)
    connus = {a["controle"] for _, a in avant.values()}
    nouvelles = [apres[k] for k in apres if k not in avant]
    revelees = [x for x in nouvelles if x[1]["controle"] not in connus]
    nouvelles = [x for x in nouvelles if x[1]["controle"] in connus]
    reglees = [avant[k] for k in avant if k not in apres]
    reconnues = [
        apres[k] for k in apres if apres[k][1].get("source") and not (k in avant and avant[k][1].get("source"))
    ]
    rouvertes = [
        apres[k] for k in apres if k in avant and avant[k][1].get("source") and not apres[k][1].get("source")
    ]
    out += [
        f"- Anomalies nouvelles : **{len(nouvelles)}**",
        f"- Anomalies réglées : {len(reglees)}",
        f"- Anomalies reconnues comme venant de la source : {len(reconnues)}",
        f"- Anomalies à examiner de nouveau : {len(rouvertes)}",
    ]
    if revelees:
        par = collections.Counter(a["controle"] for _, a in revelees)
        out.append("- Détecteurs nouveaux (défauts déjà là, révélés) : " + ", ".join(f"`{k}` {n}" for k, n in sorted(par.items())))
    out.append("")
    for titre, liste in (
        ("Nouvelles", nouvelles), ("Réglées", reglees), ("Venant de la source", reconnues), ("À examiner de nouveau", rouvertes)
    ):
        if liste:
            out += [f"### {titre}", ""] + [f"- {decrire(d, a)}" for d, a in sorted(liste, key=str)[:30]]
            if len(liste) > 30:
                out.append(f"- … et {len(liste) - 30} de plus")
            out.append("")
    return "\n".join(out)


def tous_documents(racine=None):
    racine = pathlib.Path(racine or RACINE)
    docs_dir = racine / "documents"
    return {f.stem: str(f) for f in sorted(docs_dir.rglob("*.md"))}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ids", nargs="*", help="inspecter seulement ces documents (sans écrire etat/)")
    ap.add_argument("--depuis", help="mode incrémental : recalcule le texte des documents modifiés depuis ce commit + tous les .tsv, et affiche l'effet")
    a = ap.parse_args(argv)
    if a.ids and a.depuis:
        ap.error("ne pas combiner des ids avec --depuis")

    tous = tous_documents(RACINE)
    vocs = op.charger_vocabulaires(RACINE)

    if a.ids:
        cibles = {i: tous[i] for i in a.ids if i in tous}
        du_texte = detecteurs_texte(cibles)
        par_doc, erreurs = lire_points_corpus(RACINE, vocs, docs_filtre=set(cibles))
    elif a.depuis and (RACINE / "etat" / "documents").exists():
        # Incrémental : relire seulement les `.md` modifiés depuis `--depuis`, sauf si `outils/etat.py` a changé.
        mod_outils = (_git("diff", "--name-only", a.depuis, "--", "outils/etat.py") or "").strip()
        if mod_outils:
            du_texte = detecteurs_texte(tous)
        else:
            changes_md = [
                os.path.basename(l)[:-3]
                for l in (_git("diff", "--name-only", a.depuis, "--", "documents") or "").split()
                if l.endswith(".md")
            ]
            # Inclure aussi les documents non suivis par git sous `documents/`.
            untracked_md = [
                os.path.basename(l)[:-3]
                for l in (_git("ls-files", "--others", "--exclude-standard", "documents") or "").split()
                if l.endswith(".md")
            ]
            touches = {d for d in (*changes_md, *untracked_md) if d in tous}
            du_texte = anomalies_texte_existantes(tous, touches, RACINE) + detecteurs_texte({d: tous[d] for d in touches})
        par_doc, erreurs = lire_points_corpus(RACINE, vocs)
    else:
        du_texte = detecteurs_texte(tous)
        par_doc, erreurs = lire_points_corpus(RACINE, vocs)

    marquer_ecarts(par_doc, tous)
    anomalies = controler([p for ps in par_doc.values() for p in ps], vocs) + du_texte
    texte = resume(par_doc, anomalies, erreurs)
    if not a.ids:
        ecrire(tous, anomalies, RACINE)
        (RACINE / "etat" / "resume.md").write_text(texte, encoding="utf-8")
    print(texte)
    for doc in par_doc:
        par_doc[doc] = valeurs(par_doc[doc])
    for doc, x in sorted(erreurs.items())[:20]:
        print(f"échec {doc} : {x[:200]}", file=sys.stderr)
    if a.depuis:
        print(effet(a.depuis, par_doc, anomalies, vocs, RACINE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
