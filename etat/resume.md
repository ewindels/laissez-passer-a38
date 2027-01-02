# État du corpus

*Écrit par `python3 -m outils.etat`. Ne pas modifier à la main : relancer la commande.*

## Points

- 603164 points dans 1295 documents ; 444313 valeurs distinctes, dont 113276 imprimées plus d'une fois.
- Documents lus sans aucun point : 0 ; en échec : 0.

## Anomalies

126894 anomalies dans 3666 documents : 126890 à examiner, 4 venant de la source (`errata` sans `correct`).

| Détecteur | À examiner | Venant de la source | Documents |
| --- | --- | --- | --- |
| `action-en-texte` | 2306 | 0 | 189 |
| `caractere-prive` | 160 | 0 | 68 |
| `cascade-de-niveaux` | 473 | 0 | 262 |
| `cellules-indiscernables` | 62 | 0 | 34 |
| `chevron-seul` | 15798 | 0 | 2184 |
| `contradiction` | 174 | 4 | 165 |
| `couverture-en-titres` | 2680 | 0 | 2680 |
| `donnee-en-tete` | 198 | 0 | 35 |
| `en-tete-repete` | 25845 | 0 | 2400 |
| `legende-dans-en-tete` | 412 | 0 | 276 |
| `masse-salariale-en-texte` | 43 | 0 | 23 |
| `montant-en-double` | 1152 | 0 | 547 |
| `montant-illisible` | 673 | 0 | 199 |
| `nombres-isoles` | 9446 | 0 | 1343 |
| `note-en-double-page` | 432 | 0 | 283 |
| `pied-de-tableau-hors-bloc` | 752 | 0 | 562 |
| `plusieurs-montants` | 4902 | 0 | 1203 |
| `rangee-coupee` | 932 | 0 | 507 |
| `saut-niveau-titre` | 49674 | 0 | 3336 |
| `sommaire-en-tableau` | 1 | 0 | 1 |
| `somme-des-actions` | 6 | 0 | 4 |
| `sous-code-sans-niveau` | 185 | 0 | 61 |
| `suivi-cp-en-grille` | 11 | 0 | 10 |
| `tableau-texte-non-type` | 8113 | 0 | 1270 |
| `tableau-une-colonne` | 106 | 0 | 73 |
| `titre-courant-en-texte` | 217 | 0 | 217 |
| `titre-numero` | 638 | 0 | 10 |
| `total-hors-tableau` | 1499 | 0 | 600 |
