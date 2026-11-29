---
name: nouveau-document
description: Faire entrer un nouveau document public (PDF) dans le corpus Laissez-passer A38 : retrouver sa source officielle, l'inscrire au catalogue, le construire, vérifier la sortie, la faire relire, trier les défauts entre règle du parseur, correction à la main et coquille de la source, puis écrire ses attentes. À utiliser dès qu'on demande d'ajouter, d'intégrer ou de traiter un document dans laissez-passer-a38.
---

# Faire entrer un document dans le corpus

**Un document par session.** Tu touches à son entrée dans `catalogue.json`, à `corrections/<doc-id>.jsonl`, `attentes/<doc-id>.json`, `revues/<doc-id>.jsonl` et à sa sortie dans `corpus/`. Tu ne modifies le parseur (`lpa38/`) que pour une règle qui passe le test de l'étape 7, et tu vérifies alors tous les autres documents. **Pas de commit** : l'humain relit et commite.

Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python` (à créer au besoin : `python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt`).

Ne lis pas `docs/format.md` en entier au départ. Les sections utiles sont citées au fil des étapes.

## 1. Retrouver le document et sa source officielle

- **Le PDF.** Cherche-le d'abord dans `archive/` (`find archive -iname '*mot-clé*'`). Sinon, télécharge-le depuis sa page officielle, dans `archive/sources/_communes/<famille>/` ou `archive/sources/<sujet>/`.
- **Si un site bloque le téléchargement** (anti-robots, certificat), ne le contourne pas : ni archive web, ni miroir, ni navigateur pour forcer. Arrête-toi et demande à l'humain de déposer le fichier, en donnant le titre exact et l'URL de la page de publication officielle.
- **La provenance**, pour `catalogue.json` :
  - `page_publication` : la page HTML officielle où le document est publié ;
  - `url_pdf` : le lien direct vers le PDF ;
  - `recupere_le` et `date_publication`.
  
  **Ne reconstruis jamais une URL de mémoire.** Vérifie-la : `curl -sIL <url>` doit répondre 200. Si tu télécharges le PDF, son SHA-256 doit être celui du fichier local. Ce que tu ne peux pas vérifier va dans `a_completer`, et tu le signales dans ton rapport.
- **Réutilisation** : un document d'administration est une `information-publique` (Licence Ouverte). Pour une étude universitaire ou de think tank sans licence libre, `cite-seulement` : signale-le, car il ne doit pas être publié en entier.

## 2. Inscrire le document au catalogue

Ajoute une entrée à `catalogue.json` en suivant le modèle de `plf-2026-vm-t2`. Pour l'identifiant et la collection, lis `docs/format.md`, section 3 :
- l'identifiant est de la forme `<emetteur>-<millésime>-<sujet>`, par exemple `plf-2025-vm-t2` ou `ccomptes-2025-dpe` ;
- pour un PLF, le millésime est celui du texte, pas l'année de publication.

Pour le **parseur** :

| Document | `parseur` |
| --- | --- |
| *Voies et moyens* tome 2, PLF 2021 à 2027 | `voies-et-moyens-t2@2021` |
| Tout le reste | rien (parseur générique) |

Un document d'une série dont les fiches répètent la même forme, mais sans parseur dédié (*Voies et moyens* d'avant 2021, par exemple) : construis-le d'abord en générique. Ensuite, propose à l'humain d'écrire le parseur de fiches dans une session à part.

Renseigne `liens` (`edition-precedente`, `edition-suivante`) quand le document fait partie d'une série annuelle.

## 3. Construire et lire les contrôles

```bash
.venv/bin/python -m lpa38 build <doc-id>
.venv/bin/python -m lpa38 resume <doc-id>
```

`resume` donne les contrôles, le plan, la liste des tableaux, les notes et le sommaire. Tout `avertissement` s'explique avant d'aller plus loin :

- `couverture-texte` ou `couverture-finale` : du texte du PDF manque ou a été inventé. C'est le plus grave. Trouve la page (`corpus/…/<doc-id>/controles.json`).
- `pagination` : une page sans bloc.
- Dans `resume`, regarde aussi :
  - les tableaux **SANS EN-TÊTE** ;
  - les tableaux sur plusieurs pages, pour vérifier qu'ils doivent bien être recollés ;
  - les entrées de sommaire sans titre retrouvé ;
  - les exposants non reliés à une note ;
  - le plan : un titre qui est une phrase, ou une partie qui manque.

## 4. Regarder la sortie

```bash
.venv/bin/python -m lpa38 site <doc-id>
.venv/bin/python -m http.server 8038 --bind 127.0.0.1 --directory dist/site
```

Ouvre `http://localhost:8038/d/<doc-id>/index.html` si un navigateur est disponible. Sinon, lis `corpus/…/<doc-id>/texte.md` par morceaux : le sommaire, une page de texte courant, deux ou trois tableaux, des fiches, les annexes. Pour un bloc précis : `.venv/bin/python -m lpa38 voir <doc-id> <bloc> [champ]`.

## 5. Faire relire par un modèle

Suis le skill `relire-extraction`. Sur un document de plus de 60 pages, relis d'abord un échantillon varié d'une vingtaine de pages. Ne passe au document entier que si l'échantillon est propre ou corrigé.

## 6. Vérifier ce qui est signalé

Pour chaque défaut, celui que tu as vu ou celui que la relecture a confirmé, regarde le texte brut du PDF :

```bash
.venv/bin/python -I -c "import pymupdf; print(pymupdf.open('<pdf>')[<page-1>].get_text())"
```

Au besoin, regarde aussi l'image de la page (`.venv/bin/python -m lpa38 revue-pages <doc-id> <page>`, puis lis le PNG). Un verdict de la relecture n'est pas une preuve.

## 7. Trier : règle du parseur, correction, ou coquille de la source

Lis `docs/format.md`, section 12. La question à se poser : **ce cas reviendra-t-il dans un autre document ?**

- **Règle du parseur** : une convention typographique ou une mise en page de série. On doit pouvoir la décrire sans nommer le document.
  1. Écris-la de façon générale dans `lpa38/pdf.py` (ou dans le parseur de la série).
  2. Ajoute une attente qui la protège.
  3. **Reconstruis tous les documents** (`.venv/bin/python -m lpa38 build`) : toutes leurs attentes doivent rester vertes.
  4. Relis `git diff --stat corpus/`, puis le diff des autres documents.
  
  Une règle qui change un autre document doit l'améliorer ; sinon, resserre-la.
- **Correction à la main** (`--nature extraction`) : un accident de l'extraction propre à ce document.
- **Coquille de la source** (`--nature coquille-source`) : le PDF imprime une coquille de forme. Par exemple un nombre sans espace de millier, une virgule absente, une espace manquante, ou un en-tête ambigu. On la corrige pour la lecture, et l'original reste affiché. On ne corrige pas le fond, ni la langue du document.

```bash
.venv/bin/python -m lpa38 corriger <doc-id> <bloc> '<champ>' '<valeur>' --nature coquille-source --motif "…"
.venv/bin/python -m lpa38 corriger <doc-id> <bloc> texte '<nouveau passage>' --chercher '<passage fautif>' --nature coquille-source --motif "…"
```

Une coquille vue une fois appelle souvent ses sœurs dans le même tableau : cherche-les toutes (`voir`, ou une boucle sur les cellules) avant de corriger.

## 8. Écrire les attentes

Crée `attentes/<doc-id>.json`, sur le modèle de `attentes/plf-2026-vm-t2.json`. Chaque attente dit `pourquoi`. Au minimum :

- le nombre d'enregistrements, s'il y a un parseur de fiches ;
- le nombre d'entrées du sommaire, et la cible de l'une d'elles ;
- trois à six structures qui font la valeur du document : les colonnes d'un tableau clé, un tableau sur plusieurs pages, un titre difficile, une note reliée ;
- une attente pour chaque règle du parseur ajoutée pendant la session, et pour une correction représentative.

Reconstruis : `attentes` et `corrections` doivent être `ok`.

## 9. Rendre compte

Dans ton rapport final, donne :

- le statut et les contrôles du document ;
- les nombres : pages, blocs, tableaux, enregistrements ;
- ce qui reste dans `a_completer` ;
- les règles du parseur ajoutées, et leur effet sur les autres documents (lignes changées dans `git diff --stat corpus/`) ;
- les corrections, par nature ;
- la relecture : pages relues, constats, confirmés, faux positifs ;
- ce que la méthode ou le format ne permettent pas d'exprimer, s'il y a lieu.

Ne commite pas.
