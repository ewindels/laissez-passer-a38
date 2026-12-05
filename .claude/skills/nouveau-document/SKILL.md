---
name: nouveau-document
description: Faire entrer un ou plusieurs documents publics (PDF) dans le corpus Laissez-passer A38, un document seul ou toute une collection (« plf-2006 à 2019 vm-t2 », « plf*-vm-t2 ») : retrouver leur source officielle, puis `lpa38 ingerer` (catalogue, construction, coquilles, statut, sans agent). Des agents metteur-au-point ne servent que pour les documents qui restent `brut`, un par contrôle, pour toutes les éditions à la fois. À utiliser dès qu'on demande d'ajouter, d'intégrer ou de traiter un ou des documents dans laissez-passer-a38.
---

# Faire entrer des documents dans le corpus

**Le coût se règle par collection, pas par document.** Une édition d'une collection connue entre sans modèle : `lpa38 ingerer` fait tout. Un agent ne travaille que sur ce qui dépasse les seuils (`docs/format.md`, section 10), et pour **toutes les éditions à la fois** : une règle vue dans dix éditions se compte, une règle vue dans une seule se devine. Ce qui reste sous les seuils est signalé, et se règle en **revue de collection** (skill `revue-collection`).

**Un document ou une collection par session.** Tu ne lis ni `docs/format.md`, ni `docs/parseur.md`, ni le code. Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python` (à créer au besoin : `python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt`). Ce skill ne demande que des commandes : un modèle léger suffit pour la session.

## 1. Retrouver les PDF et leur source officielle

- **Les documents.** La demande donne un identifiant, une liste, ou une forme (« plf-2006 à 2019 vm-t2 », « plf*-vm-t2 »). Cherche les PDF dans `archive/` (`find archive -iname '*vm-t2*' | sort`), et déduis-en les identifiants, sur le modèle de ceux du catalogue (`plf-2019-vm-t2` pour `archive/plf/2019/vm-t2.pdf`). Écarte ceux qui sont déjà au catalogue. Un PDF absent : télécharge-le depuis sa page officielle, dans `archive/<famille>/<millesime>/<fichier>.pdf` (ex. `archive/plf/2027/pap-defense.pdf`, `archive/ccomptes/2025/neb-travail.pdf`).
- **La provenance**, pour `catalogue.json` : `page_publication` (la page HTML officielle), `url_pdf` (le lien direct), `recupere_le` et `date_publication`. **Ne reconstruis jamais une URL de mémoire.** Vérifie-la : `curl -sIL <url>` doit répondre 200 avec le bon contenu. Si tu télécharges le PDF, son SHA-256 doit être celui du fichier local.
- **Si un site bloque** (anti-robots, certificat ; budget.gouv.fr est derrière Incapsula), ne le contourne pas : ni archive web, ni miroir, ni navigateur pour forcer. **Demande tout de suite** à l'humain, en **une seule question pour tous les documents**, ce qui manque : les fichiers absents de `archive/`, ou les URL des pages de publication et les dates, avec le titre exact de chaque document. N'attends pas sa réponse pour les PDF déjà là : continue. Ce qui reste inconnu va dans `a_completer`.
- **Réutilisation** : un document d'administration est une `information-publique` (Licence Ouverte). Pour une étude universitaire ou de think tank sans licence libre, `cite-seulement` : signale-le, car il ne doit pas être publié en entier.

## 2. `lpa38 ingerer`

**Une autre édition de la même collection est déjà au catalogue ?** Donne tous les identifiants en une commande :

```bash
.venv/bin/python -m lpa38 ingerer plf-{2006..2019}-vm-t2
```

Chaque document s'inscrit au catalogue sur le modèle de l'édition construite la plus proche de sa collection. Pour un document seul, tu peux nommer le modèle : `--depuis <doc-id>`. **La première lecture d'un PDF prend environ deux minutes** (ses tableaux sont ensuite en cache) : pour plus de trois documents, lance la commande en arrière-plan (Bash, `run_in_background`) et attends sa fin, sans la sonder.

Sinon (première édition d'une collection), ajoute d'abord l'entrée à la main sur le modèle de `plf-2026-vm-t2` (identifiant et collection : `docs/format.md`, section 3 ; `parseur` vide pour le parseur générique), puis `lpa38 ingerer <doc-id>`. Une série de fiches sans parseur dédié se construit d'abord en générique : propose à l'humain d'écrire le parseur dans une session à part.

Pour chaque document, la commande le construit (la construction corrige d'office les coquilles de la source), puis lance la passe de collection (contrôles entre éditions, statut à partir des seuils, pour toutes les éditions de la collection). Elle rend le statut de chacun et un bilan. Complète ensuite la provenance vérifiée dans `catalogue.json`, puis reconstruis (`lpa38 build <doc-id>…`).

- **Tous `conforme` ou `admis`** : c'est fini. Passe à l'étape 4.
- **Des `brut`** : un contrôle dépasse son seuil. Étape 3.

## 3. Seulement pour les documents `brut` : les `metteur-au-point`

`ingerer` (et `build`) finit par les groupes, **par contrôle** et non par document, dans l'ordre où les traiter (`continuite-collection` d'abord : des fiches non lues changent tous les autres contrôles ; puis du contrôle qui touche le plus de documents au moins). Chaque groupe est déjà le message de son agent :

> Contrôle : `<nom>`. Documents au-dessus du seuil : `<doc-id>` (<détail>), `<doc-id>` (<détail>)… Éditions au point les plus proches : `<doc-id>`.

Pour `totaux-tableaux`, seuls comptent les tableaux dont un écart a pour cause la **structure** (une cellule mal extraite, ou un total que la structure ne sait pas lire) : un écart de cause `source` (cellules saines, forme d'une faute de frappe) est une faute probable de la source, et aucune règle du parseur n'y peut rien. La dernière ligne les liste, document par document, **sans agent** : ils restent `brut` et vont à la revue de collection.

N'écris pas de script pour lire les statuts : la sortie d'`ingerer` les donne. Pour chaque groupe, lance **un** agent neuf, outil Agent, `subagent_type: "metteur-au-point"`, au premier plan, **l'un après l'autre** (deux agents en même temps se gêneraient dans `lpa38/`), avec ce message tel quel.

Il écrit les règles qui ramènent ce contrôle sous son seuil dans ces documents, relit ce qu'elles changent (`diff-corpus`), et signale le reste. Quand il a rendu la main, garde son travail comme état accepté, puis reconstruis **tous** les documents encore `brut` : la sortie redonne les groupes, car une règle en règle souvent plusieurs.

```bash
.venv/bin/python -m lpa38 accepter
.venv/bin/python -m lpa38 build <doc-id>…
```

`ingerer` a déjà accepté la première construction des éditions nouvelles. `diff-corpus` compare à l'état accepté : chaque agent ne voit que ce que ses propres règles changent, y compris dans les éditions qui ne sont pas encore publiées.

**Ne reprends jamais un agent** avec SendMessage : son contexte est plein, un agent neuf coûte moins. Un agent s'arrête à deux mécanismes (son budget) : si un groupe a baissé (moins de documents, ou moins de défauts) mais reste au-dessus du seuil, lance un agent neuf avec le message que la reconstruction redonne. Un groupe qu'un agent n'a pas fait baisser ne se relance pas : ses documents restent `brut`, avec la raison qu'il donne. Un agent qui laisse des éditions au-dessus du seuil sans signalement n'a pas fini : vérifie (`lpa38 signalements <doc-id>…`) et, au besoin, signale toi-même avec sa raison. Ce qu'un agent laisse (une question pour l'humain, un chantier du format, un défaut non réglé) est dans les signalements (`question`, `defaut`) : la revue de collection s'en chargera.

## 4. Rendre compte

En quelques lignes, à partir de la sortie de `ingerer` :

- le statut de chaque document (le bilan) ; pour un document seul, ses nombres : pages, blocs, enregistrements ;
- ce qui reste dans `a_completer` ;
- les contrôles admis, et ce qui dépasse encore les seuils ;
- le nombre de coquilles corrigées d'office ;
- s'il y a eu des agents : leurs règles, les documents qu'elles ont fait passer, leur effet sur les autres documents ;
- les signalements `question` : les questions pour l'humain ;
- pour une collection : propose la revue de collection (skill `revue-collection`) dans une session à part ;
- les commits faits.

Commite ton travail sur master, en commits cohérents (catalogue, corrections, signalements, règles éventuelles), sans pousser. `corpus/` et `series/` ne sont pas versionnés dans git : rappelle à l'humain de lancer `lpa38 publier` (pousse sur R2 et met à jour `.cache/ref/` et `etat-corpus.jsonl`) une fois la session validée.
