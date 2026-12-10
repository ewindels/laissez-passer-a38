# Worker Cloudflare (`lpa38`)

Le Worker de ce dossier sert le bucket R2 public (`lpa38`) qui héberge le site HTML, `corpus/`, `series/` et `archive/`. Il est sans état et ne met rien en forme : toute la mise en forme se fait à la construction (`lpa38/sortie.py`, `lpa38/series/`).

## Routage

Tout chemin est servi comme un objet ordinaire du bucket R2 (avec prise en charge de `Range` et des en-têtes conditionnels `ETag`, `If-None-Match`, `If-Modified-Since`), à deux règles près.

**Pages d'entité.** `s/<serie>/<slug>/` (ou `…/index.html`) n'est pas stocké : le Worker y sert le modèle `s/entite.html`, dont le script (`assets/entite.js`) retrouve la clé dans `series/<serie>/serie.json` et lit l'entité par la règle suivante. Le site garde ainsi ses adresses d'entité avec un seul fichier au lieu de près de 5 000.

**Plages d'un `.jsonl` ou d'un `.md`.**

```
<dossier>/<nom>/<id>.json
<dossier>/<nom>/<id>.md
```

Rien n'est stocké à ces adresses. Le Worker lit la plage d'octets de `<id>` dans `<dossier>/<nom>.octets.json`, puis renvoie telle quelle cette plage de `<dossier>/<nom>.jsonl` (pour `.json`) ou de `<dossier>/<nom>.md` (pour `.md`). Cette règle sert :

- les tableaux d'un document : `corpus/<collection>/<doc-id>/tableaux/<id>.json` ;
- les entités d'une série : `series/<serie>/entites/<clé>.json` ;
- une section ou un tableau du texte : `corpus/<collection>/<doc-id>/texte/<id>.md` (`texte.octets.json`, `texte.md`) ;
- un morceau du sommaire : `corpus/<collection>/<doc-id>/sommaire/<id>.md` (`sommaire.octets.json`, `sommaire.md`).

L'identifiant est encodé par `encodeURIComponent` (une clé de série peut contenir `:` ou `/`, par exemple `impot%3Aimpot-sur-le-revenu%2Fdont-credit-d-impot.json`). Le Worker découpe le chemin avant de décoder l'identifiant pour qu'un `%2F` reste dans la clé. Si `<nom>.octets.json` n'existe pas ou ne connaît pas l'identifiant, le Worker sert l'objet stocké à ce chemin s'il existe.

## Test local et déploiement

- **Tester en local** : `lpa38 servir` reproduit exactement le comportement du Worker sur les fichiers locaux.
- **Déployer** (uniquement quand `worker/index.js` ou `worker/wrangler.toml` change, et avant de publier un site qui en dépend) :
  ```bash
  cd worker && npx wrangler deploy
  ```
- **Domaine public** : lors de la première mise en place, retirer le domaine personnalisé du bucket R2 (`R2 > Settings > Custom Domains`), puis le déclarer dans `routes` de `worker/wrangler.toml`.
