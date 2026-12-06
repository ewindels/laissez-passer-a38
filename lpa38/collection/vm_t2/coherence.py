"""Contrôle propre aux Voies et moyens tome 2 : chiffrages, coquilles de numéros et déclassements."""

import collections
import json
import re

from ... import schemas, signalements
from ...controles import CODE, CODE_HEADER, table_codes, value
from ...coquilles import row_path
from ...parseur.texte import norm_text


def controles(entry, records, blocks, root):
    """Les contrôles de la collection : liste de {controle, cle, details, mesure}."""
    check, ecarts = coherence_chiffrages(records, blocks, signalements.reconnus(entry["id"], root))
    mesure = (sum(1 for e in ecarts if not e.get("reconnu")), len(records))
    return [{"controle": check, "cle": "chiffrages", "details": ecarts, "mesure": mesure}]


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
    "intitule": lambda r, _: norm_text(r["intitule"]) if r.get("intitule") else None,
    "creation": _creation,
    "references": _references,
    "impot": lambda r, _: (r.get("rubriques") or [None])[0],
    "programme": lambda r, _: (r.get("mission_programme") or {}).get("programme"),
    "annees": _annees,
}

MOTIF_ZERO = ("Zéro de tête absent dans le PDF : les numéros de dépense fiscale ont six chiffres "
              "(« {attendu} » dans les fiches).")


def coquilles(blocks, records):
    """Codes de dépense fiscale imprimés sur cinq chiffres dans un tableau alors que les fiches ont le zéro de tête."""
    nums = {r["numero"] for r in records if r.get("numero")}
    if not nums:
        return []
    width = collections.Counter(len(n) for n in nums).most_common(1)[0][0]
    props = []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        rows = b["tableau"]["lignes"]
        for _, i, j, code in table_codes([b]):
            if code not in nums and code.zfill(width) in nums:
                attendu = code.zfill(width)
                props.append({"type": "zero-de-tete", "bloc": b["id"], "champ": row_path(rows, i, j),
                              "avant": rows[i][j], "apres": attendu,
                              "motif": MOTIF_ZERO.format(attendu=attendu)})
    return props


DECLASS_OPEN = re.compile(r"^\s*D[ÉE]CLASSEMENTS?\b|\bD[ÉE]CLASS[ÉE]ES?\b", re.I)
DECLASS_PEER = re.compile(r"^\s*(RE)?CLASSEMENTS?\b", re.I)
CODE_IN_TEXT = re.compile(r"(?<!\d)\d{5,7}(?!\d)")


def _block_codes(b):
    if b["type"] == "tableau":
        t = b["tableau"]
        parts = t.get("colonnes", []) + [c for r in t.get("lignes", []) for c in r]
    elif b["type"] == "champs":
        parts = [f"{c['libelle']} {c['valeur']}" for c in b["champs"]]
    else:
        parts = [b.get("texte") or ""]
    return set(CODE_IN_TEXT.findall(" ".join(p or "" for p in parts)))


def declassed_codes(blocks):
    """Les codes cités dans une section « Déclassements » (« Autres dépenses fiscales déclassées ») :
    des mesures sorties de la liste dans cette édition, qui n'y ont plus de fiche. La section s'ouvre
    sur un titre « Déclassements » (pas « Classements et déclassements ») et se ferme au titre de rang
    supérieur suivant, ou au titre de même rang « Classements » / « Reclassement »."""
    codes, level = set(), None
    for b in blocks:
        if b["type"] == "titre":
            t, n = b.get("texte") or "", b.get("niveau") or 9
            if DECLASS_OPEN.search(t) and not re.search(r"\bCLASSEMENTS?\s+ET\b", t, re.I):
                level = n if level is None else min(level, n)
                continue
            if level is not None and (n < level or (n == level and DECLASS_PEER.search(t))):
                level = None
            continue
        if level is not None:
            codes |= _block_codes(b)
    return codes


def _preuve_bloc(doc_id, vus, rx):
    for b in reversed(vus):
        m = re.search(rx, b.get("texte") or "", re.I)
        if m:
            return f"{doc_id}#{b['id']}", m
    return None, None


def enrichir_tableaux(blocks, entry):
    """Complète `famille` des tableaux `depenses-fiscales-par-mission` avec la preuve d'année (et l'année
    pour `ecart-mission`) lue dans les titres et paragraphes qui précèdent le tableau."""
    doc_id, m, vus = entry["id"], entry.get("millesime"), []
    for b in blocks:
        if b["type"] in ("titre", "paragraphe"):
            vus.append(b)
            continue
        if b["type"] != "tableau":
            continue
        t = b["tableau"]
        f = t.get("famille")
        if not f or f.get("nom") != "depenses-fiscales-par-mission":
            continue
        if f.get("forme") == "par-mission":
            if m and not any(schemas.ANNEE.search(c or "") for c in t["colonnes"][1:]
                             if not (c or "").lower().startswith(("cp", "ratio"))):
                f["preuve_annee"], _ = _preuve_bloc(doc_id, vus, rf"\bpour\s+{m}\b|\ben\s+{m}\b")
        elif f.get("forme") == "ecart-mission":
            preuve, match = _preuve_bloc(doc_id, vus, r"l.ann[ée]e\s+((?:19|20)\d{2})")
            f["preuve_annee"] = preuve
            f["annee"] = int(match.group(1)) if match else None
