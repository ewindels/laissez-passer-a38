"""Nœud extraction : lit le PDF page par page, recolle les blocs entre pages et résout les liens.

Seul module hors de `parseur/` dont le résultat entre dans le cache d'extraction (`cache.empreinte_parseur`) :
il vit ici pour qu'un changement de `build.py` (production, écriture) ne refasse pas l'extraction.
"""

import collections
import re

import pymupdf

from . import gabarits, liens, page as generic, pipeline, recollement, source, titres, zones


def _chars(text):
    # Les points de conduite (« Introduction.....6 ») sont de la mise en page, pas du texte.
    # Trois points seulement devant un numéro en fin de ligne (« … 2010 ...261 ») : ailleurs, ce sont
    # des points de suspension, qui comptent.
    text = re.sub(r"\.{4,}|\.{3}(?=\s*\d{1,4}\s*$)", " ", text, flags=re.M)
    return collections.Counter(c for c in text if not c.isspace())


def block_text(b):
    """Tout le texte qu'un bloc reprend du PDF (sert au contrôle de couverture)."""
    if b["type"] == "tableau":
        t = b["tableau"]
        repeated = [r for rep in t.get("repetes", []) for r in rep.get("en_tetes", [])]
        parts = [t.get("titre") or "", t.get("unite_brut") or ""] + t.get("notes", []) \
            + [rep["unite_brut"] for rep in t.get("repetes", []) if rep.get("unite_brut")] \
            + [rep["legende"] for rep in t.get("repetes", []) if rep.get("legende")] \
            + [c for r in t["en_tetes"] + t["lignes"] + repeated for c in r]
        return " ".join(parts)
    if b["type"] == "champs":
        return " ".join(f"{c['libelle']} {c['valeur']}" for c in b["champs"])
    if b["type"] == "sommaire":
        return " ".join(f"{e['texte']} {e['page']}" for e in b["entrees"]) + " " + b.get("texte", "")
    return (b.get("puce") or "") + " " + b.get("texte", "")


def _show(counter, limit=60):
    """Les caractères d'un écart de couverture, du plus fréquent au moins fréquent : « é×3 1×2 ) »."""
    parts = [c if n == 1 else f"{c}×{n}" for c, n in counter.most_common(limit)]
    return " ".join(parts) + (" …" if len(counter) > limit else "")


def _image_in_body(page):
    """Une image couvre plus de 2 % de la page, hors marges haute et basse."""
    r = page.rect
    body = pymupdf.Rect(r.x0, r.y0 + r.height * 0.12, r.x1, r.y0 + r.height * 0.92)
    area = sum(abs((pymupdf.Rect(i["bbox"]) & body).get_area()) for i in page.get_image_info())
    return area > 0.02 * body.get_area()


def assign_ids(items, pno):
    seen = set()
    for it in items:
        bb = it.get("bbox") or [0, 0, 0, 0]
        y, x = max(0, round(bb[1])), max(0, round(bb[0]))
        kind = "t" if it["type"] == "tableau" else "y"
        base = f"p{pno:03d}-{kind}{y:03d}"
        if base not in seen:
            bid = base
        else:
            cand = f"{base}-x{x:03d}"
            if cand not in seen:
                bid = cand
            else:
                k = 2
                while f"{cand}-{k}" in seen:
                    k += 1
                bid = f"{cand}-{k}"
        seen.add(bid)
        it["id"] = bid
        it["page"] = pno


def couverture_finale(blocks, page_texts):
    """Couverture sur tout le document, après les recollements et avant les corrections."""
    doc_orig = collections.Counter()
    for t in page_texts.values():
        doc_orig.update(_chars(t))
    doc_got = _chars(" ".join(block_text(b) for b in blocks))
    return sum(doc_orig.values()), sum((doc_orig - doc_got).values()), sum((doc_got - doc_orig).values())


def extraire_pdf(doc, entry, parser):
    """Étape 1 : lit le PDF page par page, recolle les blocs entre pages et résout les liens."""
    profil_change = gabarits.choisir(getattr(parser, "PROFIL", None), entry.get("profil"))
    source.redresser(doc)
    heights = [p.rect.height for p in doc]
    all_lines = [source.page_lines(p) for p in doc]
    card_pages = {i for i, ls in enumerate(all_lines) if parser and parser.is_card_page(ls)}
    source.prefetch_tables(doc, [i for i in range(len(doc)) if i not in card_pages])
    table_rects = {i: [pymupdf.Rect(t.bbox) for t in source.page_tables(doc[i])]
                   for i in range(len(doc)) if i not in card_pages}
    zones.mark_running_header(all_lines, heights, exclude_pages=card_pages, table_rects=table_rects)
    styles = titres.heading_styles(all_lines, heights, exclude_pages=card_pages, table_rects=table_rects)
    offset = zones.page_offset(all_lines, heights)

    blocks, records, warnings = [], [], []
    stack = [None] * 6
    etat_parseur = {}
    prev_items = []
    suite_sommaire = None  # dernier numéro du sommaire de la page précédente
    coverage = []
    page_texts = {}  # texte brut du PDF, par page : la preuve des coquilles de la source
    for i, page in enumerate(doc):
        pno = i + 1
        if i in card_pages:
            items, recs = parser.parse_page(page, all_lines[i], styles, stack, warnings, etat_parseur)
        else:
            items, recs = generic.generic_page(page, all_lines[i], styles, suite_sommaire), []
            for it in items:
                if it["type"] == "titre":
                    titres.push_heading(stack, it["niveau"], it["texte"])
        for it in items:
            it["page"] = pno
        toc = [e["page"] for it in items if it["type"] == "sommaire" for e in it["entrees"]]
        suite_sommaire = toc[-1] if toc else None
        page_texts[pno] = source.texte(page)
        orig = _chars(page_texts[pno])
        got = _chars(" ".join(block_text(b) for b in items))
        # Page qui n'imprime que son en-tête ou son pied (page laissée blanche) : rien n'y manque.
        only_furniture = bool(items) and all(it["type"] in ("entete-page", "pied-page") for it in items)
        # Sauf si une image occupe le corps de la page (tableau sans couche texte) : ce contenu manque.
        only_furniture = only_furniture and not _image_in_body(page)
        items = recollement.merge_tables_across_pages(prev_items, items)
        items = recollement.merge_across_pages(prev_items, items)
        assign_ids(items, pno)
        # Si tout le contenu de la page a rejoint un bloc d'une page précédente, ce bloc reste le précédent.
        if any(b["type"] not in ("entete-page", "pied-page") for b in items):
            prev_items = items
        kept = []
        for rec in recs:
            roles = rec.pop("_blocks")
            sources = {role: f"{entry['id']}#{b['id']}" for role, b in roles.items()}
            if rec.get("_suite"):
                # Fin d'une fiche commencée plus haut : le parseur de collection la verse dans la fiche précédente.
                prev = kept[-1] if kept else (records[-1] if records else None)
                if prev is not None:
                    parser.suite_fiche(prev, rec, sources, warnings)
                continue
            rec["sources"] = sources
            rec["page"] = pno
            kept.append(rec)
        for it in items:
            it.pop("_role", None)
        blocks.extend(items)
        records.extend(kept)

        missing = sum((orig - got).values())
        extra = sum((got - orig).values())
        total = sum(orig.values())
        cov = {"page": pno, "caracteres": total, "manquants": missing, "en_trop": extra}
        if only_furniture and not missing:
            cov["seulement_entete"] = True
            pipeline.compte("page-blanche-sous-entete")
        if missing:
            cov["manquants_car"] = _show(orig - got)
        if extra:
            cov["en_trop_car"] = _show(got - orig)
        coverage.append(cov)

    blocks = recollement.entetes_communs(recollement.attach_table_notes(blocks))
    liens.resolve_links(blocks, offset)
    if hasattr(parser, "references_tables"):
        parser.references_tables(records, blocks, entry["id"])
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"]["pages"] = [b["page"]] + [x["page"] for x in b.get("suite", [])]
    return {"blocks": blocks, "records": records, "warnings": warnings, "coverage": coverage,
            "page_texts": page_texts, "styles": styles, "offset": offset, "profil_change": profil_change,
            # lignes du PDF, pour le contrôle `frontieres` (frontière cachée dans un paragraphe)
            "lignes": {i + 1: [(*l["bbox"], l["text"]) for l in ls if not l["vertical"]]
                       for i, ls in enumerate(all_lines)}}
