# État du corpus

Ce dossier suit les problèmes que des détecteurs trouvent dans le corpus, document par document. Il est écrit par
l'atelier (`a38md.etat`) et se met à jour dans chaque *pull request* qui le change. Seul `decisions.jsonl`
s'écrit à la main.

- `resume.md` : les points par famille de tableaux, et les anomalies par détecteur et par cause.
- `documents/<chemin du document>.jsonl` : les anomalies d'un document, au même chemin que le document dans
  `documents/`. Une ligne par anomalie, triée par détecteur et par `id`. Une anomalie qui touche deux documents
  (une contradiction) est dans les deux fichiers, avec le même `id`. Un document sans anomalie n'a pas de fichier.
- `decisions.jsonl` : les décisions prises sur des anomalies (ci-dessous).

L'`id` d'une anomalie est stable : il ne dépend que du détecteur et de ce qu'elle désigne. Les points eux-mêmes
ne sont pas ici : chaque valeur d'un tableau, avec ses tags (`referentiels/vocabulaires/`).

## État ou issue

Un problème qu'un détecteur voit se suit ici, pas dans une *issue* : il apparaît quand il entre dans le corpus et
disparaît quand il est réglé. Les *issues* servent à ce qu'aucun détecteur ne voit : un défaut repéré à la lecture,
une demande de document, une question qui attend une décision. Quand on ferme une *issue* de défaut, on se demande
si un détecteur aurait pu le trouver ; si oui, on l'écrit.

## La cause

Chaque anomalie a une cause, qui dit où elle se règle :

| Cause | Où elle se règle |
| --- | --- |
| `document` | le texte du document : un défaut d'extraction |
| `source` | `errata` si l'erreur est sûre, sinon une décision : on garde ce que dit la source |
| `atelier` | le lecteur, le taggage ou le vocabulaire |
| `a-qualifier` | à trancher : le détecteur ne sait pas laquelle des trois |

## Les décisions

`decisions.jsonl` tranche une anomalie qu'on ne règle pas tout de suite : une ligne par anomalie, avec son `id`,
sa `cause` (`document`, `source` ou `atelier`), une `raison` et une `date`. Une anomalie décidée reste listée,
avec sa décision, mais n'est plus « à traiter ». Une décision dont l'anomalie a disparu est signalée dans
`resume.md`, pour qu'on la retire.

## Les détecteurs

Un détecteur n'entre ici que s'il est très précis : il ne doit presque jamais signaler une chose juste. Avant
d'entrer, on vérifie contre la source un échantillon tiré au hasard (50 anomalies, ou toutes s'il y en a moins) :
il n'y faut aucun faux positif. Un faux positif trouvé ensuite ne se décide pas anomalie par anomalie : on
resserre le détecteur, et sa *pull request* montre les anomalies qu'il perd.

| Détecteur | Cause | Ce qu'il trouve | Précision |
| --- | --- | --- | --- |
| `hors-vocabulaire` | `atelier` | un tag de sens dont la clé ou la valeur n'est pas dans le vocabulaire | exacte par construction |
| `cellules-indiscernables` | `atelier` | deux cellules d'un même tableau ont les mêmes tags de sens : un tag manque | exacte par construction |
| `contradiction` | `a-qualifier` | la même valeur (mêmes tags de sens), imprimée dans deux tableaux, n'a pas la même valeur à l'arrondi imprimé près : un défaut d'extraction, une erreur de la source ou un tag faux | à mesurer |
| `somme-des-actions` | `document` | dans un tableau, le total d'un programme n'est pas la somme de ses actions | 50 sur 50 (26 décembre 2026) : rangées coupées, montants collés, étiquettes interverties |

Écarté : le contrôle des totaux de l'atelier, qui devine les termes d'un total d'après la mise en page. Sur tout
le corpus, il trouve 10 698 écarts, mais sur 14 tirés au hasard, deux ou trois seulement sont des défauts : il additionne des pourcentages,
des moyennes ou des cumuls. Il ne remplit pas la barre.

## La règle

Une anomalie connue est acceptable : l'état en est l'inventaire. Ce qui ne l'est pas, c'est d'en introduire une
sans le voir. Le diff de `etat/` dans une *pull request* montre ce qu'elle ajoute et ce qu'elle règle. Une
anomalie nouvelle se règle avant la fusion, ou bien elle reçoit une décision, dans la même *pull request*.

Le vérificateur ne recalcule pas l'état. Il vérifie seulement sa forme (`outils/etat.py`).
