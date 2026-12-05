# Schémas et séries : proposition

*Proposition. Les étapes 1 à 3 sont faites ; les suivantes ne sont pas encore dans le code. Elle prend la suite de l'étape 6 de `docs/structure-tableaux.md` (« les schémas suivants »). Quand une étape est faite, son contenu passe dans `docs/format.md` (sections 2, 7, 8, 9) et `docs/parseur.md`, et sort d'ici. Ce fichier disparaît avec la dernière étape.*

## Le problème

### Six façons de dire ce que vaut une cellule

Dire « cette cellule, ce sont les crédits de paiement de l'action P186-01 votés pour 2014 » est un seul travail. Le dépôt le fait de six façons :

| Où | Quoi | Lit |
| --- | --- | --- |
| `lpa38/schemas.py` (326 lignes) + `referentiels/schemas/credits-par-action.json` | le schéma déclaré, seul pour l'instant | les tableaux des PAP et RAP |
| `lpa38/series/agregats.py` (117 lignes) | cinq « familles » reconnues par leurs colonnes, dans le code (`famille()`) | les tableaux récapitulatifs du VM tome II |
| `lpa38/collection/pap_rap.py` (`_parse_sous_indicateurs`…) | les indicateurs de performance | les tableaux d'indicateurs des PAP et RAP |
| `lpa38/collection/vm_t1.py` (`_col_specs`…) | les recettes fiscales | les tableaux du VM tome I, et ses sous-sections en texte depuis 2023 |
| `lpa38/collection/vm_t2`, `vm_t2_liste` | les dépenses fiscales | les fiches et les listes, lues par la position des lignes |
| `lpa38/collection/evaluations_prealables.py` | les articles évalués | le texte |

Les quatre premières lisent des tableaux. Chacune a son lecteur de colonnes, ses années, ses natures. Le mot « famille » y a deux sens, dans deux fichiers.

### Des doublons

- **Les crédits existent deux fois.** `credits-par-action.parquet` (224 211 lignes, toutes les formes) et la série `credits-budgetaires` (25 412 points, tirés de 4 573 enregistrements `credit-budgetaire`, eux-mêmes lus par le schéma). Deux sorties, deux formes, pour la même lecture.
- **Les enregistrements tirés d'un tableau** (`credit-budgetaire`, `indicateur-performance`, `recette-fiscale`) sont une couche de plus entre la cellule et la série. Ils redisent ce que l'observation et son schéma pourraient dire. Un point de série cite son tableau (`doc-id#pXXX-tYYY`), pas sa cellule.

### Des séries difficiles à lire pour un agent

Chaque série publie un fichier par sorte de contenu : `points.jsonl` (36 Mo pour `depenses-fiscales`, 12,6 Mo pour `indicateurs-performance`, 10,8 Mo pour `credits-budgetaires`), `etats.jsonl`, `entites.jsonl` (ou `mesures.jsonl`). Un agent qui ne fait qu'un simple GET ne peut pas les lire. Or la question la plus courante porte sur une seule clé, et une clé est petite :

| Série | Clés | Points d'une clé (médiane / max) | Points rangés par clé ? |
| --- | --- | --- | --- |
| `depenses-fiscales` | 923 | 14 Ko / 25 Ko | oui |
| `recettes-fiscales` | 146 | 18 Ko / 33 Ko | oui |
| `credits-budgetaires` | 209 | 47 Ko / 108 Ko | non (4 573 suites) |
| `indicateurs-performance` | 1 848 | 9 Ko / 146 Ko | non (12 482 suites) |

## Le modèle : une couche par travail

1. **L'observation** (existe) : une cellule d'une édition, avec sa valeur, son chemin de rangée et de colonne, son contrôle. `docs/format.md`, section 7.
2. **Le schéma** (existe, à généraliser) : ce que vaut une cellule *dans une édition*, en dimensions nommées. **Tout ce qui se lit dans un tableau passe par un schéma déclaré**, et seulement par lui. Le mot « famille » ne désigne plus que lui.
3. **L'enregistrement** (existe, à restreindre) : ce qui ne se lit pas dans un tableau (fiches, listes lues par position, articles, texte). Il garde son lecteur propre à la collection.
4. **La série** (existe, à alléger) : qu'une cellule d'une édition et une cellule d'une autre sont *la même chose*. Elle donne la clé, suit les renumérotations et les renommages (`referentiels/entites/`), garde l'état de l'entité édition par édition, et lance les contrôles d'une édition à l'autre. **Elle ne lit aucun tableau** : elle lit des lignes à dimensions nommées, venues d'un schéma ou d'un enregistrement, sous une même forme.

Schéma et série restent deux choses : l'un range une édition, l'autre relie les éditions. Ce qui disparaît, ce sont les lecteurs de tableaux en dehors des schémas, et les enregistrements qui redisent une observation.

Effet de bord utile : un point de série tiré d'un schéma porte la clé de son observation (`doc`, `tableau`, `rangee`, `colonne`). On vérifie un chiffre de série jusqu'à sa cellule, donc jusqu'à sa position dans la page.

## Servir une série comme un tableau

*Fait (étape 1) ; le format publié est dans `docs/format.md`, sections 2 et 9. Ci-dessous, la proposition telle qu'écrite avant.*

Les questions d'un agent, et la forme qui y répond :

| Question | Exemple | Forme |
| --- | --- | --- |
| Une entité dans le temps (la plus courante) | « Les CP du programme 144, prévus et exécutés, depuis 2006 » ; « le coût du crédit d'impôt recherche depuis 2010 » | **une adresse par clé** : l'entité, ses états et tous ses points, en un objet JSON |
| Trouver la clé | « Quelle est la clé du crédit d'impôt recherche ? » | **la liste des clés**, avec intitulé courant et anciens intitulés, légère |
| Une année, toutes les clés | « Les dix programmes qui ont le plus augmenté » | **un Parquet par série**, interrogé en SQL (DuckDB à distance) |
| Vérifier un chiffre | « D'où vient ce montant ? » | la `source` de chaque point, jusqu'à la cellule |
| Tout sur une entité | « Tout sur P144 » | les clés partagées (`programme:PNNN`, `mission:<slug>`) : une adresse par série |

D'où, pour chaque série, la même forme que les tableaux (`docs/format.md`, section 2, « Servir un tableau ») :

```
series/<serie>/
  serie.json            métadonnées, preuves, contrôles ; et la liste légère des clés
  entites.jsonl         une ligne par entité : clé, intitulés, ruptures, renommages, `etats`, `points`
  entites.octets.json   la plage d'octets de chaque ligne
  points.parquet        tous les points, pour l'analyse
```

- **`entites/<clé>.json`** est servi par le Worker : la ligne de l'entité, rien de stocké. La règle du Worker se généralise : `<nom>/<id>.json` est la plage de `<nom>.jsonl` donnée par `<nom>.octets.json`. Elle sert les tableaux (`tableaux/<id>.json`) et les séries (`entites/<clé>.json`), sans autre logique.
- **Une clé contient `:` et parfois `/`** (`impot:impot-sur-le-revenu/dont-credit-d-impot`). L'adresse l'encode (`encodeURIComponent`). Le Worker découpe le chemin avant de le décoder.
- **Ce qui disparaît** : `points.jsonl`, `etats.jsonl`, `mesures.jsonl` (renommé `entites.jsonl` comme dans les autres séries) et `evaluations.jsonl` (les liens d'une mesure entrent dans sa ligne). Quatre fichiers de série au plus, toujours les mêmes.
- **Coût** : une série entière se réécrit à chaque calcul, comme aujourd'hui (quelques fichiers). Rien ne change pour R2.

## Étapes

Chaque étape : `lpa38 build`, `lpa38 series --anomalies`, la sortie comparée à l'état d'avant (`diff-corpus` pour `corpus/`, et une comparaison des points pour `series/`), relue en entier, puis un commit. Chaque étape dit ce qu'elle retire.

1. **Servir les séries par clé.** Indépendante des autres, et la plus visible. Chaque série écrit `entites.jsonl` (une ligne par entité, avec ses états et ses points), `entites.octets.json` et `points.parquet`. Le Worker et `lpa38 servir` prennent la règle générale. `llms.txt` annonce `entites/<clé>.json`. *Retire* `points.jsonl`, `etats.jsonl`, `mesures.jsonl`, `evaluations.jsonl`. *Vérifie* : même ensemble de points, clé par clé ; chaque clé servie retombe sur sa ligne.

   *Fait.* L'écriture est commune aux huit séries (`lpa38/series/__init__.py`, `ecrire`, 96 lignes) ; chaque constructeur l'appelle au lieu d'écrire ses fichiers. Le Worker et `lpa38 servir` n'ont plus qu'une règle (`<dossier>/<nom>/<id>.json`), qui sert aussi les tableaux. `serie.json` gagne `cles` (une clé par ligne) et `adresse_entite`. *Mesure* : 3 313 clés en tout ; même ensemble de points, clé par clé, dans les huit séries (147 423 points), mêmes états, entités et liens d'évaluation ; `points.parquet` redonne les mêmes points ; `lpa38 series --anomalies` inchangé ; chaque `entites/<clé>.json` servi (Worker sous Node, et `lpa38 servir`) égale sa ligne, `impot:impot-sur-le-revenu/dont-credit-d-impot` compris. Une ligne pèse, en médiane / au plus : 26 / 67 Ko (`depenses-fiscales`), 21 / 36 Ko (`recettes-fiscales`), 49 / 111 Ko (`credits-budgetaires`), 10 / 152 Ko (`indicateurs-performance`). `points.jsonl` pesait 12,6 Mo pour `depenses-fiscales` et 36,4 Mo pour `indicateurs-performance` (le tableau du début inverse les deux) ; `points.parquet` pèse 328 Ko et 379 Ko. Les huit dossiers passent de 94,7 à 82,1 Mo. Ce qui pèse : la liste des clés, 355 Ko dans `serie.json` pour `depenses-fiscales` et 370 Ko pour `indicateurs-performance` (intitulés longs et anciens intitulés) ; lisible par un GET, mais au-delà de ce que gardent certains outils de lecture web. Le site ne change que deux mentions de fichier.
2. **Les tableaux récapitulatifs du VM tome II en schémas.** Les cinq familles d'`agregats.py` (`par-impot`, `par-mission`, `ecart-mission`, `plus-couteuses`, `par-fiabilite`) deviennent des fichiers de `referentiels/schemas/`. `indicateurs.py` lit leurs lignes au lieu des tableaux. *Retire* la reconnaissance et la lecture d'`agregats.py`, et le second sens de « famille ». *Vérifie* : les quatre séries `depenses-fiscales-par-*` identiques. Risque : une partie de leur lecture vient d'ailleurs que du tableau (l'année prouvée par le paragraphe qui précède, la nature lue dans la grille des fiches de la même édition). Si le format des schémas ne sait pas le dire, on l'étend, mais seulement de ce qu'au moins deux familles demandent ; le reste reste dans la série.

   *Fait.* Quatre schémas, un par série (`referentiels/schemas/depenses-fiscales-par-impot.json`, `-par-mission.json` avec deux formes, `par-mission` et `ecart-mission`, `-par-fiabilite.json`, `-plus-couteuses.json`) ; leur format est dans `docs/format.md`, section 7. Le format gagne ce qu'au moins deux familles demandent : `parseurs` (le schéma nomme les parseurs de collection dont `build` lui applique les documents, après la structure : les crédits passent aussi par là, `pap_rap.py` ne fait plus qu'y ajouter la mission), `colonnes` en liste de motifs pour reconnaître une forme (`ecart-mission`, `plus-couteuses`), la lecture par libellé (`libelle` : les cinq formes), les colonnes de texte en dimensions de la rangée (`dimension` : `numero` et `intitule` des plus coûteuses, `commentaire` de l'écart), une unité déclarée par colonne ou par schéma (`unite` : `mesures` pour les nombres ; `€` par défaut pour les crédits, jusque-là écrit dans `sortie.py`). Restent dans la série (`indicateurs.py`, `lire`) : l'année du tableau d'écart (le paragraphe qui précède), la preuve de l'année d'une colonne « Coût en millions d'euros », la nature d'un coût que l'en-tête n'imprime pas (grille des fiches), le ratio lu dans un pourcentage, les lignes « dont ». *Retire* `lpa38/series/agregats.py` (117 lignes : `slug` passe dans `lpa38/series/__init__.py`, `libelle` dans `schemas.py`) et la limite « avant la première fiche » (aucun tableau reconnu après) ; `schemas.py` gagne 46 lignes. *Mesure* : 72 tableaux reconnus, les mêmes qu'avant, édition par édition (`par-impot`, `par-mission`, `plus-couteuses`, `par-fiabilite` : un par édition de 2009 à 2019, 2021 à 2026, soit 17 chacun ; `ecart-mission` : un de 2023 à 2026) ; les quatre séries identiques octet pour octet (3 222 points), `lpa38 series --anomalies` inchangé ; `diff-corpus` : seulement `famille` sur ces 72 tableaux (17 éditions acceptées) ; les `credits-par-action.parquet` et `observations.parquet` identiques. Le paquet de la collection gagne quatre ressources (897, 1 858, 91 et 262 lignes). La `source` des points ne gagne pas encore sa cellule : le point a déjà un champ `colonne` (le libellé imprimé) ; à faire avec la forme commune des lignes (étape 6).
3. **Les crédits sans enregistrement.** La série `credits-budgetaires` lit les lignes du schéma `credits-par-action`. *Retire* `_credit_records` et `extraire_credits` (`pap_rap.py`), et le type d'enregistrement `credit-budgetaire` (`docs/format.md`, section 8). *Vérifie* : les 25 412 points retrouvés, ou chaque écart relu. À trancher avant (plus bas) : quelle forme nourrit quel point.

   *Fait.* La série lit les tableaux que le schéma a nommés (`famille` dans `tableaux.jsonl`), par la même lecture que les indicateurs agrégés (`series.tableaux`, sorti d'`indicateurs.py`) ; quelle forme nourrit quel point est dans la série (`lignes_credits`), avec le montant d'une cellule (`montant`). `pap_rap.py` perd 242 lignes : il n'ajoute plus que la mission aux tableaux lus. Le format du schéma ne change pas. Deux secours lisent encore leur tableau, passés dans la série tels quels : le total de la mission au RAP (« Total Exécution », « Total Prévision » de la récapitulation par programme, 40 éditions, 160 points) et les actions fondues dans la récapitulation du PAP 2006 (« Présentation par action des crédits demandés », 140 points). Le premier se déclarerait en schéma s'il savait choisir la ligne par son libellé et écarter la colonne « AE Loi de règlement » ; le second sort mal de l'extraction (en-tête fondu dans les libellés, montants hors de leur colonne), à régler avant. *Mesure* : les 25 412 points identiques, ainsi que `serie.json`, chaque ligne d'`entites.jsonl` et les sept autres séries ; `lpa38 series --anomalies` inchangé ; `diff-corpus` : seulement les 4 573 enregistrements `credit-budgetaire` retirés de 84 documents (acceptés) ; aucun statut ne change. Puis le détail par titre (Tranché, point 2), lu dans la forme `action-et-titre` : 31 055 points nouveaux sur les clés existantes, avec `titre` (PAP Défense 2006–2022 : 6 826 ; PAP Recherche 2006–2022 : 7 364 ; RAP Défense 2006–2025 : 6 581 ; RAP Recherche 2006–2025 : 10 284), sans entité ni état nouveaux ; les 25 412 points d'avant inchangés. La somme des titres d'une entité retombe sur la récapitulation dans 9 373 cas sur 9 570 comparables. Une ligne d'entité pèse désormais 93 / 327 Ko (médiane / au plus). Puis la lecture du détail reprise dans le schéma (sans nom de document dans le code). La justification au premier euro devient une forme à part (`premier-euro`), reconnue avant la présentation à l'un des trois derniers titres au-dessus (`reconnaitre.contexte`) ; au RAP 2006, le dernier titre dit sa phase (« Loi de finances initiale », « Consommation » ; « Crédits ouverts » n'est pas lu). La série ne s'en sert que pour ce qu'aucune présentation de l'édition n'imprime (entité, grandeur, exercice, référence) : plus aucun point n'est écarté pour doublon, et le contrôle `point-double` signale deux points aux mêmes coordonnées (aucun). Le libellé d'une colonne se lit sur toutes ses lignes ; une colonne qui nomme plusieurs titres, imprime des montants dans son en-tête ou tient deux montants dans une cellule n'est pas lue (`en-tete-fondu`) ; deux rangées d'une présentation aux mêmes dimensions non plus (`rangee-double`), ni une rangée dont le libellé imprime des montants (`plusieurs-montants`). Les totaux des RAP disent leur phase par leur libellé (`totaux`), le total d'une présentation est au niveau `programme`, et les PAP depuis 2023 se lisent sur deux lignes (`pap-deux-lignes`, LFI N-1 puis PLF N). *Mesure* : les 25 412 points sans titre, `serie.json` hors comptes du détail, les états et les sept autres séries identiques ; `lpa38 series --anomalies` inchangé. 49 745 points de détail au lieu de 31 055 (PAP Défense 2006–2027 : 9 050 ; PAP Recherche 2006–2027 : 12 062 ; RAP Défense 2006–2025 : 10 182 ; RAP Recherche 2006–2025 : 18 451) : 27 411 identiques ; 65 changés (totaux « consommés » passés de la phase votée à l'exécution) ; 22 269 ajoutés (en-têtes sur plusieurs lignes, PAP 2023 et 2024, totaux de programme) ; 3 579 retirés, dont 3 231 de la justification au premier euro remplacés par la présentation (le même montant, ou le détail complet par titre), 80 de présentations retrouvés ailleurs, 62 lus à la mauvaise phase au RAP 2006 Recherche, et 206 sans remplaçant parce que leur colonne ou leur rangée est désormais écartée (colonnes décalées des RAP 2023–2025 Recherche, en-têtes fondus du PAP 2007 Défense, rangées doubles). La somme des titres retombe sur la récapitulation dans 13 941 cas sur 14 038 (9 373 sur 9 574 avant). `diff-corpus` : seulement `famille` sur 2 791 tableaux de 84 documents (acceptés) ; aucun statut ne change. Restent signalés, non lus : les présentations du PAP 2007 (en-tête fondu dans la première colonne), celles des PAP 2025 à 2027 (montants restés dans les libellés : seul le premier euro donne le détail), et les colonnes décalées du premier euro des RAP 2023–2025 Recherche (P231, P172).
4. **Les indicateurs de performance en schéma.** Un schéma `indicateurs-performance` pour les tableaux d'indicateurs des PAP et RAP. *Retire* `_parse_sous_indicateurs` et ses aides (`pap_rap.py`), et le type `indicateur-performance`. *Vérifie* : la série identique, ou chaque écart relu.
5. **Les recettes fiscales en schéma, pour leurs tableaux.** Un schéma pour les tableaux récapitulatifs et détaillés du VM tome I (2006 à 2027). Les sous-sections en texte des éditions 2023 et suivantes (« (ligne XXXX) ») gardent leur lecteur, en enregistrements. *Retire* les lecteurs de tableaux de `vm_t1.py`. *Vérifie* : la série identique, ou chaque écart relu.
6. **Ce que les séries ont en commun.** Après les étapes 2 à 5, les cinq constructeurs de séries (400 à 770 lignes chacun) lisent tous la même forme. On met en commun ce qu'au moins deux font de la même façon : la clé tirée des dimensions, la lecture du référentiel, l'écriture de `entites.jsonl` et du Parquet, les contrôles de somme. Pas de format déclaré pour les séries tant que le code commun ne le demande pas. *Retire* ce qui est redit d'un constructeur à l'autre.

Hors de cette proposition : les fiches et listes de dépenses fiscales (`vm_t2`, `vm_t2_liste`) et les évaluations préalables. Elles ne se lisent pas dans un tableau : elles restent des enregistrements. Leur seule obligation, à l'étape 6 : donner à la série la même forme de ligne que les schémas.

Les étapes 2 à 5 ne changent rien à ce qu'on publie, sauf la `source` des points, qui gagne la cellule. On peut s'arrêter après n'importe laquelle.

## Tranché

1. **La liste légère des clés** est dans `serie.json` (clé, intitulé courant, anciens intitulés), pour ne pas ajouter de fichier, tant qu'il reste lisible par un simple GET.
2. **Les crédits** (étape 3) : la récapitulation de la mission nourrit la série d'abord ; la présentation par action et titre seulement pour le détail par titre, qui n'existe pas ailleurs.
3. **La forme commune des lignes** que lit une série (étape 6) : les colonnes du Parquet d'un schéma (`doc`, `tableau`, `rangee`, `colonne`, dimensions, `montant`, `etat`, `unite`), plus un identifiant de source pour ce qui vient du texte.
4. **Un Parquet par série**, comme un par collection pour les observations ; les clés partagées suffisent pour les joindre.
