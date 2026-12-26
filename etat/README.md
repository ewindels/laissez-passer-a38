# État du corpus

Ce dossier dit où en est le corpus : combien de valeurs ses tableaux donnent, et ce que les contrôles y trouvent
de faux ou de douteux. Il est écrit par l'atelier (`a38md.etat`), jamais à la main, et se met à jour dans chaque
*pull request* qui le change.

- `resume.md` : les points par famille de tableaux et les anomalies par contrôle.
- `anomalies.jsonl` : une anomalie par ligne, triée par contrôle et par `id`. L'`id` est stable : il ne dépend que
  du contrôle et de ce que l'anomalie désigne.
- `documents.jsonl` : pour chaque document dont une famille est taggée, son nombre de points et d'anomalies.

Les points eux-mêmes ne sont pas ici : chaque valeur d'un tableau, avec ses tags (`referentiels/vocabulaires/`).

## Les contrôles

- `hors-vocabulaire` : un tag de sens dont la clé ou la valeur n'est pas dans le vocabulaire.
- `cellules-indiscernables` : deux cellules d'un même tableau ont les mêmes tags de sens. Un tag manque.
- `contradiction` : la même valeur (mêmes tags de sens), imprimée dans deux tableaux, n'a pas la même valeur à
  l'arrondi imprimé près. C'est un défaut d'extraction, une erreur de la source, ou un tag faux.

## La règle

Une anomalie connue est acceptable : l'état en est l'inventaire. Ce qui ne l'est pas, c'est d'en introduire une
sans le voir. Le diff de `anomalies.jsonl` dans une *pull request* montre exactement ce qu'elle ajoute et ce
qu'elle règle. Une anomalie nouvelle se règle avant la fusion, ou bien elle est acceptée en connaissance de
cause, et la *pull request* le dit.

Le vérificateur ne recalcule pas l'état. Il vérifie seulement sa forme (`outils/etat.py`).
