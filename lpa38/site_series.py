"""Pages du site tirées des séries (`series/`) et du catalogue : accueil des séries, une page par
série et une par collection. Les entités n'ont qu'un modèle (`s/entite.html`), dessiné dans le
navigateur par `assets/entite.js`. Découverte dynamique depuis `series/*/serie.json`."""

import json
import os
import re
from collections import defaultdict

from .site_commun import STATUTS, esc, layout as _layout, verifier_liens

SERIES = "series"
MODELE = "s/entite.html"  # le modèle des pages d'entité (`page_modele`)
TITRES_SERIES = {
    "credits-budgetaires": "Crédits budgétaires",
    "depenses-fiscales": "Dépenses fiscales",
    "depenses-fiscales-par-fiabilite": "Dépenses fiscales par fiabilité",
    "depenses-fiscales-par-impot": "Dépenses fiscales par impôt",
    "depenses-fiscales-par-mission": "Dépenses fiscales par mission",
    "depenses-fiscales-plus-couteuses": "Dépenses fiscales les plus coûteuses",
    "emplois": "Emplois",
    "exonerations-sociales": "Exonérations sociales",
    "indicateurs-performance": "Indicateurs de performance",
    "recettes-fiscales": "Recettes fiscales",
    "recettes-sociales": "Recettes sociales affectées",
}


def titre_serie(nom):
    return TITRES_SERIES.get(nom) or nom.replace("-", " ").capitalize()


def libelle_entite(e):
    return e.get("intitule_courant") or e.get("libelle_courant") or e["cle"]


def slug_cle(cle):
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", cle).strip("-") or "entite"


def lien_entite(serie, cle, up, texte=None):
    return f'<a href="{up}s/{esc(serie)}/{slug_cle(cle)}/index.html">{esc(texte if texte is not None else cle)}</a>'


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


def plages(annees):
    annees = sorted({int(a) for a in annees if a is not None})
    out, debut = [], None
    for i, a in enumerate(annees):
        debut = a if debut is None else debut
        if i + 1 == len(annees) or annees[i + 1] != a + 1:
            out.append(str(debut) if debut == a else f"{debut}–{a}")
            debut = None
    return ", ".join(out)


def _premier_phrase(txt, max_len=200):
    txt = " ".join((txt or "").split())
    m = re.match(r"^(.+?[.!?])(?:\s|$)", txt)
    res = m.group(1) if m else txt
    return res if len(res) <= max_len else res[:max_len - 1] + "…"


def page_modele(series):
    """Le modèle des pages d'entité : `s/entite.html`, servi par le Worker (et `lpa38 servir`) à chaque
    adresse `s/<serie>/<slug>/` ; `assets/entite.js` y lit l'entité dans `series/` et la dessine."""
    titres = {nom: titre_serie(nom) for nom in series}
    prefixes = defaultdict(list)
    for nom, s in series.items():
        for cle in s["entites"]:
            pref = prefixes[cle.partition(":")[0]]
            if nom not in pref:
                pref.append(nom)
    up = "../../../"
    body = f"""<main class="entite" id="entite">
  <p class="kicker"><a href="{up}s/index.html">Séries</a> · <a href="../index.html">Série</a></p>
  <h1>Entité de série</h1>
  <p class="intro">Cette page lit l'entité dans <code>series/&lt;serie&gt;/entites/&lt;clé&gt;.json</code> et la dessine avec JavaScript.
  Sans JavaScript, la <a href="../index.html">page de la série</a> mène à ses données (<code>serie.json</code>, <code>points.parquet</code>) et <a href="{up}llms.txt">llms.txt</a> décrit comment les lire.</p>
</main>
<script>window.SERIES = {json.dumps(titres, ensure_ascii=False)}; window.PREFIXES = {json.dumps(prefixes)};</script>
<script src="{up}assets/entite.js"></script>"""
    return _layout("Entité de série", body, 3)


def pages_entites(series):
    """Les adresses servies par le modèle : une par entité, `s/<serie>/<slug>/index.html`."""
    return {f"s/{nom}/{slug_cle(cle)}/index.html" for nom, s in series.items() for cle in s["entites"]}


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
        meta = json.load(open(p)) if os.path.exists(p) else None
        st = meta and meta.get("verification", {}).get("statut")
        if st and st != "brut":
            par[e["collection"]].append((e, meta))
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
    with open(os.path.join(dist, MODELE), "w") as f:
        f.write(page_modele(series))
    for nom, s in series.items():
        _ecrire(dist, f"s/{nom}", page_serie(s))
        n_ent += len(s["entites"])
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
