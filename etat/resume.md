# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 585406 points dans 1200 documents ; 429100 valeurs distinctes, dont 111341 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

130591 anomalies dans 3646 documents : 130588 à examiner, 3 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 496 | 0 | 267 |
| `cellules-indiscernables` | 61 | 0 | 33 |
| `chevron-seul` | 15938 | 0 | 2163 |
| `contradiction` | 146 | 3 | 145 |
| `couverture-en-titres` | 2685 | 0 | 2685 |
| `donnee-en-tete` | 224 | 0 | 37 |
| `en-tete-repete` | 25999 | 0 | 2394 |
| `folio-en-entete` | 3000 | 0 | 3000 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1157 | 0 | 549 |
| `montant-illisible` | 674 | 0 | 200 |
| `nombres-isoles` | 9512 | 0 | 1340 |
| `note-en-double-page` | 436 | 0 | 286 |
| `pied-de-tableau-hors-bloc` | 751 | 0 | 561 |
| `plusieurs-montants` | 4967 | 0 | 1202 |
| `rangee-coupee` | 994 | 0 | 515 |
| `saut-niveau-titre` | 49859 | 0 | 3334 |
| `sommaire-en-tableau` | 1 | 0 | 1 |
| `somme-des-actions` | 4 | 0 | 3 |
| `sous-code-sans-niveau` | 185 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8104 | 0 | 1267 |
| `tableau-une-colonne` | 106 | 0 | 73 |
| `titre-courant-en-texte` | 220 | 0 | 220 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |
