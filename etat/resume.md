# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 602271 points dans 1283 documents ; 443524 valeurs distinctes, dont 113211 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

127757 anomalies dans 3666 documents : 127753 à examiner, 4 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 496 | 0 | 267 |
| `cellules-indiscernables` | 60 | 0 | 32 |
| `chevron-seul` | 15997 | 0 | 2191 |
| `contradiction` | 158 | 4 | 153 |
| `couverture-en-titres` | 2687 | 0 | 2687 |
| `donnee-en-tete` | 224 | 0 | 37 |
| `en-tete-repete` | 25925 | 0 | 2403 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1155 | 0 | 549 |
| `montant-illisible` | 674 | 0 | 200 |
| `nombres-isoles` | 9558 | 0 | 1353 |
| `note-en-double-page` | 436 | 0 | 286 |
| `pied-de-tableau-hors-bloc` | 751 | 0 | 561 |
| `plusieurs-montants` | 4965 | 0 | 1206 |
| `rangee-coupee` | 995 | 0 | 515 |
| `saut-niveau-titre` | 49970 | 0 | 3346 |
| `sommaire-en-tableau` | 1 | 0 | 1 |
| `somme-des-actions` | 8 | 0 | 4 |
| `sous-code-sans-niveau` | 185 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8113 | 0 | 1270 |
| `tableau-une-colonne` | 106 | 0 | 73 |
| `titre-courant-en-texte` | 220 | 0 | 220 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |
