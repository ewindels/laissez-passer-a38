"""Contrôle propre aux Voies et moyens tome 2 : le chiffrage des fiches et celui des tableaux récapitulatifs."""

import json
import re
import unicodedata

from ... import signalements
from ...controles import CODE, CODE_HEADER, value


def controles(entry, records, blocks, root):
    """Les contrôles de la collection, sous la forme (contrôle, clé dans controles.json, détails)."""
    check, ecarts = coherence_chiffrages(records, blocks, signalements.reconnus(entry["id"], root))
    return [(check, "chiffrages", ecarts)]


CHIFFRAGE_HEADER = re.compile(r"(?i)chiffrage\D*((?:19|20)\d\d)")


def coherence_chiffrages(records, blocks, known=()):
    """Le chiffrage d'une fiche et celui des tableaux récapitulatifs disent la même chose.

    Les tableaux dont une colonne s'intitule « Chiffrage 2025 » (annexes des *Voies et moyens*)
    reprennent, numéro par numéro, le chiffrage des fiches. Un écart vient d'une erreur
    d'extraction (colonne décalée, chiffres collés) ou d'une incohérence de la source : les deux
    méritent d'être vus. On compare la valeur lue, sinon le texte imprimé (« nc », « ε »).
    """
    by_num = {r["numero"]: r for r in records if r.get("numero") and r.get("chiffrages")}
    if not by_num:
        return {"nom": "coherence-chiffrages", "resultat": "non-lance", "detail": "pas de fiches chiffrées"}, []
    compared, seen, ecarts = 0, set(), []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = b["tableau"]
        jc = next((j for j, c in enumerate(t["colonnes"]) if CHIFFRAGE_HEADER.search(c or "")), None)
        if jc is None:
            continue
        year = int(CHIFFRAGE_HEADER.search(t["colonnes"][jc]).group(1))
        jn = next((j for j, c in enumerate(t["colonnes"]) if CODE_HEADER.match(c or "")), 0)
        for i, r in enumerate(t["lignes"]):
            num = (r[jn] if jn < len(r) else "").strip()
            rec = by_num.get(num)
            if not CODE.match(num) or not rec:
                continue
            ch = next((c for c in rec["chiffrages"] if c.get("annee") == year), None)
            if not ch:
                continue
            cell = (r[jc] if jc < len(r) else "").strip()
            v = value(cell)
            compared += 1
            seen.add(num)
            if v is not None and ch.get("valeur") is not None:
                same = abs(v - ch["valeur"]) < 1e-9
            else:
                same = re.sub(r"\s", "", cell) == re.sub(r"\s", "", str(ch.get("brut", "")))
            if not same:
                ecarts.append({"tableau": b["id"], "ligne": i, "numero": num, "annee": year,
                               "tableau_imprime": cell, "fiche_imprime": ch.get("brut")})
    if not compared:
        return {"nom": "coherence-chiffrages", "resultat": "non-lance",
                "detail": "aucun tableau « Chiffrage <année> » à comparer"}, []
    missing = len(set(by_num) - seen)
    ok_keys = {(k.get("numero"), k.get("tableau")) for k in known if k.get("controle") == "coherence-chiffrages"}
    for e in ecarts:
        if (e["numero"], e["tableau"]) in ok_keys or (e["numero"], None) in ok_keys:
            e["reconnu"] = True
    n_known = sum(1 for e in ecarts if e.get("reconnu"))
    open_ = [e for e in ecarts if not e.get("reconnu")]
    check = {"nom": "coherence-chiffrages", "resultat": "ok" if not open_ else "avertissement",
             "detail": f"{compared} chiffrage(s) comparé(s) entre fiches et tableaux, {len(open_)} écart(s)"
                       + (f" et {n_known} écart(s) de la source reconnu(s)" if n_known else "")
                       + f" ; {missing} fiche(s) absente(s) des tableaux"
                       + (" : " + ", ".join(f"{e['numero']} ({e['tableau']} « {e['tableau_imprime']} », "
                                             f"fiche « {e['fiche_imprime']} »)" for e in open_[:6]) if open_ else "")}
    return check, ecarts


def _norm_text(s):
    """Forme comparable d'un intitulé : seule la typographie s'efface (casse, accent d'une majuscule,
    apostrophes, « oe », ponctuation, espaces, « euros »). Une lettre ou un accent de minuscule qui
    diffère reste un écart : c'est de l'orthographe, une faute à corriger quand l'autre édition
    prouve la bonne forme (docs/format.md, section 11)."""
    s = s.replace("œ", "oe").replace("Œ", "Oe").replace("’", "'")
    s = "".join(unicodedata.normalize("NFD", c)[0] if c.isupper() else c for c in s).lower()
    s = re.sub(r"\beuros?\b", "€", s)
    s = re.sub(r"[^\w€%¿]+", " ", s)
    return " ".join(s.split())


def _creation(r, _):
    c = r.get("creation")
    return None if c is None else json.dumps(c, ensure_ascii=False, sort_keys=True)


def _references(r, _):
    ents = sorted({x["entite"] for x in r.get("references", []) if x.get("entite")})
    return " | ".join(ents) if ents else None


def _annees(r, mill):
    """Les années chiffrées, relatives au millésime : (-2, -1, 0) d'une édition à l'autre."""
    if mill is None or not r.get("chiffrages"):
        return None
    return " ".join(str(c["annee"] - mill) for c in r["chiffrages"] if isinstance(c.get("annee"), int))


# Champs qui changent rarement d'une édition à l'autre (contrôle `rapprochement-editions`).
CHAMPS_STABLES = {
    "intitule": lambda r, _: _norm_text(r["intitule"]) if r.get("intitule") else None,
    "creation": _creation,
    "references": _references,
    "impot": lambda r, _: (r.get("rubriques") or [None])[0],
    "programme": lambda r, _: (r.get("mission_programme") or {}).get("programme"),
    "annees": _annees,
}
