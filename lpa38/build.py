"""Construit un document du corpus : blocs, tableaux, enregistrements, Markdown, contrôles."""

import collections
import hashlib
import json
import os
import pickle
import re
import shutil
import sys

import pymupdf

from . import __version__, admission, controles, coquilles, corrections, depot, collection, \
    schemas, signalements, sortie, structure, totaux
from .markdown import render_markdown
from .parseur import gabarits, liens, page as generic, pipeline, recollement, source, titres, zones
from .parseur.texte import deux_montants_lus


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


def _couverture_finale(blocks, page_texts):
    """Couverture sur tout le document, après les recollements et avant les corrections."""
    doc_orig = collections.Counter()
    for t in page_texts.values():
        doc_orig.update(_chars(t))
    doc_got = _chars(" ".join(block_text(b) for b in blocks))
    return sum(doc_orig.values()), sum((doc_orig - doc_got).values()), sum((doc_got - doc_orig).values())


def extraire_pdf(doc, entry, parser):
    """Étape 1 : lit le PDF page par page, recolle les blocs entre pages et résout les liens."""
    profil_change = gabarits.choisir(getattr(parser, "PROFIL", None), entry.get("profil"))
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

    blocks = recollement.attach_table_notes(blocks)
    liens.resolve_links(blocks, offset)
    if hasattr(parser, "references_tables"):
        parser.references_tables(records, blocks, entry["id"])
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"]["pages"] = [b["page"]] + [x["page"] for x in b.get("suite", [])]
    return {"blocks": blocks, "records": records, "warnings": warnings, "coverage": coverage,
            "page_texts": page_texts, "styles": styles, "offset": offset, "profil_change": profil_change}


def appliquer_surcouches(blocks, records, page_texts, entry, root, parser):
    """Étape 2 : applique les coquilles d'office puis les corrections manuelles (`corrections/`)."""
    corr = corrections.load(entry["id"], root)
    rederiver = getattr(parser, "rederiver", None)
    coq = coquilles.appliquer(blocks, records, page_texts, rederiver, extra=getattr(parser, "coquilles", None))
    corr_res = corrections.apply(corr, blocks, records, rederiver)
    return coq, corr_res


def structurer_tableaux(blocks, records, warnings, entry, root, parser):
    """Étape 3 : valeurs, totaux, structure logique, schémas de famille et enregistrements tirés des blocs."""
    tables = [b for b in blocks if b["type"] == "tableau"]
    for b in tables:
        b["tableau"]["valeurs"] = controles.table_values(b["tableau"])
    exclure = getattr(parser, "exclure_colonne_total", None)
    for k, b in enumerate(tables):
        b["calculs"] = totaux.calculs(tables, k, exclure_colonne=exclure)
    for k, b in enumerate(tables):
        t = b["tableau"]
        t["rangees"] = structure.rangees(t, b["calculs"])
        t["colonnes_chemins"] = structure.colonnes_chemins(t)
        if b["calculs"]:
            t["calculs"] = totaux.calculs_publies(tables, k, b["calculs"])
        if legende := structure.legende(blocks, b):
            t["bloc_legende"] = legende
    for sch in schemas.du_parseur(entry.get("parseur"), root):
        schemas.appliquer(sch, blocks, entry["id"], parseur=parser)
    if hasattr(parser, "enrichir_tableaux"):
        parser.enrichir_tableaux(blocks, entry)
    if hasattr(parser, "enregistrements"):
        records.extend(parser.enregistrements(blocks, entry["id"], warnings))
    return tables


def controler(doc, ext, couv_finale, tables, coq, corr_res, entry, root, parser):
    """Étape 4 : exécute les contrôles déterministes, publie les défauts de grille et calcule l'admission."""
    blocks, records, coverage, warnings = ext["blocks"], ext["records"], ext["coverage"], ext["warnings"]
    doc_orig_total, final_missing, final_extra = couv_finale
    total = sum(c["caracteres"] for c in coverage)
    missing = sum(c["manquants"] for c in coverage)
    extra = sum(c["en_trop"] for c in coverage)
    ratio = 1 - missing / total if total else 1
    bad_pages = [c["page"] for c in coverage if c["caracteres"] and c["manquants"] / c["caracteres"] > 0.01]
    pages_with_body = {b["page"] for b in blocks if b["type"] not in ("entete-page", "pied-page")}
    pages_with_body |= {s["page"] for b in blocks for s in b.get("suite", [])}
    blank_pages = [c["page"] for c in coverage if c["caracteres"] == 0 or c.get("seulement_entete")]
    empty_pages = [p for p in range(1, doc.page_count + 1) if p not in pages_with_body and p not in blank_pages]
    sigs = signalements.load(entry["id"], root)
    reconnus = [s for s in sigs if s.get("controle")]
    card_warn = list(warnings)
    stale = [r for r in corr_res if r["etat"] != "appliquee"]
    checks = [
        {"nom": "couverture-texte", "resultat": "ok" if ratio >= 0.99 and not bad_pages else "avertissement",
         "detail": f"{ratio:.2%} des caractères du PDF retrouvés ({missing} manquants, {extra} en trop) ; "
                   f"pages sous 99 % : {bad_pages[:20] if bad_pages else 'aucune'}"},
        {"nom": "couverture-finale", "resultat": "ok" if final_missing == 0 and final_extra == 0 else "avertissement",
         "detail": f"après recollements : {final_missing} caractère(s) manquant(s), {final_extra} en trop"},
        controles.pagination(empty_pages, blank_pages, reconnus),
        {"nom": "ordre-lecture", "resultat": "ok" if not card_warn else "avertissement",
         "detail": f"{len(records)} fiches lues ; {len(card_warn)} avertissement(s)"},
        {"nom": "corrections", "resultat": "ok" if not stale else "avertissement",
         "detail": f"{len(corr_res) - len(stale)} "
                   f"appliquée(s) sur {len(corr_res)} ; coquilles de la source : {len(coq)} corrigée(s)"
                   + (f" ; à revoir : {[(r['id'], r['etat']) for r in stale]}" if stale else "")},
    ]
    tot_check, tot_ecarts = controles.totaux_tableaux(blocks, reconnus)
    for b in tables:
        # les cellules qui violent un invariant de l'extraction (`defauts_grille`), publiées avec le tableau ;
        # deux montants lus comme un seul nombre (`deux_montants_lus`) ne sont pas un nombre : `valeurs` les
        # laisse vides, une fois la structure et les schémas lus (ils y cherchent les colonnes de montants).
        defauts = [[i, j, c.defaut] for i, r in enumerate(b["tableau"]["lignes"]) for j, c in enumerate(r)
                   if getattr(c, "defaut", None)]
        if defauts:
            b["tableau"]["defauts"] = defauts
        for i, j, d in defauts:
            c = b["tableau"]["lignes"][i][j]
            if d == "deux-montants" and (deux_montants_lus(c) or getattr(c, "cote_a_cote", False)):
                b["tableau"]["valeurs"][i][j] = None
    checks.append(tot_check)
    titres_check, titres_mesure = controles.intertitres_numerotes(blocks)
    checks.append(titres_check)
    entetes_check, entetes_mesure = controles.en_tete_tableaux(blocks)
    checks.append(entetes_check)
    details_parseur, mesures_parseur = {}, {}
    for res in (parser.controles(entry, records, blocks, root) if hasattr(parser, "controles") else []):
        checks.append(res["controle"])
        details_parseur[res["cle"]] = res["details"]
        mesures_parseur[res["controle"]["nom"]] = tuple(res["mesure"])
    sig_check, sig_res, sig_lost = signalements.check(sigs, blocks, records)
    checks.append(sig_check)
    known_pages = {p for k in reconnus if k["controle"] == "pagination" for p in k.get("pages", [])}
    mesures = {
        "couverture-texte": (missing, total),
        "couverture-finale": (final_missing + final_extra, doc_orig_total),
        "pagination": (len([p for p in empty_pages if p not in known_pages]), doc.page_count),
        "ordre-lecture": (len(card_warn), len(records)),
        "totaux-tableaux": (len({e["tableau"] for e in tot_ecarts if not e.get("reconnu")}), len(tables)),
        "intertitres-numerotes": titres_mesure,
        "en-tete-tableaux": entetes_mesure,
        **mesures_parseur,
    }
    statut, acc_check = admission.statut(checks, mesures)
    if acc_check:
        checks.append(acc_check)
    return {"statut": statut, "checks": checks, "tot_ecarts": tot_ecarts, "details_parseur": details_parseur,
            "sig_res": sig_res, "stale": stale, "sig_lost": sig_lost}


def ecrire_document(doc, src, entry, root, ext, ctl, coq, corr_res, regles_res, pdf_sha=None):
    """Étape 5 : écrit `document.json`, `blocs.jsonl`, les tableaux, les enregistrements, `texte.md`, `plan.json` et `controles.json`."""
    blocks, records = ext["blocks"], ext["records"]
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
            "sha256": pdf_sha or depot.sha256(src),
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
            **ext["styles"].as_dict(),
            "decalage_pages": ext["offset"],
            **({"profil": ext["profil_change"]} if ext["profil_change"] else {}),
        },
        "verification": {"statut": ctl["statut"], "controles": ctl["checks"]},
        "liens": [],  # éditions voisines : passe de collection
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
    tables_pub = []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = dict(id=b["id"], bbox=b["bbox"], **b["tableau"])
        if b.get("suite"):
            t["suite"] = b["suite"]
        if b.get("unite_bbox"):
            t["unite_position"] = b["unite_bbox"]
        tables_pub.append(t)
    table_offsets = sortie.write_tables(out, entry["id"], tables_pub)
    if records:
        with open(os.path.join(out, "enregistrements.jsonl"), "w") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    md, sections = render_markdown(meta, blocks, records)
    with open(os.path.join(out, "texte.md"), "w") as f:
        f.write(md)
    plan = {
        "id": meta["id"],
        "collection": meta["collection"],
        "titre": meta["titre"],
        "pages": meta["provenance"]["pages"],
        "pages_tailles": {str(p.number + 1): [round(p.rect.width, 1), round(p.rect.height, 1)] for p in doc},
        "octets_md": len(md.encode("utf-8")),
        "sections": sections,
        "tableaux": [
            {"id": t["id"], "pages": t["pages"], "titre": t.get("titre"), "unite": t.get("unite"),
             "colonnes": t.get("colonnes") or [], "lignes": len(t.get("lignes") or []),
             "octets": table_offsets[t["id"]], "fichier": sortie.table_file(t["id"])}
            for t in tables_pub
        ],
    }
    with open(os.path.join(out, "plan.json"), "w") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "controles.json"), "w") as f:
        json.dump({"couverture_par_page": ext["coverage"], "avertissements": ext["warnings"],
                   "corrections": corr_res, "coquilles": coq, "totaux": ctl["tot_ecarts"], "continuite": {},
                   "rapprochements": {},  # passe de collection
                   **ctl["details_parseur"], "signalements": ctl["sig_res"], "regles": regles_res},
                  f, ensure_ascii=False, indent=1)
    return out, meta


EXTRACTION_CACHE_VERSION = 1


def _fichiers_parseur(parser):
    """Les fichiers Python qui influencent l'étape 1 (`extraire_pdf`) pour ce parseur de collection."""
    pkg = os.path.dirname(os.path.abspath(__file__))
    files = [os.path.join(pkg, "build.py")]
    for base, dirs, fns in os.walk(os.path.join(pkg, "parseur")):
        dirs.sort()
        files.extend(os.path.join(base, fn) for fn in sorted(fns) if fn.endswith(".py"))
    if parser is not None:
        if hasattr(parser, "__path__"):
            for base, dirs, fns in os.walk(parser.__path__[0]):
                dirs.sort()
                files.extend(os.path.join(base, fn) for fn in sorted(fns) if fn.endswith(".py"))
        elif getattr(parser, "__file__", None):
            files.append(parser.__file__)
        for v in vars(parser).values():
            mod = sys.modules.get(getattr(v, "__module__", ""))
            if mod and mod.__name__.startswith("lpa38.collection.") and getattr(mod, "__file__", None):
                files.append(mod.__file__)
    return sorted({os.path.abspath(f) for f in files if os.path.isfile(f)})


def empreinte_parseur(parser):
    """Empreinte SHA-256 du code qui exécute l'étape 1 (`extraire_pdf`) pour `parser`."""
    pkg = os.path.dirname(os.path.abspath(__file__))
    h = hashlib.sha256()
    for p in _fichiers_parseur(parser):
        h.update(os.path.relpath(p, pkg).replace(os.sep, "/").encode("utf-8") + b"\0")
        with open(p, "rb") as f:
            h.update(f.read())
        h.update(b"\0")
    return h.hexdigest()


def _chemin_cache_extraction(root, pdf_sha, entry, parser):
    payload = json.dumps({
        "v": EXTRACTION_CACHE_VERSION,
        "pymupdf": pymupdf.VersionBind,
        "pdf": pdf_sha,
        "id": entry["id"],
        "parseur": entry.get("parseur") or "",
        "profil": entry.get("profil"),
        "code": empreinte_parseur(parser),
    }, sort_keys=True, ensure_ascii=False).encode("utf-8")
    cle = hashlib.sha256(payload).hexdigest()[:24]
    return os.path.join(depot.main_root(root), ".cache", "extraction", f"{entry['id']}-{cle}.pkl")


def _charger_cache_extraction(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as f:
            return pickle.load(f)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ValueError):
        return None


def _sauver_cache_extraction(path, data, doc_id):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)
    prefix = f"{doc_id}-"
    for fn in os.listdir(d):
        if fn.startswith(prefix) and fn.endswith(".pkl") and os.path.join(d, fn) != path:
            try:
                os.remove(os.path.join(d, fn))
            except OSError:
                pass


def build(entry, root, sans_cache=False):
    """Ne lit que le PDF et la surcouche (`corrections/`, `signalements/`), jamais les autres documents :
    les contrôles entre éditions viennent après, dans la passe de collection (`rapprochements.passe`)."""
    src = depot.source_path(root, entry["fichier_local"])
    pdf_sha = depot.sha256(src)
    pipeline.releve()  # remet le compteur à zéro
    doc = pymupdf.open(src)
    parser = collection.get(entry.get("parseur"))

    cache_path = None if (sans_cache or os.environ.get("LPA38_SANS_CACHE")) else \
        _chemin_cache_extraction(root, pdf_sha, entry, parser)
    cached = _charger_cache_extraction(cache_path) if cache_path else None
    if cached is not None:
        ext, couv_finale, regles_etape1 = cached
        regles_res = dict(regles_etape1)
    else:
        ext = extraire_pdf(doc, entry, parser)
        couv_finale = _couverture_finale(ext["blocks"], ext["page_texts"])
        regles_res = pipeline.releve()  # avant les corrections : ce que le parseur a fait seul
        if cache_path:
            _sauver_cache_extraction(cache_path, (ext, couv_finale, regles_res), entry["id"])

    coq, corr_res = appliquer_surcouches(ext["blocks"], ext["records"], ext["page_texts"], entry, root, parser)
    tables = structurer_tableaux(ext["blocks"], ext["records"], ext["warnings"], entry, root, parser)
    for nom, n in pipeline.releve().items():
        regles_res[nom] = regles_res.get(nom, 0) + n

    ctl = controler(doc, ext, couv_finale, tables, coq, corr_res, entry, root, parser)
    out, meta = ecrire_document(doc, src, entry, root, ext, ctl, coq, corr_res, regles_res, pdf_sha=pdf_sha)
    source.flush_table_cache()
    return out, meta, ext["blocks"], ext["records"], ext["warnings"] + [
        f"correction {r['id']} ({r['cible']} {r['champ']}) : {r['etat']}" for r in ctl["stale"]] + [
        f"signalement {r['id']} ({r.get('etiquette')}) : cible introuvable" for r in ctl["sig_lost"]]
