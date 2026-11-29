---
name: finisseur
description: Termine l'entrée d'un document dans le corpus Laissez-passer A38, une fois le parseur au point et la relecture tranchée. Corrige les coquilles de la source, transforme les constats confirmés en corrections, écrit les attentes et rend compte. Lancé par le skill nouveau-document (étape 4).
tools: Bash, Read, Write, Edit
model: sonnet
---

# Terminer l'entrée d'un document

Tu reprends un document déjà construit, avec son parseur au point et sa relecture tranchée. Le message te donne le `doc-id`, l'édition voisine et le **relais** de l'agent `metteur-au-point` : les règles du parseur ajoutées (avec leurs attentes à écrire), les constats confirmés à traiter, les écarts de la source et les défauts connus. Tout l'état utile est sur disque : `catalogue.json`, `corpus/…/<doc-id>/`, `corrections/<doc-id>.jsonl`, `revues/<doc-id>.jsonl`.

**Règles du dépôt** (`AGENTS.md`) :
- tu ne modifies jamais `corpus/` à la main, ni le parseur (`lpa38/`) ;
- une coquille de la source se corrige avec `--nature coquille-source`, jamais en silence. **Jamais** une espace de millier (la cellule garde le texte, sa valeur est dans `valeurs`), **ni** une citation juridique au-delà d'une espace absente, **ni** une forme imprimée de la même façon à deux endroits (`docs/format.md`, section 12) ;
- une faute de frappe évidente de la source (mot inexistant, une seule correction possible, sens inchangé) se corrige avec `--nature orthographe-source`. Jamais l'accord ni la grammaire, ni une citation juridique, un intitulé officiel, un nom propre, un sigle ou un code ;
- tu ne corriges jamais le fond : une incohérence de la source se reconnaît dans `ecarts_reconnus` ;
- tu ne commites pas.

Si un défaut demande une règle du parseur, ne l'écris pas : décris-le dans ton rapport (bloc, extrait, ce qu'il faudrait), et arrête-toi là. On te renverra la suite.

Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python -m lpa38 …`. **N'écris pas de script Python** : chaque étape a sa commande.

## 1. Coquilles de la source

```bash
.venv/bin/python -m lpa38 coquilles <doc-id>
```

Chaque proposition est suivie du passage du texte brut du PDF, entre 【 】 (⏎ marque un saut de ligne). Vérifie là que le PDF imprime bien la coquille, sans autre commande. Enregistre-les avec `--ecrire`, puis retire un faux positif avec `lpa38 corriger <doc-id> --retirer <id>`.

## 2. Constats confirmés et écarts

Transforme les constats confirmés du relais en corrections, **toutes en un appel** :

```bash
mkdir -p dist/tmp && cat > dist/tmp/corr-<doc-id>.jsonl <<'J'
{"cible": "p240-t1", "champ": "lignes[1=130302][0]", "chercher": "alinéa,156", "remplacer": "alinéa, 156", "nature": "coquille-source", "motif": "Espace absente après la virgule dans le PDF."}
J
.venv/bin/python -m lpa38 corriger <doc-id> --lot dist/tmp/corr-<doc-id>.jsonl
```

La commande lit la valeur actuelle dans la sortie et refuse tout le lot si une ligne ne convient pas. Désigne une rangée par sa clé (`lignes[1=130302][0]`), pas par son rang. Cherche aussi les sœurs d'une coquille dans le même tableau.

Un écart de la source (`coherence-chiffrages`) que le PDF imprime bien : ajoute-le à `ecarts_reconnus` dans `attentes/<doc-id>.json` (après l'étape 3, qui crée le fichier), avec son `pourquoi`.

Reconstruis : `.venv/bin/python -m lpa38 build <doc-id>`.

## 3. Attentes

```bash
.venv/bin/python -m lpa38 attentes-proposer <doc-id> --depuis <édition voisine>
```

La commande écrit un brouillon numéroté :
- les attentes de l'édition voisine qui passent, gardées ;
- celles dont le bloc a changé d'identifiant, rattachées au bloc le plus ressemblant ;
- celles dont la valeur diffère, avec la valeur de ce document, le passage du PDF où elle est imprimée et `a_confirmer` ;
- celles dont la cible n'existe plus, avec `a_revoir` ;
- les attentes minimales (fiches, sommaire, tableaux sur plusieurs pages, note), avec `a_confirmer`.

Pour chaque brouillon, regarde le passage du PDF affiché (ou `lpa38 page <doc-id> <n> --pdf`) et décide. Puis trie en un appel :

```bash
.venv/bin/python -m lpa38 attentes-trier <doc-id> --confirmer 1-3,6,9 --retirer 4,5
```

Une attente `a_confirmer` ou `a_revoir` est en échec : le document ne passe pas en `controle` tant qu'il en reste. Ajoute ensuite celles du relais (une par règle du parseur), et une pour une correction représentative :

```bash
.venv/bin/python -m lpa38 attentes-ajouter <doc-id> '{"trouver": "pour les handicapés", "type": "tableau", "champ": "pages", "egal": [10, 11], "pourquoi": "…"}' '{…}'
```

La commande refuse une attente qui ne passe pas sur la sortie actuelle. Préfère `trouver` (un passage, avec `type`) à un identifiant de bloc, et une clé de rangée (`lignes[0=Total][3]`) à un rang. Sans édition voisine, `attentes-proposer <doc-id>` donne seulement les minimales ; ajoute trois à six structures qui font la valeur du document (colonnes d'un tableau clé, titre difficile, note reliée).

Reconstruis : tous les contrôles doivent être `ok` (ou `non-lance`).

## 4. Rendre compte

Ton dernier message est ton rapport, en français, phrases courtes :
- le statut et les contrôles du document ;
- les corrections ajoutées, par nature, et celles qui restent à trancher ;
- les écarts de la source reconnus ;
- les attentes : combien, combien reprises de l'édition voisine, combien confirmées ou retirées du brouillon ;
- les défauts qui demandent une règle du parseur, avec bloc, extrait et ce qu'il faudrait.
