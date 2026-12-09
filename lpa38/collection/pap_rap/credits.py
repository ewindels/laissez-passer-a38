"""Lecteur Python du schéma `credits-par-action` (PAP / RAP).

Lecture hiérarchique par niveaux (mission, programme, action, sous-action) et titres budgétaires, sur 1 ou 2
lignes par rangée selon l'époque et la sorte du document (PAP ou RAP) ; la forme plate `total-mission` est
déléguée à `schemas.lire_libelles`.
"""

import re
from collections import Counter

from ... import schemas
from ...parseur.pipeline import compte
from ...parseur.texte import deux_montants_lus
from ...parseur.texte import norm_libelle as norm

ANNEE = schemas.ANNEE
PROG = re.compile(r"programme\s*(?:n\s*°?\s*)?(\d{3})\b", re.I)
MONTANT = re.compile(r"\d{1,3}(?:\.\d{3})+|\d{1,3}(?:[ \u00a0]\d{3})+")
ROLES_HORS = ("groupe", "entete", "suite", "dont", "ecart")

# « Total des crédits prévus en LFI * » (RAP depuis 2019) est hors fonds de concours, même sous « Total y.c.
# FdC et AdP » : la rangée fixe sa référence, que la colonne ne remplace pas (schemas.dimensions).
_TOTAUX_RAP = {
    r"prevus en lfi\s*\*": {"phase": "vote", "reference": "lfi", "reference_vote": "lfi"},
    "prevu": {"phase": "vote", "reference": "lfi"},
    "consomme": {"phase": "execute", "reference": "execution"},
    "ouvert": None,
}


def _choisir_lecture(forme_nom, cols, doc, titres):
    """La lecture qui convient à la forme, au document (PAP/RAP), à l'en-tête et aux titres au-dessus."""
    sorte = doc["sorte"]
    ctx = norm(" ".join(titres[-3:]))
    if forme_nom == "programme-et-action":
        if sorte == "pap" and re.search(r"\blfi\s+(20\d{2})\s+plf\s+(20\d{2})\b", cols[0]):
            return {
                "nom": "pap-deux-lignes",
                "colonne_0": r"\blfi\s+(20\d{2})\s+plf\s+(20\d{2})\b",
                "colonnes": [{}],
                "lignes": [
                    {"phase": "vote", "reference": "lfi", "exercice": "colonne_0:1"},
                    {"phase": "propose", "reference": "plf", "exercice": "colonne_0:2"},
                ],
                "une_ligne": {"ligne": 2, "sauf": {"texte": r"-100(?:,0+)?\s*%", "libelle": r"\(ancien\)"}, "alors": 1},
            }
        if sorte == "rap" and any("execution" in c for c in cols[1:]):
            return {
                "nom": "rap-une-ligne",
                "colonnes": [
                    {"phase": "execute", "reference": "execution", "exercice": "N-1"},
                    {"phase": "execute", "reference": "execution", "exercice": "N"},
                ],
            }
        if sorte == "rap":
            return {
                "nom": "rap-deux-lignes",
                "colonnes": [{"exercice": "N-1"}, {"exercice": "N"}],
                "lignes": [
                    {"phase": "vote", "reference": "lfi-yc-fdc"},
                    {"phase": "execute", "reference": "execution"},
                ],
                "une_ligne": {"ligne": 1, "sauf": {"libelle": r"\((?:ancien|nouveau)\)"}, "alors": 2, "ecart": True},
            }
        if sorte == "pap" and any("lfi" in c for c in cols[1:]):
            return {
                "nom": "pap-une-ligne",
                "colonnes": [
                    {"phase": "vote", "reference": "lfi", "exercice": "N-1"},
                    {"phase": "propose", "reference": "plf", "exercice": "N"},
                ],
            }
        return None
    if forme_nom == "programme-et-titre":
        if sorte == "pap" and any("lfi" in c for c in cols[1:]):
            return {
                "nom": "pap-une-ligne",
                "colonnes": [
                    {"phase": "vote", "reference": "lfi", "exercice": "N-1"},
                    {"phase": "propose", "reference": "plf", "exercice": "N"},
                ],
            }
        return None
    if forme_nom == "premier-euro":
        if sorte == "rap" and re.search(r"consommation$", ctx):
            return {"nom": "rap-consommation", "colonnes": [{"phase": "execute", "reference": "execution"}]}
        if sorte == "rap" and re.search(r"credits ouverts$", ctx):
            return {"nom": "rap-ouverts", "colonnes": []}
        if sorte == "rap" and re.search(r"loi de finances initiale$", ctx):
            return {"nom": "rap-lfi", "colonnes": [{"phase": "vote", "reference": "lfi"}]}
        if sorte == "rap":
            return {
                "nom": "rap-deux-lignes",
                "lignes": [
                    {"phase": "vote", "reference": "lfi"},
                    {"phase": "execute", "reference": "execution"},
                ],
                "une_ligne": {"ligne": 1, "sauf": {"libelle": r"\((?:ancien|nouveau)\)"}, "alors": 2, "ecart": True},
                "totaux": _TOTAUX_RAP,
            }
        if sorte == "pap":
            return {"nom": "pap-demandes", "colonnes": [{"phase": "propose", "reference": "plf", "exercice": "N"}]}
        return None
    if forme_nom == "action-et-titre":
        if sorte == "rap" and re.search(r"prevision|votes|ouverts", cols[0] + " " + ctx):
            return {
                "nom": "rap-deux-lignes",
                "lignes": [
                    {"phase": "vote", "reference": "lfi"},
                    {"phase": "execute", "reference": "execution"},
                ],
                "une_ligne": {"ligne": 1, "sauf": {"libelle": r"\((?:ancien|nouveau)\)"}, "alors": 2, "ecart": True},
                "totaux": _TOTAUX_RAP,
            }
        if sorte == "rap":
            return {"nom": "rap-une-ligne", "colonnes": [{"phase": "execute", "reference": "execution"}]}
        if sorte == "pap" and re.search(r"\blfi\s+20\d{2}\b", cols[0]):
            return {
                "nom": "pap-deux-lignes",
                "lignes": [
                    {"phase": "vote", "reference": "lfi", "exercice": "N-1"},
                    {"phase": "propose", "reference": "plf", "exercice": "N"},
                ],
                "une_ligne": {"ligne": 2, "sauf": {"libelle": r"\(ancien\)"}, "alors": 1},
            }
        if sorte == "pap" and re.search(r"intitule de l'action", cols[0]):
            if re.search(r"votes|loi de finances initiale", ctx):
                return {"nom": "pap-votes", "colonnes": [{"phase": "vote", "reference": "lfi", "exercice": "N-1"}]}
            return {"nom": "pap-demandes", "colonnes": [{"phase": "propose", "reference": "plf", "exercice": "N"}]}
        return None
    if forme_nom == "par-action":
        if sorte == "pap":
            return {"nom": "pap-demandes", "colonnes": [{"phase": "propose", "reference": "plf", "exercice": "N"}]}
        return None
    return None


def _annees(cols, debut, n):
    """Les années imprimées dans les n colonnes d'un groupe qui commence à `debut`."""
    premiere = ANNEE.findall(cols[debut])
    out = []
    for k in range(n):
        m = ANNEE.search(cols[debut + k]) if debut + k < len(cols) else None
        out.append(int(m.group(1)) if m and (k == 0 or len(premiere) < 2 or m.group(1) != premiere[0])
                   else int(premiere[k]) if k < len(premiere) else None)
    return out


def _colonnes_recap(forme, lec, cols, doc):
    """Les colonnes d'une récapitulation de mission : un groupe AE puis un groupe CP."""
    ae = next((i for i, c in enumerate(cols) if "autorisations d'engagement" in c), None)
    cp = next((i for i, c in enumerate(cols) if "credits de paiement" in c), None)
    specs = lec["colonnes"]
    if ae is None or cp is None or cp < ae + len(specs) or cp + len(specs) > len(cols):
        return None
    annees = _annees(cols, ae, len(specs))
    col0 = re.search(lec["colonne_0"], cols[0]) if lec.get("colonne_0") else None
    out = {}
    for g, debut in (("ae", ae), ("cp", cp)):
        for k, spec in enumerate(specs):
            d = {"grandeur": g, "titre": forme["titre_budgetaire"]}
            d.update({x: spec[x] for x in ("phase", "reference") if x in spec})
            if spec.get("exercice") or not lec.get("lignes"):
                d["exercice"] = schemas.resoudre_exercice(spec, annees[k], doc, col0)
            out[debut + k] = d
    return out


def _colonnes_detail(schema, lec, t, cols, doc, titres):
    """Les colonnes de la présentation d'un programme par action et titre."""
    specs = lec.get("colonnes", [{}])
    if not specs:
        return {}, False
    chemins = t.get("colonnes_chemins") or []
    dessus = norm(titres[-1]) if titres else ""
    m = ANNEE.search(dessus) or ANNEE.search(cols[0])
    spec = specs[0]
    exercice = None if any("exercice" in x for x in lec.get("lignes") or []) else \
        schemas.resoudre_exercice(spec, int(m.group(1)) if m else None, doc)
    grandeur_dessus = next((g for g, mot in schema["grandeurs"].items() if re.search(mot, dessus)), None)
    titres_b = schema["titres_budgetaires"]
    lues = [r for r, rg in zip(t.get("lignes") or [], t.get("rangees") or [])
            if rg.get("code") or re.match(schema["rangees"]["total"], norm((rg.get("chemin") or [""])[-1]))]
    out, fondu = {}, False
    for j in range(1, len(cols)):
        chemin = [norm(x) for x in (chemins[j] if j < len(chemins) and chemins[j] else [cols[j]])]
        lib = " ".join(x for x in (re.sub(r"^(?:autorisations d'engagement|credits de paiement)\s*", "", c)
                                   for c in chemin) if x)
        titre = next((v for motif, v in titres_b.items() if re.search(motif, lib)), None)
        if titre is None:
            continue
        if any(MONTANT.search(c) for c in chemin) or \
                titre != "total" and any(deux_montants_lus(r[j], colles=True) for r in lues if j < len(r)) or \
                len({v for motif, v in titres_b.items() if re.search(motif.replace("^", r"(?:^|\s)"), lib)}) > 1:
            fondu = True
            continue
        haut = " ".join(chemin)
        grandeur = "ae" if "autorisations d'engagement" in haut else "cp" if "credits de paiement" in haut \
            else grandeur_dessus
        if grandeur is None:
            continue
        d = {"grandeur": grandeur, "titre": titre}
        if exercice is not None:
            d["exercice"] = exercice
        d.update({x: spec[x] for x in ("phase", "reference") if x in spec})
        ref = next((v for motif, v in schema.get("references", {}).items() if re.search(motif, lib)), None)
        if ref:
            d["reference_vote"] = ref
        out[j] = d
    n = Counter((d["grandeur"], d["titre"], d.get("reference_vote")) for d in out.values())
    if any(v > 1 for v in n.values()):
        fondu = True
        out = {j: d for j, d in out.items() if n[(d["grandeur"], d["titre"], d.get("reference_vote"))] == 1}
    return out, fondu


def _niveau(schema, forme, code, libelle):
    for niv in forme["niveaux"]:
        if niv == "total":
            if re.search(forme["total"], norm(libelle)) if forme.get("total") \
                    else re.match(schema["rangees"]["total"], norm(libelle)):
                return "total", None
            continue
        m = re.match(schema["rangees"][niv], code or "")
        if m:
            return niv, m.groups()
    return None, None


def _intitule(libelle, code):
    s = " ".join((libelle or "").split())
    if code and s.startswith(code):
        s = re.sub(r"^[\s:–—\-]+", "", s[len(code):])
    return s


def _sauf(lec, libelle, textes):
    sauf = (lec.get("une_ligne") or {}).get("sauf") or {}
    return bool((sauf.get("texte") and any(re.search(sauf["texte"], x) for x in textes))
                or (sauf.get("libelle") and re.search(sauf["libelle"], norm(libelle))))


def _ligne(lec, n, rangs, libelle, textes):
    lignes = lec.get("lignes")
    if not lignes:
        return {}
    if rangs == 1:
        u = lec.get("une_ligne") or {"ligne": 1}
        return lignes[(u["alors"] if _sauf(lec, libelle, textes) else u["ligne"]) - 1]
    return lignes[n - 1] if n <= len(lignes) else None


def lire_niveaux(schema, forme, b, doc, titres, contexte):
    """Lecture d'un tableau par niveaux hiérarchiques (`credits-par-action`), ou None."""
    t = b["tableau"]
    cols = [norm(c) for c in t.get("colonnes") or []]
    lec = _choisir_lecture(forme["nom"], cols, doc, titres)
    if lec is None:
        return None
    recap = forme.get("programme") != "en-tete-de-page"
    colonnes, fondu = (_colonnes_recap(forme, lec, cols, doc), False) if "titre_budgetaire" in forme else \
        _colonnes_detail(schema, lec, t, cols, doc, titres)
    if not colonnes and not fondu:
        return None
    col0 = re.search(lec["colonne_0"], cols[0]) if lec.get("colonne_0") else None
    rg, valeurs = t.get("rangees") or [], t.get("valeurs") or []
    rangees, ecarts = [], [[0, "en-tete-fondu"]] if fondu else []
    prog = contexte.get("programme") if recap else contexte.get("programme_page")
    if prog is None and not recap:
        ecarts.append([0, "sans-programme"])
    i = 0
    while i < len(rg):
        n = 1
        while i + n < len(rg) and (rg[i + n].get("ligne", 0) > 1 or rg[i + n].get("role") == "suite"):
            n += 1
        bloc, r = [k for k in range(i, i + n) if k == i or rg[k].get("role") != "suite"], rg[i]
        textes = [c for k in range(i, i + n) for c in t["lignes"][k]]
        i += n
        if r.get("role") in ROLES_HORS:
            continue
        chiffre = any(v is not None for k in bloc if k < len(valeurs) for v in valeurs[k])
        libelle = (r.get("chemin") or [""])[-1]
        niv, g = _niveau(schema, forme, (r.get("code") or "").lstrip("P"), libelle)
        if niv is None:
            if chiffre and not forme.get("partielle"):
                ecarts.append([bloc[0], "rangee-sans-niveau"])
            continue
        d = {"niveau": ("mission" if recap else "programme") if niv == "total" else niv,
             "intitule": _intitule(libelle, r.get("code"))}
        if niv == "programme":
            prog = contexte["programme"] = "P" + g[0]
            d["programme"] = prog
        elif niv in ("action", "sous_action") or not recap:
            p = "P" + g[0] if niv == "action" and g[0] else prog
            if p is None:
                ecarts.append([bloc[0], "sans-programme"])
                continue
            d["programme"] = p
            if niv != "total":
                d["action"] = f"{p}-{g[-1]}" if niv == "action" else f"{p}-{g[0]}"
            if niv == "sous_action":
                d["sous_action"] = f"{p}-{g[0]}-{g[1]}"
        if any(len(MONTANT.findall(t["lignes"][k][j] or "")) >= 2 or not recap and deux_montants_lus(t["lignes"][k][j], colles=True)
               for k in bloc for j in colonnes if j < len(t["lignes"][k])) or \
                not recap and any(MONTANT.search(t["lignes"][k][0] or "") for k in bloc if t["lignes"][k]):
            ecarts.append([bloc[0], "plusieurs-montants"])
            continue
        totaux = [s for m, s in (lec.get("totaux") or {}).items() if re.search(m, norm(libelle))] \
            if niv == "total" else []
        if totaux:
            if totaux[0] and len(bloc) > 1:
                ecarts.append([bloc[0], "trop-de-lignes"])
            elif totaux[0]:
                rangees.append([bloc[0], dict(d, **totaux[0])])
            continue
        if lec.get("lignes") and chiffre:
            if len(bloc) == 1 and (lec.get("une_ligne") or {}).get("ecart") and not _sauf(lec, libelle, textes):
                ecarts.append([bloc[0], "une-ligne"])
            if len(bloc) > len(lec["lignes"]):
                ecarts.append([bloc[0], "trop-de-lignes"])
        for n_ligne, k in enumerate(bloc, 1):
            spec = _ligne(lec, n_ligne, len(bloc), libelle, textes)
            if spec is None:
                continue
            dk = dict(d, **{x: spec[x] for x in ("phase", "reference") if x in spec})
            if "exercice" in spec:
                dk["exercice"] = schemas.resoudre_exercice(spec, None, doc, col0)
            rangees.append([k, dk])
    cle = lambda d: tuple(sorted((x, v) for x, v in d.items() if x != "intitule"))
    memes = Counter() if recap else Counter(cle(d) for _, d in rangees)
    doubles = [[k, "rangee-double"] for k, d in rangees if memes[cle(d)] > 1]
    if doubles:
        ecarts += doubles
        rangees = [[k, d] for k, d in rangees if [k, "rangee-double"] not in doubles]
    for _, e in ecarts:
        compte(f"schema-{schema['famille']}-{e}")
    return {"nom": schema["famille"], "forme": forme["nom"], "lecture": lec["nom"],
            "rangees": rangees, "colonnes": sorted(colonnes.items()), "ecarts": ecarts}


def appliquer_credits_par_action(schema, blocks, doc_id):
    """Applique le schéma `credits-par-action` aux tableaux d'un PAP ou RAP."""
    annee = ANNEE.search(doc_id)
    doc = {"sorte": "rap" if "-rap-" in doc_id else "pap", "annee": int(annee.group(1)) if annee else None}
    titres, contexte, lus, page_prog = [], {}, [], (None, None)
    for b in blocks:
        if b["type"] == "entete-page":
            m = PROG.search(b.get("texte", ""))
            page_prog = (b["page"], "P" + m.group(1) if m else None)
            continue
        if b["type"] == "titre":
            titres.append(" ".join(b.get("texte", "").split()))
            m = PROG.match(norm(titres[-1]))
            if m:
                contexte["programme_titre"] = "P" + m.group(1)
            continue
        if b["type"] != "tableau":
            continue
        forme = schemas.reconnaitre_forme(schema, b["tableau"], titres)
        if forme is None:
            continue
        contexte["programme_page"] = page_prog[1] if page_prog[0] == b["page"] and page_prog[1] \
            else contexte.get("programme_titre")
        f = schemas.lire_libelles(schema, forme, b["tableau"], doc) if forme.get("libelle") else \
            lire_niveaux(schema, forme, b, doc, titres, contexte)
        if f is None:
            continue
        b["tableau"]["famille"] = f
        lus.append(b)
    return lus
