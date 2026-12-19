"""Pages de lecture d'un document, lisibles sans JavaScript (`d/<doc>/<id>.html`).

Le lecteur (`d/<doc>/index.html`) dessine le texte dans le navigateur : un moteur de recherche ou un agent de
recherche web, qui fait un simple GET, n'y voit que l'en-tête. Ces pages portent le texte en HTML, découpé
par sections en pages de `LIMITE` octets de Markdown au plus (une section plus longue sans sous-section reste
entière), avec le fil des titres, la provenance et les pages voisines. Une page prend l'id de sa première
section (`debut` pour ce qui précède le premier titre)."""

import json
import os

from . import tableur
from .markdown import apply_marks, entetes_affiches, lignes_affichees, numeric_columns, table_caption
from .parseur.tableaux import is_group_row
from .site_commun import STATUTS, esc

LIMITE = 40_000  # octets de Markdown par page : environ 10 000 tokens, ce que lit sans peine un agent web
DEBUT = "debut"
MARQUES = {"gras": ("<strong>", "</strong>"), "italique": ("<em>", "</em>"), "exposant": ("<sup>", "</sup>")}
NATURES = {"coquille-source": "Coquille du PDF corrigée", "orthographe-source": "Faute de frappe du PDF corrigée"}


def decouper(blocks, octets):
    """Les pages d'un document : `[(id, titres)]` dans l'ordre, et `{bloc: id de sa page}`. On descend dans une
    section tant qu'elle dépasse `LIMITE` ; les morceaux obtenus se regroupent ensuite, dans l'ordre, sans
    dépasser `LIMITE`. `titres` : le chemin des titres au-dessus de la première section de la page."""
    secs = [b for b in blocks if b["type"] == "titre" and b["id"] in octets]
    racine, pile, parents = {"id": DEBUT, "enfants": []}, [], {}
    for b in secs:
        while pile and pile[-1][0] >= b["niveau"]:
            pile.pop()
        n = {"id": b["id"], "enfants": []}
        (pile[-1][1]["enfants"] if pile else racine["enfants"]).append(n)
        parents[b["id"]] = [p["id"] for _, p in pile]
        pile.append((b["niveau"], n))
    atomes = [(DEBUT, octets[secs[0]["id"]][0] if secs else LIMITE)]

    def descendre(n):
        a, z = octets[n["id"]]
        if z - a <= LIMITE or not n["enfants"]:
            atomes.append((n["id"], z - a))
            return
        atomes.append((n["id"], octets[n["enfants"][0]["id"]][0] - a))
        for e in n["enfants"]:
            descendre(e)
    for n in racine["enfants"]:
        descendre(n)
    debuts, cumul = [], 0
    for aid, taille in atomes:
        if not debuts or (cumul and cumul + taille > LIMITE):
            debuts.append(aid)
            cumul = 0
        cumul += taille
    titres = {b["id"]: b["texte"] for b in secs}
    pages = [(d, [titres[p] for p in parents.get(d, [])]) for d in debuts]
    page_de, courante, ouvertes = {}, DEBUT, set(debuts)
    for b in blocks:
        if b["id"] in ouvertes:
            courante = b["id"]
        page_de[b["id"]] = courante
        if b["type"] not in ("entete-page", "pied-page"):  # le repère de page (`page-N`) est posé avant son premier bloc
            page_de.setdefault(f"page-{b['page']}", courante)
    return pages, page_de


def cible_page(cible, presentes, portee=10):
    """Une entrée de sommaire qui vise une page sans bloc (`page-N` : page blanche, en image, ou sommaire mal
    lu) mène à la première page suivante qui en a ; sinon (page au-delà du PDF) elle n'a pas de lien : None.
    Même règle dans `assets/lecteur.js` (`ciblePage`)."""
    if cible in presentes or not cible.startswith("page-"):
        return cible
    n = int(cible[5:])
    return next((f"page-{k}" for k in range(n + 1, n + portee + 1) if f"page-{k}" in presentes), None)


def _lien(cible, page, page_de):
    cible = cible_page(cible, page_de)
    p = page_de.get(cible)
    return f"#{esc(cible)}" if p is None or p == page else f"{esc(p)}.html#{esc(cible)}"


def _table(b, t):
    pages = [b["page"]] + [x["page"] for x in b.get("suite") or ()]
    head, rows = entetes_affiches(t), lignes_affichees(t) if t.get("lignes") else []
    width = max([len(head)] + [len(r) for r in rows])
    num = numeric_columns(t)
    cls = lambda i: ' class="num"' if i in num else ""
    cap = " · ".join(x for x in (f"Tableau {b['id']}", table_caption(t, pages, b.get("suite"))) if x)
    out = [f'<div class="table-wrap"><table><caption>{esc(cap)}</caption>']
    if head:
        out.append("<thead><tr>" + "".join(f"<th{cls(i)}>{esc(c)}</th>" for i, c in enumerate(head)) + "</tr></thead>")
    out.append("<tbody>")
    for r in rows:
        if is_group_row(r):
            out.append(f'<tr class="groupe"><th colspan="{width}">{esc(r[0])}</th></tr>')
        else:
            out.append("<tr>" + "".join(f"<td{cls(i)}>{esc(c)}</td>" for i, c in enumerate(r)) + "</tr>")
    out.append("</tbody></table></div>")
    out += [f'<p class="table-note">{esc(n)}</p>' for n in t.get("notes") or ()]
    return "".join(out)


def _bloc(b, tables, page, page_de):
    t = b["type"]
    texte = lambda: apply_marks(b.get("texte", ""), b.get("marques"), MARQUES, esc,
                                lambda m: m.get("note") and (f'<a class="appel" href="{_lien(m["note"], page, page_de)}">', "</a>"))
    if t == "titre":
        n = min(6, b["niveau"] + 1)
        inner = f"<h{n}>{esc(b['texte'])}</h{n}>"
    elif t == "liste":
        inner = f'<p><span class="puce">{esc(b.get("puce") or "•")}</span>{texte()}</p>'
    elif t == "note":
        retours = "".join(f' <a class="retour" href="{_lien(a, page, page_de)}" title="Revenir à l\'appel">↩</a>'
                          for a in b.get("appels") or ())
        inner = f"<p>{texte()}{retours}</p>"
    elif t == "sommaire":
        inner = '<nav class="sommaire" aria-label="Sommaire imprimé"><ol>' + "".join(
            f'<li class="som-l{e["niveau"]}">' + (f'<a href="{_lien(e["cible"], page, page_de)}">{esc(e["texte"])}</a>'
                                                 if cible_page(e["cible"], page_de) else esc(e["texte"]))
            + f'<span class="som-p">{e["page"]}</span></li>' for e in b["entrees"]) + "</ol></nav>"
    elif t == "tableau":
        inner = _table(b, tables[b["id"]]) if b["id"] in tables else ""
    elif t == "champs":
        inner = '<dl class="champs">' + "".join(f"<dt>{esc(c['libelle'])}</dt><dd>{esc(c['valeur'])}</dd>"
                                               for c in b["champs"]) + "</dl>"
    else:
        inner = f"<p>{texte()}</p>"
    if b.get("corrections"):
        items = "".join(
            (f"<li>{NATURES.get(c.get('nature'), 'Erreur d’extraction corrigée')} : {esc(c.get('apres'))}. "
             f"<span class=\"motif\">{esc(c.get('motif') or '')}</span></li>")
            if c.get("avant") is None else
            (f"<li>{NATURES.get(c.get('nature'), 'Erreur d’extraction corrigée')} : le PDF imprime « {esc(c.get('avant'))} », "
             f"on lit « {esc(c.get('apres'))} ». <span class=\"motif\">{esc(c.get('motif') or '')}</span></li>")
            for c in b["corrections"])
        inner += f'<details class="corr"><summary>Corrigé ({len(b["corrections"])})</summary><ul>{items}</ul></details>'
    return f'<div id="{esc(b["id"])}" class="blk blk-{esc(t)}">{inner}</div>'


def _description(blocs):
    for b in blocs:
        if b["type"] == "paragraphe" and len(b.get("texte", "")) > 40:
            t = " ".join(b["texte"].split())
            return t if len(t) <= 160 else t[:157].rsplit(" ", 1)[0] + "…"
    return ""


def ecrire(d, meta, blocks, tables, octets, liens, pdf_url, layout):
    """Écrit les pages de lecture du document dans `d` ; rend `[(id, titre, chemin)]` pour le sommaire du
    lecteur."""
    pages, page_de = decouper(blocks, octets)
    par_page = {}
    for b in blocks:
        if b["type"] not in ("entete-page", "pied-page"):
            par_page.setdefault(page_de[b["id"]], []).append(b)
    pages = [(pid, chemin) for pid, chemin in pages if par_page.get(pid)]
    titres = {pid: _titre(par_page[pid], meta["titre"]) for pid, _ in pages}
    corpus = f'../../corpus/{esc(meta["collection"])}/{esc(meta["id"])}'
    statut = meta["verification"]["statut"]
    annee = f" {meta['millesime']}" if meta.get("millesime") else ""
    for k, (pid, chemin) in enumerate(pages):
        corps, folio = [], None
        for b in par_page[pid]:
            if b["page"] != folio:
                folio = b["page"]
                corps.append(f'<p class="page-marker" id="page-{folio}"><a href="{esc(pdf_url)}#page={folio}">page {folio}</a></p>')
            corps.append(_bloc(b, tables, pid, page_de))
            if b["type"] == "titre" and liens.get(b["id"]):
                corps.append(liens[b["id"]])
        voisines = []
        if k:
            voisines.append(f'<a rel="prev" href="{esc(pages[k - 1][0])}.html">← {esc(titres[pages[k - 1][0]])}</a>')
        voisines.append('<a href="index.html">Sommaire</a>')
        if k + 1 < len(pages):
            voisines.append(f'<a rel="next" href="{esc(pages[k + 1][0])}.html">{esc(titres[pages[k + 1][0]])} →</a>')
        nav = f'<nav class="voisines">{" · ".join(voisines)}</nav>'
        fil = " › ".join([f'<a href="../../c/{esc(meta["collection"])}/index.html">Collection</a>',
                          f'<a href="index.html">{esc(meta["titre"])}{esc(annee)}</a>'] + [esc(c) for c in chemin])
        md = f"{corpus}/texte/{esc(pid)}.md" if pid in octets else f"{corpus}/texte.md"
        body = f"""
<main class="lecture">
  <nav class="fil" aria-label="Fil d'Ariane">{fil}</nav>
  <p class="meta-row">
    <span class="badge badge-{esc(statut)}">{esc(STATUTS.get(statut, statut))}</span>
    <span>{esc(meta.get("sous_titre") or "")}</span>
    <a href="index.html#{esc(par_page[pid][0]["id"])}">Lire avec la page d'origine</a>
    <a href="{esc(pdf_url)}#page={par_page[pid][0]["page"]}">{"Tableur" if tableur.est_tableur(pdf_url) else "PDF"} archivé</a>
    <a href="{md}">Markdown</a>
  </p>
  {nav}
  <article class="content">{"".join(corps)}</article>
  {nav}
</main>"""
        titre = f"{titres[pid]} · {meta['titre']}{annee}" if titres[pid] != meta["titre"] else meta["titre"] + annee
        head = f'<meta name="description" content="{esc(_description(par_page[pid]))}">'
        with open(os.path.join(d, f"{pid}.html"), "w") as f:
            f.write(layout(titre, body, 2, head, f"d/{meta['id']}/{pid}.html"))
    return [(pid, titres[pid], chemin) for pid, chemin in pages]


def _titre(blocs, defaut):
    """Le titre d'une page : son premier titre et, si elle va jusqu'à une autre section de même rang ou plus
    haut, le dernier de ceux-là (« 1.7 – … → 2.4 – … »)."""
    titres = [b for b in blocs if b["type"] == "titre"]
    if not titres:
        return defaut
    suivants = [b for b in titres[1:] if b["niveau"] <= titres[0]["niveau"]]
    premier = " ".join(titres[0]["texte"].split())
    return f"{premier} → {' '.join(suivants[-1]['texte'].split())}" if suivants else premier


def charger(out):
    """Les blocs, les tableaux (par id) et les octets des sections dans `texte.md` d'un document construit."""
    blocks = [json.loads(l) for l in open(os.path.join(out, "blocs.jsonl"))]
    tables = {}
    if os.path.exists(os.path.join(out, "tableaux.jsonl")):
        for l in open(os.path.join(out, "tableaux.jsonl")):
            t = json.loads(l)
            tables[t["id"]] = t
    octets = json.load(open(os.path.join(out, "texte.octets.json")))
    return blocks, tables, {k: v for k, v in octets.items() if k not in tables}
