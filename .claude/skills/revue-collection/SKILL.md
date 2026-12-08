---
name: revue-collection
description: Revue par classe de défaut du corpus Laissez-passer A38, sur une ou plusieurs collections (ex. toutes les PAP et RAP) : reprendre ensemble les signalements et corrections manuelles de plusieurs documents (contrôles admis, défauts d'extraction, questions pour l'humain), promouvoir en règle du parseur ce qui revient assez souvent, faire relire un échantillon de pages pris dans plusieurs éditions, puis vérifier les statuts. À lancer quand une ou plusieurs collections ont reçu de nouveaux documents, ou quand on demande de régler les défauts restants du corpus.
---

# Revue de collection

À l'entrée d'un document (`nouveau-document`), on ne règle que ce qui bloque l'admission. Ici, on traite ensemble les défauts récurrents, **par classe de défaut et non par collection** : une même règle sert toutes les collections d'une famille (PAP et RAP partagent un parseur), on évalue la promotion des corrections manuelles répétées (seuils dans `AGENTS.md`), et on relit un échantillon de pages.

Tu orchestres : les modifications du parseur passent par des agents `metteur-au-point` neufs ; tu fais la relecture toi-même. Ne lis ni le code ni `docs/parseur.md`. Commandes depuis la racine avec `.venv/bin/python -m lpa38 …`.

## 1. L'inventaire

```bash
.venv/bin/python -m lpa38 build <doc-id>…
.venv/bin/python -m lpa38 signalements <doc-id>… --nature defaut
.venv/bin/python -m lpa38 signalements <doc-id>… --nature question
```

Inspecte aussi les motifs répétés dans `corrections/<doc-id>.jsonl` des documents concernés. Classe le travail par rentabilité :

0. **Les documents `brut`** restants (groupes par contrôle en fin de `build`).
1. **Les défauts qui reviennent** : étiquette `defaut` ou contrôle admis touchant plusieurs documents, ou motif dans `corrections/` présent dans ≥ 5 documents (ou ≥ 10–15 corrections) éligible à une promotion en règle (`AGENTS.md`).
2. **Les questions** (`nature: question`) : regroupe-les et pose-les à l'humain **en une seule fois** (documents touchés et options). Continue sans attendre sa réponse ; traite ses réponses à l'étape 6.
3. **Les cas rares** : laisse-les en correction manuelle ou signalés.

Présente brièvement ce plan à l'humain avant de lancer les agents.

## 2. Une règle par défaut récurrent

Pour chaque défaut des listes 0 et 1, lance **un** agent neuf (`subagent_type: "metteur-au-point"`), au premier plan, **l'un après l'autre** (ne reprends jamais un agent qui a rendu la main) :

> Revue de collection. Étiquette (ou contrôle / motif de correction) : `<étiquette>`. Documents : `<doc-id>` (signalements #3, #7), `<doc-id>` (#2). Règle-le partout où il agit (ou garde les corrections manuelles si la règle dépasserait ~50 lignes), relis tout `diff-corpus`, et retire les signalements ou corrections devenus obsolètes.

Après chaque agent relu, enregistre son travail (`lpa38 accepter`) avant de lancer le suivant.

## 3. Relire un échantillon, par collection

Tu la fais toi-même, sans agent : **une vingtaine de pages par famille de documents**, prises dans trois à cinq éditions de collections différentes et d'époques différentes (en privilégiant les éditions récentes et les pages touchées par de nouvelles règles : texte, tableaux, suites de tableaux, fiches, annexes).

1. `lpa38 page <doc-id> <n> --pdf` (et `lpa38 voir <doc-id> <bloc>` pour un bloc entier).
2. Repère ce qu'un contrôle voit mal : mot tronqué, phrase coupée, cellule déplacée, titre lu comme paragraphe (la ponctuation imprimée reste telle quelle).
3. Écris tout de suite une correction (`lpa38 corriger`, `extraction` ou `orthographe-source`, `motif` court et homogène) ou un signalement (`lpa38 signaler`).
4. Si un même défaut revient massivement (seuils de `AGENTS.md`), lance un agent `metteur-au-point` neuf.
5. Propose un nouveau contrôle déterministe si une même classe de défaut revient d'une revue à l'autre.

## 4. Retrancher

- `lpa38 regles` : une règle marquée `?` (1 ou 2 actions dans tout le corpus) se retire, remplacée au besoin par une correction ou un signalement. Plusieurs règles pour un même concept se fusionnent via un agent `metteur-au-point`.
- Totaux de cause `source` (`resume <doc-id>… --controle totaux-tableaux`) : vérifie sur la page ; reconnais les fautes de la source (`lpa38 signaler`, nature `source` avec `controle`), ou confie à un agent `metteur-au-point` une lecture manquante dans `lpa38/structure.py` si elle revient dans plusieurs éditions.
- Retire tout signalement sur lequel personne ne peut agir.

## 5. Vérifier les statuts

```bash
.venv/bin/python -m lpa38 build <doc-id>…
.venv/bin/python -m lpa38 diff-corpus --publie <doc-id>…
```

Seulement les documents revus (et ceux d'une passe touchée : `--passe <nom>`), jamais `build` sans argument : le build complet ne se fait qu'avant publication, à la demande de l'humain. Sur plus d'une trentaine de documents, lance `build` en arrière-plan et relis `diff-corpus <doc-id>… --groupes` (barrière : aucune régression des contrôles ; puis chaque sorte de changement). Tous les documents doivent finir `conforme` ou `admis` (sinon explique pourquoi).

## 6. Les réponses de l'humain

Une réponse qui demande du code passe par un agent `metteur-au-point` neuf ; sinon `lpa38 corriger` ou écart reconnu (`lpa38 signaler`, `docs/format.md`, section 11). Retire ensuite la question (`lpa38 signaler <doc-id> --retirer <id>`) et reconstruis.

## 7. Rendre compte

En quelques lignes : règles ajoutées/retirées (`lpa38 regles`, lignes nettes dans `lpa38/`), corrections promues ou ajoutées, signalements réglés/restants, échantillon relu, réponses de l'humain traitées, statuts finaux, contrôles à créer, commits faits sur `master` (sans pousser) et rappel de `lpa38 publier`.
