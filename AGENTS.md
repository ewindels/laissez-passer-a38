# Consignes pour les agents

*Lues par tout agent qui travaille dans ce dépôt. Les règles détaillées sont dans les documents cités : ce fichier ne fait que les pointer.*

Laissez-passer A38 récupère des documents publics français (PDF), les met dans un format commun et les publie pour les humains (HTML) et les agents (Markdown, JSON), avec leur provenance.

## Ce qui fait foi

| Document | Rôle |
| --- | --- |
| `docs/format.md` | Le format commun : identifiants, blocs, tableaux, enregistrements, corrections, contrôles. |
| `.claude/skills/nouveau-document/SKILL.md` | La procédure pour faire entrer un document, ou toute une collection : `lpa38 ingerer` d'abord, des agents seulement pour ce qui reste `brut`, un par contrôle pour toutes les éditions. |
| `.claude/skills/revue-collection/SKILL.md` | La revue de collection : régler ensemble les défauts signalés dans plusieurs documents, et relire un échantillon. |
| `.claude/agents/` | Les sous-agents : `metteur-au-point` (règles du parseur, jusqu'aux seuils), `finisseur` (constats de relecture en corrections, en revue de collection), `relecteur-lot` (relecture d'un lot). |
| `docs/parseur.md` | La carte du parseur : quelle fonction gère quoi. À lire avant de modifier `lpa38/`. |
| `catalogue.json` | Les documents du corpus et leur provenance. |
| `attentes/<doc-id>.json` | Les faits du PDF (nombre de fiches, sommaire) et les écarts reconnus de la source. Pas de test de non-régression : la sortie commitée fait foi. |
| `series/<serie>/` | Les données suivies d'une édition à l'autre (coût et bénéficiaires de chaque dépense fiscale, et son état édition par édition ; coût par impôt, par mission, par fiabilité ; mesures les plus coûteuses), recalculées par `lpa38 series`. Voir `docs/format.md`, section 9. |
| `referentiels/entites/correspondances-depenses-fiscales.json` | Renumérotations, ruptures, fusions des dépenses fiscales, écrites à la main avec leur source. |
| `referentiels/entites/indicateurs-depenses-fiscales.json` | Renommages d'impôts et de missions, correspondances de rubriques, écarts reconnus des indicateurs agrégés (`series/depenses-fiscales-par-*`), écrits à la main avec leur source. |
| `signalements/<doc-id>.jsonl` | Ce qu'on a vu et qu'aucun autre fichier ne garde : défaut non réglé, incohérence hors contrôle, particularité de la source, limite du format. `lpa38 signalements` les regroupe pour tout le corpus. |

> **Démarrage économe :** pour traiter un document ou une collection, lis d'abord **uniquement** `.claude/skills/nouveau-document/SKILL.md`. Il dit quand lire quoi.

> **Le coût se règle par collection, pas par document.** Une édition d'une collection connue entre sans modèle (`lpa38 ingerer`) : statut `conforme`, ou `admis` si ses avertissements restent sous les seuils (`docs/format.md`, section 11). Un agent ne travaille que sur ce qui dépasse les seuils. Tout le reste est signalé, et se règle en revue de collection, une fois pour toutes les éditions.

## Règles du dépôt

- **`corpus/` est généré.** On n'y modifie rien à la main : on passe par `corrections/` (surcouche) ou par le parseur (`lpa38/`).
- **Règle du parseur ou correction ?** Un défaut qui reviendra dans d'autres documents devient une règle. Un accident propre à un document devient une correction, ou un signalement. Avant d'écrire une règle, vérifie qu'elle agira plus d'une fois (`lpa38 regles`) : une règle qui n'agit que sur une page ne vaut pas son coût. Voir `docs/format.md`, section 12.
- **La sortie commitée fait foi.** Toute modification du parseur : reconstruire tous les documents (`.venv/bin/python -m lpa38 build`), relire **en entier** `.venv/bin/python -m lpa38 diff-corpus` (chaque changement doit améliorer la sortie, sinon on resserre la règle), puis recalculer les séries (`lpa38 series --anomalies`).
- **On publie le texte le plus juste, pas une copie des erreurs.** Toute erreur de la source dont on est sûr se corrige, jamais en silence : le bloc garde ce que le PDF imprime. On ne cherche pas les fautes : on corrige celles qu'on croise (construction, revue, rapprochement de deux éditions). Si elle revient, une règle qui s'applique d'office au build ; si le cas est précis, une correction à la main, tout de suite, même en session d'entrée. Voir `docs/format.md`, section 12.
- **Les coquilles de forme se corrigent d'office au build** (`lpa38/coquilles.py`), si le PDF imprime bien le passage. Rien à écrire. `lpa38 coquilles` les relève, les formes rares d'abord ; un faux positif s'écarte par un refus (`{"refuser": …}` dans `corrections/<doc-id>.jsonl`). Jamais un nombre sans espace de millier (sa valeur est dans `valeurs`), ni une notation constante de la source (même forme à deux endroits).
- **On ne corrige jamais le fond.** Une incohérence de la source (deux chiffres qui se contredisent) se signale et se reconnaît (`ecarts_reconnus`), elle ne se corrige pas.
- **Une faute de frappe sûre de la source se corrige**, avec `--nature orthographe-source` : mot inexistant ou répété, une seule correction possible, sens inchangé. Un intitulé officiel, un nom propre ou une citation juridique aussi, quand la forme correcte est prouvée (imprimée ailleurs dans le document ou dans une autre édition). Jamais le style, un sigle ni un code. Voir `docs/format.md`, section 12.
- **Une faute apparente se signale toujours** : elle vient souvent de l'extraction (ligature, accent ou coupure perdus).
- **Un défaut déjà vu se règle, en revue de collection.** À l'entrée d'un document, un défaut sous les seuils se signale, et on passe au suivant. La revue de collection (skill `revue-collection`) reprend les signalements de tout le corpus : « même défaut que l'édition précédente » y devient une règle, vérifiée sur tous les documents. On peut changer la sortie des documents déjà entrés pour l'améliorer, en mettant à jour leurs corrections et signalements. Voir `docs/format.md`, section 12.
- **Rien ne reste seulement dans un rapport.** Un défaut non réglé, une incohérence qu'aucun contrôle ne voit, une particularité de la source, une limite du format, une question pour l'humain (`a-trancher`) : tout va dans `signalements/<doc-id>.jsonl` (`lpa38 signaler`). À l'entrée d'un document, signale-le dans ce document seulement ; la revue de collection l'étend aux autres.
- **On n'attend pas l'humain pour finir.** Une question qui lui revient (OCR, politique de correction) devient un signalement `a-trancher`, et le document finit `admis` ou `brut`. On ne garde pas un agent en attente de la réponse.
- **Sources bloquées** : si un site bloque un téléchargement, ne le contourne pas (ni archive web, ni miroir, ni navigateur pour forcer). Demande à l'humain de déposer le fichier, avec le titre exact et l'URL de la page de publication officielle. Ne reconstruis jamais une URL de mémoire.
- **Installer** : seulement dans `.venv/`, à partir de `requirements.txt`.
- **Dans un worktree** (`.claude/worktrees/…`), `.venv/`, `archive/` et `dist/` n'existent pas : ils sont ignorés par git. Lance les commandes depuis la racine du worktree avec le Python du dépôt principal : `"$(dirname "$(git rev-parse --git-common-dir)")"/.venv/bin/python -m lpa38 …`. Les PDF et le cache des tableaux sont lus dans le dépôt principal. Ne crée pas de liens, n'installe rien. Un worktree part du dernier commit : ce qui n'est pas commité dans le dépôt principal n'y est pas.
- **Un document ou une collection par session, ou une revue de collection. Pas de commit** : l'humain relit et commite. Une session d'entrée ne règle que ce qui dépasse les seuils dans les documents qu'elle fait entrer : le reste est signalé pour la revue de collection. Seule exception : une erreur précise qu'on croise se corrige à la main sur place.
- **Écriture** : français courant, phrases courtes.
