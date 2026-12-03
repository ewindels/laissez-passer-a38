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
    for b in blocks:
        if b["type"] == "sommaire":
            for e in b["entrees"]:
                target = e["page"] + offset
                key = norm(e["texte"])
                cands = [x for x in by_page.get(target, []) if x["type"] == "titre"]
                hit = next((x for x in cands if norm(x["texte"]) == key), None) or \
                    next((x for x in cands if key and (norm(x["texte"]).startswith(key) or key.startswith(norm(x["texte"])))), None)
                if not hit and key and len(titles.get(key, [])) == 1:
                    # Sommaire qui renvoie à une autre pagination : le titre, unique, est ailleurs.
                    hit = titles[key][0]
                    compte("sommaire-cible-ailleurs")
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
