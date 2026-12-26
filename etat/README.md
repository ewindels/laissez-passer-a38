# État du corpus

Ce dossier suit les problèmes que des détecteurs trouvent dans le corpus, document par document. Il est écrit par
l'atelier (`a38md.etat`), jamais à la main, et se met à jour dans chaque *pull request* qui le change.

- `resume.md` : les points par famille de tableaux, et les anomalies par détecteur.
- `documents/<chemin du document>.jsonl` : les anomalies d'un document, au même chemin que le document dans
  `documents/`. Un document sans anomalie n'a pas de fichier.

Une ligne par anomalie, triée, et rien que ce qu'il faut pour la retrouver : son détecteur (`controle`) et son lieu.
Le lieu est un `tableau` (`p042-t122`) ou une `page` ; une contradiction nomme ses `tableaux`
(`plf-2026-vm-t1#p028-t129`), et s'écrit dans le fichier de chacun de leurs documents. `hors-vocabulaire` donne
en plus le `tag` qui manque. Un détecteur donne une anomalie par tableau ou par page, quel que soit le nombre de
cas : le lieu suffit pour aller voir. Le reste se retrouve en relançant le détecteur.

Les points eux-mêmes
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
| `plusieurs-montants` | sur le texte de tous les documents : plusieurs montants, ou une rangée entière, lus dans une seule cellule (le document). Deux règles : une suite de chiffres groupés qui dépasse 10^15, ce qu'aucun montant n'atteint ; ou une cellule que sa rangée et sa colonne disent faite de deux montants (la rangée a une case vide, et la cellule est la dernière, dont le second morceau vaut la somme des autres cases, ou bien elle dépasse 10^10 avec deux groupes de chiffres de plus que tout autre nombre de sa colonne) | première règle : 50 sur 50 (26 décembre 2026), 32 confirmés sur le PDF ; seconde règle : 50 sur 50 (26 décembre 2026), 49 confirmés sur le PDF (les morceaux y sont dans deux cases ou sur deux lignes) |
| `tableau-une-colonne` | sur le texte de tous les documents : un tableau d'une seule colonne dont au moins deux cellules portent trois nombres ou plus : un graphique ou un tableau lu en une colonne (le document) | 50 sur 50 relus (26 décembre 2026) |
| `titre-numero` | dans les textes de l'Assemblée : un titre fait d'un seul numéro (1 à 3 chiffres), le numéro d'alinéa imprimé en marge (le document) | 50 sur 50 relus avec la ligne qui suit (26 décembre 2026) |
| `rangee-coupee` | une rangée sans montant dont le libellé continue sur la rangée suivante, de même niveau, qui a les montants : il finit sur un mot de liaison (« de », « et »…) ou se poursuit en minuscule. Une suite qui ouvre une rangée à part (« dont », « total », « a) »), après un libellé fini (deux-points, sigle), ne compte pas (le document) | 50 sur 50 relus (26 décembre 2026), après deux tirages de 49 sur 50 : un sigle à points (« T.A.A.F. »), puis une rangée « total des opérations… » |
| `sous-code-sans-niveau` | une sous-action (« 04-60 », « 07.22 ») au même niveau que son action (« 04 ») : il lui manque une marque « › » (`docs/format.md`, section 5.5) (le document) | 50 sur 50 relus (26 décembre 2026) |
| `nombres-isoles` | sur le texte de tous les documents : une page qui a trois paragraphes ou plus faits d'un seul nombre, hors tableau : le texte d'un graphique (axes, valeurs), des numéros d'alinéa, ou un tableau lu en paragraphes (le document) | 50 pages sur 50 relues : texte qui ne se lit pas (26 décembre 2026) |
| `en-tete-repete` | deux colonnes d'un tableau ont le même en-tête : une rangée d'en-tête restée dans le corps, ou une cellule fusionnée qui couvre des colonnes sans les nommer (le document) | exacte par construction : deux colonnes ne peuvent pas avoir le même chemin |
| `chevron-seul` | une rangée dont la première cellule n'est qu'une marque de niveau « › » : une ligne de suite prise pour une sous-rangée, ou une cellule fusionnée en hauteur, qui se répète (`docs/format.md`, section 5.5) (le document) | exacte par construction |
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
