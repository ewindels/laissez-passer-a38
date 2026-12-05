"""Pages du site tirées des séries (`series/`) et du catalogue : une par dépense fiscale, mission,
impôt et collection, et leurs index. Aucune donnée nouvelle : tout vient des fichiers recalculés."""

import html
import json
import os
import re
from collections import defaultdict

from .site_commun import STATUTS, esc, layout as _layout

SERIES = "series"
EN_ATTENTE = '<span class="vide">—</span>'


# --- Lecture -------------------------------------------------------------------------------------

def _entites(s, serie):
    """{clé: ligne d'`entites.jsonl`} d'une série ; ses `points`, `etats` et `evaluations` reprennent leur `cle`."""
    p = os.path.join(s, serie, "entites.jsonl")
    d = {}
    for l in (open(p) if os.path.exists(p) else ()):
        e = json.loads(l)
        for k in ("points", "etats", "evaluations"):
            if k in e:
                e[k] = [{"cle": e["cle"], **x} for x in e[k]]
        d[e["cle"]] = e
    return d


def charger(root):
    """Les séries utiles au site, indexées par clé."""
    s = os.path.join(root, SERIES)
    d = {}
    df = _entites(s, "depenses-fiscales")
    d["mesures"] = {c: {k: v for k, v in m.items() if k not in ("points", "etats", "evaluations")} for c, m in df.items()}
    d["etats"] = {c: m["etats"] for c, m in df.items()}
    d["points"] = {c: m["points"] for c, m in df.items()}
    d["evaluations"] = {c: m["evaluations"] for c, m in df.items()}
    d["evaluations_par_source"] = defaultdict(list)
    for evs in d["evaluations"].values():
        for ev in evs:
            titre_src = (ev.get("sources") or {}).get("titre")
            if titre_src:
                d["evaluations_par_source"][titre_src].append(ev)
    d["couteuses"] = {c: e["points"] for c, e in _entites(s, "depenses-fiscales-plus-couteuses").items()}
    for nom, serie in (("missions", "depenses-fiscales-par-mission"), ("impots", "depenses-fiscales-par-impot")):
        ents = _entites(s, serie)
        d["points_" + nom] = {c: e.pop("points") for c, e in ents.items()}
        d[nom] = ents
    d["pages"] = set(d["mesures"]) | set(d["missions"]) | set(d["impots"])
    # Par source de fiche (le bloc titre), pour les liens inverses depuis le document.
    d["par_source"] = {e["source"]: e for es in d["etats"].values() for e in es}
    # Les mesures de chaque mission et de chaque impôt, par leur état édition par édition.
    d["df_de"] = defaultdict(lambda: defaultdict(set))
    for cle, es in d["etats"].items():
        for e in es:
            for champ in ("mission", "impot"):
                if e.get(champ) and e[champ].get("cle"):
                    d["df_de"][e[champ]["cle"]][cle].add(e["millesime"])
    return d


# --- Adresses ------------------------------------------------------------------------------------

DOSSIER = {"df": "df", "mission": "mission", "impot": "impot"}


def chemin(cle):
    """`df:110256` → `df/110256` ; `impot:impot-sur-le-revenu/dont-credit-d-impot` garde son `/`."""
    type_, _, reste = cle.partition(":")
    return f"{DOSSIER[type_]}/{reste}"


def lien_cle(cle, up, texte=None):
    return f'<a href="{up}{chemin(cle)}/index.html">{esc(texte if texte is not None else cle)}</a>'


def href_source(src, up):
    doc, _, bloc = src.partition("#")
    return f"{up}d/{doc}/index.html" + (f"#{bloc}" if bloc else "")


def liens_sources(src, up):
    srcs = src if isinstance(src, list) else [src] if src else []
    return " ".join(f'<a class="mono" href="{href_source(s, up)}">{esc(s)}</a>' for s in srcs)


def _profondeur(chem):
    return chem.count("/") + 1


# --- Mise en forme -------------------------------------------------------------------------------

def nombre(v):
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.1f}".replace(",", " ").replace(".", ",")
    return f"{int(v):,}".replace(",", " ")


def valeur(p):
    """Le chiffre lu, ou le signe imprimé (« ε », « nc », « - »)."""
    if p.get("etat") == "chiffre" and p.get("valeur") is not None:
        return nombre(p["valeur"])
    return p.get("brut") or ""


def cellule_point(p, up, extra=""):
    if not p.get("source"):  # « absent » : la fiche n'imprime pas le champ
        return f'<span class="vide" title="PLF {p["millesime"]} : non imprimé">{esc(valeur(p) or "—")}</span>'
    titre = f"PLF {p['millesime']}, {p['source'].partition('#')[2]}"
    if p.get("numero") and p.get("cle", "").startswith("df:") and p["numero"] != p["cle"][3:]:
        titre += f", fiche {p['numero']}"
    if p.get("perimetre") == "modalite-calcul":
        titre += ", modalité de calcul"
    for k in ("rappel", "commentaire"):
        if p.get(k):
            titre += f" ; {p[k]}"
    cls = f"etat-{p['etat']}" if p.get("etat") != "chiffre" else ""
    return (f'<a class="{cls}" href="{href_source(p["source"], up)}" title="{esc(titre)}">'
            f"{esc(valeur(p))}{extra}</a>")


def plages(annees):
    """[2009, 2010, 2011, 2014] → « 2009–2011, 2014 »."""
    annees = sorted(set(annees))
    out, debut = [], None
    for i, a in enumerate(annees):
        if debut is None:
            debut = a
        if i + 1 == len(annees) or annees[i + 1] != a + 1:
            out.append(str(debut) if debut == a else f"{debut}–{a}")
            debut = None
    return ", ".join(out)


def _fin(f):
    if not f:
        return ""
    if f.get("annee"):
        return str(f["annee"])
    if f.get("bornee") is False:
        return "non bornée"
    return f.get("brut") or ""


FIABILITE = {"tres-bonne": "très bonne", "bonne": "bonne", "ordre-de-grandeur": "ordre de grandeur"}


# --- Coût prévu, révisé, constaté ------------------------------------------------------------------

# Une année reçoit jusqu'à trois points de coût : l'écart entre millésime et année dit lequel.
ROLES = [(0, "prevision", "Prévu", "PLF de l'année"), (1, "prevision", "Révisé", "PLF suivant"),
         (2, "realisation", "Constaté", "PLF N+2")]


def _par_role(points):
    par = defaultdict(dict)
    autres = []
    for p in points:
        cle = (p["millesime"] - p["annee"], p["nature"])
        if cle in {(o, n) for o, n, _, _ in ROLES} and cle not in par[p["annee"]]:
            par[p["annee"]][cle] = p
        else:
            autres.append(p)
    return par, autres


def table_cout(points, up, note=""):
    """Le coût par année, en trois colonnes ; chaque chiffre renvoie à son tableau."""
    if not points:
        return '<p class="intro">Aucun chiffrage.</p>'
    par, autres = _par_role(points)
    head = "".join(f'<th class="num" title="{esc(t)}">{esc(l)}</th>' for _, _, l, t in ROLES)
    rows = []
    for a in sorted(par):
        cells = "".join(f'<td class="num">{cellule_point(par[a][(o, n)], up) if (o, n) in par[a] else ""}</td>'
                        for o, n, _, _ in ROLES)
        rows.append(f"<tr><th>{a}</th>{cells}</tr>")
    html = (f'<div class="table-wrap"><table class="serie"><thead><tr><th>Année</th>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')
    if autres:
        html += ('<p class="table-note">Autres points : ' + ", ".join(
            f"{p['annee']} ({p['nature'] or 'nature non lue'}, PLF {p['millesime']}) {cellule_point(p, up)}"
            for p in autres) + "</p>")
    if note:
        html += f'<p class="table-note">{note}</p>'
    return graphique(par) + html


COULEURS = {"Prévu": "var(--accent)", "Révisé": "var(--warn)", "Constaté": "var(--ok)"}


def graphique(par, series=None):
    """Courbes en SVG inline : une par rôle (prévu, révisé, constaté), sans bibliothèque."""
    series = series or [(l, (o, n)) for o, n, l, _ in ROLES]
    pts = {l: [(a, par[a][k]["valeur"]) for a in sorted(par) if k in par[a]
               and par[a][k].get("etat") == "chiffre" and par[a][k].get("valeur") is not None]
           for l, k in series}
    annees = sorted({a for v in pts.values() for a, _ in v})
    if len(annees) < 2:
        return ""
    vmax = max(v for s in pts.values() for _, v in s) or 1
    W, H, g, b, h = 640, 200, 44, 22, 8
    x = lambda a: g + (a - annees[0]) * (W - g - 10) / (annees[-1] - annees[0])
    y = lambda v: H - b - v * (H - b - h) / vmax
    out = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Coût par année, en M€">']
    for f in (0, .5, 1):
        v = vmax * f
        out.append(f'<line x1="{g}" x2="{W - 10}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grille"/>'
                   f'<text x="{g - 4}" y="{y(v) + 4:.1f}" text-anchor="end">{esc(nombre(round(v)))}</text>')
    pas = max(1, (len(annees) + 7) // 8)
    for a in annees[::pas]:
        out.append(f'<text x="{x(a):.1f}" y="{H - 6}" text-anchor="middle">{a}</text>')
    legende = []
    for l, _ in series:
        s = pts[l]
        if not s:
            continue
        c = COULEURS.get(l, "var(--accent)")
        if len(s) > 1:
            out.append(f'<polyline fill="none" stroke="{c}" stroke-width="1.6" points="'
                       + " ".join(f"{x(a):.1f},{y(v):.1f}" for a, v in s) + '"/>')
        out += [f'<circle cx="{x(a):.1f}" cy="{y(v):.1f}" r="2.6" fill="{c}"><title>{l} {a} : {esc(nombre(v))} M€'
                f'</title></circle>' for a, v in s]
        legende.append(f'<span><i style="background:{c}"></i>{esc(l)}</span>')
    out.append("</svg>")
    return f'<figure class="chart-wrap"><figcaption class="legende">{"".join(legende)} · M€</figcaption>{"".join(out)}</figure>'


# --- Dépense fiscale -----------------------------------------------------------------------------

def _numero_vers_cle(mesures):
    """(numéro, millésime) → clé de la mesure qui porte ce numéro cette année-là (ou la plus proche)."""
    par = defaultdict(list)
    for m in mesures.values():
        for n in m["numeros"]:
            par[n["numero"]].append((n["de"], n["a"], m["cle"]))

    def trouve(numero, millesime=None):
        c = par.get(numero)
        if not c:
            return None
        if millesime is None:
            return c[-1][2]
        return min(c, key=lambda t: 0 if t[0] <= millesime <= t[1] else min(abs(millesime - t[0]), abs(millesime - t[1])))[2]
    return trouve


def _numero(n, millesime, trouve, up):
    cle = trouve(n, millesime)
    return lien_cle(cle, up, n) if cle else esc(n)


def page_df(m, d, trouve):
    cle = m["cle"]
    up = "../" * _profondeur(chemin(cle))
    etats = sorted(d["etats"].get(cle, []), key=lambda e: e["millesime"])
    points = d["points"].get(cle, [])
    couts = [p for p in points if p["grandeur"] == "cout"]
    benef = sorted((p for p in points if p["grandeur"] == "beneficiaires"), key=lambda p: p["millesime"])
    numero = m["numeros"][-1]["numero"]

    num = "".join(f"<li><span class=\"df-num\">{esc(n['numero'])}</span> {plages(range(n['de'], n['a'] + 1))}</li>"
                  for n in m["numeros"])
    ed = m["editions"]
    trous = ", ".join(f"{t['millesime']}" + (" (déclassée)" if t.get("declassee") else "") for t in ed["trous"])
    faits = [("Clé", f'<span class="mono">{esc(cle)}</span>'), ("Numéros", f'<ul class="plat">{num}</ul>'),
             ("Anciens numéros", ", ".join(esc(n) for n in m["anciens_numeros"]) or EN_ATTENTE),
             ("Rubrique", esc(m["rubrique"])), ("Éditions", f"PLF {plages(ed['presentes'])}"),
             ("Absente", trous or EN_ATTENTE)]
    if m.get("modalite_calcul"):
        faits.append(("Modalité de calcul", f"PLF {plages(m['modalite_calcul'])} : fiche de l'annexe des modalités "
                      "de calcul de l'impôt, hors des totaux des dépenses fiscales"))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in faits)

    intit = "".join(f"<li>{esc(i['intitule'])} <span class=\"muted\">PLF {plages(i['editions'])}</span></li>"
                    for i in m["intitules"])

    # État de la fiche, édition par édition.
    lignes = []
    for e in etats:
        imp = e.get("impot") or {}
        mis = e.get("mission") or {}
        imp_h = lien_cle(imp["cle"], up, imp["libelle"]) if imp.get("cle") in d["pages"] else esc(imp.get("libelle"))
        mis_h = lien_cle(mis["cle"], up, mis["libelle"]) if mis.get("cle") in d["pages"] else esc(mis.get("libelle"))
        if mis.get("programme"):
            mis_h += f' <span class="muted" title="{esc(mis.get("intitule_programme"))}">{esc(mis["programme"])}</span>'
        refs = "; ".join(f'<span title="{esc(r.get("texte"))}">{esc(r.get("article") or r.get("texte"))}</span>'
                         for r in e.get("references") or [])
        perim = ' <span class="muted">(modalité)</span>' if e.get("perimetre") == "modalite-calcul" else ""
        lignes.append(
            f'<tr><th><a href="{href_source(e["source"], up)}">PLF {e["millesime"]}</a>{perim}</th>'
            f'<td class="mono">{esc(e["numero"])}</td><td>{imp_h}</td><td>{mis_h}</td>'
            f'<td>{esc(FIABILITE.get(e.get("fiabilite"), e.get("fiabilite") or ""))}</td>'
            f'<td class="num">{esc(e.get("creation") or "")}</td><td class="num">{esc(e.get("derniere_modification") or "")}</td>'
            f'<td>{esc(_fin(e.get("fin_fait_generateur")))}</td><td>{esc(_fin(e.get("fin_incidence_budgetaire")))}</td>'
            f"<td>{refs}</td></tr>")
    etat_html = (f'<div class="table-wrap"><table class="serie"><thead><tr><th>Édition</th><th>Numéro</th><th>Impôt</th>'
                 f'<th>Mission</th><th>Fiabilité</th><th class="num">Création</th><th class="num">Dernière modif.</th>'
                 f'<th>Fin du fait générateur</th><th>Fin de l\'incidence budgétaire</th><th>Références</th></tr></thead>'
                 f'<tbody>{"".join(lignes)}</tbody></table></div>')

    # Bénéficiaires : un point par édition.
    b_rows = "".join(
        f'<tr><th>{p["annee"] or EN_ATTENTE}</th><td class="num">{cellule_point(p, up)}</td>'
        f'<td>{esc(p.get("unite") or "")}</td><td>PLF {p["millesime"]}</td></tr>' for p in benef)
    b_html = (f'<div class="table-wrap"><table class="serie"><thead><tr><th>Année</th><th class="num">Nombre</th>'
              f'<th>Catégorie</th><th>Édition</th></tr></thead><tbody>{b_rows}</tbody></table></div>') if benef else ""

    # Référentiel : renumérotations, ruptures, fusions, scissions.
    ref = []
    for r in m.get("renumerotations", []):
        ref.append(f'<li>Renumérotation au PLF {r["millesime"]} : {_numero(r["ancien"], r["millesime"] - 1, trouve, up)} → '
                   f'{_numero(r["nouveau"], r["millesime"], trouve, up)}. {esc(r.get("pourquoi"))} {liens_sources(r.get("source"), up)}</li>')
    for r in m.get("ruptures", []):
        qui = "la règle" if r.get("origine") == "regle" else "le référentiel"
        ref.append(f'<li>Rupture au PLF {r["millesime"]} (numéro {esc(r["numero"])}, par {qui}) : '
                   f'{esc(r.get("pourquoi"))} {liens_sources(r.get("source"), up)}</li>')
    for r in m.get("fusions", []):
        ref.append(f'<li>Fusion au PLF {r["millesime"]} : {_numero(r["absorbee"], r["millesime"] - 1, trouve, up)} '
                   f'fusionnée dans {_numero(r["dans"], r["millesime"], trouve, up)}. {esc(r.get("pourquoi"))} '
                   f'{liens_sources(r.get("source"), up)}</li>')
    for r in m.get("scissions", []):
        nouv = ", ".join(_numero(n, r["millesime"], trouve, up) for n in r["nouveaux"])
        ref.append(f'<li>Scission au PLF {r["millesime"]} : {_numero(r["numero"], r["millesime"], trouve, up)} → {nouv}. '
                   f'{esc(r.get("pourquoi"))} {liens_sources(r.get("source"), up)}</li>')
    ref_html = f'<h2>Identité de la mesure</h2><ul class="refs">{"".join(ref)}</ul>' if ref else ""

    rangs = sorted(d["couteuses"].get(cle, []), key=lambda p: p["millesime"])
    rang_html = ""
    if rangs:
        rang_html = ('<h2>Parmi les plus coûteuses</h2><p>' + " · ".join(
            f'PLF {p["millesime"]} : rang {p["rang"]}, {cellule_point(p, up)} M€' for p in rangs) + "</p>")

    evals = sorted(d["evaluations"].get(cle, []),
                   key=lambda ev: (ev["millesime"], int(re.match(r"\d+", str(ev["numero"])).group()), str(ev["numero"])))
    eval_html = ""
    if evals:
        e_rows = []
        for ev in evals:
            src = ev.get("sources") or {}
            art_label = f"{ev.get('article') or ('Article ' + str(ev['numero']))} — {ev.get('intitule') or ''}".strip(" —")
            art_h = f'<a href="{href_source(src["titre"], up)}">{esc(art_label)}</a>' if src.get("titre") else esc(art_label)
            passages = []
            if src.get("dispositif"):
                passages.append(f'<a href="{href_source(src["dispositif"], up)}">Dispositif</a>')
            if src.get("incidences_budgetaires"):
                passages.append(f'<a href="{href_source(src["incidences_budgetaires"], up)}">4.2.1 Incidences</a>')
            tabs = src.get("tableaux_incidences") or []
            for idx, tid in enumerate(tabs, 1):
                lbl = f"Tableau {idx}" if len(tabs) > 1 else "Tableau 4.2.1"
                passages.append(f'<a href="{href_source(tid, up)}">{lbl}</a>')
            motifs_h = []
            for mo in ev.get("motifs") or []:
                lbl = mo["entite"] if mo.get("type") == "reference" else f'n° {mo.get("numero")}'
                if mo.get("zones"):
                    lbl += f' ({", ".join(mo["zones"])})'
                elif mo.get("section"):
                    lbl += f' ({mo["section"]})'
                msrc = mo.get("source")
                motifs_h.append(f'<a class="mono" href="{href_source(msrc, up)}">{esc(lbl)}</a>' if msrc else f'<span class="mono">{esc(lbl)}</span>')
            e_rows.append(
                f'<tr><th>PLF {ev["millesime"]}</th><td>{art_h}</td>'
                f'<td>{" · ".join(passages) or EN_ATTENTE}</td>'
                f'<td>{", ".join(motifs_h)}</td></tr>')
        eval_html = (
            '<h2>Évaluations préalables</h2>'
            '<p class="intro">Articles du projet de loi de finances (PLF 2010–2027) reliés par référence juridique '
            'ou numéro de dépense fiscale (<code>evaluations</code>, dans <code>series/depenses-fiscales/entites.jsonl</code>).</p>'
            '<div class="table-wrap"><table class="serie"><thead><tr><th>Édition</th><th>Article</th>'
            f'<th>Passages</th><th>Lien</th></tr></thead><tbody>{"".join(e_rows)}</tbody></table></div>')

    body = f"""
<main class="entite">
  <p class="kicker"><a href="{up}df/index.html">Dépenses fiscales</a> · <span class="df-num">{esc(numero)}</span></p>
  <h1>{esc(m["intitule_courant"])}</h1>
  <dl class="champs">{dl}</dl>
  <h2>Intitulés successifs</h2>
  <ul class="refs">{intit}</ul>
  <h2>Coût</h2>
  <p class="intro">En millions d'euros. Chaque année est chiffrée trois fois : prévue au PLF de l'année, révisée au PLF
  suivant, constatée deux ans après. Chaque chiffre renvoie au tableau de la fiche dans son document.</p>
  {table_cout(couts, up)}
  <h2>Bénéficiaires</h2>
  {b_html or '<p class="intro">Aucun nombre.</p>'}
  {eval_html}
  <h2>La fiche, édition par édition</h2>
  {etat_html}
  {ref_html}
  {rang_html}
  <p class="sources">Série <code>depenses-fiscales</code> : <code>series/depenses-fiscales/</code>, recalculée par <code>lpa38 series</code>.</p>
</main>"""
    return _layout(f"{numero} – {m['intitule_courant']}", body, _profondeur(chemin(cle)))


# --- Mission et impôt ----------------------------------------------------------------------------

def _liste_df(d, cle, up):
    df = d["df_de"].get(cle, {})
    if not df:
        return '<p class="intro">Aucune fiche rattachée.</p>'
    rows = []
    for c in sorted(df, key=lambda c: d["mesures"][c]["numeros"][-1]["numero"] if c in d["mesures"] else c):
        m = d["mesures"].get(c)
        n = m["numeros"][-1]["numero"] if m else c[3:]
        rows.append(f'<tr><td class="mono">{lien_cle(c, up, n)}</td><td>{esc(m["intitule_courant"] if m else "")}</td>'
                    f"<td>{plages(df[c])}</td></tr>")
    return (f'<p class="intro">{len(df)} mesures rattachées par leurs fiches, édition par édition.</p>'
            f'<input type="search" id="filter" placeholder="Filtrer : numéro, intitulé…" aria-label="Filtrer les mesures">'
            f'<div class="table-wrap"><table id="data"><thead><tr><th data-k="t">Numéro</th><th data-k="t">Intitulé</th>'
            f'<th data-k="t">Éditions rattachées</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
            f'<script src="{up}assets/donnees.js"></script>')


def _libelles(e, up, entites):
    lis = "".join(f"<li>{esc(l['libelle'])} <span class=\"muted\">PLF {plages(l['editions'])}</span></li>"
                  for l in e["libelles"])
    ren = "".join(f"<li>Renommage au PLF {r['millesime']} : <span class=\"mono\">{esc(r['de'])}</span> → "
                  f"<span class=\"mono\">{esc(r['vers'])}</span></li>" for r in e.get("renommages", []))
    fus = ""
    if e.get("fusion"):
        f = e["fusion"]
        texte = entites[f["dans"]]["libelle_courant"] if f["dans"] in entites else f["dans"]
        fus = f"<li>Fusionnée dans {lien_cle(f['dans'], up, texte)} au PLF {f['millesime']}</li>"
    for a in e.get("absorbe") or []:
        c = a["mission"]
        texte = entites[c]["libelle_courant"] if c in entites else c
        fus += f"<li>Absorbe {lien_cle(c, up, texte)} au PLF {a['millesime']}</li>"
    return f'<ul class="refs">{lis}{ren}{fus}</ul>'


GRANDEURS_MISSION = [
    (("cout", "prevision", 0), "Coût prévu (PLF de l'année)"),
    (("cout", "prevision", 2), "Prévision rappelée (PLF N+2)"),
    (("cout", "realisation", 2), "Coût exécuté (PLF N+2)"),
    (("nombre", None, 0), "Nombre de mesures"),
    (("credits-paiement", "prevision", 0), "Crédits de paiement"),
    (("ratio", None, 0), "Ratio dépenses fiscales / CP"),
    (("ecart-evolution-spontanee", None, 2), "Écart : évolution spontanée"),
    (("ecart-changement-methode", None, 2), "Écart : changement de méthode"),
]


def _table_mission(points, up):
    par = defaultdict(dict)
    for p in points:
        k = (p["grandeur"], p["nature"], p["millesime"] - p["annee"])
        par[p["annee"]].setdefault(k, p)
    cols = [(k, l) for k, l in GRANDEURS_MISSION if any(k in v for v in par.values())]
    autres = [p for p in points if (p["grandeur"], p["nature"], p["millesime"] - p["annee"])
              not in {k for k, _ in GRANDEURS_MISSION}]
    if not par:
        return '<p class="intro">Aucun chiffre.</p>'
    unite = {k: next(p["unite"] for p in points if (p["grandeur"], p["nature"], p["millesime"] - p["annee"]) == k)
             for k, _ in cols}
    head = "".join(f'<th class="num">{esc(l)}' + (f' <span class="muted">{esc(unite[k])}</span>' if unite[k] != "mesures" else "")
                   + "</th>" for k, l in cols)
    rows = "".join(f"<tr><th>{a}</th>" + "".join(
        f'<td class="num">{cellule_point(par[a][k], up) if k in par[a] else ""}</td>' for k, _ in cols) + "</tr>"
        for a in sorted(par))
    html = (f'<div class="table-wrap"><table class="serie"><thead><tr><th>Année</th>{head}</tr></thead>'
            f"<tbody>{rows}</tbody></table></div>")
    if autres:
        html += '<p class="table-note">Autres points : ' + ", ".join(
            f"{p['grandeur']} {p['annee']} (PLF {p['millesime']}) {cellule_point(p, up)}" for p in autres) + "</p>"
    cle_prev, cle_exe = ("cout", "prevision", 0), ("cout", "realisation", 2)
    g = graphique(par, [("Prévu", cle_prev), ("Constaté", cle_exe)])
    return g + html


def page_entite(e, d, nom):
    cle = e["cle"]
    chem = chemin(cle)
    up = "../" * _profondeur(chem)
    entites = d[nom]
    points = d["points_" + nom].get(cle, [])
    mission = nom == "missions"
    titre_type = "Mission" if mission else "Impôt"
    index = f'{up}{"mission" if mission else "impot"}/index.html'
    ed = e["editions"]
    parent = enfants = ""
    if "/" in cle:
        p = cle.split("/")[0]
        if p in entites:
            parent = f' · {lien_cle(p, up, entites[p]["libelle_courant"])}'
    fils = [c for c in entites if c.startswith(cle + "/")]
    if fils:
        enfants = "<p>Lignes « dont » : " + ", ".join(lien_cle(c, up, entites[c]["libelle_courant"]) for c in fils) + "</p>"
    if mission:
        chiffres = _table_mission(points, up)
        intro = ("Tels que le tableau « Dépenses fiscales par mission » de chaque édition les imprime ; depuis le "
                 "PLF 2023, un second tableau rappelle la prévision de l'année N-2 et son exécution. "
                 "Chaque chiffre renvoie à son tableau.")
    else:
        chiffres = table_cout(points, up, "Les coûts N-2 et N-1 de chaque édition sont calculés au périmètre des "
                              "mesures de l'édition N (note sous le tableau) : ce ne sont pas les totaux publiés "
                              "les années précédentes.")
        intro = ("Tel que le tableau « Dépenses fiscales par impôt » de chaque édition l'imprime, en millions "
                 "d'euros. Chaque chiffre renvoie à son tableau.")
    absentes = f" ; absente des PLF {plages(ed['absentes'])}" if ed.get("absentes") else ""
    body = f"""
<main class="entite">
  <p class="kicker"><a href="{index}">{"Missions" if mission else "Impôts"}</a>{parent}</p>
  <h1>{esc(e["libelle_courant"])}</h1>
  <p class="meta-row"><span>{titre_type}</span><span class="mono">{esc(cle)}</span>
  <span>PLF {plages(ed["presentes"])}{absentes}</span></p>
  {enfants}
  <h2>Libellés successifs</h2>
  {_libelles(e, up, entites)}
  <h2>{"Coût et nombre de mesures" if mission else "Coût"}</h2>
  <p class="intro">{intro}</p>
  {chiffres}
  <h2>Ses dépenses fiscales</h2>
  {_liste_df(d, cle, up)}
  <p class="sources">Série <code>{"depenses-fiscales-par-mission" if mission else "depenses-fiscales-par-impot"}</code>,
  et les <code>etats</code> de <code>series/depenses-fiscales/entites.jsonl</code> pour les mesures rattachées.</p>
</main>"""
    return _layout(e["libelle_courant"], body, _profondeur(chem))


# --- Index des séries ----------------------------------------------------------------------------

def index_df(d):
    up = "../"
    rows = []
    for c, m in sorted(d["mesures"].items(), key=lambda kv: kv[1]["numeros"][-1]["numero"]):
        ed = m["editions"]
        rows.append(f'<tr><td class="mono">{lien_cle(c, up, m["numeros"][-1]["numero"])}</td>'
                    f'<td>{esc(m["intitule_courant"])}</td><td>{esc(m["rubrique"])}</td>'
                    f'<td data-s="{ed["premiere"]}">{ed["premiere"]}–{ed["derniere"]}</td></tr>')
    body = f"""
<main class="data">
  <p class="kicker"><a href="../index.html">Accueil</a></p>
  <h1>Dépenses fiscales : {len(rows)} mesures</h1>
  <p class="intro">Chaque mesure suivie d'une édition des Voies et moyens tome II à l'autre, sous son numéro
  courant (série <code>depenses-fiscales</code>).</p>
  <input type="search" id="filter" placeholder="Filtrer : numéro, intitulé, rubrique…" aria-label="Filtrer les mesures">
  <div class="table-wrap"><table id="data"><thead><tr><th data-k="t">Numéro</th><th data-k="t">Intitulé</th>
  <th data-k="t">Rubrique</th><th data-k="n">Éditions</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
</main>
<script src="../assets/donnees.js"></script>"""
    return _layout("Dépenses fiscales", body, 1)


def index_entites(d, nom):
    mission = nom == "missions"
    up = "../"
    rows = []
    for c, e in sorted(d[nom].items(), key=lambda kv: kv[1]["libelle_courant"].lower()):
        ed = e["editions"]
        n = len(d["df_de"].get(c, {}))
        ren = len(e["libelles"]) - 1
        rows.append(f'<tr><td>{lien_cle(c, up, e["libelle_courant"])}</td>'
                    f'<td data-s="{ed["premiere"]}">{plages(ed["presentes"])}</td>'
                    f'<td class="num" data-s="{n}">{n or ""}</td><td class="num" data-s="{ren}">{ren or ""}</td></tr>')
    titre = "Missions" if mission else "Impôts"
    body = f"""
<main class="data">
  <p class="kicker"><a href="../index.html">Accueil</a></p>
  <h1>{titre} : {len(rows)}</h1>
  <p class="intro">Les lignes du tableau « Dépenses fiscales par {"mission" if mission else "impôt"} » des Voies et
  moyens tome II, renommages suivis (série <code>{"depenses-fiscales-par-mission" if mission else "depenses-fiscales-par-impot"}</code>).</p>
  <input type="search" id="filter" placeholder="Filtrer…" aria-label="Filtrer">
  <div class="table-wrap"><table id="data"><thead><tr><th data-k="t">Libellé courant</th><th data-k="n">Éditions</th>
  <th data-k="n" class="num">Mesures rattachées</th><th data-k="n" class="num">Renommages</th></tr></thead>
  <tbody>{"".join(rows)}</tbody></table></div>
</main>
<script src="../assets/donnees.js"></script>"""
    return _layout(titre, body, 1)


# --- Collections ---------------------------------------------------------------------------------

def collections(root):
    """Les collections du catalogue, avec les métadonnées de chaque document construit."""
    cat = json.load(open(os.path.join(root, "catalogue.json")))["documents"]
    par = defaultdict(list)
    for e in cat:
        p = os.path.join(root, "corpus", e["collection"], e["id"], "document.json")
        meta = json.load(open(p)) if os.path.exists(p) else None
        par[e["collection"]].append((e, meta))
    for v in par.values():
        v.sort(key=lambda x: x[0].get("millesime") or 0)
    return dict(sorted(par.items()))


def _titre_collection(docs):
    titres = [e["titre"] for e, _ in docs]
    return max(set(titres), key=titres.count)


def page_collection(nom, docs):
    up = "../" * (nom.count("/") + 2)
    mil = [e["millesime"] for e, _ in docs if e.get("millesime")]
    manquants = sorted(set(range(min(mil), max(mil) + 1)) - set(mil)) if mil else []
    rows = []
    for e, meta in docs:
        lien = f'<a href="{up}d/{esc(e["id"])}/index.html">{esc(e["titre"])}</a>'
        if not meta:
            rows.append(f'<tr><th>{esc(e.get("millesime"))}</th><td>{lien}</td><td colspan="3">non construit</td></tr>')
            continue
        st = meta["verification"]["statut"]
        prec = [l["cible"] for l in meta.get("liens", []) if l.get("type") == "edition-precedente"]
        prec_h = ", ".join(f'<a class="mono" href="{up}d/{esc(c)}/index.html">{esc(c)}</a>' for c in prec)
        rows.append(f'<tr><th>{esc(e.get("millesime"))}</th><td>{lien}<br><span class="muted">{esc(meta.get("sous_titre") or "")}</span></td>'
                    f'<td><span class="badge badge-{esc(st)}">{esc(STATUTS.get(st, st))}</span></td>'
                    f'<td class="num">{meta["provenance"]["pages"]}</td><td>{prec_h}</td></tr>')
    statuts = defaultdict(int)
    for _, meta in docs:
        if meta:
            statuts[meta["verification"]["statut"]] += 1
    resume = ", ".join(f"{n} {STATUTS.get(s, s).lower()}" for s, n in sorted(statuts.items()))
    periode = f"PLF {min(mil)} à {max(mil)}" if mil else ""
    if manquants:
        periode += f" (manquent : {plages(manquants)})"
    body = f"""
<main class="entite">
  <p class="kicker"><a href="{up}index.html">Collections</a> · <span class="mono">{esc(nom)}</span></p>
  <h1>{esc(_titre_collection(docs))}</h1>
  <p class="meta-row"><span>{len(docs)} éditions</span><span>{esc(periode)}</span><span>{esc(resume)}</span></p>
  <div class="table-wrap"><table class="serie"><thead><tr><th>Millésime</th><th>Document</th><th>Statut</th>
  <th class="num">Pages</th><th>Édition précédente</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
  <p class="sources">Tiré de <code>catalogue.json</code> et des <code>liens</code> de chaque <code>document.json</code>.</p>
</main>"""
    return _layout(_titre_collection(docs), body, nom.count("/") + 2)


# --- Écriture ------------------------------------------------------------------------------------

def _ecrire(dist, chem, html):
    d = os.path.join(dist, chem)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "index.html"), "w") as f:
        f.write(html)


def build(dist, root, d=None):
    """Écrit les pages des séries et des collections ; rend le bloc d'accueil qui y mène."""
    d = d or charger(root)
    trouve = _numero_vers_cle(d["mesures"])
    for m in d["mesures"].values():
        _ecrire(dist, chemin(m["cle"]), page_df(m, d, trouve))
    _ecrire(dist, "df", index_df(d))
    for nom, dossier in (("missions", "mission"), ("impots", "impot")):
        for e in d[nom].values():
            _ecrire(dist, chemin(e["cle"]), page_entite(e, d, nom))
        _ecrire(dist, dossier, index_entites(d, nom))
    cols = collections(root)
    for nom, docs in cols.items():
        _ecrire(dist, f"c/{nom}", page_collection(nom, docs))
    print(f"site : {len(d['mesures'])} dépenses fiscales, {len(d['missions'])} missions, "
          f"{len(d['impots'])} impôts, {len(cols)} collections")
    cartes = "".join(
        f'<li><a href="c/{esc(nom)}/index.html"><strong>{esc(_titre_collection(docs))}</strong></a><br>'
        f'<span>{len(docs)} éditions · PLF {min(e["millesime"] for e, _ in docs)} à '
        f'{max(e["millesime"] for e, _ in docs)} · <span class="mono">{esc(nom)}</span></span></li>'
        for nom, docs in cols.items())
    return f"""
  <h2>Collections</h2>
  <ul class="doc-list">{cartes}</ul>
  <h2>Séries</h2>
  <ul class="doc-list">
    <li><a href="df/index.html"><strong>Dépenses fiscales</strong></a><br><span>{len(d["mesures"])} mesures suivies
    d'une édition à l'autre : coût prévu, révisé, constaté ; bénéficiaires ; état de la fiche</span></li>
    <li><a href="mission/index.html"><strong>Missions</strong></a><br><span>{len(d["missions"])} missions du budget :
    coût et nombre de leurs dépenses fiscales, libellés successifs</span></li>
    <li><a href="impot/index.html"><strong>Impôts</strong></a><br><span>{len(d["impots"])} impôts : coût de leurs
    dépenses fiscales, libellés successifs</span></li>
  </ul>"""


def liens_fiches(d, doc_id, up="../../"):
    """Bloc titre d'une fiche ou d'un article évalué → liens vers ses entités (pour la page du document)."""
    out = {}
    prefixe = doc_id + "#"
    for src, e in d["par_source"].items():
        if not src.startswith(prefixe):
            continue
        liens = [lien_cle(e["cle"], up, f"La dépense fiscale {e['cle'][3:]}, édition par édition")]
        mis = e.get("mission") or {}
        if mis.get("cle") in d["pages"]:
            liens.append("mission " + lien_cle(mis["cle"], up, mis["libelle"]))
        imp = e.get("impot") or {}
        if imp.get("cle") in d["pages"]:
            liens.append("impôt " + lien_cle(imp["cle"], up, imp["libelle"]))
        out[src[len(prefixe):]] = f'<p class="fiche-liens">{" · ".join(liens)}</p>'
    for src, evs in d.get("evaluations_par_source", {}).items():
        if not src.startswith(prefixe):
            continue
        liens = []
        for ev in sorted(evs, key=lambda x: x["cle"]):
            cle = ev["cle"]
            if cle not in d["pages"]:
                continue
            m = d["mesures"].get(cle)
            num = m["numeros"][-1]["numero"] if m else cle[3:]
            titre = m["intitule_courant"] if m else cle
            liens.append(f'<a href="{up}{chemin(cle)}/index.html" title="{esc(titre)}">{esc(num)}</a>')
        if liens:
            out[src[len(prefixe):]] = f'<p class="fiche-liens">Dépenses fiscales liées : {", ".join(liens)}</p>'
    return out


# --- Liens internes ------------------------------------------------------------------------------

HREF = re.compile(r'(?:href|src)="([^"]+)"')
ID = re.compile(r'\bid="([^"]+)"')


def verifier_liens(dist, root=None):
    """Chaque lien relatif du site mène à un fichier qui existe, et chaque ancre à un `id` de la page.
    Les liens vers `archive/` et `corpus/` (servis sur le même bucket) sont vérifiés depuis `root`.
    Rend la liste des liens cassés : (page, lien)."""
    from . import depot
    ids, casses = {}, []
    for dossier, _, fichiers in os.walk(dist):
        for f in fichiers:
            if not f.endswith(".html"):
                continue
            page = os.path.join(dossier, f)
            for h in set(HREF.findall(open(page).read())):
                h = html.unescape(h)
                if h.startswith(("http:", "https:", "mailto:", "data:")):
                    continue
                cible, _, ancre = h.partition("#")
                cible = os.path.normpath(os.path.join(dossier, cible)) if cible else page
                if os.path.isdir(cible):
                    cible = os.path.join(cible, "index.html")
                if not os.path.exists(cible):
                    rel = os.path.relpath(cible, dist)
                    if root and (rel.startswith("archive/") or rel.startswith("corpus/") or rel.startswith("series/")):
                        alt = depot.source_path(root, rel) if rel.startswith("archive/") else os.path.join(root, rel)
                        if os.path.exists(alt):
                            continue
                    casses.append((os.path.relpath(page, dist), h))
                    continue
                if ancre and cible.endswith(".html"):
                    if cible not in ids:
                        ids[cible] = set(ID.findall(open(cible).read()))
                    if ancre not in ids[cible]:
                        casses.append((os.path.relpath(page, dist), h))
    return casses
