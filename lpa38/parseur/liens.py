"""Liens dans le document : sommaire vers titres, appels vers notes."""

import collections
import re

from .pipeline import compte
from .texte import norm


NOTE_SEARCH_PAGES = 12  # une note peut être regroupée en fin de partie, quelques pages plus loin


# appel de note « [1] » collé au mot, imprimé à la taille du corps (export de traitement de texte)
BRACKET_CALL = re.compile(r"(?<=[^\s\[(])\[(\d{1,2})\]")


def resolve_links(blocks, offset):
    """Relie les entrées du sommaire à leurs titres, et les appels de note à leurs notes."""
    by_page = collections.defaultdict(list)
    for b in blocks:
        by_page[b["page"]].append(b)
        for s in b.get("suite", []):
            by_page[s["page"]].append(b)
    # Un titre par texte, s'il est unique dans le document.
    titles = collections.defaultdict(list)
    for b in blocks:
        if b["type"] == "titre":
            titles[norm(b["texte"])].append(b)
    def title_at(page, key, fin=False):
        """Titre de la page au même libellé, ou qui le commence ; avec `fin`, qui le finit après un
        mot d'en-tête que le sommaire n'imprime pas (« OPÉRATEUR Ecole navale », « ACTION 01 – … »)."""
        cands = [x for x in by_page.get(page, []) if x["type"] == "titre"]
        if fin:
            return next((x for x in cands if len(key) >= 8 and norm(x["texte"]).endswith(" " + key)), None)
        return next((x for x in cands if norm(x["texte"]) == key), None) or \
            next((x for x in cands if key and (norm(x["texte"]).startswith(key) or key.startswith(norm(x["texte"])))), None)

    for b in blocks:
        if b["type"] == "sommaire":
            # Décalage appris : celui du dernier titre trouvé ailleurs que sur sa page imprimée.
            appris = offset
            for e in b["entrees"]:
                target = e["page"] + offset
                key = norm(e["texte"])
                hit = title_at(target, key)
                if not hit and key and len(titles.get(key, [])) == 1:
                    # Sommaire qui renvoie à une autre pagination : le titre, unique, est ailleurs.
                    hit = titles[key][0]
                    compte("sommaire-cible-ailleurs")
                # Titre répété (« Présentation stratégique… ») : on le cherche avec le décalage du
                # titre précédent (pages intercalaires non numérotées, extrait d'un recueil), puis à
                # une page près ou deux plus loin (séparateur et verso blanc), puis en fin de titre.
                bases = list(dict.fromkeys((e["page"] + appris, target)))
                essais = [(p, False, "sommaire-decalage-appris") for p in bases[:1] if p != target] + \
                    [(base + d, False, "sommaire-cible-voisine") for base in bases for d in (1, -1, 2)] + \
                    [(base + d, True, "sommaire-cible-voisine") for base in bases for d in (0, 1, -1, 2)]
                for p, fin, regle in essais:
                    if hit:
                        break
                    hit = title_at(p, key, fin)
                    if hit:
                        compte(regle)
                if hit:
                    appris = hit["page"] - e["page"]
                e["page_pdf"] = target
                e["cible"] = hit["id"] if hit else f"page-{target}"
    def notes_at(p, num):
        return [x for x in by_page.get(p, []) if x["type"] == "note" and x.get("numero") == num]

    # Les appels : exposants numériques, et appels « [n] » imprimés à la taille du corps.
    calls = []
    for b in blocks:
        for m in b.get("marques", []):
            if m["type"] != "exposant":
                continue
            num = b["texte"][m["debut"]:m["fin"]].strip()
            if num.isdigit():
                calls.append((b, m, num))
        if b["type"] in ("paragraphe", "liste"):
            taken = [(m["debut"], m["fin"]) for m in b.get("marques", []) if m["type"] == "exposant"]
            for g in BRACKET_CALL.finditer(b["texte"]):
                if any(d < g.end() and g.start() < f for d, f in taken):
                    continue
                if any(notes_at(p, g.group(1)) for p in range(b["page"], b["page"] + NOTE_SEARCH_PAGES)):
                    m = {"type": "exposant", "debut": g.start(), "fin": g.end()}
                    b.setdefault("marques", []).append(m)
                    b["marques"].sort(key=lambda x: (x["debut"], -x["fin"]))
                    calls.append((b, m, g.group(1)))
                    compte("appel-de-note-entre-crochets")
    # Chaque appel va à la note la plus proche, de préférence à une note pas encore prise :
    # deux séries de notes « [1] [2] » sur une même page (bas de page, puis fin de partie)
    # vont chacune à leurs appels.
    # On ne cherche que sur la page de la note la plus proche : un second appel vers une note
    # déjà prise y reste relié, au lieu d'aller à une note de même numéro plus loin.
    located = []
    for b, m, num in calls:
        p = next((p for p in range(b["page"], b["page"] + NOTE_SEARCH_PAGES) if notes_at(p, num)), None)
        if p is not None:
            located.append((p - b["page"], p, b, m, num))
    claimed = set()
    for _, p, b, m, num in sorted(located, key=lambda c: c[0]):
        cands = notes_at(p, num)
        note = next((x for x in cands if x["id"] not in claimed), cands[0])
        claimed.add(note["id"])
        m["note"] = note["id"]
        note.setdefault("appels", []).append(b["id"])
