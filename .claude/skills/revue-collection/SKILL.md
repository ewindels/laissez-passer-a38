---
name: revue-collection
description: Revue de collection du corpus Laissez-passer A38 : reprendre ensemble les signalements de plusieurs documents (contrôles admis, défauts d'extraction, questions pour l'humain), écrire les règles du parseur pour ce qui revient, faire relire un échantillon de pages pris dans plusieurs éditions, puis vérifier les statuts. À lancer quand une collection a reçu plusieurs nouveaux documents, ou quand on demande de régler les défauts restants du corpus.
---

# Revue de collection

À l'entrée d'un document, on ne règle que ce qui dépasse les seuils (skill `nouveau-document`). Le reste est signalé. Ici, on le règle **une fois pour toutes les éditions** : une règle qui agit dans dix documents coûte autant qu'une règle qui n'agit que dans un, et elle vaut dix fois plus.

**Pas de commit** : l'humain relit et commite. Tu orchestres : les règles se font dans des agents `metteur-au-point`, un par défaut, au contexte neuf ; le tri de la relecture dans un agent `finisseur`. Ne lis ni le code, ni `docs/parseur.md`. Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python -m lpa38 …`.

## 1. L'inventaire

```bash
.venv/bin/python -m lpa38 build | grep -v "^   ·"
.venv/bin/python -m lpa38 signalements <doc-id>… --nature defaut
.venv/bin/python -m lpa38 signalements <doc-id>… --nature question
```

`build` donne le statut de chaque document et ses contrôles en avertissement : ceux d'un document `admis` sont les contrôles admis. Sans `<doc-id>`, tout le corpus. Fais la liste du travail, du plus rentable au moins rentable :

0. **Les documents `brut`** que l'entrée a laissés : leurs contrôles au-dessus des seuils (ligne `admission`), regroupés par contrôle. Chaque groupe est un défaut qui revient.
1. **Ce qui revient** : une étiquette `defaut`, ou un même contrôle admis, dans **plusieurs documents**. C'est le cœur de la revue.
2. **Les questions** (nature `question`) : regroupe-les et pose-les à l'humain **en une seule fois**, avec, pour chacune, les documents touchés et les options. N'attends pas sa réponse pour avancer : traite ses réponses à la fin (étape 5).
3. **Ce qui n'agit qu'une fois** (une page, un tableau) : on le laisse signalé. On n'écrit une règle que la deuxième fois qu'on croise un cas.

Montre cette liste à l'humain en quelques lignes, avec ce que tu comptes traiter, avant de lancer les agents.

## 2. Une règle par défaut qui revient

Pour chaque défaut des listes 0 et 1, lance **un** agent, outil Agent, `subagent_type: "metteur-au-point"`, au premier plan, **l'un après l'autre** (deux règles en même temps se gêneraient dans `lpa38/`). Un agent neuf à chaque fois : **ne reprends jamais** un agent qui a rendu la main. Son message :

> Revue de collection. Étiquette (ou contrôle) : `<étiquette>`. Documents : `<doc-id>` (signalements #3, #7), `<doc-id>` (#2). Règle-le partout où il agit, relis tout `diff-corpus`, et retire les signalements réglés.

Après chaque agent, lis son résumé. S'il n'a pas pu régler le défaut, passe au suivant : le signalement reste.

## 3. Relire un échantillon, par collection

La relecture par des modèles trouve ce qu'aucun contrôle ne voit. Elle se fait ici, une fois par collection, pas à l'entrée de chaque document. L'échantillon : **une vingtaine de pages en tout**, prises dans trois à cinq éditions, en privilégiant les éditions entrées depuis la dernière revue et les pages touchées par les nouvelles règles (texte courant, tableaux, une suite de tableau, fiches, annexes).

1. Pour chaque édition retenue : `lpa38 revue-preparer <doc-id> --pages … --nouvelle` (ou `--ajouter`).
2. Lance **tous** les lots de toutes les éditions **dans un seul message** : un appel Agent par lot, `subagent_type: "relecteur-lot"`, au premier plan. Le message, en chemins absolus : « Lot : `/…/dist/revue/<doc-id>/lots/lot-NNN.md`. Constats : `/…/dist/revue/<doc-id>/constats/lot-NNN.json`. » Attends qu'ils aient tous rendu ; relance une fois un lot en échec.
3. Lance **un** agent `finisseur`, au premier plan : « Revue de collection. Constats à trancher : `<doc-id>`, `<doc-id>`… ». Il tranche chaque constat sur le texte brut du PDF, écrit les corrections et les signalements, et rend la liste des défauts qui demandent une règle.
4. Un défaut qui demande une règle **et revient** (plusieurs pages, plusieurs éditions) : un agent `metteur-au-point` neuf, comme à l'étape 2. Sinon, il reste signalé.
5. **Les coquilles corrigées d'office** : lis le haut de `lpa38 coquilles <doc-id>… --max 15` (les formes rares, donc suspectes). Un faux positif s'écarte par un refus (`docs/format.md`, section 12) ; un faux positif qui revient se règle dans `lpa38/coquilles.py`. Une erreur que tu croises et qui revient dans plusieurs éditions devient une règle de `coquilles.py` (un agent `metteur-au-point`) ; un cas précis, une correction à la main.
6. **Un genre de constat qui revient d'une revue à l'autre** devrait devenir un contrôle déterministe : il vérifierait alors chaque document sans modèle. Propose-le à l'humain dans ton rapport.

## 4. Vérifier les statuts

Les règles ont changé la sortie. Le statut se recalcule à chaque construction : rien à écrire.

```bash
.venv/bin/python -m lpa38 build | grep -v "^   ·"
.venv/bin/python -m lpa38 diff-corpus
```

Tous les documents doivent finir `conforme` ou `admis`. Un document `brut` : dis pourquoi dans ton rapport.

## 5. Les réponses de l'humain

Une réponse à une `question` qui demande du code (un nouveau champ du format, un écart reconnu d'un nouveau genre) : un agent `metteur-au-point` neuf, avec la réponse et les documents touchés. Une réponse qui ne demande qu'une correction ou une reconnaissance : `lpa38 corriger`, ou un écart reconnu (`lpa38 signaler`, nature `source` avec `controle` : `docs/format.md`, section 12). Retire ensuite la question (`lpa38 signaler <doc-id> --retirer <id>`), puis reconstruis.

## 6. Rendre compte

En quelques lignes :
- les règles ajoutées, avec le nombre de cas dans le corpus (`lpa38 regles`) et les documents touchés ;
- les signalements réglés et retirés, ceux qui restent, par nature ;
- la relecture : pages relues, constats, confirmés, faux positifs ;
- les questions posées à l'humain, et ce qui a été fait de ses réponses ;
- le statut de chaque document ;
- les contrôles déterministes à créer ;
- les fichiers à relire avant le commit.
