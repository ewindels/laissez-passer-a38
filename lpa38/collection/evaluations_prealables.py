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
from ..parseur.pipeline import compte
from ..schemas import nom_element
from ..parseur.texte import ADVERBES_LATINS, norm_cgi, norm_cibs

TYPE = "evaluation-prealable"
# « Article 2 : … », « ARTICLE 38 Relèvement… » (PLF 2026, sans deux-points), « Article 1er : … »
ARTICLE = re.compile(r"^\s*(articles?\s+(\d+)(er)?)\b\s*:?\s*(.*)$", re.I | re.S)
# Le titre de la section 1 est parfois précédé de « Évaluation préalable de l'article : » (PLF 2010, 2011).
SECTION = re.compile(r"^\s*(?:[ÉE]valuation préalable de l.article\s*:?\s*)?([1-9](?:\.\d{1,2}){0,2})\.?\s+(\S.*)$", re.S)
TITRE_ARTICLE = re.compile(r"^\s*articles?\s+\d+(?:er)?\s*:", re.I)
EVALUATION = re.compile(r"^\s*[ÉE]valuation préalable de l.article", re.I)
INCIDENCES_BUDGETAIRES = "4.2.1"
SECTIONS_DF = {"3.2", "4.2.1", "4.3"}
HORS_TEXTE = ("entete-page", "pied-page")

# --- Extraction déterministe des références juridiques et numéros de dépenses fiscales -------------

_ADV_CI = rf"(?i:{ADVERBES_LATINS})"

_CODE_PATS = [
    (re.compile(r"\b(?:code\s+g[ée]n[ée]ral\s+des\s+imp[ôo]ts|CGI)\b", re.I), "cgi"),
    (re.compile(r"\b(?:code\s+des\s+impositions\s+sur\s+les\s+biens\s+et\s+(?:les\s+)?services|CIBS)\b", re.I), "cibs"),
    (re.compile(r"\bcode\s+des\s+douanes\b", re.I), "cdouanes"),
]
_AUTRE_CODE = re.compile(
    r"\b(?:livre\s+des\s+proc[ée]dures\s+fiscales|LPF|"
    r"code\s+(?:de\s+la\s+s[ée]curit[ée]\s+sociale|g[ée]n[ée]ral\s+des\s+collectivit[ée]s\s+territoriales|"
    r"de\s+commerce|mon[ée]taire\s+et\s+financier|de\s+la\s+construction|de\s+l['’]environnement|"
    r"rural|du\s+travail|de\s+l['’][ée]nergie|des\s+transports|de\s+l['’]action\s+sociale|"
    r"du\s+patrimoine|de\s+la\s+sant[ée]|de\s+l['’][ée]ducation|p[ée]nal|civil|des\s+postes|"
    r"de\s+la\s+d[ée]fense|forestier|minier|des\s+juridictions|des\s+relations|de\s+la\s+consommation|"
    r"de\s+la\s+propri[ée]t[ée]|de\s+l['’]urbanisme|du\s+cin[ée]ma|du\s+sport|du\s+tourisme|"
    r"de\s+la\s+recherche|de\s+l['’]entr[ée]e|de\s+proc[ée]dure|d['’]organisation|des\s+communes)|"
    r"annexe\s+(?:I|II|III|IV)\s+(?:au|du)\s+(?:code\s+g[ée]n[ée]ral\s+des\s+imp[ôo]ts|CGI))\b",
    re.I,
)
_ANNEXE_CGI = re.compile(r"\bannexe\s+(?:I|II|III|IV)\b", re.I)

# Numéro d'article CGI / code des douanes (sensible à la casse sur [A-Z]{1,2} pour ne pas avaler « du »).
_ART_CGI = (
    r"\d{1,4}"
    r"(?:(?:\s*-\s*0{1,2}|\s+" + _ADV_CI + r"))*"
    r"(?:\s+(?!(?:I{1,3}|IV|VI{0,3}|IX|X|L|M)\b)[A-Z]{1,2}(?:\s+" + _ADV_CI + r")?)?"
    r"(?:\s*-\s*0{1,2}\s+[A-Z]{1,2}(?:\s+" + _ADV_CI + r")?)?"
)
_ART_CIBS = r"L\.?\s*\d+-\d+(?:-\d+)?"

_QUOTED_ART_HEAD = re.compile(r"^\s*(?:\(\d+\)\s*)?«\s*Art\.\s+(" + _ART_CIBS + r"|" + _ART_CGI + r")\s*\.")
_ANCRE_POSITION = re.compile(
    r"\b(?i:Apr[èe]s|Avant)\s+(?i:l['’]article)\s+(?:" + _ART_CIBS + r"|" + _ART_CGI + r")"
    r"(?:\s+(?i:du)\s+(?i:m[êe]me\s+code|code\s+g[ée]n[ée]ral\s+des\s+imp[ôo]ts|CGI|code\s+des\s+douanes|"
    r"code\s+des\s+impositions[^,]*))?"
    r"\s*,\s*(?i:il\s+est\s+ins[ée]r[ée])",
)
_LISTE_ARTICLES = re.compile(
    r"\b(?i:articles?)\s+((?:" + _ART_CIBS + r"|" + _ART_CGI + r")"
    r"(?:\s*(?:,|(?i:et))\s*(?:" + _ART_CIBS + r"|" + _ART_CGI + r"))*)"
    r"(?:\s+(?i:du|au|dans\s+le)\s+([^.;:\n]+))?",
)
_STOP_32 = re.compile(r"^\s*(?:Par\s+ailleurs\s*,\s*plusieurs\s+dispositifs|Version\s+consolid[ée]e)", re.I)
_TRANSITION_CODE = re.compile(
    r"(?:est\s+ainsi\s+modifi[ée]|sont\s+supprim[ée]s|au\s+code\s+g[ée]n[ée]ral|"
    r"^\s*(?:[IVX]+\.\s*[-–]?\s*)?(?:Le\s+)?(?:code|livre)\b|du\s+CGI\s*:|"
    r"(?:Apr[èe]s|Avant)\s+l['’]article\b.*?\bil\s+est\s+ins[ée]r[ée])",
    re.I,
)
_NUM_DF = re.compile(r"(?<![\d,.])(\d{6})(?![\d,.])")
_INDICE_DF = re.compile(r"d[ée]pense|vmt2|voies\s+et\s+moyens|\bDF\b|n°\s*\d{6}|num[ée]ro", re.I)


def _detecter_code(text):
    if _ANNEXE_CGI.search(text):
        return "other"
    for rx, pref in _CODE_PATS:
        if rx.search(text):
            return pref
    if _AUTRE_CODE.search(text):
        return "other"
    return None


def _hors_guillemets(blocs_texte):
    """Texte du dispositif hors citations « … », plus les articles créés en tête de citation (« Art. X. »)."""
    in_quote = False
    for bid, text in blocs_texte:
        created = []
        t_strip = re.sub(r"^\s*\(\d+\)\s*", "", text)
        if t_strip.startswith("«"):
            m = _QUOTED_ART_HEAD.match(text)
            if m:
                created.append(m.group(1))
            if "»" in t_strip:
                in_quote = False
                yield bid, t_strip.rsplit("»", 1)[1], created
            else:
                in_quote = True
                yield bid, "", created
            continue
        if in_quote:
            if "»" in text:
                in_quote = False
                yield bid, text.rsplit("»", 1)[1], created
            else:
                yield bid, "", created
            continue
        out, i = [], 0
        while i < len(text):
            if text[i] == "«":
                j = text.find("»", i + 1)
                if j != -1:
                    out.append(" ")
                    i = j + 1
                else:
                    in_quote = True
                    break
            else:
                out.append(text[i])
                i += 1
        yield bid, "".join(out), created


def _extraire_refs_zone(blocs_texte, est_dispositif=True):
    """Références juridiques (`cgi:`, `cibs:`, `cdouanes:`) d'une zone : {entite: premier_bloc_id}."""
    found = {}
    active_code = None
    stream = _hors_guillemets(blocs_texte) if est_dispositif else ((bid, txt, []) for bid, txt in blocs_texte)
    for bid, txt, created in stream:
        if not est_dispositif and _STOP_32.match(txt):
            break
        txt = txt.replace("\xa0", " ").replace("\u202f", " ")
        code_blk = _detecter_code(txt)
        if code_blk and _TRANSITION_CODE.search(txt):
            active_code = None if code_blk == "other" else code_blk
        elif not est_dispositif and code_blk and len(txt.strip()) < 60:
            active_code = None if code_blk == "other" else code_blk

        if created and active_code:
            for c in created:
                c = c.replace("\xa0", " ").replace("\u202f", " ")
                if active_code == "cibs" and c.startswith("L"):
                    ent = f"cibs:{norm_cibs(c)}"
                elif active_code in ("cgi", "cdouanes") and not c.startswith("L"):
                    ent = f"{active_code}:{norm_cgi(c)}"
                else:
                    continue
                found.setdefault(ent, bid)

        clean = _ANCRE_POSITION.sub("il est inséré", txt)
        for m in _LISTE_ARTICLES.finditer(clean):
            art_list, trailing = m.group(1), m.group(2) or ""
            code = _detecter_code(trailing)
            if code == "other":
                continue
            if code is None:
                if re.search(r"\bm[êe]me\s+code\b", trailing, re.I):
                    code = active_code
                elif re.search(r"\bde\s+la\s+loi\b|\bdu\s+pr[ée]sent\b|\bde\s+l['’]ordonnance\b", trailing, re.I):
                    continue
                elif re.search(r"\bdu\s+CGI\b|\bdu\s+code\s+g[ée]n[ée]ral", txt[max(0, m.start() - 80):m.start()], re.I):
                    code = "cgi"
                else:
                    code = active_code
            if not code or code == "other":
                continue
            if _ANNEXE_CGI.search(clean[max(0, m.start() - 40):m.start()]):
                continue
            if _detecter_code(trailing) in ("cgi", "cibs", "cdouanes"):
                active_code = code
            for item in re.split(r"\s*(?:,|(?i:et))\s*", art_list):
                item = item.strip()
                if not item:
                    continue
                if code == "cibs":
                    if not item.startswith("L"):
                        continue
                    ent = f"cibs:{norm_cibs(item)}"
                else:
                    if item.startswith("L"):
                        continue
                    if int(re.match(r"(\d+)", item).group(1)) >= 1970:
                        continue
                    ent = f"{code}:{norm_cgi(item)}"
                found.setdefault(ent, bid)
    return found


def _texte_bloc(b):
    if b.get("type") == "tableau":
        t = b.get("tableau")
        if isinstance(t, dict):
            parts = list(t.get("colonnes") or [])
            for row in t.get("lignes") or []:
                parts.extend(row)
            return " | ".join(parts)
        return ""
    return b.get("texte") or ""


def _est_liste_dispositions(section):
    return "liste des dispositions" in (section.get("titre") or "").lower()


def _references_article(corps, dispositif, sections, doc_id):
    """Références juridiques (`cgi:`, `cibs:`, `cdouanes:`) modifiées/créées/abrogées et numéros de DF cités."""
    par_id = {b["id"]: b for b in corps}
    disp_blks = [(bid, _texte_bloc(par_id[bid])) for bid in dispositif if bid in par_id]
    s32_blks = []
    for s in sections:
        if _est_liste_dispositions(s):
            s32_blks.extend((bid, _texte_bloc(par_id[bid])) for bid in s["blocs"][1:] if bid in par_id)
    r_disp = _extraire_refs_zone(disp_blks, est_dispositif=True)
    r_s32 = _extraire_refs_zone(s32_blks, est_dispositif=False)
    refs = []
    vus = {}
    for ent, bid in r_disp.items():
        vus[ent] = {"entite": ent, "zones": ["dispositif"], "source": f"{doc_id}#{bid}"}
        refs.append(vus[ent])
    for ent, bid in r_s32.items():
        if ent in vus:
            vus[ent]["zones"].append("3.2")
        else:
            vus[ent] = {"entite": ent, "zones": ["3.2"], "source": f"{doc_id}#{bid}"}
            refs.append(vus[ent])

    # Numéros de dépenses fiscales (6 chiffres) explicitement cités dans les sections 3.2, 4.2.1 ou 4.3.
    dfs, vus_num = [], set()
    for s in sections:
        if not (_est_liste_dispositions(s) or s.get("numero") in SECTIONS_DF):
            continue
        sec_num = s.get("numero") or ""
        for bid in s.get("blocs") or []:
            if bid not in par_id:
                continue
            txt = _texte_bloc(par_id[bid])
            if not _INDICE_DF.search(txt):
                continue
            for m in _NUM_DF.finditer(txt):
                code = m.group(1)
                if code not in vus_num:
                    vus_num.add(code)
                    dfs.append({"numero": code, "section": sec_num, "source": f"{doc_id}#{bid}"})
    return refs, dfs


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
        _nommer_tableaux(blocks[i:fin], rec)
    return records


def _nommer_tableaux(blocs, rec):
    """Le nom d'un tableau de l'article commence par l'article et son intitulé : « Évaluation préalable de
    l'article », souvent au-dessus de « Article n » dans le plan, ferme son titre dans le chemin des titres."""
    tete = nom_element(f"{rec['article']} : {rec['intitule']}" if rec.get("intitule") else rec["article"])
    for b in blocs:
        nom = b["type"] == "tableau" and b["tableau"].get("nom")
        if nom:
            parts = nom.split(" › ")
            k = max((n for n, p in enumerate(parts) if EVALUATION.match(p) or ARTICLE.match(p)), default=-1)
            b["tableau"]["nom"] = " › ".join([tete] + parts[k + 1:])
            compte("nom-tableau-article-evaluation-prealable")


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
    refs, dfs = _references_article(corps, dispositif, sections, doc_id)
    rec = {
        "type": TYPE,
        "numero": m.group(2),
        "article": " ".join(m.group(1).split()),
        "intitule": " ".join(intitule.split()),
        "dispositif": dispositif,
        "sections": sections,
        "incidences_budgetaires": tableaux,
        "references": refs,
        "depenses_fiscales": dfs,
        "sources": sources,
        "page": tete["page"],
    }
    if len(titre) > 1:
        sources["titre_suite"] = f"{doc_id}#{titre[-1]['id']}"
    return rec


# --- Contrôle : les articles lus sont ceux du sommaire ---------------------------------------------

NOM = "coherence-sommaire"


def controles(entry, records, blocks, root):
    """Les contrôles de la collection : liste de {controle, cle, details, mesure}."""
    check, details = coherence_sommaire(records, blocks, signalements.reconnus(entry["id"], root))
    return [{"controle": check, "cle": "sommaire", "details": details, "mesure": tuple(details["mesure"])}]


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
