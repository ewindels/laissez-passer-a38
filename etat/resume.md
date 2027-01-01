# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 603008 points dans 1292 documents ; 444157 valeurs distinctes, dont 113276 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

127396 anomalies dans 3667 documents : 127392 à examiner, 4 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 477 | 0 | 265 |
| `cellules-indiscernables` | 62 | 0 | 34 |
| `chevron-seul` | 15933 | 0 | 2190 |
| `contradiction` | 174 | 4 | 165 |
| `couverture-en-titres` | 2683 | 0 | 2683 |
| `donnee-en-tete` | 198 | 0 | 35 |
| `en-tete-repete` | 25847 | 0 | 2402 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1154 | 0 | 548 |
| `montant-illisible` | 674 | 0 | 200 |
| `nombres-isoles` | 9540 | 0 | 1350 |
| `note-en-double-page` | 434 | 0 | 284 |
| `pied-de-tableau-hors-bloc` | 752 | 0 | 562 |
| `plusieurs-montants` | 4913 | 0 | 1206 |
| `rangee-coupee` | 932 | 0 | 507 |
| `saut-niveau-titre` | 49922 | 0 | 3343 |
| `sommaire-en-tableau` | 1 | 0 | 1 |
| `somme-des-actions` | 6 | 0 | 4 |
| `sous-code-sans-niveau` | 185 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8113 | 0 | 1270 |
| `tableau-une-colonne` | 106 | 0 | 73 |
| `titre-courant-en-texte` | 217 | 0 | 217 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |
