# État du corpus

Ce dossier suit les problèmes que des détecteurs trouvent dans le corpus, document par document. Il est écrit par
l'atelier (`a38md.etat`), jamais à la main, et se met à jour dans chaque *pull request* qui le change.

- `resume.md` : les points par famille de tableaux, et les anomalies par détecteur.
- `documents/<chemin du document>.jsonl` : les anomalies d'un document, au même chemin que le document dans
  `documents/`. Une ligne par anomalie, triée par détecteur et par `id`. Une anomalie qui touche deux documents
  (une contradiction) est dans les deux fichiers, avec le même `id`. Un document sans anomalie n'a pas de fichier.

L'`id` d'une anomalie est stable : il ne dépend que du détecteur et de ce qu'elle désigne (pour une ligne de texte, son contenu, pas son numéro). Les points eux-mêmes
ne sont pas ici : chaque valeur d'un tableau, avec ses tags (`referentiels/vocabulaires/`).

## État ou issue

Un problème qu'un détecteur voit se suit ici, pas dans une *issue* : il apparaît quand il entre dans le corpus et
disparaît quand il est réglé. Les *issues* servent à ce qu'aucun détecteur ne voit : un défaut repéré à la lecture,
une demande de document, une question qui attend une décision. Quand on ferme une *issue* de défaut, on se demande
si un détecteur aurait pu le trouver ; si oui, on l'écrit.

## Les détecteurs

Un détecteur n'entre ici que s'il est très précis : il ne doit presque jamais signaler une chose juste. Avant
d'entrer, on vérifie contre la source un échantillon tiré au hasard (50 anomalies, ou toutes s'il y en a moins) :
il n’y faut aucun faux positif. Un faux positif trouvé ensuite ne se traite pas anomalie par anomalie : on
resserre le détecteur, et sa *pull request* montre les anomalies qu'il perd.

| Détecteur | Ce qu'il trouve, et où cela se règle | Précision |
| --- | --- | --- |
| `hors-vocabulaire` | un tag de sens dont la clé ou la valeur n'est pas dans le vocabulaire (atelier ou vocabulaire) | exacte par construction |
| `cellules-indiscernables` | deux cellules d'un même tableau ont les mêmes tags de sens : un tag manque (atelier) | exacte par construction |
| `contradiction` | la même valeur (mêmes tags de sens), imprimée dans deux tableaux, n'a pas la même valeur à l'arrondi imprimé près : un défaut d'extraction (le document), une erreur de la source ou un tag faux (l'atelier) | 50 sur 50 (26 décembre 2026) : 10 défauts du texte (montants collés, étiquettes interverties), 40 tags faux ou manquants de l'atelier |
| `somme-des-actions` | dans un tableau, le total d'un programme n'est pas la somme de ses actions (le texte du document) | 50 sur 50 (26 décembre 2026) : rangées coupées, montants collés, étiquettes interverties |
| `caractere-prive` | sur le texte de tous les documents : un caractère de la zone d'usage privé (U+E000 à U+F8FF), qui ne dit aucun signe (le document) | exacte par construction |
| `titre-ministre-colle` | sur le texte de tous les documents : un titre qui porte aussi « MINISTRE CONCERNÉ », qui s'écrit en deux titres (le document) | exacte par construction ; 15 sur 15 relus |
| `montant-en-double` | sur le texte de tous les documents : une cellule de tableau qui imprime deux fois le même montant, et qui ne peut pas se lire comme un seul nombre (« 581 581 » en est un) : deux cellules fondues ou un texte lu deux fois (le document) | 100 sur 100 vérifiés sur le PDF (26 décembre 2026) ; un premier motif, sans la règle du nombre unique, en avait 6 faux sur 50 |
| `plusieurs-montants` | sur le texte de tous les documents : une cellule dont une suite de chiffres groupés dépasse 10^15, ce qu'aucun montant n'atteint, même en milliers d'euros : plusieurs montants, ou une rangée entière, lus dans une seule cellule (le document) | 50 sur 50 (26 décembre 2026) : 32 confirmés sur le PDF (les montants y sont séparés), les autres lisibles sans doute (un libellé et plusieurs montants) |
| `tableau-une-colonne` | sur le texte de tous les documents : un tableau d'une seule colonne dont au moins deux cellules portent trois nombres ou plus : un graphique ou un tableau lu en une colonne (le document) | 50 sur 50 relus (26 décembre 2026) |
| `titre-numero` | dans les textes de l'Assemblée : un titre fait d'un seul numéro (1 à 3 chiffres), le numéro d'alinéa imprimé en marge (le document) | 50 sur 50 relus avec la ligne qui suit (26 décembre 2026) |
| `nombres-isoles` | sur le texte de tous les documents : une page qui a trois paragraphes ou plus faits d'un seul nombre, hors tableau : le texte d'un graphique (axes, valeurs), des numéros d'alinéa, ou un tableau lu en paragraphes. Une anomalie par page (le document) | 50 pages sur 50 relues : texte qui ne se lit pas (26 décembre 2026) |
| `suivi-cp-en-grille` | dans les PAP et RAP : le formulaire « Suivi des crédits de paiement » lu en grille, avec une rangée de codes « (3) \| (4) \| (5) » ; il s'écrit une rangée par case (le document) | exacte par construction (forme décidée) |
| `suivi-cp-bandeau-fondu` | dans les RAP : le bandeau « AUTORISATIONS D'ENGAGEMENT » du même formulaire fondu dans le premier libellé (le document) | exacte par construction |
| `masse-salariale-en-texte` | dans les PAP : le haut du tableau des facteurs d'évolution de la masse salariale lu en paragraphe (« Socle Exécution 2019 retraitée 278,28 … ») (le document) | exacte par construction |

Écarté : le contrôle des totaux de l'atelier, qui devine les termes d'un total d'après la mise en page. Sur tout
le corpus, il trouve 10 698 écarts, mais sur 14 tirés au hasard, deux ou trois seulement sont des défauts : il additionne des pourcentages,
des moyennes ou des cumuls. Il ne remplit pas la barre.

## La règle

Une anomalie connue est acceptable : l'état en est l'inventaire. Ce qui ne l'est pas, c'est d'en introduire une
sans le voir. Le diff de `etat/` dans une *pull request* montre ce qu'elle ajoute et ce qu'elle règle. Une
anomalie nouvelle se règle avant la fusion, ou bien la *pull request* dit pourquoi on la garde. Celui qui règle une
anomalie en trouve la cause : une erreur sûre de la source va dans `errata`, un défaut du texte se corrige dans le
document, un défaut de l'atelier dans l'atelier.

Le vérificateur ne recalcule pas l'état. Il vérifie seulement sa forme (`outils/etat.py`).
