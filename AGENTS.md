# Consignes pour les agents

*Lues par tout agent qui travaille dans ce dépôt. Les règles détaillées sont dans les documents cités : ce fichier ne fait que les pointer.*

Laissez-passer A38 récupère des documents publics français (PDF), les met dans un format commun et les publie pour les humains (HTML) et les agents (Markdown, JSON), avec leur provenance.

## Ce qui fait foi

| Document | Rôle |
| --- | --- |
| `docs/format.md` | Le format commun : identifiants, blocs, tableaux, enregistrements, corrections, contrôles. |
| `.claude/skills/nouveau-document/SKILL.md` | La procédure pour faire entrer un document, ou toute une collection : `lpa38 ingerer` d'abord, des agents seulement pour ce qui reste `brut`, un par contrôle pour toutes les éditions. |
| `.claude/skills/revue-collection/SKILL.md` | La revue de collection : régler ensemble les défauts signalés dans plusieurs documents, et relire un échantillon de pages. |
| `.claude/agents/` | Le sous-agent `metteur-au-point` : règles du parseur, jusqu'aux seuils. |
| `docs/parseur.md` | La carte du parseur : quelle fonction gère quoi. À lire avant de modifier `lpa38/`. |
| `docs/projet.md` | Ce qui reste à faire : des idées, rien qui existe dans le code. |
| `catalogue.json` | Les documents du corpus et leur provenance (dont `"repere": true` pour le jeu repère). |
| `etat-corpus.jsonl` | Résumé versionné du corpus publié : une ligne par document et par série (statut, avertissements, empreinte SHA-256). |
| `series/<serie>/` | Les données suivies d'une édition à l'autre (coût et bénéficiaires de chaque dépense fiscale, et son état édition par édition ; coût par impôt, par mission, par fiabilité ; mesures les plus coûteuses), recalculées par `lpa38 series`. Voir `docs/format.md`, section 9. |
| `referentiels/entites/correspondances-depenses-fiscales.json` | Renumérotations, ruptures, fusions des dépenses fiscales, écrites à la main avec leur source. |
| `referentiels/entites/indicateurs-depenses-fiscales.json` | Renommages d'impôts et de missions, correspondances de rubriques, écarts reconnus des indicateurs agrégés (`series/depenses-fiscales-par-*`), écrits à la main avec leur source. |
| `signalements/<doc-id>.jsonl` | Ce qu'on a vu et qu'aucun autre fichier ne garde, en trois natures : `defaut` (la sortie s'écarte du PDF), `source` (la source se contredit, ou un écart levé par un contrôle est reconnu), `question` (pour l'humain). `lpa38 signalements` les regroupe pour tout le corpus. |

> **Démarrage économe :** pour traiter un document ou une collection, lis d'abord **uniquement** `.claude/skills/nouveau-document/SKILL.md`. Il dit quand lire quoi.

> **Le coût se règle par collection, pas par document.** Une édition d'une collection connue entre sans modèle (`lpa38 ingerer`) : statut `conforme`, ou `admis` si ses avertissements restent sous les seuils (`docs/format.md`, section 10). Un agent ne travaille que sur ce qui dépasse les seuils. Tout le reste est signalé, et se règle en revue de collection, une fois pour toutes les éditions.

## Règles du dépôt

- **Retrancher avant d'ajouter.** Avant d'ajouter un fichier, une commande, une nature, un champ, un contrôle ou une étape de procédure, montre qu'aucun existant ne suffit. Un mécanisme répond à un problème vu plusieurs fois, pas à un problème prévu. Si tu peux régler le cas en retirant ou en généralisant, fais-le.
- **`corpus/` est généré.** On n'y modifie rien à la main : on passe par `corrections/` (surcouche) ou par le parseur (`lpa38/`).
- **Règle du parseur ou correction ?** Un défaut qui reviendra dans d'autres documents devient une règle, si elle agit plus d'une fois (`lpa38 regles`). Un accident propre à un document devient une correction, ou un signalement. Voir `docs/format.md`, section 11.
- **La sortie de référence fait foi.** Pour itérer vite sur le parseur : `.venv/bin/python -m lpa38 build --repere` puis `lpa38 diff-corpus --repere`. `diff-corpus` compare à l'état accepté (`lpa38 accepter`, après chaque agent relu ; `ingerer` accepte la première construction d'une édition nouvelle), sinon à la publication. Avant de publier : reconstruire tous les documents (`lpa38 build`), relire **en entier** `lpa38 diff-corpus --publie` (contre `.cache/ref/` ; chaque changement doit améliorer la sortie, sinon on resserre la règle), recalculer les séries (`lpa38 series --anomalies`), puis `lpa38 publier` (pousse les deltas sur R2 et met à jour `.cache/ref/` et `etat-corpus.jsonl`). Sur une autre machine : `git pull && lpa38 sync`.
- **On publie le texte le plus juste.** Une erreur sûre de la source se corrige, jamais en silence ; on corrige celles qu'on croise, sans les chercher. La ponctuation reste telle qu'imprimée. Le fond ne se corrige jamais : il se signale. Une faute apparente se signale toujours (elle vient souvent de l'extraction). Le détail : `docs/format.md`, section 11.
- **Un document ou une collection par session, ou une revue de collection.** Une erreur précise qu'on croise se corrige à la main sur place, même en session d'entrée.
- **Rien ne reste seulement dans un rapport.** Un défaut non réglé, une incohérence qu'aucun contrôle ne voit, une question pour l'humain : tout va dans `signalements/<doc-id>.jsonl` (`lpa38 signaler`). On n'attend pas l'humain pour finir : sa question devient un signalement `question`.
- **Sources bloquées** : si un site bloque un téléchargement, ne le contourne pas (ni archive web, ni miroir, ni navigateur pour forcer). Demande à l'humain de déposer le fichier, avec le titre exact et l'URL de la page de publication officielle. Ne reconstruis jamais une URL de mémoire.
- **Installer** : seulement dans `.venv/`, à partir de `requirements.txt`.
- **Dans un worktree** (`.claude/worktrees/…`), `.venv/`, `archive/`, `.cache/` et `dist/` n'existent pas : ils sont ignorés par git. Lance les commandes depuis la racine du worktree avec le Python du dépôt principal : `"$(dirname "$(git rev-parse --git-common-dir)")"/.venv/bin/python -m lpa38 …`. Les PDF, la référence `.cache/ref/` et le cache des tableaux sont lus dans le dépôt principal. Ne crée pas de liens, n'installe rien. Un worktree part du dernier commit.
- **Commits** : l'agent commite son travail sur master, en commits cohérents, sans pousser.
- **Écriture** : français courant, phrases courtes.
