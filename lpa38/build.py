"""Construit un document du corpus : blocs, tableaux, enregistrements, Markdown, contrôles."""

import collections
import datetime
import json
import os
import re
import shutil

import pymupdf

from . import __version__, admission, attentes, controles, coquilles, corrections, depot, rapprochements, collection, \
    signalements, sortie
from .markdown import render_markdown
from .parseur import liens, page as generic, profil, recollement, regles, source, titres, zones


def _chars(text):
    # Les points de conduite (« Introduction.....6 ») sont de la mise en page, pas du texte.
    text = re.sub(r"\.{4,}", " ", text)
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
    nb = nt = 0
    for it in items:
        if it["type"] == "tableau":
            nt += 1
            it["id"] = f"p{pno:03d}-t{nt}"
        else:
            nb += 1
            it["id"] = f"p{pno:03d}-b{nb:02d}"
        it["page"] = pno


def build(entry, root, voisins=None, fiches_voisines=None):
    """`voisins` : {doc-id: numéros des fiches} des éditions liées, lus dans corpus/ (continuité de collection).
    `fiches_voisines` : les fiches des éditions précédente et suivante (rapprochement des éditions)."""
    src = depot.source_path(root, entry["fichier_local"])
    regles.releve()  # remet le compteur à zéro
    doc = pymupdf.open(src)
    parser = collection.get(entry.get("parseur"))
    profil_change = profil.choisir(getattr(parser, "PROFIL", None), entry.get("profil"))
    heights = [p.rect.height for p in doc]
    all_lines = [source.page_lines(p) for p in doc]
    zones.mark_running_header(all_lines, heights)
    card_pages = {i for i, ls in enumerate(all_lines) if parser and parser.is_card_page(ls)}
    source.prefetch_tables(doc, [i for i in range(len(doc)) if i not in card_pages])
    table_rects = {i: [pymupdf.Rect(t.bbox) for t in source.page_tables(doc[i])]
                   for i in range(len(doc)) if i not in card_pages}
    styles = titres.heading_styles(all_lines, heights, exclude_pages=card_pages, table_rects=table_rects)
    offset = zones.page_offset(all_lines, heights)

    blocks, records, warnings = [], [], []
    stack = [None] * 6
    prev_items = []
    coverage = []
    page_texts = {}  # texte brut du PDF, par page : la preuve des coquilles de la source
    for i, page in enumerate(doc):
        pno = i + 1
        if i in card_pages:
            items, recs = parser.parse_page(page, all_lines[i], styles, stack, warnings)
        else:
            items, recs = generic.generic_page(page, all_lines[i], styles), []
            for it in items:
                if it["type"] == "titre":
                    titres.push_heading(stack, it["niveau"], it["texte"])
        for it in items:
            it["page"] = pno
        page_texts[pno] = page.get_text()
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
        recs = kept
        for it in items:
            it.pop("_role", None)
        blocks.extend(items)
        records.extend(recs)

        missing = sum((orig - got).values())
        extra = sum((got - orig).values())
        total = sum(orig.values())
        cov = {"page": pno, "caracteres": total, "manquants": missing, "en_trop": extra}
        if only_furniture and not missing:
            cov["seulement_entete"] = True
            regles.compte("page-blanche-sous-entete")
        if missing:
            cov["manquants_car"] = _show(orig - got)
        if extra:
            cov["en_trop_car"] = _show(got - orig)
        coverage.append(cov)

    blocks = [b for b in blocks if not b.get("_drop")]
    blocks = recollement.attach_table_notes(blocks)
    liens.resolve_links(blocks, offset)
    if hasattr(parser, "references_tables"):
        parser.references_tables(records, blocks, entry["id"])
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"]["pages"] = [b["page"]] + [x["page"] for x in b.get("suite", [])]

    # Couverture finale : sur tout le document, après les recollements (avant les corrections).
    # Elle attrape ce qu'un recollement perdrait, que le contrôle page par page ne voit pas.
    doc_orig = collections.Counter()
    for t in page_texts.values():
        doc_orig.update(_chars(t))
    doc_got = _chars(" ".join(block_text(b) for b in blocks))
    final_missing = sum((doc_orig - doc_got).values())
    final_extra = sum((doc_got - doc_orig).values())

    # Contrôles
    total = sum(c["caracteres"] for c in coverage)
    missing = sum(c["manquants"] for c in coverage)
    extra = sum(c["en_trop"] for c in coverage)
    ratio = 1 - missing / total if total else 1
    bad_pages = [c["page"] for c in coverage if c["caracteres"] and c["manquants"] / c["caracteres"] > 0.01]
    pages_with_body = {b["page"] for b in blocks if b["type"] not in ("entete-page", "pied-page")}
    pages_with_body |= {s["page"] for b in blocks for s in b.get("suite", [])}
    blank_pages = [c["page"] for c in coverage if c["caracteres"] == 0 or c.get("seulement_entete")]
    empty_pages = [p for p in range(1, doc.page_count + 1) if p not in pages_with_body and p not in blank_pages]
    card_warn = [w for w in warnings]
    checks = [
        {"nom": "empreinte", "resultat": "ok", "detail": "SHA-256 calculé sur le fichier local"},
        {"nom": "couverture-texte", "resultat": "ok" if ratio >= 0.99 and not bad_pages else "avertissement",
         "detail": f"{ratio:.2%} des caractères du PDF retrouvés ({missing} manquants, {extra} en trop) ; "
                   f"pages sous 99 % : {bad_pages[:20] if bad_pages else 'aucune'}"},
        {"nom": "couverture-finale", "resultat": "ok" if final_missing == 0 and final_extra == 0 else "avertissement",
         "detail": f"après recollements : {final_missing} caractère(s) manquant(s), {final_extra} en trop"},
        controles.pagination(empty_pages, blank_pages, attentes.load_known(entry["id"], root)),
        {"nom": "ordre-lecture", "resultat": "ok" if not card_warn else "avertissement",
         "detail": f"{len(records)} fiches lues ; {len(card_warn)} avertissement(s)"},
    ]

    regles_res = regles.releve()  # avant les corrections : ce que le parseur a fait seul

    # Coquilles de la source, corrigées d'office (une règle, comptée à part), puis corrections à la main
    # (surcouche), puis attentes : toutes après le travail du parseur.
    corr, refus = corrections.split(corrections.load(entry["id"], root))
    rederiver = getattr(parser, "rederiver", None)
    coq, refus_vides = coquilles.appliquer(blocks, records, voisins or {}, page_texts, refus, rederiver)
    corr_res = corrections.apply(corr, blocks, records, rederiver)
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"]["valeurs"] = controles.table_values(b["tableau"])
    stale = [r for r in corr_res if r["etat"] != "appliquee"]
    stale += [{"id": r["id"], "cible": r.get("bloc"), "champ": r.get("champ", ""), "etat": "refus-sans-objet"}
              for r in refus_vides]
    checks.append({"nom": "corrections", "resultat": "ok" if not stale else "avertissement",
                   "detail": f"{len(corr_res) - len([r for r in stale if r['etat'] != 'refus-sans-objet'])} "
                             f"appliquée(s) sur {len(corr_res)} ; coquilles de la source : {len(coq)} corrigée(s)"
                             + (f", {len(refus) - len(refus_vides)} refusée(s)" if refus else "")
                             + (f" ; à revoir : {[(r['id'], r['etat']) for r in stale]}" if stale else "")})
    tot_check, tot_ecarts = controles.totaux_tableaux(blocks, attentes.load_known(entry["id"], root))
    checks.append(tot_check)
    continuite_check, continuite = controles.continuite_collection(entry, records, blocks, voisins or {})
    checks.append(continuite_check)
    rap_check, rap = rapprochements.rapprochement_editions(
        entry, records, blocks, fiches_voisines or {}, getattr(parser, "CHAMPS_STABLES", None),
        attentes.load_known(entry["id"], root))
    checks.append(rap_check)
    details_parseur = {}
    for check, key, details in (parser.controles(entry, records, blocks, root) if hasattr(parser, "controles") else []):
        checks.append(check)
        details_parseur[key] = details
    att = attentes.load(entry["id"], root)
    att_res = attentes.check(att, blocks, records)
    failed = [r for r in att_res if not r["ok"]]
    checks.append({"nom": "attentes", "resultat": ("ok" if not failed else "avertissement") if att_res else "non-lance",
                   "detail": f"{len(att_res) - len(failed)} sur {len(att_res)} vérifiée(s)"
                             + (f" ; en échec : {[r['n'] for r in failed]}" if failed else "")})
    sigs = signalements.load(entry["id"], root)
    sig_check, sig_res, sig_lost = signalements.check(sigs, blocks, records)
    checks.append(sig_check)
    known_pages = {p for k in attentes.load_known(entry["id"], root) if k.get("controle") == "pagination"
                   for p in k.get("pages", [])}
    mesures = {
        "couverture-texte": (missing, total),
        "couverture-finale": (final_missing + final_extra, sum(doc_orig.values())),
        "pagination": (len([p for p in empty_pages if p not in known_pages]), doc.page_count),
        "ordre-lecture": (len(card_warn), len(records)),
        "totaux-tableaux": (len({e["tableau"] for e in tot_ecarts if not e.get("reconnu")}), sum(1 for b in blocks if b["type"] == "tableau")),
        "continuite-collection": (1, 0) if continuite.get("trop_peu") else
            (len(continuite.get("zero_de_tete", [])) + len(continuite.get("longueur_anormale", [])), len(records)),
        "rapprochement-editions": rapprochements.mesure(rap),
        "coherence-chiffrages": (len([e for e in details_parseur.get("chiffrages", []) if not e.get("reconnu")]),
                                 len(records)),
    }
    statut, acc_check = admission.statut(checks, mesures, sigs)
    if acc_check:
        checks.append(acc_check)

    meta = {
        "id": entry["id"],
        "collection": entry["collection"],
        "titre": entry["titre"],
        "sous_titre": entry.get("sous_titre"),
        "emetteur": entry["emetteur"],
        "millesime": entry.get("millesime"),
        "type": entry.get("type"),
        "date_publication": entry.get("date_publication"),
        "langue": "fr",
        "provenance": {
            "page_publication": entry.get("page_publication"),
            "url_pdf": entry.get("url_pdf"),
            "recupere_le": entry.get("recupere_le"),
            "sha256": depot.sha256(src),
            "octets": os.path.getsize(src),
            "pages": doc.page_count,
            "producteur_pdf": doc.metadata.get("producer") or None,
            "date_pdf": doc.metadata.get("creationDate") or None,
        },
        "reutilisation": entry["reutilisation"],
        "extraction": {
            "parseur": entry.get("parseur") or "generique",
            "version": __version__,
            "outils": [f"pymupdf {pymupdf.VersionBind}"],
            "date": datetime.date.today().isoformat(),
            **styles.as_dict(),
            "decalage_pages": offset,
            **({"profil": profil_change} if profil_change else {}),
        },
        "verification": {"statut": statut, "controles": checks, "relu_par": []},
        "liens": entry.get("liens", []),
        "a_completer": entry.get("a_completer", []),
    }

    out = os.path.join(root, "corpus", entry["collection"], entry["id"])
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    with open(os.path.join(out, "document.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "blocs.jsonl"), "w") as f:
        for b in blocks:
            row = {k: b[k] for k in ("id", "page", "type", "niveau", "puce", "numero", "texte", "marques",
                                     "entrees", "champs", "appels", "corrections") if k in b}
            if b["type"] == "tableau":
                row["tableau"] = b["id"]
            row["bbox"] = b["bbox"]
            if b.get("suite"):
                row["suite"] = b["suite"]
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    tables = []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = dict(id=b["id"], bbox=b["bbox"], **b["tableau"])
        if b.get("suite"):
            t["suite"] = b["suite"]
        if b.get("unite_bbox"):
            t["unite_position"] = b["unite_bbox"]
        tables.append(t)
    sortie.write_tables(out, tables)
    if records:
        with open(os.path.join(out, "enregistrements.jsonl"), "w") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(out, "texte.md"), "w") as f:
        f.write(render_markdown(meta, blocks, records))
    with open(os.path.join(out, "controles.json"), "w") as f:
        json.dump({"couverture_par_page": coverage, "avertissements": warnings,
                   "corrections": corr_res, "coquilles": coq, "attentes": att_res, "totaux": tot_ecarts, "continuite": continuite,
                   "rapprochements": rap,
                   **details_parseur, "signalements": sig_res, "regles": regles_res},
                  f, ensure_ascii=False, indent=1)
    source.flush_table_cache()
    return out, meta, blocks, records, warnings + [
        f"correction {r['id']} ({r['cible']} {r['champ']}) : {r['etat']}" for r in stale] + [
        f"attente {r['n']} ({r['cible']}) : {r['detail']}" for r in failed] + [
        f"signalement {r['id']} ({r.get('etiquette')}) : cible introuvable" for r in sig_lost]
