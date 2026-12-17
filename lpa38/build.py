"""Nœud production d'un document : surcouches, structure des tableaux, écriture de `corpus/` (l'extraction vit
dans `parseur/extraction.py`, la vérification dans `verification.py`)."""

import json
import os
import shutil

import pymupdf

from . import __version__, cache, coquilles, corrections, depot, collection, schemas, sortie, structure, \
    tableur, totaux, verification
from .markdown import render_markdown
from .vues import sommaires, vues_texte
from .parseur import pipeline, source
from .parseur.extraction import couverture_finale, extraire_pdf
from .parseur.texte import deux_montants_lus


def appliquer_surcouches(blocks, records, page_texts, entry, root, parser):
    """Étape 2 : applique les coquilles d'office puis les corrections manuelles (`corrections/`)."""
    corr = corrections.load(entry["id"], root)
    rederiver = getattr(parser, "rederiver", None)
    coq = coquilles.appliquer(blocks, records, page_texts, rederiver, extra=getattr(parser, "coquilles", None))
    corr_res = corrections.apply(corr, blocks, records, rederiver)
    return coq, corr_res


def structurer_tableaux(blocks, records, warnings, entry, root, parser):
    """Étape 3 : valeurs, totaux, structure logique, schémas de famille et enregistrements tirés des blocs."""
    if hasattr(parser, "raccorder_tableaux"):
        parser.raccorder_tableaux(blocks)
    tables = [b for b in blocks if b["type"] == "tableau"]
    for b in [b for b in tables if b["tableau"].get("registre")]:  # un registre : ses colonnes, rien d'autre
        b["tableau"]["colonnes_chemins"] = structure.colonnes_chemins(b["tableau"])
    tables = [b for b in tables if not b["tableau"].get("registre")]
    for b in tables:
        b["tableau"]["valeurs"] = structure.table_values(b["tableau"])
    exclure = getattr(parser, "exclure_colonne_total", None)
    for k, b in enumerate(tables):
        b["calculs"] = (hasattr(parser, "calculs_tableau") and parser.calculs_tableau(tables, k)) \
            or totaux.calculs(tables, k, exclure_colonne=exclure)
    for k, b in enumerate(tables):
        t = b["tableau"]
        t["rangees"] = structure.rangees(t, b["calculs"])
        t["colonnes_chemins"] = structure.colonnes_chemins(t)
        if b["calculs"]:
            t["calculs"] = totaux.calculs_publies(tables, k, b["calculs"])
        if legende := schemas.legende(blocks, b):
            t["bloc_legende"] = legende
    for bid, nom in schemas.noms(blocks).items():
        next(b for b in blocks if b["type"] == "tableau" and b["id"] == bid)["tableau"]["nom"] = nom
    for sch in schemas.du_parseur(entry.get("parseur"), root, entry.get("collection")):
        schemas.appliquer(sch, blocks, entry["id"], parseur=parser, lecteurs=collection.LECTEURS_SCHEMAS)
    if hasattr(parser, "enrichir_tableaux"):
        parser.enrichir_tableaux(blocks, entry)
    if hasattr(parser, "enregistrements"):
        records.extend(parser.enregistrements(blocks, entry["id"], warnings))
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
    return tables


def infos_pdf(doc):
    """Ce que `document.json` et `plan.json` disent d'un PDF ouvert."""
    return {"pages": doc.page_count, "outils": [f"pymupdf {pymupdf.VersionBind}"],
            "producteur": doc.metadata.get("producer") or None, "date": doc.metadata.get("creationDate") or None,
            "tailles": {str(p.number + 1): [round(p.rect.width, 1), round(p.rect.height, 1)] for p in doc}}


def ecrire_document(infos, src, entry, root, ext, couv_finale, coq, corr_res, regles_res, pdf_sha=None):
    """Étape 4 : écrit `document.json`, `blocs.jsonl`, les tableaux, les enregistrements, `texte.md`, `plan.json`
    et, dans `controles.json`, ce que la production a mesuré. Le statut et les contrôles viennent ensuite
    (`verification.verifier`), sur cette sortie."""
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
            **({"url_source": entry["url_source"]} if entry.get("url_source") else {}),
            "recupere_le": entry.get("recupere_le"),
            "sha256": pdf_sha or depot.sha256(src),
            "octets": os.path.getsize(src),
            "pages": infos["pages"],
            **({"onglets": infos["onglets"], **({"ignores": infos["ignores"]} if infos.get("ignores") else {})}
               if infos.get("onglets") else
               {"producteur_pdf": infos["producteur"], "date_pdf": infos["date"]}),
        },
        "reutilisation": entry["reutilisation"],
        "extraction": {
            "parseur": entry.get("parseur") or "generique",
            "version": __version__,
            "outils": infos["outils"],
            **ext["styles"].as_dict(),
            "decalage_pages": ext["offset"],
            **({"profil": ext["profil_change"]} if ext["profil_change"] else {}),
        },
        "verification": {"statut": None, "controles": []},  # `verification.verifier`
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
    for b in blocks:
        if b["type"] == "tableau" and b["tableau"].get("registre"):
            ecrire_registre(out, b["tableau"])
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
    plages = {}
    md, sections = render_markdown(meta, blocks, records, plages)
    with open(os.path.join(out, "texte.md"), "w") as f:
        f.write(md)
    # lire par identifiant (worker/index.js) : `texte/<id>.md`, une section ou un tableau de `texte.md`, et
    # `sommaire/<id>.md`, un morceau du sommaire
    with open(os.path.join(out, "texte.octets.json"), "w") as f:
        json.dump({**{s["id"]: s["octets"] for s in sections}, **plages}, f, separators=(",", ":"))
    base_url = f"/corpus/{meta['collection']}/{meta['id']}"
    tableaux_meta = [
        {"id": t["id"], "pages": t["pages"], "nom": t.get("nom"), "colonnes": t.get("colonnes"),
         "lignes": len(t.get("lignes") or []), "octets": plages[t["id"]]}
        for t in tables_pub if t["id"] in plages
    ]
    vues = vues_texte(base_url, meta["titre"], md, sections, tableaux_meta)
    with open(os.path.join(out, "texte.vues.json"), "w") as f:
        json.dump(vues, f, ensure_ascii=False, separators=(",", ":"))
    som, som_octets = sommaires(base_url, meta["titre"], sections, tableaux_meta)
    with open(os.path.join(out, "sommaire.md"), "w") as f:
        f.write(som)
    with open(os.path.join(out, "sommaire.octets.json"), "w") as f:
        json.dump(som_octets, f, separators=(",", ":"))
    plan = {
        "id": meta["id"],
        "collection": meta["collection"],
        "titre": meta["titre"],
        "pages": meta["provenance"]["pages"],
        "pages_tailles": infos["tailles"],
        "octets_md": len(md.encode("utf-8")),
        "sections": sections,
        "tableaux": [
            {"id": t["id"], "pages": t["pages"], "nom": t.get("nom"), "unite": t.get("unite"),
             "colonnes": t.get("colonnes") or [], "lignes": len(t.get("lignes") or []),
             "octets": table_offsets[t["id"]], "fichier": sortie.table_file(t["id"])}
            for t in tables_pub
        ],
    }
    with open(os.path.join(out, "plan.json"), "w") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "controles.json"), "w") as f:
        # la couverture finale se mesure avant les corrections : la vérification ne peut pas la refaire
        json.dump({"couverture_par_page": ext["coverage"],
                   "couverture_finale": {"manquants": couv_finale[1], "en_trop": couv_finale[2]},
                   "avertissements": ext["warnings"], "corrections": corr_res, "coquilles": coq, "regles": regles_res},
                  f, ensure_ascii=False, indent=1)
    return out, meta


def produire(entry, root, sans_cache=False):
    """Nœud production : ne lit que le PDF (ou le cache d'extraction), les corrections et les schémas, jamais les
    autres documents ni les signalements. Écrit la sortie de `corpus/` sans son statut."""
    src = depot.source_path(root, entry["fichier_local"])
    pdf_sha = depot.sha256(src)
    pipeline.releve()  # remet le compteur à zéro
    if tableur.est_tableur(src):
        return produire_tableur(entry, root, src, pdf_sha)
    doc = pymupdf.open(src)
    parser = collection.get(entry.get("parseur"))

    cache_path = None if (sans_cache or os.environ.get("LPA38_SANS_CACHE")) else \
        cache.chemin_extraction(root, pdf_sha, entry, parser)
    cached = cache.charger_extraction(cache_path) if cache_path else None
    if cached is not None:
        ext, couv_finale, regles_etape1 = cached
        regles_res = dict(regles_etape1)
    else:
        ext = extraire_pdf(doc, entry, parser)
        couv_finale = couverture_finale(ext["blocks"], ext["page_texts"])
        regles_res = pipeline.releve()  # avant les corrections : ce que le parseur a fait seul
        if cache_path:
            cache.sauver_extraction(cache_path, (ext, couv_finale, regles_res), entry["id"])

    coq, corr_res = appliquer_surcouches(ext["blocks"], ext["records"], ext["page_texts"], entry, root, parser)
    structurer_tableaux(ext["blocks"], ext["records"], ext["warnings"], entry, root, parser)
    for nom, n in pipeline.releve().items():
        regles_res[nom] = regles_res.get(nom, 0) + n

    out, _ = ecrire_document(infos_pdf(doc), src, entry, root, ext, couv_finale, coq, corr_res, regles_res,
                             pdf_sha=pdf_sha)
    source.flush_table_cache()
    return out, ext


def ecrire_registre(out, t):
    """Un registre (`tableur.REGISTRE`) : toutes ses rangées dans `<tableau>.parquet` (une colonne de texte par
    colonne du tableau, telle qu'affichée, et `rangee_source`) ; le texte et `tableaux.jsonl` n'en gardent que
    les `tableur.APERCU` premières."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    noms, vus = [], set()
    for j, c in enumerate(t.get("colonnes") or []):
        nom = " ".join((c or "").split()) or f"colonne {j + 1}"
        while nom in vus:
            nom += f" ({j + 1})"
        vus.add(nom)
        noms.append(nom)
    cols = {nom: [r[j] if j < len(r) else "" for r in t["lignes"]] for j, nom in enumerate(noms)}
    cols["rangee_source"] = t["rangees_source"]
    pq.write_table(pa.table(cols), os.path.join(out, t["registre"]["fichier"]), compression="zstd")
    t["lignes"], t["rangees_source"] = t["lignes"][:tableur.APERCU], t["rangees_source"][:tableur.APERCU]


def produire_tableur(entry, root, src, sha):
    """Nœud production d'un tableur (`tableur.py`) : mêmes étapes que pour un PDF, sans cache d'extraction
    (la lecture d'un classeur prend quelques secondes)."""
    parser = collection.get(entry.get("parseur"))
    ext, couv_finale, infos = tableur.extraire(entry, src)
    regles_res = pipeline.releve()
    coq, corr_res = appliquer_surcouches(ext["blocks"], ext["records"], ext["page_texts"], entry, root, parser)
    structurer_tableaux(ext["blocks"], ext["records"], ext["warnings"], entry, root, parser)
    for nom, n in pipeline.releve().items():
        regles_res[nom] = regles_res.get(nom, 0) + n
    out, _ = ecrire_document(infos, src, entry, root, ext, couv_finale, coq, corr_res, regles_res, pdf_sha=sha)
    return out, ext


def build(entry, root, sans_cache=False):
    """Production puis vérification d'un document. Les contrôles entre éditions viennent après, dans la passe
    de collection (`rapprochements.passe`)."""
    out, ext = produire(entry, root, sans_cache=sans_cache)
    meta, _, _, warnings = verification.verifier(entry, root, lignes=ext.get("lignes"))
    return out, meta, ext["blocks"], ext["records"], warnings
