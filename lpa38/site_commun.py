"""Éléments communs aux pages HTML du site (`site.py` et `site_series.py`)."""

import html
import os
import re

STATUTS = {"brut": "Brut", "admis": "Admis", "conforme": "Conforme"}
HREF = re.compile(r'(?:href|src)="([^"]+)"')
ID = re.compile(r'\bid="([^"]+)"')


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def layout(title, body, depth, extra_head=""):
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


def verifier_liens(dist, root=None, virtuelles=(), modeles=(), ancres=None):
    """Chaque lien relatif du site mène à un fichier qui existe, et chaque ancre à un `id` de la page.
    `virtuelles` : pages servies par un modèle, sans fichier (`s/<serie>/<slug>/index.html`) ; `modeles` :
    ces modèles, dont les liens valent depuis les pages qu'ils servent et non depuis leur fichier ;
    `ancres` : page → `id` posés par son script (les blocs d'un document, `d/<doc>/index.html`). Les liens
    qu'un script insère dans une page (`d/<doc>/liens.json`) valent depuis cette page."""
    import json
    from . import depot
    ids, casses = {}, []
    for dossier, _, fichiers in os.walk(dist):
        for f in fichiers:
            if f == "liens.json":
                page = os.path.join(dossier, "index.html")
                texte = "".join(json.load(open(os.path.join(dossier, f))).values())
            elif not f.endswith(".html") or os.path.relpath(os.path.join(dossier, f), dist) in modeles:
                continue
            else:
                page = os.path.join(dossier, f)
                texte = open(page).read()
            for h in set(HREF.findall(texte)):
                h = html.unescape(h)
                if h.startswith(("http:", "https:", "mailto:", "data:")):
                    continue
                cible, _, ancre = h.partition("#")
                cible = os.path.normpath(os.path.join(dossier, cible)) if cible else page
                if os.path.isdir(cible):
                    cible = os.path.join(cible, "index.html")
                if not os.path.exists(cible):
                    rel = os.path.relpath(cible, dist)
                    if rel in virtuelles:
                        continue
                    if root and (rel.startswith("archive/") or rel.startswith("corpus/") or rel.startswith("series/")):
                        alt = depot.source_path(root, rel) if rel.startswith("archive/") else os.path.join(root, rel)
                        if os.path.exists(alt):
                            continue
                    casses.append((os.path.relpath(page, dist), h))
                    continue
                if ancre and cible.endswith(".html"):
                    if cible not in ids:
                        ids[cible] = set(ID.findall(open(cible).read()))
                        ids[cible] |= (ancres or {}).get(os.path.relpath(cible, dist), set())
                    if ancre not in ids[cible]:
                        casses.append((os.path.relpath(page, dist), h))
    return casses
