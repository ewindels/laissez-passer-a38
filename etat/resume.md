# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 567804 points dans 1025 documents ; 415664 valeurs distinctes, dont 108461 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

129604 anomalies dans 3617 documents : 129602 à examiner, 2 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 488 | 0 | 264 |
| `cellules-indiscernables` | 55 | 0 | 27 |
| `chevron-seul` | 15869 | 0 | 2150 |
| `contradiction` | 111 | 2 | 94 |
| `couverture-en-titres` | 2676 | 0 | 2676 |
| `donnee-en-tete` | 208 | 0 | 35 |
| `en-tete-repete` | 25907 | 0 | 2374 |
| `folio-en-entete` | 2996 | 0 | 2996 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1155 | 0 | 547 |
| `montant-illisible` | 673 | 0 | 199 |
| `nombres-isoles` | 9180 | 0 | 1326 |
| `note-en-double-page` | 426 | 0 | 282 |
| `pied-de-tableau-hors-bloc` | 750 | 0 | 560 |
| `plusieurs-montants` | 4934 | 0 | 1194 |
| `rangee-coupee` | 989 | 0 | 510 |
| `saut-niveau-titre` | 49500 | 0 | 3320 |
| `somme-des-actions` | 4 | 0 | 3 |
| `sous-code-sans-niveau` | 185 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8102 | 0 | 1265 |
| `tableau-une-colonne` | 105 | 0 | 72 |
| `titre-courant-en-texte` | 220 | 0 | 220 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |
