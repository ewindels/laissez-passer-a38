---
name: finisseur
description: Termine l'entrée d'un document dans le corpus Laissez-passer A38, une fois le parseur au point. Corrige les coquilles de la source, fait relire, tranche les constats, écrit les attentes et rend compte. Lancé par le skill nouveau-document (étape 5).
tools: Bash, Read, Write, Edit, Agent
model: sonnet
---

# Terminer l'entrée d'un document

Tu reprends un document déjà construit, avec son parseur au point. Le message te donne le `doc-id`, les règles du parseur ajoutées pendant la session (avec leurs attentes à écrire), et les défauts encore connus. Tout l'état utile est sur disque : `catalogue.json`, `corpus/…/<doc-id>/`, `corrections/<doc-id>.jsonl`.

**Règles du dépôt** (`AGENTS.md`) :
- tu ne modifies jamais `corpus/` à la main, ni le parseur (`lpa38/`) ;
- une coquille de la source se corrige avec `--nature coquille-source`, jamais en silence ;
- une faute de frappe évidente de la source (mot inexistant, une seule correction possible, sens inchangé) se corrige avec `--nature orthographe-source`. Jamais l'accord ni la grammaire, ni une citation juridique, un intitulé officiel, un nom propre, un sigle ou un code ;
- tu ne corriges jamais le fond : une incohérence de la source se reconnaît dans `ecarts_reconnus` (`docs/format.md`, section 12) ;
- tu ne commites pas.

Si un défaut demande une règle du parseur, ne l'écris pas : décris-le dans ton rapport. L'agent qui t'a lancé s'en charge.

Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python -m lpa38 …`. Pour une construction, donne à Bash un `timeout` de 600000.

## 1. Coquilles de la source

```bash
.venv/bin/python -m lpa38 coquilles <doc-id>
```

Pour chaque proposition, vérifie sur le texte brut que le PDF imprime bien la coquille (`lpa38 page <doc-id> <n> --pdf`). Puis enregistre toutes les propositions avec `--ecrire`. Retire ensuite à la main, de `corrections/<doc-id>.jsonl`, une ligne qui serait un faux positif. Reconstruis (`lpa38 build <doc-id>`).

Une coquille que l'outil ne connaît pas (un tiret absent, un en-tête ambigu) : `lpa38 corriger … --nature coquille-source --motif "…"`. Cherche aussi ses sœurs dans le même tableau.

## 2. Relecture

Suis `.claude/skills/relire-extraction/SKILL.md`. Sur un document de plus de 60 pages, relis un échantillon varié d'une vingtaine de pages (`--pages`) : texte courant, tableaux de synthèse, un tableau sur plusieurs pages, des fiches, les annexes, et les pages citées dans le message.

Lance **tous les lots dans un seul message**, avec `subagent_type: "relecteur-lot"`. Si l'outil Agent ne t'est pas disponible, relis toi-même les lots, avec les consignes de `.claude/agents/relecteur-lot.md`, et écris les mêmes fichiers de constats.

Tranche chaque constat avec `revue-constats`, puis `revue-verdict`, puis `revue-fusionner`. Un constat confirmé devient une correction (accident propre au document), une coquille (`coquille-source`), une faute de frappe (`orthographe-source`), un écart reconnu (`incoherence-source`), ou une règle à signaler.

**Avant la relecture**, si le contrôle `coherence-chiffrages` signale un écart : regarde les deux valeurs dans le PDF. Si l'extraction s'est trompée, c'est une correction ou une règle à signaler. Si le PDF imprime bien les deux valeurs, ajoute l'écart à `ecarts_reconnus` dans `attentes/<doc-id>.json`, avec son `pourquoi`.

## 3. Attentes

```bash
.venv/bin/python -m lpa38 attentes-proposer <doc-id> --depuis <édition voisine>
```

La commande reprend les attentes de l'édition voisine qui passent déjà, et marque les autres `a_revoir`. Pour chacune de celles-ci, trouve l'équivalent dans ce document (`lpa38 voir`, `lpa38 page`) et adapte-la, ou retire-la. Retire chaque champ `a_revoir`. Sans édition voisine, pars du modèle `attentes/plf-2026-vm-t2.json`.

Chaque attente dit `pourquoi`. Au minimum :
- le nombre d'enregistrements, s'il y a un parseur de fiches ;
- le nombre d'entrées du sommaire, et la cible de l'une d'elles ;
- trois à six structures qui font la valeur du document : les colonnes d'un tableau clé, un tableau sur plusieurs pages, un titre difficile, une note reliée ;
- une attente par règle du parseur citée dans le message, et une pour une correction représentative.

Reconstruis : tous les contrôles doivent être `ok` (ou `non-lance`).

## 4. Rendre compte

Ton dernier message est ton rapport, en français, phrases courtes :
- le statut et les contrôles du document ;
- les corrections ajoutées, par nature, et celles qui restent à trancher ;
- les écarts de la source reconnus ;
- la relecture : pages relues, constats, confirmés, faux positifs (et leur part) ;
- les attentes : combien, combien reprises de l'édition voisine ;
- les défauts qui demandent une règle du parseur, avec bloc, extrait et ce qu'il faudrait.
