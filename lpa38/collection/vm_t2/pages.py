"""Pages du site propres aux Voies et moyens tome 2 : le tableau des fiches et son CSV."""

import csv
import os

from ...site_commun import esc, layout

ETAT_LABEL = {"epsilon": "ε", "non-chiffre": "nc", "non-disponible": "nd", "sans-objet": "–"}


def site(d, meta, records):
    """Écrit `donnees.html` et `depenses-fiscales.csv` dans le dossier du document."""
    page, years = _data_page(meta, records)
    with open(os.path.join(d, "donnees.html"), "w") as f:
        f.write(page)
    _write_csv(os.path.join(d, "depenses-fiscales.csv"), records, years)


def _fmt_amount(c):
    if c["etat"] == "chiffre":
        return f'{c["valeur"]:,}'.replace(",", " ")
    return ETAT_LABEL.get(c["etat"], c.get("brut", ""))


def _data_page(meta, records):
    years = []
    for r in records:
        for c in r["chiffrages"]:
            k = (c["annee"], c["nature"])
            if k not in years:
                years.append(k)
    head = "".join(f'<th class="num" data-k="n">{"Réalisé" if n == "realisation" else "Prévu"} {y}</th>'
                   for y, n in years)
    rows = []
    for r in records:
        anchor = r["sources"]["titre"].split("#", 1)[1]
        by = {(c["annee"], c["nature"]): c for c in r["chiffrages"]}
        cells = []
        for k in years:
            c = by.get(k)
            if not c:
                cells.append('<td class="num"></td>')
                continue
            sort = c["valeur"] if c["etat"] == "chiffre" else -1
            cells.append(f'<td class="num etat-{esc(c["etat"])}" data-s="{sort}">{esc(_fmt_amount(c))}</td>')
        ben = r.get("beneficiaires", {})
        rows.append(
            f'<tr><td class="mono"><a href="index.html#{anchor}">{esc(r["numero"])}</a></td>'
            f'<td>{esc(r["intitule"])}</td><td>{esc(r["rubriques"][0] if r["rubriques"] else "")}</td>'
            + "".join(cells)
            + f'<td>{esc(r.get("fiabilite") or "")}</td><td>{esc(ben.get("brut", ""))}</td></tr>')
    body = f"""
<main class="data">
  <p class="kicker"><a href="index.html">← {esc(meta["titre"])}</a></p>
  <h1>Dépenses fiscales : {len(records)} fiches, PLF {esc(meta.get("millesime"))}</h1>
  <p class="intro">En millions d'euros. « ε » : moins de 0,5 M€ ; « nc » : non chiffré ; « – » : sans objet.
  Chaque numéro renvoie à la fiche dans le document. <a href="depenses-fiscales.csv">Télécharger en CSV</a> ·
  <a href="../../corpus/{esc(meta["collection"])}/{esc(meta["id"])}/enregistrements.jsonl">JSONL</a></p>
  <input type="search" id="filter" placeholder="Filtrer : numéro, intitulé, impôt…" aria-label="Filtrer les fiches">
  <div class="table-wrap"><table id="data">
    <thead><tr><th data-k="t">Numéro</th><th data-k="t">Intitulé</th><th data-k="t">Impôt</th>{head}<th data-k="t">Fiabilité</th><th data-k="t">Bénéficiaires</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table></div>
</main>
<script src="../../assets/donnees.js"></script>"""
    return layout("Données · " + meta["titre"], body, 2), years


def _write_csv(path, records, years):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["numero", "intitule", "impot"]
                   + [f"{n}_{y}" for y, n in years] + [f"etat_{n}_{y}" for y, n in years]
                   + ["fiabilite", "beneficiaires", "methode_chiffrage", "creation", "source"])
        for r in records:
            by = {(c["annee"], c["nature"]): c for c in r["chiffrages"]}
            w.writerow([r["numero"], r["intitule"], r["rubriques"][0] if r["rubriques"] else ""]
                       + [by[k]["valeur"] if k in by else "" for k in years]
                       + [by[k]["etat"] if k in by else "" for k in years]
                       + [r.get("fiabilite") or "", (r.get("beneficiaires") or {}).get("brut", ""),
                          r.get("methode_chiffrage") or "", r.get("creation") or "", r["sources"]["titre"]])
