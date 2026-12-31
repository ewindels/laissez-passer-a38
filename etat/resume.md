# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 592196 points dans 1252 documents ; 435455 valeurs distinctes, dont 111661 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

130914 anomalies dans 3677 documents : 130911 à examiner, 3 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 496 | 0 | 267 |
| `cellules-indiscernables` | 60 | 0 | 32 |
| `chevron-seul` | 15997 | 0 | 2191 |
| `contradiction` | 149 | 3 | 147 |
| `couverture-en-titres` | 2687 | 0 | 2687 |
| `donnee-en-tete` | 224 | 0 | 37 |
| `en-tete-repete` | 26067 | 0 | 2417 |
| `folio-en-entete` | 3000 | 0 | 3000 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1157 | 0 | 549 |
| `montant-illisible` | 674 | 0 | 200 |
| `nombres-isoles` | 9559 | 0 | 1352 |
| `note-en-double-page` | 436 | 0 | 286 |
| `pied-de-tableau-hors-bloc` | 751 | 0 | 561 |
| `plusieurs-montants` | 4976 | 0 | 1206 |
| `rangee-coupee` | 996 | 0 | 516 |
| `saut-niveau-titre` | 49984 | 0 | 3345 |
| `sommaire-en-tableau` | 1 | 0 | 1 |
| `somme-des-actions` | 4 | 0 | 3 |
| `sous-code-sans-niveau` | 185 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8113 | 0 | 1270 |
| `tableau-une-colonne` | 106 | 0 | 73 |
| `titre-courant-en-texte` | 220 | 0 | 220 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |
