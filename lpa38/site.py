"""Site HTML statique, généré depuis le corpus."""

import json
import os
import shutil

from . import collection, depot, site_sections, site_series
from .site_commun import STATUTS, esc, layout as _layout

PDFJS = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/"
ASSETS = os.path.join(os.path.dirname(__file__), "assets")
PAGES = os.path.join(os.path.dirname(__file__), "pages")  # le corps des pages fixes du site


def _load(out):
    meta = json.load(open(os.path.join(out, "document.json")))
    rec_path = os.path.join(out, "enregistrements.jsonl")
    records = [json.loads(l) for l in open(rec_path)] if os.path.exists(rec_path) else []
    return meta, records


def _ancres(out):
    """Les `id` que le lecteur pose dans la page d'un document (ses blocs et ses repères de page), et les
    ancres de ses liens internes (sommaire, appels et retours de note)."""
    ids, cibles = set(), set()
    for l in open(os.path.join(out, "blocs.jsonl")):
        b = json.loads(l)
        ids.update((b["id"], f"page-{b['page']}"))
        cibles.update(e["cible"] for e in b.get("entrees") or ())
        cibles.update(m["note"] for m in b.get("marques") or () if m.get("note"))
        cibles.update(b.get("appels") or ())
    return ids, {site_sections.cible_page(c, ids) for c in cibles} - {None}


def _page_sizes(out, root, e):
    plan_path = os.path.join(out, "plan.json")
    if os.path.exists(plan_path):
        tailles = json.load(open(plan_path)).get("pages_tailles")
        if tailles:
            return tailles
    import pymupdf
    src = depot.source_path(root, e["fichier_local"])
    doc = pymupdf.open(src)
    return {p.number + 1: [round(p.rect.width, 1), round(p.rect.height, 1)] for p in doc}


def _pages(sizes):
    """Tailles des pages pour le lecteur : la plus fréquente, et les autres page par page."""
    sizes = {int(k): list(v) for k, v in sizes.items()}
    tailles = [tuple(v) for v in sizes.values()]
    courante = max(tailles, key=tailles.count) if tailles else (0, 0)  # à égalité, la première
    return {"n": len(sizes), "taille": list(courante),
            "autres": {k: v for k, v in sorted(sizes.items()) if tuple(v) != courante}}


def _reader(meta, records, page_sizes, pdf_url, has_data=False, has_liens=False, lecture=()):
    """Page légère : en-tête, provenance et visionneuse. Le texte, le sommaire et les tableaux sont dessinés
    dans le navigateur par `assets/lecteur.js`, depuis `blocs.jsonl` et `tableaux.jsonl` du corpus. Avant lui,
    et sans JavaScript, la page donne la liste des pages de lecture (`lecture` : id, titre, profondeur)."""
    doc_id = meta["id"]
    corpus_base = f'../../corpus/{esc(meta["collection"])}/{esc(doc_id)}'
    config = json.dumps({"id": doc_id, "pdf": pdf_url, "corpus": f"../../corpus/{meta['collection']}/{doc_id}/",
                         "pages": _pages(page_sizes), "fiches": bool(records), "liens": has_liens},
                        ensure_ascii=False).replace("</", "<\\/")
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

    pages_lecture, avant = [], []
    for pid, titre, chemin in lecture:  # les titres au-dessus d'une page, quand ils changent, puis la page
        k = next((i for i, (a, b) in enumerate(zip(avant, chemin)) if a != b), min(len(avant), len(chemin)))
        pages_lecture += [f'<li class="toc-l{min(i + 1, 4)}">{esc(c)}</li>' for i, c in enumerate(chemin[k:], k)]
        pages_lecture.append(f'<li class="toc-l{min(len(chemin) + 1, 4)}"><a href="{esc(pid)}.html">{esc(titre)}</a></li>')
        avant = chemin
    pages_lecture = "".join(pages_lecture)
    body_html = f"""
<main class="reader">
  {head}
  <div class="cols">
    <nav class="toc" aria-label="Sommaire">
      <label class="toggle"><input type="checkbox" id="show-furniture"> Afficher en-têtes et pieds de page</label>
      <ol id="toc-liste"></ol>
    </nav>
    <article class="content" id="content">
      <p class="chargement" id="chargement">Chargement du texte…</p>
      <nav class="pages-lecture" aria-label="Pages de lecture"><h2>Sommaire</h2><ol>{pages_lecture}</ol></nav>
    </article>
    {viewer}
  </div>
  <button type="button" class="show-page" id="show-page" hidden>Voir la page</button>
</main>
<script>window.DOC = {config};</script>
<script src="{PDFJS}pdf.min.js"></script>
<script>if (window.pdfjsLib) pdfjsLib.GlobalWorkerOptions.workerSrc = "{PDFJS}pdf.worker.min.js";</script>
<script src="../../assets/lecteur.js"></script>"""
    return _layout(meta["titre"], body_html, 2, chemin=f"d/{doc_id}/")


def build_site(entries, root, partiel=False):
    dist = os.path.join(root, "dist", "site")
    if not partiel:  # une génération complète repart de zéro : rien de périmé ne reste publié
        shutil.rmtree(dist, ignore_errors=True)
    os.makedirs(dist, exist_ok=True)
    shutil.copytree(ASSETS, os.path.join(dist, "assets"), dirs_exist_ok=True)
    series = site_series.charger(root)
    cards, ancres, internes = [], {}, []
    for e in entries:
        out = os.path.join(root, "corpus", e["collection"], e["id"])
        meta, records = _load(out)
        page = f"d/{e['id']}/index.html"
        ancres[page], cibles = _ancres(out)
        internes += [(page, "#" + c) for c in sorted(cibles - ancres[page])]
        d = os.path.join(dist, "d", e["id"])
        os.makedirs(d, exist_ok=True)
        pdf_url = "../../" + e["fichier_local"]
        sizes = _page_sizes(out, root, e)
        parseur_c = collection.get(e.get("parseur"))
        has_data = bool(records) and hasattr(parseur_c, "site")
        if has_data:
            parseur_c.site(d, meta, records)
        liens, liens_path = site_series.liens_fiches(series, e["id"]), os.path.join(d, "liens.json")
        if liens:
            with open(liens_path, "w") as f:
                json.dump(liens, f, ensure_ascii=False)
        elif os.path.exists(liens_path):
            os.remove(liens_path)
        blocs, tables, octets = site_sections.charger(out)
        lecture = site_sections.ecrire(d, meta, blocs, tables, octets, liens or {}, pdf_url, _layout)
        with open(os.path.join(d, "index.html"), "w") as f:
            f.write(_reader(meta, records, sizes, pdf_url, has_data, bool(liens), lecture))
        cards.append(
            f'<li><a href="d/{esc(e["id"])}/index.html"><strong>{esc(meta["titre"])}</strong></a>'
            f'<br><span>{esc(meta.get("sous_titre") or "")} · {meta["provenance"]["pages"]} pages · '
            f'{len(records)} fiches · <span class="badge badge-{esc(meta["verification"]["statut"])}">'
            f'{esc(STATUTS.get(meta["verification"]["statut"]))}</span></span></li>')
        print(f"site : {e['id']} -> {os.path.relpath(d, root)}")
    if partiel:
        return
    entites = site_series.build(dist, root, series)
    index = f"""
<main class="home">
  <h1>Laissez-passer A38</h1>
  <p class="intro">Prototype, site indépendant et non officiel. Chaque document est transcrit depuis son PDF officiel, avec l'adresse de chaque passage et l'image de la page d'origine. Les séries suivent chaque entité d'une édition à l'autre ; chaque chiffre renvoie à son passage.</p>
  {entites}
  <h2>Documents</h2>
  <ul class="doc-list">{''.join(cards)}</ul>
</main>"""
    with open(os.path.join(dist, "index.html"), "w") as f:
        f.write(_layout("Accueil", index, 0, chemin=""))
    _ecrire_a_propos(dist)
    for fn in ("catalogue.json", "etat-corpus.jsonl"):
        p = os.path.join(root, fn)
        if os.path.exists(p):
            shutil.copyfile(p, os.path.join(dist, fn))
    _write_llms_txt(dist, root, entries)
    _ecrire_robots(dist, site_series.pages_entites(series["series"]))
    casses = site_series.verifier_liens(dist, root, site_series.pages_entites(series["series"]),
                                        {site_series.MODELE}, ancres) + internes
    print(f"site : {len(casses)} liens internes cassés")
    for page, lien in casses[:20]:
        print(f"  {page} -> {lien}")


def _ecrire_a_propos(dist):
    """`a-propos.html` : ce qu'est le site, la fiabilité des statuts, la réutilisation et les mentions légales.
    L'éditeur (mention obligatoire) vient de `LPA38_EDITEUR` ; sans lui, la page le marque à compléter."""
    editeur = os.environ.get("LPA38_EDITEUR")
    if not editeur:
        print("site : mentions légales incomplètes (LPA38_EDITEUR, l'éditeur du site, n'est pas défini)")
    corps = open(os.path.join(PAGES, "a-propos.html")).read().replace(
        "{editeur}", esc(editeur) if editeur else '<span class="missing">à compléter avant la mise en ligne</span>')
    with open(os.path.join(dist, "a-propos.html"), "w") as f:
        f.write(_layout("À propos", corps, 0, chemin="a-propos.html"))


def _ecrire_robots(dist, virtuelles, par_fichier=40_000):
    """`robots.txt` et, si l'adresse publique est connue (`LPA38_URL`, ex. `https://exemple.fr`), le plan du site
    pour les moteurs de recherche : `sitemap.xml` (index) et `sitemap-<n>.xml`, chacun sous la limite de
    50 000 adresses. Il liste les pages HTML, celles servies par un modèle comprises."""
    url = (os.environ.get("LPA38_URL") or "").rstrip("/")
    for f in os.listdir(dist):
        if f.startswith("sitemap"):
            os.remove(os.path.join(dist, f))
    robots = ["User-agent: *", "Allow: /"]
    if url:
        pages = set(virtuelles)
        for dossier, _, fichiers in os.walk(dist):
            pages.update(os.path.relpath(os.path.join(dossier, f), dist) for f in fichiers if f.endswith(".html"))
        pages.discard(site_series.MODELE)
        pages = sorted(p[: -len("index.html")] if p.endswith("index.html") else p for p in pages)
        morceaux = [pages[i:i + par_fichier] for i in range(0, len(pages), par_fichier)]
        xmlns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
        for n, m in enumerate(morceaux, 1):
            with open(os.path.join(dist, f"sitemap-{n}.xml"), "w") as f:
                f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset {xmlns}>\n' + "".join(
                    f"<url><loc>{esc(url + '/' + p)}</loc></url>\n" for p in m) + "</urlset>\n")
        with open(os.path.join(dist, "sitemap.xml"), "w") as f:
            f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex {xmlns}>\n' + "".join(
                f"<sitemap><loc>{url}/sitemap-{n}.xml</loc></sitemap>\n" for n in range(1, len(morceaux) + 1))
                + "</sitemapindex>\n")
        robots.append(f"Sitemap: {url}/sitemap.xml")
        print(f"site : plan du site, {len(pages)} pages")
    else:
        print("site : pas de plan du site (LPA38_URL, l'adresse publique, n'est pas définie)")
    with open(os.path.join(dist, "robots.txt"), "w") as f:
        f.write("\n".join(robots) + "\n")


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
        "Trouver une valeur suivie d'une année à l'autre, en quelques Ko par étape :",
        "1. `/series/<serie>/cles/racine.md` : l'index des clés, par groupes (missions, programmes, indicateurs, rubriques).",
        "2. `/series/<serie>/cles/<id>.md` : un groupe, avec l'intitulé, la clé et les éditions de chaque entité.",
        "3. `/series/<serie>/resume/<clé>.md` : l'entité en bref, une valeur par année et par colonne, avec sa source.",
        "Exemple : `/series/credits-budgetaires/cles/racine.md`, puis `…/cles/mission%3Apouvoirs-publics.md`, puis `…/resume/programme%3AP501.md` (Présidence de la République).",
        "",
        "Chaque série expose aussi :",
        "- `serie.json` : métadonnées, preuves, contrôles, et `cles` : chaque clé avec son intitulé courant et ses anciens intitulés (lourd : jusqu'à 3 Mo ; préférer `cles/racine.md`).",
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
        "Parcours conseillé, quelques Ko à chaque étape, par de simples GET (`<doc>` = `/corpus/<collection>/<doc-id>`) :",
        "1. `<doc>/sommaire/racine.md` : les deux premiers rangs de sections, avec pour chacune son id, sa page, sa taille et son nombre de tableaux.",
        "2. `<doc>/sommaire/<id>.md` : le détail d'une section marquée « détail » (ses sous-sections, puis ses tableaux avec leur nom).",
        "3. `<doc>/texte/<id>.md` : une section ou un tableau en Markdown, précédé d'un en-tête minimal (titre, page, fil d'Ariane, `statut` du document avec bandeau d'avertissement si `brut`). Pour une section parente dépassant 8 Ko qui possède des sous-sections, la vue par défaut est bornée (en-tête, chapeau et liste compacte des sous-sections avec liens directs) ; ajouter `?complet=1` pour lire le texte complet.",
        "4. `<doc>/tableaux/<id>.json` : un tableau en données (valeurs lues, structure, totaux vérifiés).",
        "Exemple : `/corpus/plr/rap-justice/plr-2021-rap-justice/sommaire/racine.md`, puis `…/sommaire/p128-y126.md` (objectifs et indicateurs du programme 107), puis `…/texte/p136-y616.md` (taux d'occupation des établissements pénitentiaires).",
        "",
        "Chaque dossier `/corpus/<collection>/<doc-id>/` contient aussi :",
        "- `sommaire.md` : tous les morceaux du sommaire à la suite (`sommaire.octets.json` : leurs octets).",
        "- `texte.vues.json` : index des vues `texte/<id>.md` (titres, pages, fils d'Ariane, statut, chapeaux et sous-sections).",
        "- `texte.octets.json` : les octets de chaque section et de chaque tableau dans `texte.md`.",
        "- `plan.json` : carte du document (sections avec `octets: [debut, fin]` dans `texte.md`, tableaux avec leur nom (chemin des titres au-dessus), colonnes, nb de lignes et `octets: [debut, fin]` dans `tableaux.jsonl`).",
        "- `texte.md` : texte intégral Markdown (supporte `Range: bytes=<debut>-<fin-1>` pour lire un seul chapitre).",
        "- `tableaux/<tableau>.json` : un tableau en format large, lu par un simple GET, sans `Range` (chemin donné par `fichier` dans `plan.json`) : sa grille telle qu'imprimée (`lignes`, `valeurs`), ce que mesure chaque rangée et chaque colonne (`rangees`, `colonnes_chemins`), les rangées que somme chaque total (`calculs`) et son schéma de famille (`famille`). Les observations au format long sont dans `/corpus/<collection>/observations.parquet`.",
        "- `tableaux.jsonl` : les mêmes tableaux en format large, un par ligne (supporte `Range: bytes=<debut>-<fin-1>`).",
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
