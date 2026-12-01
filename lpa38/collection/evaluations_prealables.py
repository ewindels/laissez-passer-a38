"""Évaluations préalables des articles du PLF (PLF 2010 et suivants) : un enregistrement par article évalué.

Le document est lu par le parseur générique : aucune page n'est lue à part (`is_card_page`). Les
enregistrements sont tirés des blocs, après les corrections (`enregistrements`), jamais du PDF :
- le titre de l'article, « Article 2 : Intitulé » (« ARTICLE 2 : » depuis le PLF 2023), au niveau
  de titre le plus fréquent pour cette forme ; l'intitulé peut continuer dans les titres de même
  niveau qui suivent (PLF 2010 : « Article 30 : », puis l'intitulé sur deux blocs centrés) ;
- le dispositif : les blocs entre ce titre et le titre « Évaluation préalable de l'article » ;
- les sections du plan fixé par la LOLF (article 51) : « 1 », « 1.1 »… « 4.1.7 », « 4.2.1 »…
  « 6.3 ». Une section est un titre numéroté à un ou deux rangs, ou à trois sous « 4.1 » et « 4.2 »,
  dont le numéro suit celui de la section précédente : un « 1. » d'une énumération à l'intérieur
  d'une section n'en ouvre pas une. Elle couvre ses blocs jusqu'à la section suivante. Un article
  sans plan (évaluation renvoyée ailleurs) a une section sans numéro ;
- les tableaux de la section 4.2.1 (incidences budgétaires), désignés, pas interprétés.

Contrôle `coherence-sommaire` : les articles lus sont ceux du sommaire du document.
"""

import re

from .. import signalements

TYPE = "evaluation-prealable"
# « Article 2 : … », « ARTICLE 38 Relèvement… » (PLF 2026, sans deux-points), « Article 1er : … »
ARTICLE = re.compile(r"^\s*(articles?\s+(\d+)(er)?)\b\s*:?\s*(.*)$", re.I | re.S)
# Le titre de la section 1 est parfois précédé de « Évaluation préalable de l'article : » (PLF 2010, 2011).
SECTION = re.compile(r"^\s*(?:[ÉE]valuation préalable de l.article\s*:?\s*)?([1-9](?:\.\d{1,2}){0,2})\.?\s+(\S.*)$", re.S)
TITRE_ARTICLE = re.compile(r"^\s*articles?\s+\d+(?:er)?\s*:", re.I)
EVALUATION = re.compile(r"^\s*[ÉE]valuation préalable de l.article", re.I)
INCIDENCES_BUDGETAIRES = "4.2.1"
HORS_TEXTE = ("entete-page", "pied-page")


def is_card_page(lines):
    """Aucune page n'est lue à part : les enregistrements viennent des blocs du parseur générique."""
    return False


def _cle(numero):
    return tuple(int(p) for p in numero.split("."))


def _du_plan(numero):
    """Un numéro de section du plan : un ou deux rangs, ou trois sous « 4.1 » et « 4.2 »."""
    k = _cle(numero)
    return len(k) <= 2 or (len(k) == 3 and k[:2] in ((4, 1), (4, 2)))


def _niveau_article(blocks):
    """Le niveau de titre des articles : le plus fréquent parmi les titres « Article n : … »."""
    n = {}
    for b in blocks:
        if b["type"] == "titre" and TITRE_ARTICLE.match(b["texte"]):
            n[b["niveau"]] = n.get(b["niveau"], 0) + 1
    return max(n, key=n.get) if n else None


def enregistrements(blocks, doc_id, warnings):
    """Un enregistrement par article évalué, tiré des blocs (après les corrections)."""
    niveau = _niveau_article(blocks)
    if niveau is None:
        return []
    debuts = [i for i, b in enumerate(blocks)
              if b["type"] == "titre" and b["niveau"] == niveau and ARTICLE.match(b["texte"])]
    records, vus = [], {}
    for k, i in enumerate(debuts):
        fin = debuts[k + 1] if k + 1 < len(debuts) else _fin_du_dernier(blocks, i, niveau)
        rec = _article(blocks, i, fin, niveau, doc_id)
        if rec["numero"] in vus:
            warnings.append(f"article {rec['numero']} lu deux fois (pages {vus[rec['numero']]} et {rec['page']})")
            rec["numero"] = f"{rec['numero']}-{rec['page']}"
        vus[rec["numero"]] = rec["page"]
        records.append(rec)
    return records


def _fin_du_dernier(blocks, i, niveau):
    """Le dernier article va jusqu'au premier titre d'un niveau supérieur (une annexe du document),
    sauf « Évaluation préalable de l'article », qui est parfois au-dessus du titre de l'article."""
    for j in range(i + 1, len(blocks)):
        b = blocks[j]
        if b["type"] == "titre" and b["niveau"] < niveau and not EVALUATION.match(b["texte"]):
            return j
    return len(blocks)


def _article(blocks, i, fin, niveau, doc_id):
    tete = blocks[i]
    m = ARTICLE.match(tete["texte"])
    titre = [tete]
    j = i + 1
    # Titre « Article 30 : » seul, l'intitulé dans les titres de même niveau qui suivent (PLF 2010).
    if not m.group(4).strip():
        while j < fin and blocks[j]["type"] == "titre" and blocks[j]["niveau"] == niveau \
                and not EVALUATION.match(blocks[j]["texte"]) and not SECTION.match(blocks[j]["texte"]):
            titre.append(blocks[j])
            j += 1
    intitule = " ".join([m.group(4).strip()] + [b["texte"].strip() for b in titre[1:]]).strip()
    corps = [b for b in blocks[j:fin] if b["type"] not in HORS_TEXTE]

    # Le dispositif s'arrête au titre « Évaluation préalable de l'article ». Ce qui le suit avant la
    # section 1 (un renvoi à une autre annexe, la mention d'un article obligatoire) forme une section
    # sans numéro.
    sections, dispositif, derniere, evaluation = [], [], None, None
    for b in corps:
        s = SECTION.match(b["texte"]) if b["type"] == "titre" else None
        if s and _du_plan(s.group(1)) and (derniere is None or _cle(s.group(1)) > derniere):
            derniere = _cle(s.group(1))
            sections.append({"numero": s.group(1), "titre": " ".join(s.group(2).split()), "blocs": []})
        elif not sections and evaluation is None and b["type"] == "titre" and EVALUATION.match(b["texte"]):
            evaluation = {"numero": None, "titre": " ".join(b["texte"].split()), "blocs": []}
        if sections:
            sections[-1]["blocs"].append(b["id"])
        elif evaluation is not None:
            evaluation["blocs"].append(b["id"])
        else:
            dispositif.append(b["id"])
    if evaluation and len(evaluation["blocs"]) > 1:
        sections.insert(0, evaluation)

    en_tableau = {b["id"] for b in corps if b["type"] == "tableau"}
    tableaux = [bid for s in sections if s["numero"] == INCIDENCES_BUDGETAIRES for bid in s["blocs"] if bid in en_tableau]
    sources = {"titre": f"{doc_id}#{tete['id']}"}
    if dispositif:
        sources["dispositif"] = f"{doc_id}#{dispositif[0]}"
    s421 = next((s for s in sections if s["numero"] == INCIDENCES_BUDGETAIRES), None)
    if s421:
        sources["incidences_budgetaires"] = f"{doc_id}#{s421['blocs'][0]}"
    rec = {
        "type": TYPE,
        "numero": m.group(2),
        "article": " ".join(m.group(1).split()),
        "intitule": " ".join(intitule.split()),
        "dispositif": dispositif,
        "sections": sections,
        "incidences_budgetaires": tableaux,
        "sources": sources,
        "page": tete["page"],
    }
    if len(titre) > 1:
        sources["titre_suite"] = f"{doc_id}#{titre[-1]['id']}"
    return rec


# --- Contrôle : les articles lus sont ceux du sommaire ---------------------------------------------

NOM = "coherence-sommaire"


def controles(entry, records, blocks, root):
    """Les contrôles de la collection, sous la forme (contrôle, clé dans controles.json, détails)."""
    check, ecarts = coherence_sommaire(records, blocks, signalements.reconnus(entry["id"], root))
    return [(check, "sommaire", ecarts)]


def coherence_sommaire(records, blocks, known=()):
    """Chaque article du sommaire a un enregistrement, et chaque enregistrement est au sommaire.

    Un écart vient d'un titre d'article mal lu (règle du parseur, ou correction), d'une entrée de
    sommaire mal lue, ou de la source (un sommaire qui omet un article, ou le numérote autrement que
    le corps du document) : celle-ci se reconnaît par un signalement `source` (`controle`, `numero`).
    """
    sommaire = {}
    for b in blocks:
        if b["type"] != "sommaire":
            continue
        for e in b["entrees"]:
            m = ARTICLE.match(e["texte"])
            if m:
                sommaire.setdefault(m.group(2), e["page"])
    if not sommaire:
        return {"nom": NOM, "resultat": "non-lance", "detail": "pas de sommaire des articles"}, \
            {"mesure": [0, len(records)]}
    lus = {r["numero"]: r["page"] for r in records}
    ok = {k.get("numero") for k in known if k.get("controle") == NOM}
    ecarts = [{"numero": n, "sommaire": p, "reconnu": n in ok} for n, p in sommaire.items() if n not in lus]
    ecarts += [{"numero": n, "page": p, "sommaire": None, "reconnu": n in ok} for n, p in lus.items() if n not in sommaire]
    ecarts.sort(key=lambda e: int(re.match(r"\d+", e["numero"]).group()))
    ouverts = [e for e in ecarts if not e["reconnu"]]
    manquants = [e["numero"] for e in ouverts if e["sommaire"] is not None]
    hors = [e["numero"] for e in ouverts if e["sommaire"] is None]
    parts = [f"{len(records)} article(s) lu(s), {len(sommaire)} au sommaire"]
    if manquants:
        parts.append(f"au sommaire sans enregistrement : {', '.join(manquants)}")
    if hors:
        parts.append(f"lus hors du sommaire : {', '.join(hors)}")
    if len(ecarts) > len(ouverts):
        parts.append(f"{len(ecarts) - len(ouverts)} écart(s) reconnu(s)")
    check = {"nom": NOM, "resultat": "ok" if not ouverts else "avertissement", "detail": " ; ".join(parts)}
    return check, {"ecarts": ecarts, "mesure": [len(ouverts), max(len(records), len(sommaire))]}
