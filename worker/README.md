# Worker Cloudflare (`lpa38`)

Le Worker de ce dossier sert le bucket R2 public (`lpa38`) qui héberge le site HTML, `corpus/`, `series/` et `archive/`. Il est sans état et ne met rien en forme : toute la mise en forme se fait à la construction (`lpa38/sortie.py`, `lpa38/series/`).

## Routage

Tout chemin est servi comme un objet ordinaire du bucket R2 (avec prise en charge de `Range` et des en-têtes conditionnels `ETag`, `If-None-Match`, `If-Modified-Since`), à trois règles près.

**Recherche unifiée (`/recherche`).** `GET /recherche?q=<requête>` (Markdown court par défaut, `&format=json` optionnel) interroge la base Cloudflare D1 FTS5 (`env.DB`, `unicode61 remove_diacritics 2`, classement **BM25**, mots vides français ignorés, tolérance singulier/pluriel, ET strict puis repli OR) sur trois périmètres (`&type=catalogue|series|texte|tout`, `&limite=10`, max 50) :

- **Catalogue** (`catalogue_fts`) : filtres `&collection=<col>`, `&annee=<AAAA>` ; renvoie `/corpus/<col>/<id>/sommaire/racine.md`.
- **Clés de séries** (`series_fts`) : filtre `&serie=<nom>` ; cherche dans `cle`, `intitule` et `anciens` (libellés historiques des `etats`) avec repli par radical si la requête exacte ne renvoie rien ; renvoie `/series/<serie>/resume/<cle-encodee>.md` et suggère `/series/<serie>/cles/racine.md` en pied de réponse quand la recherche filtrée sur une série renvoie 0 résultat (ou ≤ 3 résultats sur une petite série ≤ 500 clés).
- **Plein texte** : recherche **inter-documents** sur les titres de sections et de tableaux (`texte_fts`, `detail=none`, filtrable par `&annee=`), recherche **par collection** (ou préfixe) sur le corps complet (`&collection=<col>&type=texte&q=...`, optionnellement `&annee=<AAAA>`, lue à la volée dans `texte.md` sur R2 pour les 50 documents les plus récents et renvoyée groupée par `doc-id` avec ancres `doc-id#bloc-id`), et recherche **intra-document** sur le corps complet (`&doc=<doc-id>&q=...`, lue à la volée dans `texte.md` sur R2 sans stocker de corps de texte en D1).

**Pages d'entité.** `s/<serie>/<slug>/` (ou `…/index.html`) n'est pas stocké : le Worker y sert le modèle `s/entite.html`, dont le script (`assets/entite.js`) retrouve la clé dans `series/<serie>/serie.json` et lit l'entité par la règle suivante. Le site garde ainsi ses adresses d'entité avec un seul fichier au lieu de près de 5 000.

**Plages d'un `.jsonl` ou d'un `.md`.**

```
<dossier>/<nom>/<id>.json
<dossier>/<nom>/<id>.md
```

Rien n'est stocké à ces adresses. Le Worker lit la plage d'octets de `<id>` dans `<dossier>/<nom>.octets.json`, puis renvoie telle quelle cette plage de `<dossier>/<nom>.jsonl` (pour `.json`) ou de `<dossier>/<nom>.md` (pour `.md`). Cette règle sert :

- les tableaux d'un document : `corpus/<collection>/<doc-id>/tableaux/<id>.json` ;
- les entités d'une série : `series/<serie>/entites/<clé>.json` ;
- une section, un tableau ou tout bloc feuille du texte : `corpus/<collection>/<doc-id>/texte/<id>.md` (`texte.vues.json` + `texte.md`, avec en-tête minimal, vue bornée par défaut au-delà de 8 Ko pour les sections parentes et `?complet=1` pour le texte complet ; si `<id>` est un bloc feuille de `blocs.jsonl`, résolution vers sa section parente en indiquant l'ancre demandée ; repli sur `texte.octets.json` si `texte.vues.json` est absent) ;
- un morceau du sommaire : `corpus/<collection>/<doc-id>/sommaire/<id>.md` (`sommaire.octets.json`, `sommaire.md` ; si `<id>` est une section feuille, un tableau ou un bloc feuille de `blocs.jsonl`, résolution vers le sommaire parent le plus proche).
- l'index des clés et le résumé d'une entité de série : `series/<serie>/cles/<id>.md` et `series/<serie>/resume/<clé>.md` (`cles.md`, `resume.md` et leurs octets).

L'identifiant est encodé par `encodeURIComponent` (une clé de série peut contenir `:` ou `/`, par exemple `impot%3Aimpot-sur-le-revenu%2Fdont-credit-d-impot.json`). Le Worker découpe le chemin avant de décoder l'identifiant pour qu'un `%2F` reste dans la clé. Si `<nom>.octets.json` n'existe pas ou ne connaît pas l'identifiant, le Worker sert l'objet stocké à ce chemin s'il existe.

## Test local et déploiement

- **Tester en local** : `lpa38 servir` reproduit exactement le comportement du Worker sur les fichiers locaux.
- **Déployer** (uniquement quand `worker/index.js` ou `worker/wrangler.toml` change, et avant de publier un site qui en dépend) :
  ```bash
  cd worker && npx wrangler deploy
  ```
- **Domaine public** : lors de la première mise en place, retirer le domaine personnalisé du bucket R2 (`R2 > Settings > Custom Domains`), puis le déclarer dans `routes` de `worker/wrangler.toml`.

## Cache

Une réponse entière (GET sans `Range`, statut 200) est gardée dans le cache de Cloudflare (`caches.default`) pendant une heure, une semaine pour `archive/`. Une requête suivante ne lit plus R2 : un robot d'indexation qui parcourt les 40 000 pages du plan du site ne consomme ses opérations R2 qu'une fois par heure et par page. Contrepartie : une publication se voit au plus une heure après. Pour la voir tout de suite, purger le cache du domaine (`Caching > Configuration > Purge Everything`).

## Première mise en ligne

1. Vérifier la syntaxe : `node --check worker/index.js` (Node n'est pas requis ailleurs dans le dépôt).
2. Créer la base D1 (`cd worker && npx wrangler d1 create lpa38`), renseigner `[[d1_databases]]` dans `wrangler.toml`, puis importer l'index :
   ```bash
   .venv/bin/python -m lpa38 indexer --d1 .cache/d1.sql
   cd worker && npx wrangler d1 execute lpa38 --remote --file=../.cache/d1.sql
   ```
3. Choisir le domaine, le déclarer dans `routes` de `wrangler.toml`, puis `npx wrangler deploy`.
3. Publier avec l'adresse publique et l'éditeur des mentions légales :
   ```bash
   LPA38_URL=https://<domaine> LPA38_EDITEUR="<nom, ou nom et adresse>" .venv/bin/python -m lpa38 publier
   ```
   `LPA38_URL` sert au plan du site (`sitemap.xml`, cité par `robots.txt`) et au lien « Signaler une erreur » ; sans `LPA38_EDITEUR`, la page `a-propos.html` affiche « à compléter ».
4. Déclarer `https://<domaine>/sitemap.xml` dans Google Search Console et Bing Webmaster Tools.
