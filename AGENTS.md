# Consignes pour les agents

*Lues par tout agent qui travaille dans ce dépôt. Les règles générales sont définies ici une seule fois ; les documents ci-dessous détaillent le format et les procédures.*

Laissez-passer A38 récupère des documents publics français (PDF), les met dans un format commun et les publie pour les humains (HTML) et les agents (Markdown, JSON, Parquet), avec leur provenance.

## Ce qui fait foi

| Document | Rôle |
| --- | --- |
| `docs/format.md` | Le format générique : identifiants, blocs, tableaux, observations, contrôles, corrections, signalements. |
| `docs/collections.md` | Les règles métier des 14 collections, 7 schémas de famille, 3 types d'enregistrements et 8 séries. |
| `docs/parseur.md` | La carte du parseur : quelle fonction gère quoi. À lire avant de modifier `lpa38/`. |
| `docs/projet.md` | Ce qui reste à faire : chantiers à venir, rien qui existe déjà dans le code. |
| `worker/README.md` | Le Worker Cloudflare R2 (routage des `.jsonl` par index d'octets et déploiement). |
| `.claude/skills/nouveau-document/SKILL.md` | Faire entrer un document ou une collection (`lpa38 ingerer`, puis `metteur-au-point` uniquement pour ce qui reste `brut`). |
| `.claude/skills/revue-collection/SKILL.md` | Revue par classe de défaut, sur une ou plusieurs collections : traiter ensemble les défauts récurrents, promouvoir les corrections répétées, relire un échantillon. |
| `.claude/skills/traiter-demandes/SKILL.md` | Traiter en séquentiel les issues GitHub (`sav`) via `./scripts/gh-a38.sh`. |
| `.claude/agents/metteur-au-point.md` | Sous-agent qui règle un défaut précis (correction ou règle du parseur) jusqu'aux seuils. |
| `catalogue.json` | Les documents du corpus et leur provenance (dont `"repere": true` pour le jeu repère : le plus petit jeu où agit chaque règle du parseur). |
| `etat-corpus.jsonl` | Résumé versionné du corpus publié : une ligne par document et par série (statut, avertissements, SHA-256). |
| `referentiels/schemas/` | Les 7 schémas de famille déclaratifs (JSON) appliqués aux tableaux lors du build. |
| `referentiels/entites/` | Les 6 référentiels écrits à la main (nomenclature budgétaire, renommages, renumérotations, écarts reconnus). |
| `series/<serie>/` | Les 8 séries suivies d'une édition à l'autre, recalculées par `lpa38 series`. |
| `signalements/<doc-id>.jsonl` | Ce qu'aucun autre fichier ne garde : `defaut`, `source` (ou écart reconnu), `question`. `lpa38 signalements` les regroupe. |

> **Démarrage économe :** pour traiter un document ou une ou plusieurs collections, lis d'abord **uniquement** `.claude/skills/nouveau-document/SKILL.md`. Il dit quand lire quoi.

> **Le coût se règle par collection, pas par document.** Une édition d'une collection connue entre sans modèle (`lpa38 ingerer`) : statut `conforme`, ou `admis` si ses avertissements restent sous les seuils (`docs/format.md`, section 10). Un agent ne travaille que sur ce qui dépasse les seuils.

## Règles du dépôt

- **Retrancher avant d'ajouter.** Avant d'ajouter un fichier, une commande, un champ ou un contrôle, montre qu'aucun existant ne suffit. Un mécanisme répond à un problème vu plusieurs fois, pas à un problème prévu.
- **`corpus/` et `series/` sont générés.** On n'y modifie rien à la main : on passe par `corrections/` (surcouche) ou par le parseur (`lpa38/`).
- **Règle du parseur ou correction ?**
  - *À l'ingestion (`nouveau-document`)* : privilégier la correction manuelle (`corrections/`) pour tout défaut bloquant l'admission (`brut`) qui touche < 10 blocs/cellules dans un document (ou < 3 éditions), avec un `motif` court et homogène ; `signaler` si le défaut ne bloque pas l'admission (`admis`/`conforme`). N'écrire une règle du parseur à l'ingestion que si un défaut structurel bloque l'admission sur ≥ 3 éditions (ou ≥ 10 occurrences dans un document) et se règle proprement en ≤ ~50 lignes sans régression sur `--repere`.
  - *En revue de collection (`revue-collection`)* : passer périodiquement en revue `corrections/` et `signalements/` ; promouvoir un motif en règle du parseur seulement s'il apparaît dans ≥ 5 documents (ou ≥ 10–15 corrections) et qu'une règle propre (≤ ~50 lignes) permet de supprimer ces corrections manuelles. Sinon, garder les corrections manuelles.
- **Une règle du parseur se vérifie sur des PDF réels, pas par un test unitaire.** Toute règle de `lpa38/parseur/` ou `lpa38/collection/` appelle `compte("nom")` et agit dans au moins un document repère (`"repere": true` dans `catalogue.json`) : `build --repere` la rejoue à chaque itération. Le jeu repère est minimal : chaque document y est le seul pour au moins une règle ; on n'en ajoute pas « au cas où ». `tests/test_hygiene.py` vérifie les deux sens et nomme le document à marquer ou à retirer. Ce que le jeu repère ne couvre pas (une règle juste sur une mise en page, fausse sur une autre) se voit à la reconstruction en arrière-plan, avec la barrière de `diff-corpus`. N'écris pas de test synthétique pour une règle. `tests/` ne couvre que ce qu'une construction ne voit pas ou ne sait pas juger : outils, cache, dépôt, contrats de format, lecture des nombres et des totaux (une lecture trop lâche ferait baisser les écarts sans que la barrière le voie), gardes décidées par l'humain sans compteur (`tests/test_gardes.py`).
- **La sortie de référence fait foi.** Pour itérer vite sur le parseur : `.venv/bin/python -m unittest discover -s tests`, `.venv/bin/python -m lpa38 build --repere` puis `lpa38 diff-corpus --repere`. `build` ne rejoue que ce qui a changé : un contrôle ou un signalement seul ne rejoue que la vérification, en quelques secondes, sans repasser le parseur (`docs/parseur.md`, « Le chemin d'une construction »). **On n'attend jamais un `build` sur des centaines de documents** : on itère avec des doc-id, `--passe <nom>` ou `--repere`. Une reconstruction large (toute une famille, ex. toutes les PAP et RAP) se lance en arrière-plan (`run_in_background`), après les tests et `--repere` ; jamais `build` sans argument sauf avant publication, à la demande de l'humain. Un changement qui ne peut pas toucher la sortie des autres documents (une erreur qui faisait planter un document, une branche qu'ils ne prennent pas) ne reconstruit que les documents touchés : `build --estampiller <doc-id>…` tient les autres pour à jour, et la prochaine reconstruction large le vérifie. `diff-corpus` compare à l'état accepté (`lpa38 accepter`, après chaque agent relu ; `ingerer` accepte la première construction d'une édition nouvelle), sinon à la publication. Il sert de **barrière** : un statut qui baisse ou un contrôle qui compte plus de défauts est une régression (code 1), à régler ou justifier document par document. Jusqu'à une trentaine de documents, on relit le diff en entier ; au-delà, `diff-corpus <doc-id>… --groupes` regroupe les changements par sorte, avec un exemple par collection : chaque sorte doit améliorer la sortie, et on lit le détail d'une sorte douteuse (`diff-corpus <doc-id> --max 0`). Avant de publier : `lpa38 build`, `lpa38 diff-corpus --publie --groupes` (contre `.cache/ref/`), recalculer les séries (`lpa38 series --anomalies`), puis `lpa38 publier` (R2 + `.cache/ref/` + `etat-corpus.jsonl`). Sur une autre machine : `git pull && lpa38 sync`.
- **On publie le texte le plus juste.** Une erreur sûre de la source se corrige, jamais en silence ; on corrige celles qu'on croise, sans les chercher. La ponctuation reste telle qu'imprimée. Le fond ne se corrige jamais : il se signale. Une faute apparente se signale toujours. Détails : `docs/format.md`, section 11.
- **Une entrée de documents ou une classe de défaut par session.** L'entrée (`nouveau-document`) peut couvrir plusieurs collections à la fois : `ingerer` ne coûte pas de modèle. Une session de mise au point traite une seule classe de défaut, partout où elle agit, toutes collections confondues : c'est ce qui borne le contexte d'un agent et le périmètre d'un commit. Une erreur précise qu'on croise se corrige à la main sur place, même en session d'entrée.
- **Rien ne reste seulement dans un rapport.** Tout défaut non réglé, incohérence non couverte ou question pour l'humain va dans `signalements/<doc-id>.jsonl` (`lpa38 signaler`). On n'attend pas l'humain pour finir : sa question devient un signalement `question`.
- **Sources bloquées :** si un site bloque un téléchargement, ne le contourne pas (ni archive web, ni miroir, ni navigateur pour forcer). Demande à l'humain de déposer le fichier, avec le titre exact et l'URL officielle. Ne reconstruis jamais une URL de mémoire.
- **Environnement :** installer seulement dans `.venv/`, à partir de `requirements.txt`. Dans un worktree (`.claude/worktrees/…`), lancer les commandes depuis sa racine avec le Python du dépôt principal : `"$(dirname "$(git rev-parse --git-common-dir)")"/.venv/bin/python -m lpa38 …`, sans créer de liens ni rien installer.
- **Commits :** commiter sur `master`, en commits cohérents, sans pousser.
- **Écriture :** français courant, phrases courtes.
