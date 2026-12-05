"""Éléments communs aux pages HTML du site (`site.py` et `site_series.py`)."""

import html

STATUTS = {"brut": "Brut", "admis": "Admis", "conforme": "Conforme"}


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
