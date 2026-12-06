"""Pages du site tirées des séries (`series/`) et du catalogue : accueil des séries, une page par
série, une par entité et une par collection. Découverte dynamique depuis `series/*/serie.json`."""

import json
import os
import re
from collections import defaultdict

from .site_commun import STATUTS, esc, layout as _layout, verifier_liens

SERIES = "series"
VIDE = '<span class="vide">—</span>'
COULEURS = ("var(--accent)", "var(--warn)", "var(--ok)")
TITRES_SERIES = {
    "credits-budgetaires": "Crédits budgétaires",
    "depenses-fiscales": "Dépenses fiscales",
    "depenses-fiscales-par-fiabilite": "Dépenses fiscales par fiabilité",
    "depenses-fiscales-par-impot": "Dépenses fiscales par impôt",
    "depenses-fiscales-par-mission": "Dépenses fiscales par mission",
    "depenses-fiscales-plus-couteuses": "Dépenses fiscales les plus coûteuses",
    "indicateurs-performance": "Indicateurs de performance",
    "recettes-fiscales": "Recettes fiscales",
}
CHAMPS_META = (
    ("niveau", "Niveau"), ("rubrique", "Rubrique"), ("categorie", "Catégorie"),
    ("code_ligne", "Code ligne"), ("mission", "Mission"), ("programme", "Programme"),
    ("action", "Action"), ("objectif_courant", "Objectif"), ("indicateur_courant", "Indicateur"),
    ("unite_courante", "Unité"), ("point_de_vue", "Point de vue"),
)
COLONNES_ETATS = (
    ("numero", "Numéro"), ("niveau", "Niveau"), ("impot", "Impôt"), ("mission", "Mission"),
    ("programme", "Programme"), ("action", "Action"), ("fiabilite", "Fiabilité"),
    ("unite", "Unité"), ("atteinte_cible", "Atteinte cible"), ("intitule", "Intitulé"),
)


def titre_serie(nom):
    return TITRES_SERIES.get(nom) or nom.replace("-", " ").capitalize()


def libelle_entite(e):
    return e.get("intitule_courant") or e.get("libelle_courant") or e["cle"]


def slug_cle(cle):
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", cle).strip("-") or "entite"


def lien_entite(serie, cle, up, texte=None):
    return f'<a href="{up}s/{esc(serie)}/{slug_cle(cle)}/index.html">{esc(texte if texte is not None else cle)}</a>'


def href_source(src, up):
    doc, _, bloc = src.partition("#")
    return f"{up}d/{doc}/index.html" + (f"#{bloc}" if bloc else "")


def charger(root):
    """Découvre toutes les séries construites dans `series/*/serie.json` et charge leurs entités."""
    sroot = os.path.join(root, SERIES)
    series, index_cles = {}, {}
    par_source, evals_par_source = defaultdict(list), defaultdict(list)
    if os.path.isdir(sroot):
        for nom in sorted(os.listdir(sroot)):
            meta_p = os.path.join(sroot, nom, "serie.json")
            if not os.path.isfile(meta_p):
                continue
            with open(meta_p) as f:
                meta = json.load(f)
            ent_p = os.path.join(sroot, nom, "entites.jsonl")
            entites = {}
            if os.path.isfile(ent_p):
                with open(ent_p) as f:
                    for line in f:
                        if not line.strip():
                            continue
                        e = json.loads(line)
                        entites[e["cle"]] = e
                        index_cles.setdefault(e["cle"], (nom, e))
                        for st in e.get("etats") or ():
                            if st.get("source"):
                                par_source[st["source"]].append((nom, e, st))
                        for ev in e.get("evaluations") or ():
                            tsrc = (ev.get("sources") or {}).get("titre")
                            if tsrc:
                                evals_par_source[tsrc].append((nom, e))
            series[nom] = {"nom": nom, "meta": meta, "entites": entites}
    return {"series": series, "index_cles": index_cles,
            "par_source": par_source, "evals_par_source": evals_par_source}


def nombre(v):
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.2f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")
    return f"{int(v):,}".replace(",", " ")


def plages(annees):
    annees = sorted({int(a) for a in annees if a is not None})
    out, debut = [], None
    for i, a in enumerate(annees):
        debut = a if debut is None else debut
        if i + 1 == len(annees) or annees[i + 1] != a + 1:
            out.append(str(debut) if debut == a else f"{debut}–{a}")
            debut = None
    return ", ".join(out)


def cellule_point(p, up):
    txt = nombre(p["valeur"]) if p.get("etat") == "chiffre" and p.get("valeur") is not None else (p.get("brut") or p.get("etat") or "")
    if not p.get("source"):
        return f'<span class="vide" title="{esc(p.get("edition") or "")}">{esc(txt or "—")}</span>'
    parts = [p.get("edition") or f"millésime {p.get('millesime')}", p["source"].partition("#")[2]]
    if p.get("rang") is not None:
        parts.append(f"rang {p['rang']}")
    parts += [str(p[k]) for k in ("rappel", "commentaire") if p.get(k)]
    cls = f"etat-{p['etat']}" if p.get("etat") and p["etat"] != "chiffre" else ""
    return f'<a class="{cls}" href="{href_source(p["source"], up)}" title="{esc(", ".join(x for x in parts if x))}">{esc(txt or "—")}</a>'


def _premier_phrase(txt, max_len=200):
    txt = " ".join((txt or "").split())
    m = re.match(r"^(.+?[.!?])(?:\s|$)", txt)
    res = m.group(1) if m else txt
    return res if len(res) <= max_len else res[:max_len - 1] + "…"


def graphique(par, cols, unite=""):
    """Courbes SVG inline (jusqu'à 3 séries numériques), sans bibliothèque."""
    choisies = []
    for k, label in cols:
        pts = [(a, par[a][k]["valeur"]) for a in sorted(par) if k in par[a]
               and par[a][k].get("etat") == "chiffre" and par[a][k].get("valeur") is not None]
        if len(pts) >= 2:
            choisies.append((label, pts))
        if len(choisies) == len(COULEURS):
            break
    annees = sorted({a for _, pts in choisies for a, _ in pts})
    if len(annees) < 2:
        return ""
    vals = [v for _, pts in choisies for _, v in pts]
    vmin, vmax = min(0, min(vals)), max(0, max(vals))
    vmax = vmax if vmax > vmin else vmin + 1
    W, H, g, b, h = 640, 200, 56, 22, 10
    x = lambda a: g + (a - annees[0]) * (W - g - 10) / (annees[-1] - annees[0])
    y = lambda v: H - b - (v - vmin) * (H - b - h) / (vmax - vmin)
    out = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Évolution par année">']
    for f in (0, .5, 1):
        v = vmin + (vmax - vmin) * f
        out.append(f'<line x1="{g}" x2="{W - 10}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grille"/>'
                   f'<text x="{g - 4}" y="{y(v) + 4:.1f}" text-anchor="end">{esc(nombre(round(v)))}</text>')
    for a in annees[::max(1, (len(annees) + 7) // 8)]:
        out.append(f'<text x="{x(a):.1f}" y="{H - 6}" text-anchor="middle">{a}</text>')
    legende, u = [], (f" {unite}" if unite else "")
    for i, (label, pts) in enumerate(choisies):
        c = COULEURS[i]
        out.append(f'<polyline fill="none" stroke="{c}" stroke-width="1.6" points="' + " ".join(f"{x(a):.1f},{y(v):.1f}" for a, v in pts) + '"/>')
        out += [f'<circle cx="{x(a):.1f}" cy="{y(v):.1f}" r="2.6" fill="{c}"><title>{esc(label)} {a} : {esc(nombre(v))}{esc(u)}</title></circle>' for a, v in pts]
        legende.append(f'<span><i style="background:{c}"></i>{esc(label)}</span>')
    out.append("</svg>")
    u_lbl = f" · {esc(unite)}" if unite else ""
    return f'<figure class="chart-wrap"><figcaption class="legende">{"".join(legende)}{u_lbl}</figcaption>{"".join(out)}</figure>'


def _col_cle(p, avec_ecart=False):
    parts = [p.get(k) for k in ("nature", "reference", "titre", "document_type") if p.get(k)]
    if avec_ecart and p.get("millesime") is not None and p.get("annee") is not None:
        ecart = p["millesime"] - p["annee"]
        parts.append("N" if ecart == 0 else f"N{ecart:+d}")
    return tuple(parts) or ("valeur",)


def _table_points_liste(points, up):
    rows = []
    for p in sorted(points, key=lambda x: (x.get("annee") or 0, x.get("millesime") or 0, str(x.get("grandeur") or ""))):
        dim = " · ".join(str(p[k]) for k in ("nature", "reference", "titre", "document_type") if p.get(k))
        rows.append(
            f'<tr><th>{esc(p["annee"] if p.get("annee") is not None else "—")}</th>'
            f'<td>{esc(p.get("edition") or p.get("millesime") or "")}</td><td>{esc(dim)}</td>'
            f'<td class="num">{cellule_point(p, up)}</td><td>{esc(p.get("unite") or "")}</td></tr>')
    return ('<div class="table-wrap"><table class="serie"><thead><tr><th>Année</th><th>Édition</th>'
            '<th>Détail</th><th class="num">Valeur</th><th>Unité</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def _table_points_groupe(points, up):
    avec_annee = [p for p in points if p.get("annee") is not None]
    if not avec_annee:
        return _table_points_liste(points, up)
    avec_ecart = len({(p["annee"], _col_cle(p, False)) for p in avec_annee}) < len(avec_annee)
    par, autres, cols_ordre = defaultdict(dict), [], []
    for p in sorted(avec_annee, key=lambda x: (x["annee"], x.get("millesime") or 0)):
        k = _col_cle(p, avec_ecart)
        if k not in par[p["annee"]]:
            par[p["annee"]][k] = p
            if k not in cols_ordre:
                cols_ordre.append(k)
        else:
            autres.append(p)
    if len(cols_ordre) > 8:
        return _table_points_liste(points, up)
    cols = [(k, " · ".join(str(x) for x in k)) for k in cols_ordre]
    unites = {p.get("unite") for p in avec_annee if p.get("unite")}
    unite = next(iter(unites)) if len(unites) == 1 else ""
    head = "".join(f'<th class="num">{esc(lbl)}</th>' for _, lbl in cols)
    rows = "".join(f"<tr><th>{a}</th>" + "".join(
        f'<td class="num">{cellule_point(par[a][k], up) if k in par[a] else ""}</td>' for k, _ in cols
    ) + "</tr>" for a in sorted(par))
    tbl = f'<div class="table-wrap"><table class="serie"><thead><tr><th>Année</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
    if autres:
        tbl += '<p class="table-note">Autres points : ' + ", ".join(
            f"{p.get('annee')} ({p.get('edition') or p.get('millesime')}) {cellule_point(p, up)}"
            for p in autres[:20]) + (f" (+{len(autres) - 20})" if len(autres) > 20 else "") + "</p>"
    return graphique(par, cols, unite) + tbl


def _points_html(points, up):
    if not points:
        return '<p class="intro">Aucun point chiffré.</p>'
    groupes = defaultdict(list)
    for p in points:
        groupes[p.get("grandeur") or ""].append(p)
    if len(groupes) == 1:
        return _table_points_groupe(next(iter(groupes.values())), up)
    return "".join(f'<h3>{esc(g.replace("-", " ").capitalize() if g else "Points")}</h3>{_table_points_groupe(pts, up)}'
                   for g, pts in groupes.items())


def _val_ou_lien(val, index_cles, up):
    if isinstance(val, dict):
        cle, lbl = val.get("cle"), val.get("libelle") or val.get("intitule") or val.get("cle") or ""
        return lien_entite(index_cles[cle][0], cle, up, lbl) if cle and cle in index_cles else esc(lbl)
    if isinstance(val, str) and val in index_cles:
        s_nom, target = index_cles[val]
        return lien_entite(s_nom, val, up, libelle_entite(target))
    return esc(val)


def _historique_html(e, index_cles, up):
    items = [f'<li>{esc(h.get("intitule") or h.get("libelle") or "")} <span class="muted">{esc(plages(h.get("editions") or ()))}</span></li>'
             for h in (e.get("intitules") or e.get("libelles") or ())]
    items += [f'<li>Renommage ({esc(r.get("millesime"))}) : <span class="mono">{esc(r.get("de"))}</span> → <span class="mono">{esc(r.get("vers"))}</span></li>'
              for r in (e.get("renommages") or ())]
    for champ, label in (("renumerotations", "Renumérotation"), ("ruptures", "Rupture"),
                         ("fusions", "Fusion"), ("scissions", "Scission"),
                         ("changements_perimetre", "Changement de périmètre")):
        for r in e.get(champ) or ():
            srcs = r.get("source")
            srcs = srcs if isinstance(srcs, list) else ([srcs] if srcs else [])
            src_h = " ".join(f'<a class="mono" href="{href_source(s, up)}">{esc(s)}</a>' for s in srcs)
            items.append(f'<li>{label} ({esc(r.get("millesime"))}) : {esc(r.get("pourquoi") or r.get("description") or r.get("detail") or "")} {src_h}</li>')
    if e.get("fusion"):
        f = e["fusion"]
        items.append(f'<li>Fusionnée dans {_val_ou_lien(f.get("dans"), index_cles, up)} ({esc(f.get("millesime"))})</li>')
    items += [f'<li>Absorbe {_val_ou_lien(a.get("mission") or a.get("cle"), index_cles, up)} ({esc(a.get("millesime"))})</li>'
              for a in (e.get("absorbe") or ())]
    return f'<h2>Intitulés et historique</h2><ul class="refs">{"".join(items)}</ul>' if items else ""


def _etats_html(etats, index_cles, up):
    if not etats:
        return ""
    cols = [(k, lbl) for k, lbl in COLONNES_ETATS if any(st.get(k) for st in etats)][:7]
    rows = []
    for st in sorted(etats, key=lambda x: (x.get("millesime") or 0, x.get("edition") or "")):
        ed_lbl = st.get("edition") or str(st.get("millesime") or "")
        ed_h = f'<a href="{href_source(st["source"], up)}">{esc(ed_lbl)}</a>' if st.get("source") else esc(ed_lbl)
        tds = "".join(f"<td>{_val_ou_lien(st.get(k), index_cles, up) if st.get(k) is not None else ''}</td>" for k, _ in cols)
        rows.append(f"<tr><th>{ed_h}</th>{tds}</tr>")
    head = "".join(f"<th>{esc(lbl)}</th>" for _, lbl in cols)
    return ('<h2>Édition par édition</h2><div class="table-wrap"><table class="serie">'
            f'<thead><tr><th>Édition</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def _evaluations_html(evals, up):
    if not evals:
        return ""
    rows = []
    for ev in sorted(evals, key=lambda x: (x.get("millesime") or 0, str(x.get("numero") or ""))):
        src = ev.get("sources") or {}
        lbl = f"{ev.get('article') or ('Article ' + str(ev.get('numero') or ''))} — {ev.get('intitule') or ''}".strip(" —")
        art_h = f'<a href="{href_source(src["titre"], up)}">{esc(lbl)}</a>' if src.get("titre") else esc(lbl)
        passages = [f'<a href="{href_source(src[k], up)}">{nom}</a>'
                    for k, nom in (("dispositif", "Dispositif"), ("incidences_budgetaires", "Incidences")) if src.get(k)]
        passages += [f'<a href="{href_source(tid, up)}">Tableau {idx}</a>'
                     for idx, tid in enumerate(src.get("tableaux_incidences") or (), 1)]
        rows.append(f'<tr><th>{esc(ev.get("millesime"))}</th><td>{art_h}</td><td>{" · ".join(passages) or VIDE}</td></tr>')
    return ('<h2>Évaluations préalables</h2><div class="table-wrap"><table class="serie">'
            f'<thead><tr><th>Édition</th><th>Article</th><th>Passages</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def page_entite(serie_nom, e, d):
    up, index_cles, ed = "../../../", d["index_cles"], e.get("editions") or {}
    faits = [("Clé", f'<span class="mono">{esc(e["cle"])}</span>')]
    if e.get("numeros"):
        faits.append(("Numéros", esc(", ".join(f"{n['numero']} ({n['de']}–{n['a']})" for n in e["numeros"]))))
    if ed.get("presentes"):
        faits.append(("Éditions", esc(plages(ed["presentes"]))))
    absentes = ed.get("absentes") or [t["millesime"] for t in ed.get("trous") or () if "millesime" in t]
    if absentes:
        faits.append(("Absente", esc(plages(absentes))))
    faits += [(lbl, _val_ou_lien(e[k], index_cles, up)) for k, lbl in CHAMPS_META if e.get(k) not in (None, "")]
    dl = "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in faits)
    body = f"""<main class="entite">
  <p class="kicker"><a href="{up}s/index.html">Séries</a> · <a href="{up}s/{esc(serie_nom)}/index.html">{esc(titre_serie(serie_nom))}</a></p>
  <h1>{esc(libelle_entite(e))}</h1>
  <dl class="champs">{dl}</dl>
  {_historique_html(e, index_cles, up)}
  <h2>Chiffres</h2>
  {_points_html(e.get("points") or (), up)}
  {_evaluations_html(e.get("evaluations") or (), up)}
  {_etats_html(e.get("etats") or (), index_cles, up)}
  <p class="sources">Série <code>{esc(serie_nom)}</code> : <a href="{up}series/{esc(serie_nom)}/serie.json">serie.json</a> · <a href="{up}series/{esc(serie_nom)}/points.parquet">points.parquet</a></p>
</main>"""
    return _layout(libelle_entite(e), body, 3)


def page_serie(s):
    nom, meta, entites, up = s["nom"], s["meta"], s["entites"], "../../"
    rows = []
    for cle, e in sorted(entites.items(), key=lambda kv: (libelle_entite(kv[1]).lower(), kv[0])):
        ed = e.get("editions") or {}
        pres = ed.get("presentes") or ()
        prem = ed.get("premiere") or (min(pres) if pres else 0)
        n_pts = len(e.get("points") or ())
        rows.append(f'<tr><td class="mono">{lien_entite(nom, cle, up, cle)}</td><td>{lien_entite(nom, cle, up, libelle_entite(e))}</td>'
                    f'<td data-s="{prem}">{esc(plages(pres))}</td><td class="num" data-s="{n_pts}">{n_pts}</td></tr>')
    mil = [e["millesime"] for e in meta.get("editions") or () if e.get("millesime")]
    periode = f" · {plages(mil)}" if mil else ""
    body = f"""<main class="data">
  <p class="kicker"><a href="../index.html">Séries</a> · <span class="mono">{esc(nom)}</span></p>
  <h1>{esc(titre_serie(nom))} : {len(rows)} entités</h1>
  <p class="intro">{esc(meta.get("description") or "")}</p>
  <p class="meta-row"><span>{len(rows)} entités{esc(periode)}</span>
    <a href="{up}series/{esc(nom)}/serie.json">serie.json</a>
    <a href="{up}series/{esc(nom)}/points.parquet">points.parquet</a></p>
  <input type="search" id="filter" placeholder="Filtrer : clé, intitulé…" aria-label="Filtrer les entités">
  <div class="table-wrap"><table id="data"><thead><tr><th data-k="t">Clé</th><th data-k="t">Intitulé</th>
  <th data-k="n">Éditions</th><th data-k="n" class="num">Points</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
</main>
<script src="../../assets/donnees.js"></script>"""
    return _layout(titre_serie(nom), body, 2)


def _cartes_series(series, prefixe=""):
    out = []
    for nom, s in series.items():
        mil = [e["millesime"] for e in s["meta"].get("editions") or () if e.get("millesime")]
        per = f" · {plages(mil)}" if mil else ""
        desc = _premier_phrase(s["meta"].get("description") or "")
        out.append(f'<li><a href="{prefixe}{esc(nom)}/index.html"><strong>{esc(titre_serie(nom))}</strong></a><br>'
                   f'<span>{len(s["entites"])} entités{esc(per)} — {esc(desc)}</span></li>')
    return "".join(out)


def page_index_series(series):
    body = f"""<main class="home">
  <p class="kicker"><a href="../index.html">Accueil</a></p>
  <h1>Séries temporelles ({len(series)})</h1>
  <p class="intro">Chaque série suit des entités d'une édition à l'autre ; chaque chiffre renvoie au passage du document source.</p>
  <ul class="doc-list">{_cartes_series(series)}</ul>
</main>"""
    return _layout("Séries", body, 1)


def collections(root):
    cat = json.load(open(os.path.join(root, "catalogue.json")))["documents"]
    par = defaultdict(list)
    for e in cat:
        p = os.path.join(root, "corpus", e["collection"], e["id"], "document.json")
        par[e["collection"]].append((e, json.load(open(p)) if os.path.exists(p) else None))
    for v in par.values():
        v.sort(key=lambda x: x[0].get("millesime") or 0)
    return dict(sorted(par.items()))


def page_collection(nom, docs):
    up = "../" * (nom.count("/") + 2)
    mil = [e["millesime"] for e, _ in docs if e.get("millesime")]
    manquants = sorted(set(range(min(mil), max(mil) + 1)) - set(mil)) if mil else []
    titres = [e["titre"] for e, _ in docs]
    titre = max(set(titres), key=titres.count)
    rows, statuts = [], defaultdict(int)
    for e, meta in docs:
        lien = f'<a href="{up}d/{esc(e["id"])}/index.html">{esc(e["titre"])}</a>'
        if not meta:
            rows.append(f'<tr><th>{esc(e.get("millesime"))}</th><td>{lien}</td><td colspan="3">non construit</td></tr>')
            continue
        st = meta["verification"]["statut"]
        statuts[st] += 1
        prec = ", ".join(f'<a class="mono" href="{up}d/{esc(l["cible"])}/index.html">{esc(l["cible"])}</a>'
                         for l in meta.get("liens", []) if l.get("type") == "edition-precedente")
        rows.append(f'<tr><th>{esc(e.get("millesime"))}</th><td>{lien}<br><span class="muted">{esc(meta.get("sous_titre") or "")}</span></td>'
                    f'<td><span class="badge badge-{esc(st)}">{esc(STATUTS.get(st, st))}</span></td>'
                    f'<td class="num">{meta["provenance"]["pages"]}</td><td>{prec}</td></tr>')
    resume = ", ".join(f"{n} {STATUTS.get(s, s).lower()}" for s, n in sorted(statuts.items()))
    periode = (f"{min(mil)} à {max(mil)}" if mil else "") + (f" (manquent : {plages(manquants)})" if manquants else "")
    body = f"""<main class="entite">
  <p class="kicker"><a href="{up}index.html">Collections</a> · <span class="mono">{esc(nom)}</span></p>
  <h1>{esc(titre)}</h1>
  <p class="meta-row"><span>{len(docs)} éditions</span><span>{esc(periode)}</span><span>{esc(resume)}</span></p>
  <div class="table-wrap"><table class="serie"><thead><tr><th>Millésime</th><th>Document</th><th>Statut</th>
  <th class="num">Pages</th><th>Édition précédente</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
  <p class="sources">Tiré de <code>catalogue.json</code> et des <code>liens</code> de chaque <code>document.json</code>.</p>
</main>"""
    return _layout(titre, body, nom.count("/") + 2)


def _ecrire(dist, chem, content):
    d = os.path.join(dist, chem)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "index.html"), "w") as f:
        f.write(content)


def build(dist, root, d=None):
    """Écrit toutes les pages des séries et des collections ; rend le bloc d'accueil qui y mène."""
    d = d or charger(root)
    series, n_ent = d["series"], 0
    _ecrire(dist, "s", page_index_series(series))
    for nom, s in series.items():
        _ecrire(dist, f"s/{nom}", page_serie(s))
        for e in s["entites"].values():
            _ecrire(dist, f"s/{nom}/{slug_cle(e['cle'])}", page_entite(nom, e, d))
            n_ent += 1
    cols = collections(root)
    for nom, docs in cols.items():
        _ecrire(dist, f"c/{nom}", page_collection(nom, docs))
    print(f"site : {len(series)} séries ({n_ent} entités), {len(cols)} collections")
    cartes_col = []
    for nom, docs in cols.items():
        titres = [e["titre"] for e, _ in docs]
        mil = [e["millesime"] for e, _ in docs if e.get("millesime")]
        per = f" · {min(mil)} à {max(mil)}" if mil else ""
        cartes_col.append(f'<li><a href="c/{esc(nom)}/index.html"><strong>{esc(max(set(titres), key=titres.count))}</strong></a><br>'
                          f'<span>{len(docs)} éditions{esc(per)} · <span class="mono">{esc(nom)}</span></span></li>')
    return f"""  <h2>Collections</h2>
  <ul class="doc-list">{"".join(cartes_col)}</ul>
  <h2><a href="s/index.html">Séries</a></h2>
  <ul class="doc-list">{_cartes_series(series, "s/")}</ul>"""


def liens_fiches(d, doc_id, up="../../"):
    """Bloc d'un document → liens vers les entités de séries qui le citent comme source."""
    out, prefixe, index_cles = {}, doc_id + "#", d["index_cles"]
    for src, items in d["par_source"].items():
        if not src.startswith(prefixe):
            continue
        liens = []
        for nom, e, st in items:
            liens.append(lien_entite(nom, e["cle"], up, f"{titre_serie(nom)} : {e['cle']}"))
            for champ in ("mission", "impot"):
                ref = st.get(champ)
                cle = ref.get("cle") if isinstance(ref, dict) else ref
                if cle and cle in index_cles:
                    s_nom, target = index_cles[cle]
                    liens.append(f"{champ} " + lien_entite(s_nom, cle, up, libelle_entite(target)))
        if liens:
            out[src[len(prefixe):]] = f'<p class="fiche-liens">{" · ".join(liens)}</p>'
    for src, items in d["evals_par_source"].items():
        if not src.startswith(prefixe):
            continue
        liens = [lien_entite(nom, e["cle"], up, e["cle"].partition(":")[2] or e["cle"])
                 for nom, e in sorted(items, key=lambda x: x[1]["cle"])]
        if liens:
            out[src[len(prefixe):]] = f'<p class="fiche-liens">Entités liées : {", ".join(liens)}</p>'
    return out
