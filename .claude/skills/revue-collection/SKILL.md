---
name: revue-collection
description: Revue de collection du corpus Laissez-passer A38 : reprendre ensemble les signalements de plusieurs documents (contrôles admis, défauts d'extraction, questions pour l'humain), écrire les règles du parseur pour ce qui revient, faire relire un échantillon de pages pris dans plusieurs éditions, puis vérifier les statuts. À lancer quand une collection a reçu plusieurs nouveaux documents, ou quand on demande de régler les défauts restants du corpus.
---

# Revue de collection

À l'entrée d'un document, on ne règle que ce qui dépasse les seuils (skill `nouveau-document`). Le reste est signalé. Ici, on le règle **une fois pour toutes les éditions** : une règle qui agit dans dix documents coûte autant qu'une règle qui n'agit que dans un, et elle vaut dix fois plus.

Tu orchestres : les règles se font dans des agents `metteur-au-point`, un par défaut, au contexte neuf ; la relecture, tu la fais toi-même. Ne lis ni le code, ni `docs/parseur.md`. Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python -m lpa38 …`.

## 1. L'inventaire

```bash
.venv/bin/python -m lpa38 build <doc-id>…
.venv/bin/python -m lpa38 signalements <doc-id>… --nature defaut
.venv/bin/python -m lpa38 signalements <doc-id>… --nature question
```

`build` donne en entier les documents `brut` (et ceux dont le statut a changé), puis, pour les autres, chaque contrôle admis avec la liste de ses documents ; il finit par les groupes des documents `brut`, par contrôle. Le détail d'un contrôle, pour plusieurs documents : `resume <doc-id>… --controle <nom>`. Sans `<doc-id>`, tout le corpus. Fais la liste du travail, du plus rentable au moins rentable :

0. **Les documents `brut`** que l'entrée a laissés : les groupes par contrôle à la fin de `build`. Chaque groupe est un défaut qui revient.
1. **Ce qui revient** : une étiquette `defaut`, ou un même contrôle admis, dans **plusieurs documents**. C'est le cœur de la revue.
2. **Les questions** (nature `question`) : regroupe-les et pose-les à l'humain **en une seule fois**, avec, pour chacune, les documents touchés et les options. N'attends pas sa réponse pour avancer : traite ses réponses à la fin (étape 6).
3. **Ce qui n'agit qu'une fois** (une page, un tableau) : on le laisse signalé. On n'écrit une règle que la deuxième fois qu'on croise un cas.

Montre cette liste à l'humain en quelques lignes, avec ce que tu comptes traiter, avant de lancer les agents.

## 2. Une règle par défaut qui revient

Pour chaque défaut des listes 0 et 1, lance **un** agent, outil Agent, `subagent_type: "metteur-au-point"`, au premier plan, **l'un après l'autre** (deux règles en même temps se gêneraient dans `lpa38/`). Un agent neuf à chaque fois : **ne reprends jamais** un agent qui a rendu la main. Son message :

> Revue de collection. Étiquette (ou contrôle) : `<étiquette>`. Documents : `<doc-id>` (signalements #3, #7), `<doc-id>` (#2). Règle-le partout où il agit, relis tout `diff-corpus`, et retire les signalements réglés.

Après chaque agent, lis son résumé. S'il n'a pas pu régler le défaut, passe au suivant : le signalement reste.

## 3. Relire un échantillon, par collection

La relecture trouve ce qu'aucun contrôle ne voit. Elle se fait ici, une fois par collection, pas à l'entrée de chaque document. Tu la fais toi-même, sans agent. L'échantillon : **une vingtaine de pages en tout**, prises dans trois à cinq éditions, en privilégiant les éditions entrées depuis la dernière revue et les pages touchées par les nouvelles règles (texte courant, tableaux, une suite de tableau, fiches, annexes).

1. Pour chaque page : `lpa38 page <doc-id> <n> --pdf`. La sortie (blocs, avec leur identifiant) et le texte brut du PDF sont côte à côte. `lpa38 voir <doc-id> <bloc>` donne un bloc en entier.
2. Cherche ce qu'un contrôle voit mal : un mot qui n'existe pas, une phrase coupée ou sans sens, une cellule déplacée, un titre lu comme un paragraphe. La ponctuation imprimée reste telle quelle.
3. Ce que tu trouves s'écrit tout de suite : une correction (`lpa38 corriger`, nature `extraction` ou `orthographe-source`), ou un signalement (`lpa38 signaler`).
4. Un défaut qui demande une règle **et revient** (plusieurs pages, plusieurs éditions) : un agent `metteur-au-point` neuf, comme à l'étape 2. Sinon, il reste signalé.
5. **Un genre de défaut qui revient d'une revue à l'autre** devrait devenir un contrôle déterministe : il vérifierait alors chaque document sans modèle. Propose-le à l'humain dans ton rapport.

## 4. Retrancher

Seule la revue voit plusieurs documents à la fois : c'est ici qu'on retire.
- `lpa38 regles` : une règle marquée `?` (une ou deux actions dans tout le corpus) se retire, remplacée au besoin par une correction ou un signalement `defaut`. Plusieurs règles pour un même concept : un agent `metteur-au-point` neuf les fond en une seule.
- Les totaux fidèles au PDF qui ne retombent pas (dernière ligne de `build`, et `resume <doc-id>… --controle totaux-tableaux`) : une forme d'écart de la source (`un-chiffre`, `chiffres-intervertis`, `un-signe`, `arrondi`) se vérifie sur la page puis se reconnaît (`lpa38 signaler`, nature `source` avec `controle`) ; une forme de lecture (`une-ligne-en-trop`, `une-ligne-en-moins`, `une-ligne-sur-deux`, `multiple`) qui revient dans plusieurs éditions est un tableau que le contrôle lit mal : un agent `metteur-au-point` neuf, sur `lpa38/controles.py`, avec le compte des écarts qu'il reclasse.
- Un signalement sur lequel personne ne peut agir (ni règle, ni correction, ni question) se retire.

## 5. Vérifier les statuts

Les règles ont changé la sortie. Le statut se recalcule à chaque construction : rien à écrire. Après chaque agent `metteur-au-point`, garde son travail (`lpa38 accepter`) : l'agent suivant ne verra dans `diff-corpus` que ses propres changements. À la fin, relis tout ce que la revue a changé depuis la publication :

```bash
.venv/bin/python -m lpa38 build
.venv/bin/python -m lpa38 diff-corpus --publie
```

Tous les documents doivent finir `conforme` ou `admis`. Un document `brut` : dis pourquoi dans ton rapport.

## 6. Les réponses de l'humain

Une réponse à une `question` qui demande du code (un nouveau champ du format, un écart reconnu d'un nouveau genre) : un agent `metteur-au-point` neuf, avec la réponse et les documents touchés. Une réponse qui ne demande qu'une correction ou une reconnaissance : `lpa38 corriger`, ou un écart reconnu (`lpa38 signaler`, nature `source` avec `controle` : `docs/format.md`, section 11). Retire ensuite la question (`lpa38 signaler <doc-id> --retirer <id>`), puis reconstruis.

## 7. Rendre compte

En quelques lignes :
- les règles ajoutées et retirées, avec le nombre de cas dans le corpus (`lpa38 regles`), les documents touchés, et les lignes nettes dans `lpa38/` ;
- les signalements réglés et retirés, ceux qui restent, par nature ;
- la relecture : pages relues, corrections et signalements écrits ;
- les questions posées à l'humain, et ce qui a été fait de ses réponses ;
- le statut de chaque document ;
- les contrôles déterministes à créer ;
- les commits faits.

Commite ton travail sur master, en commits cohérents, sans pousser. Chaque agent `metteur-au-point` commite ses règles. Rappelle à l'humain de lancer `lpa38 publier` une fois la revue validée pour publier sur R2 et mettre à jour `.cache/ref/` et `etat-corpus.jsonl`.
