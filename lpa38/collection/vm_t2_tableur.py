"""Tableur des *Voies et moyens* tome II (PLF 2020 et suivants : « Liste des dépenses fiscales »).

Le classeur a un onglet par champ (chiffrages, échéances, bénéficiaires, méthodologie, références, programme
de rattachement) et un onglet « Modalités de calcul de l'impôt » : les mesures déclassées, que le PDF ne
chiffre plus depuis le PLF 2020. Chaque numéro donne un enregistrement `depense-fiscale`, de même forme que
les fiches du PDF (`vm_t2`) ; une modalité porte `perimetre: "modalite-calcul"` et `plf_declassement`.

Les colonnes se trouvent par leur en-tête (`colonnes_chemins`), pas par leur rang. Les années des chiffrages
sont celles de l'en-tête ; le PLF 2020 et l'onglet des modalités ne les impriment pas : ce sont alors N-2, N-1
et N, dans l'ordre des colonnes (« Réalisation », « Prévision de réalisation », « Prévision »).

`sources` donne le tableau de chaque champ (`<doc>#<tableau>`) et `cellules` sa rangée dans ce tableau.
"""

import re

from ..parseur.pipeline import compte
from ..structure import colonnes_chemins
from .vm_t2.champs import parse_amount, parse_reference, parse_year

FEUILLES = {
    "explication": r"^explication", "chiffrages": r"^chiffrage", "echeances": r"^[ée]ch[ée]ance",
    "beneficiaires": r"^b[ée]n[ée]fic", "methodologie": r"^m[ée]thodolog", "references": r"^r[ée]f[ée]rence",
    "programmes": r"^programme", "modalites": r"^modalit",
}
PERIMETRE_MODALITE = "modalite-calcul"


def _tableaux(blocks):
    out = {}
    for b in blocks:
        if b["type"] != "tableau":
            continue
        nom = (b["tableau"].get("feuille") or "").strip().lower()
        cle = next((k for k, motif in FEUILLES.items() if re.search(motif, nom)), None)
        if cle and cle not in out:
            out[cle] = b
    return out


def _colonnes(t):
    return [" › ".join(c) for c in (t.get("colonnes_chemins") or colonnes_chemins(t))]


def _col(cols, motif):
    return next((j for j, c in enumerate(cols) if re.search(motif, c, re.I)), None)


def _rangs(b):
    """{numéro: (rang, rangée)} des rangées d'un onglet qui portent un numéro de mesure à six chiffres."""
    t = b["tableau"]
    j = _col(_colonnes(t), r"num[ée]ro")
    out = {}
    for i, r in enumerate(t["lignes"]):
        n = (r[j] if j is not None and j < len(r) else "").strip()
        if re.fullmatch(r"\d{6}", n) and n not in out:
            out[n] = (i, r)
    return out


def _txt(r, j):
    return (r[j] if j is not None and j < len(r) else "").strip()


def _chiffrages(t, r, millesime, j0):
    """Les montants d'une rangée, colonnes « Réalisation… » et « Prévision… » à partir de `j0`."""
    cols = _colonnes(t)
    montants = [j for j, c in enumerate(cols) if j >= j0 and re.match(r"(r[ée]alisation|pr[ée]vision)", c, re.I)]
    out = []
    for k, j in enumerate(montants):
        an = re.search(r"\b(20\d\d)\b", cols[j])
        if an:
            annee = int(an.group(1))
        else:
            compte("tableur-annees-implicites")
            annee = millesime - len(montants) + 1 + k
        tete = cols[j].split(" › ")[0].lower()
        nature = "prevision" if re.match(r"pr[ée]vision", tete) else "realisation"
        a = parse_amount(_txt(r, j))
        out.append({"annee": annee, "nature": nature, "brut": a["brut"], "valeur": a["valeur"],
                    "etat": a.get("etat"), "unite": "M€"})
    return out


def _annee_ou_brut(v):
    if not v:
        return None
    y = parse_year(v)
    return y if y is not None else {"brut": v}


def _echeances(rec, t, r):
    cols = _colonnes(t)
    for cle, motif in (("creation", r"^cr[ée]ation$"), ("derniere_modification", r"derni[èe]re modification"),
                       ("fin_fait_generateur", r"fin du fait"), ("fin_incidence_budgetaire", r"fin d.incidence"),
                       ("suppression", r"^suppression$")):
        if (v := _annee_ou_brut(_txt(r, _col(cols, motif)))) is not None:
            rec[cle] = v


def _references(t, r):
    cols = _colonnes(t)
    code, art = _txt(r, _col(cols, r"code$")), _txt(r, _col(cols, r"r[ée]f[ée]rence$"))
    return parse_reference(f"{code} {art}") if art else []


def is_card_page(lines):
    """Aucune page n'est lue à part : le classeur n'a pas de lignes de PDF."""
    return False


def enregistrements(blocks, doc_id, warnings):
    """Les enregistrements `depense-fiscale` du classeur : les dépenses de l'onglet des chiffrages, complétées
    par les autres onglets, puis les modalités de calcul."""
    tabs = _tableaux(blocks)
    if "chiffrages" not in tabs:
        warnings.append("onglet des chiffrages introuvable")
        return []
    millesime = int(re.search(r"-(\d{4})-", doc_id).group(1))
    rangs = {k: _rangs(b) for k, b in tabs.items()}
    src = lambda k: f"{doc_id}#{tabs[k]['id']}"
    records = []

    def base(cle, n, i, r):
        t = tabs[cle]["tableau"]
        cols = _colonnes(t)
        rubriques = [x for x in (_txt(r, 0), _txt(r, 1), _txt(r, 2)) if x]
        return {"type": "depense-fiscale", "numero": n, "intitule": _txt(r, _col(cols, r"libell")),
                "rubriques": rubriques, "sources": {"titre": src(cle), "chiffrages": src(cle)},
                "cellules": {"chiffrages": {"tableau": tabs[cle]["id"], "rangee": i}},
                "page": tabs[cle]["page"]}

    t_ch = tabs["chiffrages"]["tableau"]
    j_lib = _col(_colonnes(t_ch), r"libell")
    for n, (i, r) in rangs["chiffrages"].items():
        rec = base("chiffrages", n, i, r)
        rec["chiffrages"] = _chiffrages(t_ch, r, millesime, j_lib + 1)
        if (x := rangs.get("explication", {}).get(n)):
            info = _txt(x[1], _col(_colonnes(tabs["explication"]["tableau"]), r"information"))
            if m := re.match(r"finalit[ée]\s*:\s*(.+)", info, re.I | re.S):
                rec["finalite"] = m.group(1).strip()
            elif info:
                rec["information"] = info
        if (x := rangs.get("echeances", {}).get(n)):
            _echeances(rec, tabs["echeances"]["tableau"], x[1])
        if (x := rangs.get("beneficiaires", {}).get(n)):
            cols = _colonnes(tabs["beneficiaires"]["tableau"])
            nature, nombre = _txt(x[1], _col(cols, r"nature")), _txt(x[1], _col(cols, r"nombre"))
            chiffre = re.fullmatch(r"[\d  ]+", nombre)
            rec["beneficiaires"] = {"brut": " ".join(v for v in (nombre, nature) if v),
                                    "nombre": int(re.sub(r"\D", "", nombre)) if chiffre else None,
                                    "unite": nature or None}
        if (x := rangs.get("methodologie", {}).get(n)):
            cols = _colonnes(tabs["methodologie"]["tableau"])
            fiab = _txt(x[1], _col(cols, r"fiabilit"))
            rec["fiabilite"] = re.sub(r"\W+", "-", fiab.lower().replace("è", "e").replace("é", "e")).strip("-") or None
            rec["methode_chiffrage"] = _txt(x[1], _col(cols, r"m[ée]thode")) or None
            chg = _txt(x[1], _col(cols, r"changement"))
            if chg:
                rec["changement_methode"] = {"brut": chg, "valeur": chg.lower() == "x"}
        if (x := rangs.get("references", {}).get(n)):
            t = tabs["references"]["tableau"]
            rec["norme_reference"] = _txt(x[1], _col(_colonnes(t), r"norme")) or None
            rec["references"] = _references(t, x[1])
        records.append(rec)

    vus = {r["numero"] for r in records}
    if "modalites" in tabs:
        t = tabs["modalites"]["tableau"]
        cols = _colonnes(t)
        j_decl = _col(cols, r"d[ée]classement")
        for n, (i, r) in rangs["modalites"].items():
            if n in vus:
                warnings.append(f"{n} : à la fois dépense fiscale et modalité de calcul")
                continue
            rec = base("modalites", n, i, r)
            rec["perimetre"] = PERIMETRE_MODALITE
            decl = re.sub(r"\D", "", _txt(r, j_decl))
            if decl:
                rec["plf_declassement"] = decl
            rec["chiffrages"] = _chiffrages(t, r, millesime, (j_decl if j_decl is not None else 4) + 1)
            _echeances(rec, t, r)
            rec["references"] = _references(t, r)
            records.append(rec)
    return records
