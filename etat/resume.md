# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 575062 points dans 1069 documents ; 420477 valeurs distinctes, dont 110172 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

129876 anomalies dans 3622 documents : 129874 à examiner, 2 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 492 | 0 | 265 |
| `cellules-indiscernables` | 58 | 0 | 30 |
| `chevron-seul` | 15880 | 0 | 2152 |
| `contradiction` | 132 | 2 | 126 |
| `couverture-en-titres` | 2678 | 0 | 2678 |
| `donnee-en-tete` | 221 | 0 | 36 |
| `en-tete-repete` | 25929 | 0 | 2377 |
| `folio-en-entete` | 2997 | 0 | 2997 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1157 | 0 | 549 |
| `montant-illisible` | 673 | 0 | 199 |
| `nombres-isoles` | 9268 | 0 | 1330 |
| `note-en-double-page` | 430 | 0 | 284 |
| `pied-de-tableau-hors-bloc` | 751 | 0 | 561 |
| `plusieurs-montants` | 4947 | 0 | 1197 |
| `rangee-coupee` | 990 | 0 | 511 |
| `saut-niveau-titre` | 49586 | 0 | 3323 |
| `somme-des-actions` | 4 | 0 | 3 |
| `sous-code-sans-niveau` | 185 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8102 | 0 | 1265 |
| `tableau-une-colonne` | 105 | 0 | 72 |
| `titre-courant-en-texte` | 220 | 0 | 220 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |
