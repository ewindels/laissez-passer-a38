"""Les liens de la série `depenses-fiscales` avec les évaluations préalables des articles du PLF
(`plf/evaluations-prealables`) : une mesure et l'évaluation de l'article qui la crée ou la modifie."""

import json
import os
import re

from ..parseur.texte import ADVERBE_LATIN_RE
from .. import series

COLLECTION_EP = "plf/evaluations-prealables"
SEUIL_ARTICLE_PARTAGE = 5

_ART_I_CGI = {150, 199, 200, 220, 223, 244, 990, 1383, 1384, 1466}


def entite_article_base(ent):
    """(prefixe, article_base, a_subdivision) d'une `entite` de fiche (`cgi:`, `cibs:`, `cdouanes:`), ou None."""
    if not ent or ":" not in ent:
        return None
    prefix, rest = ent.split(":", 1)
    if prefix not in ("cgi", "cibs", "cdouanes"):
        return None
    r = re.sub(r"^Article-", "", rest)
    if prefix == "cibs":
        m = re.match(r"^(L\.?-\d+-\d+(?:-\d+)?)(.*)$", r)
        if not m:
            return None
        return prefix, re.sub(r"^L\.?-", "L.-", m.group(1)), bool(m.group(2).strip("-"))
    toks = r.split("-")
    if not toks or not re.fullmatch(r"\d{1,4}", toks[0]):
        return None
    art = [toks[0]]
    i = 1
    while i < len(toks):
        t = toks[i]
        if t in ("0", "00"):
            art.append(t)
        elif ADVERBE_LATIN_RE.fullmatch(t):
            art.append(t.lower())
        elif re.fullmatch(r"[A-Z]{1,2}", t):
            if t in ("II", "III", "IV", "VI", "VII", "VIII", "IX"):
                break
            if t in ("I", "V", "X") and i + 1 < len(toks) and not ADVERBE_LATIN_RE.fullmatch(toks[i + 1]):
                break
            if t == "I" and len(art) >= 2 and re.fullmatch(r"[A-Z]{1,2}", art[-1]):
                break
            if t == "I" and int(art[0]) not in _ART_I_CGI:
                break
            art.append(t)
        else:
            break
        i += 1
    return prefix, "-".join(art), bool("-".join(toks[i:]))


def charger_evaluations(cat, doc_dir):
    """Les éditions construites de `plf/evaluations-prealables` : [{id, millesime, records}]."""
    def lire(e, out):
        with open(os.path.join(out, "enregistrements.jsonl")) as f:
            return {"records": [json.loads(l) for l in f]}
    return series.editions_collection(cat, doc_dir, COLLECTION_EP, "enregistrements.jsonl", lire)


def lier_evaluations(mesures, etats, eval_eds):
    """Relie chaque dépense fiscale (`cle`) aux articles d'évaluations préalables qui la créent ou la modifient.

    Deux motifs déterministes :
    - une référence juridique (`cgi:`, `cibs:`, `cdouanes:`) modifiée/créée/abrogée dans le dispositif ou la
      section 3.2 : correspondance sur l'article entier si ≤ `SEUIL_ARTICLE_PARTAGE` mesures le citent (ou sur
      un article subdivisé quand une seule mesure du corpus le cite), ce qui exclut les articles-conteneurs
      (`cgi:81`, `cgi:223-O`, `cgi:157`, `cgi:261`, …) ;
    - un numéro de dépense fiscale (6 chiffres) explicitement cité dans les sections 3.2, 4.2.1 ou 4.3.
    """
    exact_par_ent, tous_par_ent = {}, {}
    for e in etats:
        for ref in e.get("references") or []:
            p = entite_article_base(ref.get("entite"))
            if not p:
                continue
            k = f"{p[0]}:{p[1]}"
            tous_par_ent.setdefault(k, set()).add(e["cle"])
            if not p[2]:
                exact_par_ent.setdefault(k, set()).add(e["cle"])

    num_vers_mesures = {}
    for m in mesures:
        for n in m["numeros"]:
            num_vers_mesures.setdefault(n["numero"], []).append((n["de"], n["a"], m["cle"]))

    def cle_du_numero(num, millesime):
        cands = num_vers_mesures.get(num)
        if not cands:
            return None
        return min(cands, key=lambda t: 0 if t[0] <= millesime <= t[1]
                   else min(abs(millesime - t[0]), abs(millesime - t[1])))[2]

    liens = []
    for ed in eval_eds:
        doc_id, mil = ed["id"], ed["millesime"]
        for r in ed["records"]:
            par_cle = {}
            for ref in r.get("references") or []:
                ent = ref.get("entite")
                tous = tous_par_ent.get(ent)
                if not tous:
                    continue
                if len(tous) == 1:
                    cands = tous
                elif len(tous) <= SEUIL_ARTICLE_PARTAGE:
                    cands = exact_par_ent.get(ent, set())
                else:
                    cands = set()
                for cle in cands:
                    par_cle.setdefault(cle, []).append({
                        "type": "reference", "entite": ent,
                        "zones": ref.get("zones") or [], "source": ref.get("source"),
                    })
            for df_ref in r.get("depenses_fiscales") or []:
                cle = cle_du_numero(df_ref.get("numero"), mil)
                if cle:
                    par_cle.setdefault(cle, []).append({
                        "type": "numero", "numero": df_ref["numero"],
                        "section": df_ref.get("section") or "", "source": df_ref.get("source"),
                    })
            if not par_cle:
                continue
            src = r.get("sources") or {}
            sources = {k: src[k] for k in ("titre", "dispositif", "incidences_budgetaires") if src.get(k) or k == "titre"}
            if tableaux := [f"{doc_id}#{tid}" for tid in (r.get("incidences_budgetaires") or [])]:
                sources["tableaux_incidences"] = tableaux
            for cle, motifs in par_cle.items():
                liens.append({"cle": cle, "millesime": mil, "edition": doc_id, "numero": r["numero"],
                              "article": r.get("article"), "intitule": r.get("intitule"),
                              "motifs": motifs, "sources": sources})
    liens.sort(key=lambda x: (x["cle"], x["millesime"], int(re.match(r"\d+", str(x["numero"])).group()), str(x["numero"])))
    return liens
