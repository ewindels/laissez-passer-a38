# Structure des tableaux : proposition

*Proposition, pas encore dans le code. Quand une étape est faite, son contenu passe dans `docs/format.md` (section 7) et `docs/parseur.md`, et sort d'ici. Ce fichier disparaît avec la dernière étape.*

## Le problème

Le parseur lit la structure d'un tableau puis la jette. `table_item` (`parseur/passes/tableaux.py`) change chaque cellule PyMuPDF en texte dès le départ. Les passes de réparation corrigent ensuite une grille de chaînes, en relisant la géométrie dans `body_lines`. La sortie ne garde que des chaînes : ni position de cellule, ni retrait, ni gras, ni rôle de rangée.

Trois lecteurs devinent donc la structure, chacun à sa façon :

- `totaux_tableaux` (`controles.py`) : environ 220 lignes de lectures possibles d'un total (`_formula_rows`, `_key_rows`, `_collapse`, `_paired_rows`, `_detail_prefix`, `_section_rows`, totaux en tête de groupe, deux volets, « nomenclature ×2 ou ×3 ») ;
- `pap_rap` (`_credit_action_table_schema`, `_classify_credit_row`) : mission, programme, action, sous-action, `suite`, `merged-actions` ;
- `lecture_tableau` et `forme_ecart` (`outils.py`) relisent le PDF pour dire si un tableau est mal extrait.

## Ce qu'on a mesuré

Sur RAP Défense (20 éditions, 387 tableaux dont un total ne retombe pas : 173 « mal extraits », 214 « fidèles au PDF »), et sur un échantillon de tableaux à total d'autres collections : 1 282 tableaux de RAP Défense (2008, 2015, 2022) et 1 801 tableaux de VM tome II (2012, 2024), PAP Défense (2010, 2023), RAP Recherche (2012, 2021) et VM tome I (2016). Chaque rangée de `lignes` a été rapprochée des lignes du PDF par ses nombres : 86 % des rangées en RAP Défense, 97 % ailleurs (les pages à l'italienne de 2021 à 2025 se rapprochent mal).

### Les indices imprimés

| Indice | Ce qu'on voit | Fiable pour |
| --- | --- | --- |
| Libellé « Total », « Sous-total », « dont », code (« 06 », « 06-83 », « 11.01 ») | Toujours imprimé quand il existe. 31 % des rangées des tableaux en écart de RAP Défense portent un code ; sa profondeur se lit aux séparateurs. | Le rôle d'une rangée, et le niveau des rangées codées. |
| Gras | Nombres en gras : 57 % des totaux, 3 à 7 % des détails. Le total ne se distingue des détails par le gras (ou un fond) que dans 42 à 47 % des tableaux. | Un parent parmi des rangées de même retrait (« Civils » / « Catégorie A », « Action n° 01 » / « Subventions… »). Pas pour reconnaître un total. |
| Retrait (x0 du libellé) | Au moins deux retraits parmi les détails dans 32 à 36 % des tableaux. Mais le retrait mêle hiérarchie et libellé sur deux lignes (41,8 pt puis 49,8 pt pour la ligne suivante, RAP Recherche 2021 p. 428). | La hiérarchie, si on lit le x0 de la première ligne de la rangée, pas des lignes suivantes. |
| Rangées sur deux lignes (prévision / consommation) | 19 % des tableaux en écart de RAP Défense, 5 à 9 % ailleurs. La seconde ligne n'a pas de libellé, ou la fin du libellé. Ses nombres ont un autre style que la première dans 88 % des cas en RAP Défense (prévision en italique, comme la légende « Prévision LFI » de l'en-tête), 51 % ailleurs. | Le rattachement de la seconde ligne à la première : toujours. Le nom de la ligne : par le style de la légende, quand elle existe. |
| Cellule fusionnée en hauteur (« AE » / « CP », « OS » / « OP » / « OB », « Fonctionnement ») | Le texte est centré sur son bloc, donc rangé par PyMuPDF dans une rangée du milieu. Son étendue est dans les cellules PyMuPDF (`CachedTable.cells`), perdue aujourd'hui. | Les groupes de rangées. |
| Fond coloré | Moins de 5 % des rangées, hors bandeaux d'en-tête. | Rien. |
| Filets | Au-dessus de 73 à 86 % des totaux, mais aussi de 42 à 68 % des détails. | Séparer les rangées, pas leur rôle. |

### Ce que le contrôle actuel lit

Part des totaux vérifiés selon la lecture qui les fait retomber (tout le corpus de chaque collection) :

| Lecture | RAP Défense | PAP Défense | RAP Recherche | VM t. I | VM t. II |
| --- | ---: | ---: | ---: | ---: | ---: |
| somme simple depuis le dernier groupe ou total | 69 % | 77 % | 38 % | 77 % | 98 % |
| « nomenclature ×2 ou ×3 » | 10 % | 10 % | 18 % | 10 % | — |
| catégorie ou clé (`_key_rows`) | 9 % | 12 % | 4 % | — | — |
| rangées en paires | 7 % | 5 % | 16 % | — | — |
| total précédent plus lignes | 4 % | 1 % | 11 % | 1 % | — |
| sous-totaux implicites (`_collapse`) | 3 % | 3 % | 10 % | 4 % | — |

Une lecture sur trois, en PAP et RAP, devine une structure. La « nomenclature ×2 ou ×3 » accepte un total égal au double de la somme sans savoir quelles rangées il couvre.

Un prototype qui lit les rôles par les seuls indices de style (retrait, gras, codes, paires), sans les autres lectures, perd 302 des 1 232 tableaux justes de RAP Défense et 673 des 1 779 tableaux justes des autres collections. Les structures que les lectures actuelles devinent existent bien (volets, groupes par cellule fusionnée, sous-totaux, totaux en tête de groupe, totaux cumulés). Il faut les garder, mais les lire une fois, sur la géométrie, et les publier.

### D'où viennent les 387 écarts

**Les 214 tableaux fidèles au PDF.** 48 ont la forme d'une faute de la source (`un-chiffre`, `un-signe`, `arrondi`, `chiffres-intervertis`). Sur un tirage de 35 des 166 autres, relus à la main :

| Cause | Tirage | Estimation sur 166 |
| --- | ---: | ---: |
| Structure imprimée que le contrôle ne lit pas : blocs AE / CP à cellule fusionnée et rangée « Écart (d-c) » (RAP 2007 : 9), autre cellule fusionnée en hauteur (3), retrait (3), gras (1), paires et codes (2) | 18 | ≈ 85 |
| Règle de collection : « Total dépense constatée INDI » est un chiffre rapporté, pas une somme | 3 | ≈ 14 |
| Sous-total sans aucun indice imprimé (la rangée vaut la somme des suivantes) | 1 | ≈ 5 |
| Faute de la source | 6 | ≈ 28 |
| Défaut d'extraction que `lecture_tableau` ne voit pas : rangée coupée en plusieurs par un montant centré (4), tableau sur deux pages non recollé (3) | 7 | ≈ 33 |

L'échantillon est petit : compter ±15 points sur chaque part.

**Les 173 tableaux mal extraits.** `lecture_tableau` y trouve des nombres du PDF sautés (120), des cellules absentes ou déplacées (123), des cellules hors de leur colonne (72). Exemples relus : deux lignes d'une rangée lues dans une cellule (« 376 285 139 436 135 209 »), un montant coupé entre deux colonnes (« 462 » | « 776 503 »), l'en-tête redit au milieu des lignes. Tous violent une règle de géométrie que le parseur peut vérifier lui-même, s'il garde la place de chaque cellule (plus bas, « Invariants »).

**Au total.** Avec une structure lue par le parseur, on attend sur les 387 : environ 100 écarts qui disparaissent (la structure dit quelles rangées le total couvre), environ 76 fautes de la source, environ 206 défauts d'extraction (les 173 plus 33 aujourd'hui pris pour fidèles). Chacun tombe dans l'une des deux causes, sans troisième.

## Le modèle

### Ce qui est publié : `structure`

`lignes` ne change pas : les rangées restent telles qu'imprimées, une par ligne visuelle. Les chemins `lignes[3][1]` des corrections et les `ligne` des signalements restent valables.

Un nouveau champ `structure`, parallèle à `lignes`, dit pour chaque rangée ce qu'elle est. Les valeurs par défaut sont omises (une rangée de détail de niveau 0 sans parent s'écrit `{}`).

```json
"structure": [
  {"niveau": 1, "parent": 12, "bbox": [54.9, 172.7, 548.2, 180.1]},
  {"role": "sous-ligne", "de": 0, "rang": 1, "nom": "Consommation", "bbox": [54.9, 182.8, 548.2, 190.0]},
  {"role": "total", "termes": [0, 2, 4], "bbox": [54.9, 241.5, 548.3, 249.0]}
]
```

- **`role`** : `detail` (par défaut), `total`, `groupe` (intitulé sans montant, ou cellule fusionnée en hauteur qui regroupe des rangées), `dont`, `sous-ligne` (deuxième ou troisième ligne d'une rangée), `calcul` (rangée qui n'est pas un terme : « Écart (d-c) », « en % », « Crédits consommés - crédits ouverts »).
- **`niveau`** et **`parent`** : la hiérarchie (programme, action, sous-action ; « Civils », « Catégorie A »). `parent` est le rang de la rangée parente dans `lignes`.
- **`termes`** : pour un total, et pour un parent qui vaut la somme de ses enfants, les rangs des rangées qu'il somme. La liste est explicite. Un total qui somme les lignes de prévision vise ces lignes ; une sous-ligne de total vise les sous-lignes de même rang. Un total sans `termes` n'est pas vérifiable (chiffre rapporté).
- **`de`**, **`rang`**, **`nom`** : pour une sous-ligne, la rangée qu'elle complète, sa place (1, 2), et son nom quand la légende de l'en-tête le donne par son style (« Prévision LFI » en italique, « Consommation » en romain). La première ligne porte `"rang": 0` et `nom` quand il est connu.
- **`bbox`** : la bande de la rangée sur sa page (`page` ajouté si le tableau est sur plusieurs pages). C'est la provenance au niveau de la rangée, pour le site et pour citer un montant.

Un tableau à deux volets (Charges / Produits) a une `structure` par volet : `"volets": [{"colonnes": [0, 1, 2], "structure": […]}, {"colonnes": [3, 4, 5], "structure": […]}]`, sans `structure` au niveau du tableau.

`groupes` devient redondant (les rangées `groupe`). Il reste une étape pour les lecteurs, puis disparaît.

Taille : environ 25 octets par rangée avec les défauts omis, soit +12 % sur `tableaux.jsonl` (116 Mo pour 563 590 rangées aujourd'hui).

### Ce qui reste interne : la cellule

Dans le parseur, une cellule n'est plus une chaîne : `Cellule(texte, morceaux, bbox)`. `morceaux` sont les lignes du PDF (ou leurs fragments, quand `split_line_by_cols` coupe une ligne) qui la composent, avec leur style. `texte` se calcule toujours à partir des morceaux (`join_lines`, `clean_cell`). `Grille.rows` devient une grille de `Cellule`. Le style (gras, italique, taille) et la place de chaque cellule ne sont pas publiés : ils servent à lire la structure.

### Invariants

Avec les morceaux, le parseur vérifie lui-même son extraction, sans relire le PDF :

1. chaque ligne du PDF dans le cadre du tableau va dans une seule cellule (ou dans l'en-tête, l'unité, une note) ;
2. les morceaux d'une cellule tombent dans la bande de sa colonne et de sa rangée ;
3. une cellule de montants porte un seul montant (deux montants sur deux lignes : deux rangées lues en une) ;
4. un tableau qui commence par une sous-ligne, ou par une rangée de niveau 1 sans parent, sous un tableau de la page précédente qui a les mêmes colonnes, n'a pas été recollé.

Une rangée qui viole un invariant est marquée dans `structure` (`"defaut": "hors-colonne"`, `"saute"`, `"deux-montants"`, `"non-recolle"`). Ces marques remplacent `lecture_tableau`.

## Les passes

Les passes calculent déjà leurs cellules à partir de `body_lines` : `_band_row`, `stacked_rows`, `labelled_rows`, `fill_missing_cells`, `split_amount_column`, `nested_cells` assemblent des lignes avant de les joindre en texte. La migration consiste à garder la liste des lignes au lieu de la joindre :

- `table_item` construit la grille de départ à partir de `t.cells` (les rectangles PyMuPDF) et des lignes qui y tombent, au lieu de `t.extract()`. Le texte PyMuPDF et le texte refait sur les lignes peuvent différer : la première étape mesure l'écart (`diff-corpus` doit rester vide, ou ne montrer que des améliorations) ;
- les passes qui écrivent `rows[i][j] = clean_cell(join_lines(...))` écrivent `Cellule(lignes)` ;
- `vertical_grid_rows`, `grid_rows`, `ruled_tables` rendent des grilles de `Cellule` ;
- `merge_tables_across_pages` concatène des grilles de `Cellule` ;
- `make_table` sort les textes dans `lignes`, et donne la grille à la lecture de la structure.

L'étendue des cellules fusionnées en hauteur (une cellule PyMuPDF qui couvre plusieurs rangées) est gardée : c'est elle qui fait les groupes « AE » / « CP ».

## La lecture de la structure

Un seul module (`parseur/structure.py`) lit la structure, une fois, après `make_table` et le recollement. Il lit dans cet ordre, et chaque lecture est une règle comptée (`lpa38 regles`) :

1. **sous-lignes** : une rangée sans libellé, ou qui ne porte que la fin du libellé (minuscule, même x0 que la ligne précédente du libellé), et des montants dans les mêmes colonnes que la rangée du dessus ; le nom par le style de la légende de l'en-tête ;
2. **rôles par le texte** : « Total », « Sous-total », « S/Total », « dont », « Écart », « en % », formules (« [4] = [1]+[3] ») ;
3. **groupes** : intitulé seul, cellule fusionnée en hauteur ;
4. **niveaux** : profondeur du code, sinon rang du retrait de la première ligne, sinon gras parmi des rangées de même retrait ;
5. **termes** : un total somme les rangées de plus haut niveau de sa portée (depuis le groupe ou le total précédent du même niveau) ; un total en tête de groupe somme les rangées qui le suivent ; un total général somme les sous-totaux ; un total cumulé (« Total des crédits ouverts ») somme le total précédent et les rangées entre eux ; un total sur sous-ligne somme les sous-lignes de même rang ;
6. **en dernier recours, par les valeurs** : une rangée de détail égale à la somme des rangées suivantes devient leur parent (ce que fait `_collapse` aujourd'hui), seulement quand aucun indice imprimé ne dit le contraire.

Une collection peut préciser une lecture que le texte générique ne connaît pas, dans son gabarit : par exemple, en PAP et RAP, « Total dépense constatée » n'a pas de `termes`.

Les lectures 5 et 6 reprennent les lectures du contrôle actuel. Elles ne disparaissent pas : elles quittent le contrôle pour le parseur, s'appuient sur la géométrie, et leur résultat est publié, donc relu et corrigeable.

## Le contrôle `totaux-tableaux`

Il devient une somme :

```python
for i, s in enumerate(structure):
    for j in colonnes_de_montants:
        if s.get("termes") and valeurs[i][j] is not None:
            termes = [valeurs[t][j] for t in s["termes"] if valeurs[t][j] is not None]
            if termes and not proche(sum(termes), valeurs[i][j], len(termes)):
                ecart(i, j, cause)
```

Les colonnes de moyennes et de pourcentages restent écartées par leur titre (`MOYENNE`, `RATIO`), comme aujourd'hui.

Chaque écart a une cause, et une seule des deux :

- **`structure`** : une rangée du total ou de ses termes porte un `defaut` (invariants), ou la structure vient de la lecture 6 (par les valeurs). C'est le parseur : un agent `metteur-au-point`.
- **`source`** : la structure est lue sur des indices imprimés et les cellules respectent les invariants. C'est une faute probable de la source, à vérifier sur le PDF puis à reconnaître par un signalement `source`, ou une structure mal lue que la relecture renvoie au parseur.

`forme_ecart` peut rester comme aide à la relecture ; `lecture_tableau` disparaît. `_groupes` (`__main__.py`) route les écarts `structure` vers les agents, les écarts `source` vers la revue de collection.

Ce qui sort de `controles.py` : `_formula_rows`, `_key_rows`, `_collapse`, `_paired_rows`, `_detail_prefix`, `_section_rows`, `_without_dont`, la lecture des deux volets, des totaux en tête de groupe, du total cumulé, de la « nomenclature ×2 ou ×3 » (qui n'a plus lieu d'être : les niveaux sont connus). `en_tete_donnees` reste tel quel dans un premier temps.

## Les autres lecteurs

- **`pap_rap`** : `_classify_credit_row` lit `role`, `niveau` et le code au lieu de les deviner. `suite` devient `sous-ligne` ; `merged-actions` est un `defaut` (`deux-montants`), vu par le parseur. `_credit_action_table_schema` prend la prévision et la consommation dans `nom` des sous-lignes. Les enregistrements ne changent pas de forme : la sortie de `enregistrements.jsonl` doit rester identique, ou s'améliorer.
- **Les séries** lisent des enregistrements : rien ne change pour elles. `series/agregats.py` peut lire `structure` pour reconnaître un total au lieu de son libellé, plus tard.

## Effets sur le reste

- **`corrections/`** : les chemins actuels restent valables. Une structure mal lue sur un seul document se corrige comme une cellule : `structure[6].termes`, `structure[3].parent`.
- **`diff-corpus`** : l'étape qui publie `structure` change tous les tableaux. `diff-corpus` doit résumer un champ ajouté (« 81 211 tableaux reçoivent `structure` ») au lieu de le lister, puis, à partir de l'état accepté, montrer chaque changement de `structure` comme un changement de cellule. La relecture se fait sur un tirage de tableaux et sur les chiffres de `totaux-tableaux`.
- **`texte.md`** : rien ne change d'abord. Plus tard, et seulement si on le décide : totaux en gras, libellés des enfants en retrait.
- **Site** : la `bbox` de rangée permet de surligner une rangée dans le PDF ; `role` et `niveau` donnent des classes CSS. Plus tard.

## Étapes

Chaque étape : `lpa38 build` complet, `lpa38 diff-corpus` lu en entier, `lpa38 accepter` après relecture, `lpa38 regles`, un commit.

1. **Cellules à morceaux.** `Cellule` dans `Grille`, passes et recollement. Aucun changement de sortie attendu ; tout changement dans `diff-corpus` doit être une amélioration (texte refait sur les lignes du PDF). Les invariants sont calculés et comptés, pas publiés.
2. **Structure calculée, contrôle en double.** `parseur/structure.py`, `structure` publiée, `diff-corpus` qui résume le champ ajouté. Le nouveau contrôle tourne à côté de l'ancien et affiche les deux comptes. Critère : sur tout le corpus, au moins autant de totaux vérifiés qu'aujourd'hui, et les écarts de RAP Défense répartis entre `structure` et `source`.
3. **Le contrôle bascule.** L'ancien `totaux_tableaux` et ses lectures sortent de `controles.py`, `lecture_tableau` de `outils.py`. `_groupes` route par cause. Les signalements `source` devenus sans objet sont relus.
4. **`pap_rap` sur la structure.** Enregistrements identiques ou meilleurs.
5. **Ménage.** `groupes` retiré ; `docs/format.md` et `docs/parseur.md` à jour ; ce fichier supprimé.

Les étapes 1 à 3 sont le cœur. On peut s'arrêter après la 3 et décider de la suite au vu des chiffres.

## À trancher

1. Publier `structure` dans `tableaux.jsonl` (proposé), ou la garder interne et ne publier que les écarts ?
2. Garder `lignes` telles qu'imprimées, avec des sous-lignes (proposé), ou fondre chaque rangée sur deux lignes en une rangée par mesure, libellé recopié (données plus faciles à lire, mais du texte ajouté, et `couverture-finale` à adapter) ?
3. Publier la `bbox` de chaque rangée (proposé), de chaque cellule (+40 % environ), ou aucune ?
