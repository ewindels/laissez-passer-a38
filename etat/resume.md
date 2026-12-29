# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 566261 points dans 1007 documents ; 414662 valeurs distinctes, dont 108249 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

129702 anomalies dans 3614 documents : 129700 à examiner, 2 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 487 | 0 | 263 |
| `cellules-indiscernables` | 51 | 0 | 27 |
| `chevron-seul` | 15867 | 0 | 2148 |
| `contradiction` | 104 | 2 | 91 |
| `couverture-en-titres` | 2675 | 0 | 2675 |
| `donnee-en-tete` | 208 | 0 | 35 |
| `en-tete-repete` | 25903 | 0 | 2372 |
| `folio-en-entete` | 2995 | 0 | 2995 |
| `hors-vocabulaire` | 141 | 0 | 30 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1155 | 0 | 547 |
| `montant-illisible` | 673 | 0 | 199 |
| `nombres-isoles` | 9163 | 0 | 1324 |
| `note-en-double-page` | 426 | 0 | 282 |
| `pied-de-tableau-hors-bloc` | 749 | 0 | 559 |
| `plusieurs-montants` | 4933 | 0 | 1193 |
| `rangee-coupee` | 990 | 0 | 511 |
| `saut-niveau-titre` | 49495 | 0 | 3318 |
| `somme-des-actions` | 4 | 0 | 3 |
| `sous-code-sans-niveau` | 185 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8102 | 0 | 1265 |
| `tableau-une-colonne` | 105 | 0 | 72 |
| `titre-courant-en-texte` | 220 | 0 | 220 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |

Clés des tags hors vocabulaire : `composante` (141)
