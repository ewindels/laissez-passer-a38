---
name: nouveau-document
description: Faire entrer un ou plusieurs documents publics (PDF) dans le corpus Laissez-passer A38, un document seul, une collection ou plusieurs à la fois (« plf-2006 à 2019 vm-t2 », « plf*-vm-t2 », « toutes les PAP ») : trouver les PDF dans l'archive, puis `lpa38 ingerer` (catalogue, construction, coquilles, statut, sans agent). Des agents metteur-au-point ne servent que pour les documents qui restent `brut`, un par contrôle, pour tous les documents à la fois. À utiliser dès qu'on demande d'ajouter, d'intégrer ou de traiter un ou des documents dans laissez-passer-a38.
---

# Faire entrer des documents dans le corpus

Tu orchestres l'entrée d'un document, d'une collection ou de plusieurs collections (règles générales : `AGENTS.md`). Ne lis ni `docs/format.md`, ni `docs/parseur.md`, ni le code. Toutes les commandes se lancent depuis la racine avec `.venv/bin/python -m lpa38 …`.

## 1. Retrouver les PDF

- **Les documents.** Cherche les PDF dans `archive/` (`find archive -iname '*vm-t2*' | sort`), déduis les identifiants sur le modèle du catalogue et écarte ceux déjà présents. Un PDF absent se télécharge depuis sa page officielle dans `archive/<emetteur>/[serie/]<millesime>/<fichier>.pdf` selon `referentiels/emetteurs.json` (ex. `archive/gouvernement/plf/2026/vm-t2.pdf`).
- **La provenance** (`page_publication`, `url_pdf`, `recupere_le`, `date_publication`) n'est pas requise pour entrer : le PDF officiel dans `archive/` et son SHA-256 suffisent, et `a_completer` garde ce qui manque. Ne la cherche pas pour un PDF déjà archivé, sauf demande de l'humain. Pour un PDF que tu télécharges, note l'URL que tu as suivie et vérifie-la (`curl -sIL <url>` répond 200 avec le bon contenu).
- **Si un site bloque** (voir `AGENTS.md`, « Sources bloquées ») : passe par le navigateur si l'humain l'a ouvert ; sinon, ou au premier captcha, demande tout de suite à l'humain, en **une seule question pour tous les documents**, les fichiers absents ou métadonnées manquantes (titre exact et URL officielle). Continue sans attendre sur les PDF déjà présents ; ce qui reste inconnu va dans `a_completer`.
- **Réutilisation** : `information-publique` pour une administration ; signale tout document protégé (`cite-seulement`, non publié en entier). Un document payant ou non public (article de revue sous abonnement…) n'entre pas, même en `cite-seulement` : on le dit dans l'issue et on ne demande pas à l'humain de le déposer.

## 2. `lpa38 ingerer`

- **Collection déjà au catalogue** : donne tous les identifiants en une commande (chaque document reprend le modèle de l'édition la plus proche ; `--depuis <doc-id>` pour forcer un modèle). Au-delà de 3 documents (≈ 2 min par PDF neuf), lance en arrière-plan (`run_in_background`) et attends la fin sans sonder :
  ```bash
  .venv/bin/python -m lpa38 ingerer plf-{2006..2019}-vm-t2
  ```
- **Première édition d'une collection** : ajoute l'entrée dans `catalogue.json` sur le modèle d'une collection de la même famille (même `parseur`, ex. une PAP pour une autre PAP), puis lance `lpa38 ingerer <doc-id>`. Un éventuel parseur dédié se fait dans une session à part.
- **Plusieurs collections** : ajoute la première édition de chaque collection nouvelle, puis donne tous les identifiants à un seul `ingerer` en arrière-plan. Au-delà d'une centaine de PDF neufs, préviens l'humain : la première détection des tableaux prend environ une nuit, une fois pour toutes.

Si tous les documents finissent `admis`, passe directement à l'étape 4.

## 3. Seulement pour les documents `brut` : les `metteur-au-point`

`ingerer` (et `build`) termine par les groupes **par contrôle**, prêts à être passés tels quels à l'agent :

> Contrôle : `<nom>`. Documents au-dessus du seuil : `<doc-id>` (<détail>), … Éditions au point les plus proches : `<doc-id>`.

Pour `totaux-tableaux`, seuls les écarts de cause `structure` forment un groupe : les écarts de cause `source` restent `brut` pour la revue de collection.

**Un contrôle n'est pas une cause.** Un groupe qui couvre plusieurs collections mêle souvent des causes différentes : trie-le d'abord. Un seul agent en lecture seule (`subagent_type: "general-purpose"`) compare au PDF 20 à 30 cas pris dans plusieurs collections et éditions, nomme les causes et, pour chacune, un critère qui range automatiquement tous les cas ; le tri va dans le scratchpad, pas dans le dépôt. Chaque cause devient alors un groupe, du plus gros au plus petit. Un groupe d'une seule collection part directement.

Pour chaque groupe, lance **un** sous-agent neuf (`subagent_type: "metteur-au-point"`), au premier plan, **l'un après l'autre** (jamais en parallèle, et ne reprends jamais un agent avec SendMessage). Il applique la règle de partage correction/parseur de `AGENTS.md`, relit `diff-corpus` et signale le reste.

Après chaque agent, accepte son travail puis reconstruis les documents encore `brut` :

```bash
.venv/bin/python -m lpa38 accepter
.venv/bin/python -m lpa38 build <doc-id>…
```

Si un groupe a baissé mais reste au-dessus du seuil (budget atteint), lance un agent neuf avec le nouveau message ; s'il n'a pas baissé, laisse les documents `brut` avec leurs signalements (`lpa38 signalements <doc-id>…`).

## 4. Rendre compte

En quelques lignes :
- le statut de chaque document (et pages/blocs/enregistrements pour un document seul) ;
- ce qui reste dans `a_completer`, les contrôles admis et ce qui reste `brut` ;
- le nombre de coquilles corrigées d'office ;
- s'il y a eu des agents : corrections/règles ajoutées, documents passés sous le seuil, effet sur le reste du corpus ;
- les signalements `question` ;
- pour une ou plusieurs collections : proposer la revue (`revue-collection`), en commençant par les classes de défaut qui touchent le plus de documents ;
- les commits faits sur `master` (sans pousser), en rappelant `lpa38 publier` à l'humain.
