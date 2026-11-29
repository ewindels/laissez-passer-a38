# Consignes pour les agents

*Lues par tout agent qui travaille dans ce dépôt. Les règles détaillées sont dans les documents cités : ce fichier ne fait que les pointer.*

Laissez-passer A38 récupère des documents publics français (PDF), les met dans un format commun et les publie pour les humains (HTML) et les agents (Markdown, JSON), avec leur provenance.

## Ce qui fait foi

| Document | Rôle |
| --- | --- |
| `docs/format.md` | Le format commun : identifiants, blocs, tableaux, enregistrements, corrections, contrôles. |
| `.claude/skills/nouveau-document/SKILL.md` | La procédure pour faire entrer un document, pas à pas. |
| `.claude/skills/relire-extraction/SKILL.md` | La relecture d'une extraction par des agents légers. |
| `.claude/agents/` | Les sous-agents : `metteur-au-point` (construction, règles du parseur, relecture), `finisseur` (coquilles, constats, attentes), `relecteur-lot` (relecture d'un lot). |
| `docs/parseur.md` | La carte du parseur : quelle fonction gère quoi. À lire avant de modifier `lpa38/`. |
| `catalogue.json` | Les documents du corpus et leur provenance. |
| `attentes/<doc-id>.json` | Ce que la sortie de chaque document doit contenir. |
| `signalements/<doc-id>.jsonl` | Ce qu'on a vu et qu'aucun autre fichier ne garde : défaut non réglé, incohérence hors contrôle, particularité de la source, limite du format. `lpa38 signalements` les regroupe pour tout le corpus. |

> **Démarrage économe :** pour traiter un document, lis d'abord **uniquement** `.claude/skills/nouveau-document/SKILL.md`. Il dit quand lire quoi.

## Règles du dépôt

- **`corpus/` est généré.** On n'y modifie rien à la main : on passe par `corrections/` (surcouche) ou par le parseur (`lpa38/`).
- **Règle du parseur ou correction ?** Un défaut qui reviendra dans d'autres documents devient une règle, avec une attente. Un accident propre à un document devient une correction. Voir `docs/format.md`, section 12.
- **Toute modification du parseur** : reconstruire tous les documents (`.venv/bin/python -m lpa38 build`), vérifier que toutes les attentes passent, relire `.venv/bin/python -m lpa38 diff-corpus`.
- **Une coquille de la source se corrige**, avec `--nature coquille-source`. La correction n'est jamais silencieuse. Jamais un nombre sans espace de millier (sa valeur est dans `valeurs`), ni une citation juridique au-delà d'une espace absente, ni une forme imprimée de la même façon à deux endroits. Voir `docs/format.md`, section 12.
- **On ne corrige jamais le fond.** Une incohérence de la source (deux chiffres qui se contredisent) se signale et se reconnaît (`ecarts_reconnus`), elle ne se corrige pas.
- **Une faute de frappe évidente de la source se corrige**, avec `--nature orthographe-source` : mot inexistant, une seule correction possible, sens inchangé. Jamais l'accord ni la grammaire, ni une citation juridique, un intitulé officiel, un nom propre, un sigle ou un code. Voir `docs/format.md`, section 12.
- **Une faute apparente se signale toujours** : elle vient souvent de l'extraction (ligature, accent ou coupure perdus).
- **Un défaut déjà vu se règle.** « Même défaut que l'édition précédente » n'est pas une raison de le laisser : c'est une règle à écrire, vérifiée sur tous les documents. On peut changer la sortie des documents déjà entrés pour l'améliorer, en mettant à jour leurs attentes, corrections et signalements. Voir `docs/format.md`, section 12.
- **Rien ne reste seulement dans un rapport.** Un défaut non réglé, une incohérence qu'aucun contrôle ne voit, une particularité de la source, une limite du format : tout va dans `signalements/<doc-id>.jsonl` (`lpa38 signaler`), dans chaque document touché.
- **Sources bloquées** : si un site bloque un téléchargement, ne le contourne pas (ni archive web, ni miroir, ni navigateur pour forcer). Demande à l'humain de déposer le fichier, avec le titre exact et l'URL de la page de publication officielle. Ne reconstruis jamais une URL de mémoire.
- **Installer** : seulement dans `.venv/`, à partir de `requirements.txt`.
- **Dans un worktree** (`.claude/worktrees/…`), `.venv/`, `archive/` et `dist/` n'existent pas : ils sont ignorés par git. Lance les commandes depuis la racine du worktree avec le Python du dépôt principal : `"$(dirname "$(git rev-parse --git-common-dir)")"/.venv/bin/python -m lpa38 …`. Les PDF et le cache des tableaux sont lus dans le dépôt principal. Ne crée pas de liens, n'installe rien. Un worktree part du dernier commit : ce qui n'est pas commité dans le dépôt principal n'y est pas.
- **Un document par session. Pas de commit** : l'humain relit et commite. Régler dans les autres documents un défaut trouvé dans celui-ci reste dans le cadre de la session.
- **Écriture** : français courant, phrases courtes.
