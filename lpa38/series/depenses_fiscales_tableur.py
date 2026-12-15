"""Le tableur des *Voies et moyens* tome II (PLF 2020 et suivants) dans la série des dépenses fiscales.

Il chiffre les modalités de calcul de l'impôt, que le PDF ne chiffre plus : elles s'ajoutent aux fiches de
l'édition (`completer`). Pour les dépenses fiscales, la fiche du PDF fait foi ; le tableur la contrôle
(`ecarts`).
"""

import os

from .. import series

COLLECTION = "plf/voies-et-moyens-t2-tableur"
PERIMETRE_MODALITE = "modalite-calcul"


def _modalite(r):
    return r.get("perimetre") == PERIMETRE_MODALITE


def charger(cat, doc_dir, load_output):
    """{millésime: {id, records}} des tableurs construits."""
    out = {}
    for e in cat.values():
        if e.get("collection") == COLLECTION and e.get("millesime") \
                and os.path.exists(os.path.join(doc_dir(e), "enregistrements.jsonl")):
            out[e["millesime"]] = {"id": e["id"], "records": load_output(e)[1]}
    return out


def completer(records, tab):
    """Les fiches du PDF, suivies des modalités du tableur qu'elles n'ont pas."""
    if not tab:
        return records
    nums = {r.get("numero") for r in records}
    return records + [r for r in tab["records"] if _modalite(r) and r["numero"] not in nums]


def ecarts(serie, eds, points):
    """Les fiches du PDF face au tableur de la même édition : une dépense d'un seul des deux
    (`absente-tableur`, `absente-pdf`), un chiffrage qui diffère (`ecart-tableur` : valeur, ou état « nc », « ε »,
    « - »). Les modalités ne viennent que du tableur : elles ne se comparent pas."""
    cle = {(p["edition"], p["numero"]): p["cle"] for p in points}
    out = []
    for ed in eds:
        tab = ed.get("tableur")
        if not tab:
            continue
        pdf = {r["numero"]: r for r in ed["records"] if r.get("numero") and not _modalite(r)}
        xls = {r["numero"]: r for r in tab["records"] if not _modalite(r)}
        for n in sorted(set(pdf) ^ set(xls)):
            seul = "absente-tableur" if n in pdf else "absente-pdf"
            out.append(series.anomalie(serie, seul, f"{n} : fiche du PDF absente du tableur" if n in pdf else
                                       f"{n} : ligne du tableur sans fiche dans le PDF", cle=cle.get((ed["id"], n)),
                                       numero=n, edition=ed["id"], tableur=tab["id"]))
        for n in sorted(set(pdf) & set(xls)):
            a = {c.get("annee"): c for c in pdf[n].get("chiffrages") or []}
            for c in xls[n].get("chiffrages") or []:
                p = a.get(c["annee"])
                if p is None or (p.get("etat"), p.get("valeur")) == (c.get("etat"), c.get("valeur")):
                    continue
                out.append(series.anomalie(
                    serie, "ecart-tableur", f"{n} {c['annee']} : « {p.get('brut')} » dans le PDF, "
                    f"« {c.get('brut')} » dans le tableur", cle=cle.get((ed["id"], n)), numero=n, annee=c["annee"],
                    edition=ed["id"], tableur=tab["id"], source=(pdf[n].get("sources") or {}).get("chiffrages"),
                    source_tableur=(xls[n].get("sources") or {}).get("chiffrages")))
    return out
