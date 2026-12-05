"""Site HTML statique, généré depuis le corpus."""

import html
import json
import os
import shutil

import pymupdf

from . import collection, depot, sortie
from .markdown import apply_marks

PDFJS = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/"
ASSETS = os.path.join(os.path.dirname(__file__), "assets")
STATUTS = {"brut": "Brut", "admis": "Admis", "conforme": "Conforme", "relu": "Relu"}


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def _load(out):
    meta = json.load(open(os.path.join(out, "document.json")))
    blocks = [json.loads(l) for l in open(os.path.join(out, "blocs.jsonl"))]
    tables = sortie.load_tables(out)
    rec_path = os.path.join(out, "enregistrements.jsonl")
    records = [json.loads(l) for l in open(rec_path)] if os.path.exists(rec_path) else []
    return meta, blocks, tables, records


def _layout(title, body, depth, extra_head=""):
    up = "../" * depth
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · Laissez-passer A38</title>
<link rel="stylesheet" href="{up}assets/style.css">
{extra_head}
</head>
<body>
<header class="topbar">
  <a class="brand" href="{up}index.html"><span class="stamp">A38</span> Laissez-passer A38</a>
  <span class="tagline">Les documents publics, trouvables, lisibles et vérifiables</span>
</header>
{body}
</body>
</html>
"""


def _table_html(t, pages, suite=None):
    from .markdown import numeric_columns, table_caption
    from .parseur.tableaux import is_group_row
    head = t.get("colonnes") or []
    rows = t["lignes"]
    width = max([len(head)] + [len(r) for r in rows] or [0])
    num = numeric_columns(t)
    cls = lambda i: ' class="num"' if i in num else ""
    out = ['<div class="table-wrap"><table>']
    cap = table_caption(t, pages, suite)
    btn = f' <button type="button" class="csv-btn" data-id="{esc(t["id"])}" title="Télécharger en CSV">CSV</button>'
    out.append(f"<caption>{esc(cap) if cap else ''}{btn}</caption>")
    if head:
        out.append("<thead><tr>" + "".join(f"<th{cls(i)}>{esc(c)}</th>" for i, c in enumerate(head)) + "</tr></thead>")
    out.append("<tbody>")
    for r in rows:
        if is_group_row(r):
            out.append(f'<tr class="groupe"><th colspan="{width}">{esc(r[0])}</th></tr>')
            continue
        out.append("<tr>" + "".join(f"<td{cls(i)}>{esc(c)}</td>" for i, c in enumerate(r)) + "</tr>")
    out.append("</tbody></table></div>")
    for n in t.get("notes", []):
        out.append(f'<p class="table-note">{esc(n)}</p>')
    return "".join(out)


HTML_MARKS = {"gras": ("<strong>", "</strong>"), "italique": ("<em>", "</em>"), "exposant": ("<sup>", "</sup>")}


def _rich(b):
    def link(m):
        if m.get("note"):
            return (f'<a class="appel" href="#{m["note"]}">', "</a>")
        return None
    return apply_marks(b.get("texte", ""), b.get("marques"), HTML_MARKS, escape=esc, link=link)


def _block_html(b, tables, in_card, rec_by_champs, doc_id):
    bid = b["id"]
    cls = ["blk", f"blk-{b['type']}"]
    if b["type"] in ("entete-page", "pied-page"):
        cls.append("furniture")
    if in_card:
        cls.append("in-fiche")
    bb = ",".join(str(v) for v in b["bbox"])
    attrs = f'id="{bid}" class="{" ".join(cls)}" data-p="{b["page"]}" data-bb="{bb}"'
    if b.get("suite"):
        s0 = b["suite"][0]
        attrs += f' data-p2="{s0["page"]}" data-bb2="{",".join(str(v) for v in s0["bbox"])}"'
    gutter = f'<a class="anchor" href="#{bid}" title="Lien vers ce passage">{bid}</a>'
    t = b["type"]
    if t == "titre":
        lv = min(6, b["niveau"] + 1)
        texte = esc(b["texte"])
        if in_card == "title":
            num, _, rest = b["texte"].partition(" – ")
            texte = f'<span class="df-num">{esc(num)}</span> {esc(rest)}'
        inner = f"<h{lv}>{texte}</h{lv}>"
    elif t == "liste":
        inner = f'<p><span class="puce">{esc(b.get("puce") or "•")}</span>{_rich(b)}</p>'
    elif t == "note":
        back = "".join(f' <a class="retour" href="#{a}" title="Revenir à l\'appel">↩</a>' for a in b.get("appels", []))
        inner = f'<p>{_rich(b)}{back}</p>'
    elif t == "sommaire":
        lis = "".join(
            f'<li class="som-l{e["niveau"]}"><a href="#{esc(e["cible"])}">{esc(e["texte"])}</a>'
            f'<span class="som-p">{e["page"]}</span></li>' for e in b["entrees"])
        inner = f'<nav class="sommaire" aria-label="Sommaire du document"><ol>{lis}</ol></nav>'
    elif t == "tableau":
        pages = [b["page"]] + [x["page"] for x in b.get("suite", [])]
        inner = _table_html(tables[bid], pages, b.get("suite"))
    elif t == "champs":
        dl = "".join(f"<dt>{esc(c['libelle'])}</dt><dd>{esc(c['valeur']) or '<span class=vide>—</span>'}</dd>"
                     for c in b["champs"])
        inner = f'<dl class="champs">{dl}</dl>'
        rec = rec_by_champs.get(bid)
        if rec:
            inner += (f'<details class="rec"><summary>Données extraites de la fiche {esc(rec["numero"])}</summary>'
                      f'<pre>{esc(json.dumps(rec, ensure_ascii=False, indent=2))}</pre></details>')
    else:
        inner = f"<p>{_rich(b)}</p>"
        if b.get("suite"):
            inner += f'<p class="suite-note">Ce paragraphe continue page {b["suite"][0]["page"]}.</p>'
    if b.get("corrections"):
        items = []
        for c in b["corrections"]:
            kind = {"coquille-source": "Coquille du PDF corrigée",
                    "orthographe-source": "Faute de frappe du PDF corrigée"}.get(c.get("nature"), "Erreur d'extraction corrigée")
            par = f' (règle <code>{esc(c["regle"])}</code>)' if c.get("regle") else ""
            items.append(f'<li>{kind}{par} : le PDF imprime « {esc(c.get("avant"))} », '
                         f'on lit « {esc(c.get("apres"))} ». <span class="motif">{esc(c.get("motif") or "")}</span></li>')
        auto = sum(1 for c in b["corrections"] if c.get("regle"))
        label = ("Corrigé d'office" if auto == len(items) else "Corrigé à la main" if not auto else "Corrigé")
        inner += f'<details class="corr"><summary>{label} ({len(items)})</summary><ul>{"".join(items)}</ul></details>'
    return f'<div {attrs}>{gutter}{inner}</div>'


def _reader(meta, blocks, tables, records, page_sizes, pdf_url, has_data=False, fiche_liens=None):
    doc_id = meta["id"]
    corpus_base = f'../../corpus/{esc(meta["collection"])}/{esc(doc_id)}'
    rec_by_champs = {}
    for r in records:
        src = r["sources"].get("champs")
        if src:
            rec_by_champs[src.split("#", 1)[1]] = r
    # Les fiches de dépense fiscale seulement : un article évalué n'a pas de numéro de fiche à mettre en avant.
    card_titles = {r["sources"]["titre"].split("#", 1)[1] for r in records if r.get("type") == "depense-fiscale"}

    toc, body = [], []
    page = None
    in_card = False
    for b in blocks:
        if b["page"] != page:
            page = b["page"]
            body.append(f'<div class="page-marker" id="page-{page}"><span>page {page}</span></div>')
        flag = False
        if b["type"] == "titre":
            in_card = b["id"] in card_titles
            flag = "title" if in_card else False
        elif in_card and b["type"] not in ("entete-page", "pied-page"):
            flag = True
        body.append(_block_html(b, tables, flag, rec_by_champs, doc_id))
        if b["type"] == "titre" and fiche_liens and b["id"] in fiche_liens:
            body.append(fiche_liens[b["id"]])
        if b["type"] == "titre" and b["id"] not in card_titles and b["niveau"] <= 4:
            toc.append(f'<li class="toc-l{b["niveau"]}"><a href="#{b["id"]}">{esc(b["texte"])}</a></li>')

    p = meta["provenance"]
    v = meta["verification"]
    statut = v["statut"]
    checks = "".join(
        f'<li class="chk chk-{esc(c["resultat"])}"><strong>{esc(c["nom"])}</strong> '
        f'<span class="res">{esc(c["resultat"])}</span><br><span class="det">{esc(c["detail"])}</span></li>'
        for c in v["controles"])
    official = (f'<a href="{esc(p["url_pdf"])}">PDF officiel</a>' if p.get("url_pdf")
                else '<span class="missing" title="Lien officiel à compléter dans catalogue.json">PDF officiel : lien à compléter</span>')
    todo = (f'<p class="todo">À compléter : {esc(", ".join(meta["a_completer"]))}</p>' if meta.get("a_completer") else "")
    n_rec = len(records)
    data_link = f'<a href="donnees.html">Données : {n_rec} fiches</a>' if has_data else ""

    head = f"""
<section class="doc-head">
  <p class="kicker">{esc(meta.get("sous_titre") or "")}</p>
  <h1>{esc(meta["titre"])}</h1>
  <p class="meta-row">
    <span class="badge badge-{esc(statut)}">{esc(STATUTS.get(statut, statut))}</span>
    <span>{p["pages"]} pages</span>
    <span>Émetteur : {esc(meta["emetteur"])}</span>
    <span class="mono">{esc(doc_id)}</span>
    <a href="../../c/{esc(meta["collection"])}/index.html">Collection</a>
  </p>
  <p class="links">
    {official}
    <a href="{esc(pdf_url)}">PDF archivé</a>
    <a href="{corpus_base}/texte.md">Markdown</a>
    <a href="{corpus_base}/blocs.jsonl">Blocs (JSONL)</a>
    <a href="{corpus_base}/document.json">Métadonnées</a>
    {data_link}
  </p>
  <details class="prov">
    <summary>Provenance et contrôles</summary>
    <dl class="champs">
      <dt>SHA-256</dt><dd class="mono">{esc(p["sha256"])}</dd>
      <dt>Taille</dt><dd>{p["octets"]:,} octets</dd>
      <dt>Producteur du PDF</dt><dd>{esc(p.get("producteur_pdf"))}</dd>
      <dt>Date interne du PDF</dt><dd>{esc(p.get("date_pdf"))}</dd>
      <dt>Réutilisation</dt><dd>{esc(meta["reutilisation"]["regime"])}, {esc(meta["reutilisation"]["licence"])}</dd>
      <dt>Extraction</dt><dd>{esc(meta["extraction"]["parseur"])} v{esc(meta["extraction"]["version"])}, {esc(", ".join(meta["extraction"]["outils"]))}</dd>
    </dl>
    <ul class="checks">{checks}</ul>
    {todo}
  </details>
</section>"""

    viewer = f"""
<aside class="viewer" id="viewer" aria-label="Page du PDF d'origine">
  <div class="viewer-bar">
    <button type="button" id="v-prev" aria-label="Page précédente">‹</button>
    <span id="v-label">Cliquez un passage pour voir sa page</span>
    <button type="button" id="v-next" aria-label="Page suivante">›</button>
    <a id="v-pdf" href="{esc(pdf_url)}" target="_blank" rel="noopener">PDF</a>
    <button type="button" id="v-close" class="v-close" aria-label="Fermer">×</button>
  </div>
  <div class="viewer-page" id="v-page">
    <p class="v-empty" id="v-empty">Cliquez un passage : sa page du PDF d'origine s'affiche ici, passage surligné.</p>
    <canvas id="v-canvas" hidden></canvas>
    <div id="v-hl" class="hl" hidden></div>
    <div id="v-hl2" class="hl" hidden></div>
  </div>
</aside>"""

    body_html = f"""
<main class="reader">
  {head}
  <div class="cols">
    <nav class="toc" aria-label="Sommaire">
      <label class="toggle"><input type="checkbox" id="show-furniture"> Afficher en-têtes et pieds de page</label>
      <ol>{''.join(toc)}</ol>
    </nav>
    <article class="content" id="content">
      {''.join(body)}
    </article>
    {viewer}
  </div>
  <button type="button" class="show-page" id="show-page" hidden>Voir la page</button>
</main>
<script>window.PAGES = {json.dumps(page_sizes)}; window.PDF_URL = {json.dumps(pdf_url)}; window.DOC_ID = {json.dumps(doc_id)};</script>
<script src="{PDFJS}pdf.min.js"></script>
<script>if (window.pdfjsLib) pdfjsLib.GlobalWorkerOptions.workerSrc = "{PDFJS}pdf.worker.min.js";</script>
<script src="../../assets/lecteur.js"></script>"""
    return _layout(meta["titre"], body_html, 2)


def build_site(entries, root):
    from . import site_series  # import tardif : `site_series` importe `lpa38.site`
    dist = os.path.join(root, "dist", "site")
    os.makedirs(dist, exist_ok=True)
    shutil.copytree(ASSETS, os.path.join(dist, "assets"), dirs_exist_ok=True)
    series = site_series.charger(root)
    cards = []
    for e in entries:
        out = os.path.join(root, "corpus", e["collection"], e["id"])
        meta, blocks, tables, records = _load(out)
        d = os.path.join(dist, "d", e["id"])
        os.makedirs(d, exist_ok=True)
        src = depot.source_path(root, e["fichier_local"])
        pdf_url = "../../" + e["fichier_local"]
        doc = pymupdf.open(src)
        sizes = {p.number + 1: [round(p.rect.width, 1), round(p.rect.height, 1)] for p in doc}
        parseur_c = collection.get(e.get("parseur"))
        has_data = bool(records) and hasattr(parseur_c, "site")
        if has_data:
            parseur_c.site(d, meta, records)
        with open(os.path.join(d, "index.html"), "w") as f:
            f.write(_reader(meta, blocks, tables, records, sizes, pdf_url, has_data,
                            site_series.liens_fiches(series, e["id"])))
        cards.append(
            f'<li><a href="d/{esc(e["id"])}/index.html"><strong>{esc(meta["titre"])}</strong></a>'
            f'<br><span>{esc(meta.get("sous_titre") or "")} · {meta["provenance"]["pages"]} pages · '
            f'{len(records)} fiches · <span class="badge badge-{esc(meta["verification"]["statut"])}">'
            f'{esc(STATUTS.get(meta["verification"]["statut"]))}</span></span></li>')
        print(f"site : {e['id']} -> {os.path.relpath(d, root)}")
    entites = site_series.build(dist, root, series)
    index = f"""
<main class="home">
  <h1>Laissez-passer A38</h1>
  <p class="intro">Prototype. Chaque document est transcrit depuis son PDF officiel, avec l'adresse de chaque passage et l'image de la page d'origine. Les séries suivent chaque dépense fiscale, mission et impôt d'une édition à l'autre ; chaque chiffre renvoie à son passage.</p>
  {entites}
  <h2>Documents</h2>
  <ul class="doc-list">{''.join(cards)}</ul>
</main>"""
    with open(os.path.join(dist, "index.html"), "w") as f:
        f.write(_layout("Accueil", index, 0))
    for fn in ("catalogue.json", "etat-corpus.jsonl"):
        p = os.path.join(root, fn)
        if os.path.exists(p):
            shutil.copyfile(p, os.path.join(dist, fn))
    _write_llms_txt(dist, root, entries)
    casses = site_series.verifier_liens(dist, root)
    print(f"site : {len(casses)} liens internes cassés")
    for page, lien in casses[:20]:
        print(f"  {page} -> {lien}")


def _write_llms_txt(dist, root, entries):
    """Point d'entrée concis pour les agents (`/llms.txt`)."""
    cols = {}
    for e in entries:
        cols.setdefault(e["collection"], []).append(e["id"])
    sroot = os.path.join(root, "series")
    s_names = sorted(d for d in os.listdir(sroot) if os.path.isdir(os.path.join(sroot, d))
                     and os.path.exists(os.path.join(sroot, d, "serie.json"))) if os.path.isdir(sroot) else []
    lines = [
        "# Laissez-passer A38",
        "",
        "> Documents publics français (PDF officiels) transcrits en blocs adressables, tableaux structurés, Markdown et séries temporelles vérifiées.",
        "",
        "## Index",
        "- `/catalogue.json` : liste complète des documents (id, collection, titre, millésime, émetteur, provenance).",
        "- `/etat-corpus.jsonl` : statut de vérification (`conforme`, `admis`, `brut`) et empreinte SHA-256 par document et série.",
        "",
        "## Séries temporelles (`/series/<serie>/`)",
        "Chaque série expose :",
        "- `serie.json` : métadonnées, preuves, contrôles, et `cles` : chaque clé avec son intitulé courant et ses anciens intitulés (pour trouver une clé).",
        "- `entites/<clé>.json` : une entité, lue par un simple GET, sans `Range` : ses champs, ses `etats` édition par édition (si la série en a), ses `evaluations` (depenses-fiscales) et tous ses `points` (année, nature, valeur, édition, `source` vers le passage cité ; pour un point lu dans un tableau, `cellule` : `tableau`, `rangee`, `colonne`, la clé de son observation dans l'édition). La clé s'écrit encodée, comme par `encodeURIComponent` (`:` → `%3A`, `/` → `%2F`) : `/series/depenses-fiscales-par-impot/entites/impot%3Aimpot-sur-le-revenu%2Fdont-credit-d-impot.json`.",
        "- `entites.jsonl` : les mêmes entités, une par ligne ; `entites.octets.json` donne la plage d'octets de chaque ligne (`Range: bytes=<debut>-<fin-1>`).",
        "- `points.parquet` : tous les points de la série, une colonne par champ, pour l'analyse (SQL, par exemple DuckDB à distance).",
        "",
        "Séries :",
    ] + [f"- `/series/{s}/`" for s in s_names] + [
        "",
        "## Collections (`/corpus/<collection>/<doc-id>/`)",
        "Chaque collection a aussi un paquet Frictionless : `/corpus/<collection>/datapackage.json` (schéma) et `/corpus/<collection>/observations.parquet` (toutes les observations de ses tableaux, une par nombre ; interrogeable à distance, par exemple avec DuckDB).",
    ] + [f"- `{c}` ({len(ids)} document(s) : {', '.join(sorted(ids)[:3])}{'…' if len(ids) > 3 else ''})"
         for c, ids in sorted(cols.items())] + [
        "",
        "## Lire un document sans tout télécharger",
        "Chaque dossier `/corpus/<collection>/<doc-id>/` contient :",
        "- `plan.json` : carte légère du document (sections avec `octets: [debut, fin]` dans `texte.md`, tableaux avec colonnes, nb de lignes et `octets: [debut, fin]` dans `tableaux.jsonl`).",
        "- `texte.md` : texte intégral Markdown (supporte `Range: bytes=<debut>-<fin-1>` pour lire un seul chapitre).",
        "- `tableaux/<tableau>.json` : un tableau, lu par un simple GET, sans `Range` (chemin donné par `fichier` dans `plan.json`) : sa grille telle qu'imprimée (`lignes`, `valeurs`), ce que mesure chaque rangée et chaque colonne (`rangees`, `colonnes_chemins`), les rangées que somme chaque total (`calculs`), et `observations` : une ligne par nombre (valeur, unité, chemin de la rangée et de la colonne, agrégat ou non, contrôle des totaux).",
        "- `tableaux.jsonl` : les mêmes tableaux, un par ligne, avec leurs `observations` (supporte `Range: bytes=<debut>-<fin-1>`).",
        "- `blocs.jsonl` : source canonique bloc par bloc (`id`, `page`, `type`, `texte`, `bbox`).",
        "- `enregistrements.jsonl` : fiches typées (quand la collection a un parseur dédié : dépenses fiscales, évaluations préalables, recettes fiscales).",
        "- `document.json` : métadonnées, provenance et résultats de contrôles.",
        "",
        "## Citer un passage",
        "- Identifiant géométrique stable : `<doc-id>#p<page sur 3 chiffres>-y<ordonnée>` (ou `-t<ordonnée>` pour un tableau), ex. `plf-2026-vm-t2#p106-y247`.",
        "- Lien public : `/d/<doc-id>/#p106-y247`.",
        "",
    ]
    with open(os.path.join(dist, "llms.txt"), "w") as f:
        f.write("\n".join(lines))
