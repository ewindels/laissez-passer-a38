# Consignes pour les agents

*Lues par tout agent qui travaille dans ce dépôt. Les règles détaillées sont dans les documents cités : ce fichier ne fait que les pointer.*

Laissez-passer A38 récupère des documents publics français (PDF), les met dans un format commun et les publie pour les humains (HTML) et les agents (Markdown, JSON), avec leur provenance.

## Ce qui fait foi

| Document | Rôle |
| --- | --- |
| `docs/format.md` | Le format commun : identifiants, blocs, tableaux, enregistrements, corrections, contrôles. |
| `.claude/skills/nouveau-document/SKILL.md` | La procédure pour faire entrer un document, pas à pas. |
| `.claude/skills/relire-extraction/SKILL.md` | La relecture d'une extraction par des agents légers. |
| `catalogue.json` | Les documents du corpus et leur provenance. |
| `attentes/<doc-id>.json` | Ce que la sortie de chaque document doit contenir. |

> **Démarrage économe :** pour traiter un document, lis d'abord **uniquement** `.claude/skills/nouveau-document/SKILL.md`. Il dit quand lire quoi.

## Règles du dépôt

- **`corpus/` est généré.** On n'y modifie rien à la main : on passe par `corrections/` (surcouche) ou par le parseur (`lpa38/`).
- **Règle du parseur ou correction ?** Un défaut qui reviendra dans d'autres documents devient une règle, avec une attente. Un accident propre à un document devient une correction. Voir `docs/format.md`, section 12.
- **Toute modification du parseur** : reconstruire tous les documents (`.venv/bin/python -m lpa38 build`), vérifier que toutes les attentes passent, relire `git diff corpus/`.
- **Une coquille de la source se corrige**, avec `--nature coquille-source`. La correction n'est jamais silencieuse. On ne corrige ni le fond, ni la langue du document.
- **Sources bloquées** : si un site bloque un téléchargement, ne le contourne pas (ni archive web, ni miroir, ni navigateur pour forcer). Demande à l'humain de déposer le fichier, avec le titre exact et l'URL de la page de publication officielle. Ne reconstruis jamais une URL de mémoire.
- **Installer** : seulement dans `.venv/`, à partir de `requirements.txt`.
- **Un document par session. Pas de commit** : l'humain relit et commite.
- **Écriture** : français courant, phrases courtes.
