"""Lecteur Python du lecteur `depenses-fiscales-par-revenu` du schéma `montants`.

Le classeur « Top 8 » du tome II des Voies et moyens (`plf/voies-et-moyens-t2-top-8`, PLF 2022 et suivants) donne,
pour quelques grandes dépenses fiscales de l'impôt sur le revenu, la répartition de leur coût par décile de revenu
fiscal de référence (RFR) : un onglet par dépense fiscale (« Dépense fiscale n° 110246 »), puis un tableau par année
de revenus, sous son titre (« … au titre des revenus 2022 (incidence budgétaire 2023) »). Colonnes : borne inférieure
et supérieure de RFR, nombre de foyers concernés (parfois en milliers), répartition du coût (en M€) ; dix rangées et
un total.

L'exercice est l'année d'incidence budgétaire du titre, celle du coût de la dépense fiscale. La borne inférieure de
chaque décile est lue en euros : l'onglet Pinel des PLF 2022 et 2023 dit « en k€ » des montants en euros
(signalé).
"""

import re

from ..parseur.texte import norm_libelle as _norm

_INCIDENCE = re.compile(r"incidence budgetaire (\d{4})")
_DF = re.compile(r"depense fiscale n\D{0,3}(\d{6})")
COLONNES = (
    (r"^borne inferieure", {"grandeur": "seuil", "unite": "€"}),
    (r"^nombre de foyers.*milliers", {"grandeur": "beneficiaires", "unite": "milliers"}),
    (r"^nombre de foyers", {"grandeur": "beneficiaires", "unite": "foyers"}),
    (r"^repartition du cout", {"grandeur": "cout", "unite": "M€"}),
)


def _colonnes(t, exercice):
    out = []
    for j, c in enumerate(t.get("colonnes") or []):
        spec = next((d for motif, d in COLONNES if re.search(motif, _norm(c))), None)
        if spec:
            out.append([j, {**spec, "exercice": exercice, "nature": "realisation", "reference": "constate"}])
    return out


def _rangees(t, df):
    """Les déciles (1 à 10, dans l'ordre) et le total ; None si le tableau n'en a pas la forme."""
    lignes = t.get("lignes") or []
    deciles = [i for i, r in enumerate(lignes) if _norm(r[0] if r else "") != "total"]
    total = [i for i, r in enumerate(lignes) if _norm(r[0] if r else "") == "total"]
    if len(deciles) != 10 or len(total) != 1:
        return None
    out = [[i, {"libelle": f"Décile {k}", "tranche": str(k), "df": df}] for k, i in enumerate(deciles, 1)]
    return out + [[total[0], {"libelle": "Total", "tranche": "total", "df": df}]]


def lire(schema, blocks, doc_id):
    """Pose `famille` sur chaque tableau de répartition par décile de RFR du document."""
    lus, df, titre = [], None, ""
    for b in blocks:
        texte = _norm(b.get("texte") or "")
        if b["type"] == "titre":
            df, titre = None, ""
        if b["type"] != "tableau":
            if m := _DF.search(texte):
                df = m.group(1)
            if "repartition par revenu" in texte:
                titre = texte
            continue
        t = b["tableau"]
        m = _INCIDENCE.search(titre)
        if not (df and m and "borne inferieure" in _norm(" ".join(t.get("colonnes") or []))):
            continue
        rangees, colonnes = _rangees(t, df), _colonnes(t, int(m.group(1)))
        if rangees and colonnes:
            t["famille"] = {"nom": schema["famille"], "forme": "repartition-rfr", "rangees": rangees,
                            "colonnes": colonnes, "ecarts": []}
            lus.append(b)
        titre = ""
    return lus
