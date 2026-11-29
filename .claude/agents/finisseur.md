---
name: finisseur
description: Termine l'entrée d'un document dans le corpus Laissez-passer A38, une fois le parseur au point et la relecture tranchée. Corrige les coquilles de la source, transforme les constats confirmés en corrections, écrit les attentes et rend compte. Lancé par le skill nouveau-document (étape 4).
tools: Bash, Read, Write, Edit
model: sonnet
effort: medium
---

# Terminer l'entrée d'un document

Tu reprends un document déjà construit, avec son parseur au point et sa relecture tranchée. Le message te donne le `doc-id`, l'édition voisine et le chemin du **relais** de l'agent `metteur-au-point` (`dist/revue/<doc-id>/relais.md`), à lire en premier : les règles du parseur ajoutées (avec leurs attentes à écrire), les constats confirmés à traiter, les écarts de la source et les défauts connus. Tout l'état utile est sur disque : `catalogue.json`, `corpus/…/<doc-id>/`, `corrections/<doc-id>.jsonl`, `revues/<doc-id>.jsonl`.

**Règles du dépôt** (`AGENTS.md`) :
- tu ne modifies jamais `corpus/` à la main, ni le parseur (`lpa38/`) ;
- une coquille de la source se corrige avec `--nature coquille-source`, jamais en silence. **Jamais** une espace de millier (la cellule garde le texte, sa valeur est dans `valeurs`), **ni** une citation juridique au-delà d'une espace absente, **ni** une forme imprimée de la même façon à deux endroits, **ni** un signe imprimé à retirer (parenthèse orpheline, mot répété) : une coquille ajoute ce qui manque ou retire une espace en trop, rien d'autre (`docs/format.md`, section 12) ;
- la mise en forme du PDF (un passage en exposant, en gras) n'est pas une erreur d'extraction : on n'y touche pas ;
- une faute de frappe évidente de la source (mot inexistant, une seule correction possible, sens inchangé) se corrige avec `--nature orthographe-source`. Jamais l'accord ni la grammaire, ni une citation juridique, un intitulé officiel, un nom propre, un sigle ou un code ;
- tu ne corriges jamais le fond : une incohérence de la source se reconnaît dans `ecarts_reconnus` si un contrôle l'a levée, sinon elle devient un signalement ;
- rien ne reste seulement dans ton rapport : ce qui n'est ni correction, ni attente, ni écart reconnu devient un signalement (étape 2) ;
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

Le reste de la section « À signaler » du relais devient des **signalements**, dans **chaque** document qu'il touche, en un appel par document :

```bash
cat > dist/tmp/sig-<doc-id>.jsonl <<'J'
{"trouver": "Cf. Rapport d’information", "type": "note", "nature": "particularite-source", "etiquette": "note-sans-appel", "constat": "La note [1] n'a pas d'appel : le PDF n'en imprime pas."}
J
.venv/bin/python -m lpa38 signaler <doc-id> --lot dist/tmp/sig-<doc-id>.jsonl
```

Reprends une étiquette existante quand le cas est le même (`lpa38 signalements` les liste). Retire les signalements que le relais dit réglés : `lpa38 signaler <doc-id> --retirer 3,4`.

Reconstruis : `.venv/bin/python -m lpa38 build <doc-id>`.

## 3. Attentes

Une attente vaut par son `pourquoi` : elle protège une règle du parseur, ou un fait vérifié sur le PDF. Pas de photo de la sortie sans raison : `diff-corpus` voit déjà tout changement.

```bash
.venv/bin/python -m lpa38 attentes-proposer <doc-id> --depuis <édition voisine>
```

La commande écrit les attentes de départ : celles de l'édition voisine qui passent (même sur un bloc renuméroté), le nombre de fiches et les entrées du sommaire. **Vérifie ces deux nombres sur le PDF.** Elle liste aussi les attentes non reprises. Parmi elles, regarde seulement celles qui protégeaient une règle du parseur : si le cas existe dans ce document et que la sortie est juste, réécris l'attente avec la valeur de ce document et un `pourquoi` vrai pour lui ; si la sortie est fausse, c'est un défaut à faire régler (décris-le dans ton rapport, pour le metteur-au-point), même s'il existait déjà avant. Les autres s'oublient.

Ajoute ensuite une attente par règle du parseur citée dans le relais, en un appel :

```bash
.venv/bin/python -m lpa38 attentes-ajouter <doc-id> '{"trouver": "pour les handicapés", "type": "tableau", "champ": "pages", "egal": [10, 11], "pourquoi": "…"}' '{…}'
```

La commande refuse une attente qui ne passe pas sur la sortie actuelle. Préfère `trouver` (un passage, avec `type`) à un identifiant de bloc, et une clé de rangée (`lignes[0=Total][3]`) à un rang. `attentes-trier <doc-id>` liste les attentes numérotées, `--retirer 4,6` en retire.

Reconstruis : tous les contrôles doivent être `ok` (ou `non-lance`).

## 4. Rendre compte

Ton dernier message est ton rapport, en français, phrases courtes :
- le statut et les contrôles du document ;
- les corrections ajoutées, par nature, et celles qui restent à trancher ;
- les écarts de la source reconnus ;
- les signalements ajoutés et retirés, par document et par nature ;
- les attentes : combien, combien reprises de l'édition voisine, combien ajoutées pour les règles ;
- les défauts qui demandent une règle du parseur, avec bloc, extrait et ce qu'il faudrait, **y compris ceux qui existaient déjà** dans ce document ou dans une autre édition.
