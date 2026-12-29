# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 484562 points dans 945 documents ; 367241 valeurs distinctes, dont 86145 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

129754 anomalies dans 3613 documents : 129754 à examiner, 0 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 477 | 0 | 263 |
| `cellules-indiscernables` | 49 | 0 | 25 |
| `chevron-seul` | 15887 | 0 | 2148 |
| `contradiction` | 102 | 0 | 85 |
| `couverture-en-titres` | 2675 | 0 | 2675 |
| `donnee-en-tete` | 208 | 0 | 35 |
| `en-tete-repete` | 25912 | 0 | 2371 |
| `folio-en-entete` | 2995 | 0 | 2995 |
| `hors-vocabulaire` | 144 | 0 | 32 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1160 | 0 | 548 |
| `montant-illisible` | 683 | 0 | 199 |
| `nombres-isoles` | 9169 | 0 | 1324 |
| `note-en-double-page` | 427 | 0 | 282 |
| `pied-de-tableau-hors-bloc` | 749 | 0 | 559 |
| `plusieurs-montants` | 4936 | 0 | 1194 |
| `rangee-coupee` | 991 | 0 | 511 |
| `saut-niveau-titre` | 49499 | 0 | 3318 |
| `somme-des-actions` | 4 | 0 | 3 |
| `sous-code-sans-niveau` | 191 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8102 | 0 | 1265 |
| `tableau-une-colonne` | 105 | 0 | 72 |
| `titre-courant-en-texte` | 220 | 0 | 220 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |

Clés des tags hors vocabulaire : `composante` (144)
