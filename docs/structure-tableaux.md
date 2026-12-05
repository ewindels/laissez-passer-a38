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

### Ce qu'un lecteur trouve aujourd'hui

Sur les 81 211 tableaux du corpus (1 691 604 cellules numériques) :

- **4 % ont un titre** (`titre`), **24 % une unité**. Pourtant 81 % des tableaux suivent de près (moins de 40 pt) un titre (39 %) ou un paragraphe (42 %) qui est le plus souvent leur légende.
- **Les enregistrements ne couvrent qu'environ 2 % des nombres** : 25 412 valeurs de crédits budgétaires et 6 488 de recettes fiscales. Le reste n'existe que sous forme de grille à décoder.
- **Les familles sont nombreuses, mais concentrées.** En regroupant les tableaux dont l'en-tête a les mêmes mots (millésimes et chiffres retirés, Jaccard ≥ 0,7), on obtient 3 007 groupes. 28 groupes portent la moitié des nombres du corpus, 82 en portent 70 %, 143 en portent 80 %, et 299 en portent 90 %. Le premier groupe (crédits par action : « Numéro et intitulé de l'action… Titre 2… Autres titres… ») porte à lui seul 8 % des nombres, et ses en-têtes s'écrivent de 111 façons différentes d'une édition et d'une collection à l'autre.
- Par collection, les tableaux dont l'en-tête exact revient dans au moins trois éditions portent 64 % des nombres en PAP Défense, 51 % en RAP Défense, 64 % en RAP Recherche, 63 % en VM tome II, 31 % dans les évaluations préalables (où 59 % des nombres sont dans des tableaux uniques).

Conséquence : un schéma écrit à la main pour chaque famille ne couvrira jamais tout. Une trentaine de schémas couvrent la moitié des nombres ; le reste doit se lire sans schéma. Il faut donc une représentation générique pour tous les tableaux, et des schémas par-dessus pour les familles qui comptent.

## Ce qui existe ailleurs

Le problème est connu, en trois couches de maturité inégale :

1. **La structure physique** (où sont les cellules) : outils établis, imparfaits. C'est ce que font `find_tables` de PyMuPDF, Camelot, Tabula, Docling ou Table Transformer. Nos 173 tableaux mal extraits sont à ce niveau.
2. **La structure logique** (quels en-têtes s'appliquent à une cellule, quelles rangées sont des totaux) : le modèle est classique, sa lecture automatique reste un sujet de recherche.
   - Xinxin Wang ([*Tabular Abstraction, Editing, and Formatting*](https://uwspace.uwaterloo.ca/handle/10012/10962), thèse, Waterloo, 1996) sépare la structure logique d'un tableau de sa mise en page. Le *tableau abstrait* décrit les catégories d'en-tête sous forme d'arbres, un pour les rangées, un pour les colonnes (parfois plus). Chaque valeur est désignée par un chemin dans chaque arbre. La page imprimée n'est qu'un dessin parmi d'autres de ce tableau abstrait.
   - HiTab ([Cheng et al., ACL 2022](https://aclanthology.org/2022.acl-long.78)) réunit 3 597 tableaux hiérarchiques de rapports statistiques, avec leurs en-têtes en arbre et les calculs implicites entre cellules (sommes, différences). Ce sont nos tableaux. Leur lecture automatique y est traitée comme un problème ouvert.
3. **La sémantique** (ce que les dimensions veulent dire) : réglée par des normes, pas par des algorithmes.
   - Les données « rangées » (*tidy data*, Wickham 2014) : une observation par ligne, une variable par colonne.
   - Les cubes statistiques : SDMX et le vocabulaire RDF Data Cube du W3C. Une observation a des *dimensions* (programme, année, phase), une *mesure* (le montant) et des *attributs* (unité, statut).
   - Pour les budgets, le [Fiscal Data Package](https://specs.frictionlessdata.io/fiscal-data-package/) (Open Knowledge, OpenSpending ; version 1.0-rc.1 de 2018) : classifications administrative, fonctionnelle et économique, et une dimension de [phase](https://docs.openspending.org/en/latest/contributors/package/) (proposé, voté, ajusté, exécuté). C'est notre « Prévision LFI » / « Consommation ».

Nous n'avons donc rien à inventer. La représentation générique suit le tableau abstrait de Wang, avec les calculs explicites de HiTab. Les schémas de famille suivent le Fiscal Data Package, et nomment dimensions, mesure et attributs comme un cube.

### Ce que l'État publie déjà

Le ministère publie en données ouvertes, pour certaines années, les crédits par mission, programme, action et titre, votés et exécutés : par exemple [PLF 2017](https://data.economie.gouv.fr/explore/dataset/projet-de-loi-de-finances-pour-2017-plf-2017), [PLF 2025 par destination](https://www.data.gouv.fr/datasets/plf-2025-depenses-2025-selon-destination) (jusqu'à la sous-action), [PLR 2013](https://www.data.gouv.fr/en/datasets/execution-du-budget-de-letat-2013-en-autorisations-dengagement-ae-et-des-credits-de-paiement-cp-plr-2013/), [PLR 2018](https://www.data.gouv.fr/datasets/projet-de-loi-de-reglement-2018-plr-2018), [PLR 2020](https://www.data.gouv.fr/datasets/projet-de-loi-de-reglement-2020-plr-2020) (avec une synthèse des RAP : crédits, emplois, performance). La couverture année par année reste à relever.

Conséquence : pour la plus grosse famille (crédits par action), nos chiffres ont une référence officielle à côté, quand elle existe. Le schéma `credits-par-action` sert d'abord à rapprocher nos tableaux de ces données (un contrôle de plus, contre une source extérieure), et à couvrir les années et le détail qu'elles n'ont pas. Notre apport propre est ailleurs : la provenance de chaque chiffre jusqu'à la page, et les 50 % des nombres qui ne sont dans aucun jeu de données (indicateurs détaillés, opérations, opérateurs, effectifs, dépenses fiscales).

## Le modèle, en trois couches (et le format long qui en découle)

Pour un lecteur, et d'abord pour un agent, la question n'est pas « comment le tableau est-il imprimé » mais « que vaut ce nombre ». Il veut, pour chaque nombre : ce qu'il mesure (le chemin des libellés de sa rangée et de sa colonne), son unité, s'il est un agrégat (pour ne pas compter deux fois), et d'où il vient (document, page, tableau, rangée). Il veut aussi trouver le tableau : un titre, sa place dans le plan du document.

D'où trois couches :

| Couche | Pour qui | Publiée ? |
| --- | --- | --- |
| **`lignes`** : la grille telle qu'imprimée (la mise en page, au sens de Wang) | lecture humaine, provenance, corrections | oui, inchangée |
| **la structure** : cellules à morceaux, style, positions, invariants | le parseur et ses contrôles | non (sauf les écarts, dans `controles.json`) |
| **le tableau abstrait** : arbres des rangées et des colonnes, calculs entre cellules | les lecteurs | oui, pour tous les tableaux ; typé par un schéma pour les familles qui en ont un |

### Le tableau abstrait (publié, tous les tableaux)

*Fait (étape 3) ; le format publié est dans `docs/format.md`, section 7. Écarts avec ce plan : la légende est `bloc_legende` (un identifiant de bloc), pas `titre` ; les rangées de différence ont le rôle `ecart` ; s'ajoutent les rôles `entete` et `suite`.*

Quatre champs s'ajoutent à chaque tableau de `tableaux.jsonl`. Les nombres restent dans `valeurs` : un nombre est désigné par sa rangée et sa colonne, et le tableau abstrait dit ce qu'elles mesurent. Rien n'est recopié.

```json
"titre": "Récapitulation des crédits par action",
"rangees": [
  {"chemin": ["05 – Logistique et soutien interarmées", "05-83 Soutiens complémentaires"], "ligne": "Prévision LFI"},
  {"chemin": ["05 – Logistique et soutien interarmées", "05-83 Soutiens complémentaires"], "ligne": "Consommation"},
  {"chemin": ["06 – Surcoûts liés aux opérations extérieures"], "ligne": "Prévision LFI"},
  {"chemin": ["06 – Surcoûts liés aux opérations extérieures"], "ligne": "Consommation"},
  {"chemin": ["Total des crédits prévus en LFI"], "agregat": true}
],
"colonnes_chemins": [["Numéro et intitulé de l'action / sous-action"], null,
                     ["Autorisations d'engagement", "Titre 2 Dépenses de personnel (*)"],
                     ["Autorisations d'engagement", "Autres titres (*)"],
                     ["Autorisations d'engagement", "Total y.c. FDC et ADP"], …],
"calculs": [
  {"rangee": 10, "somme": [0, 2, 4, 6, 8]},
  {"rangee": 13, "somme": [10, 11]},
  {"colonne": 4, "somme": [2, 3]},
  {"rangee": 15, "difference": [14, 13]}
]
```

- **`rangees`** : l'arbre des rangées, une entrée par rangée de `lignes`.
  - `chemin` : les libellés de la rangée et de ses parents, du plus haut au plus bas, libellé complet (« Surcoûts liés aux opérations » et « extérieures », imprimés sur deux lignes, ne font qu'un) ;
  - `ligne` : pour une rangée imprimée sur plusieurs lignes, le nom de la ligne (« Prévision LFI », « Consommation ») quand l'en-tête le donne, sinon son rang ;
  - `agregat` : `true` pour une rangée qui est le résultat d'un calcul de `calculs` (pour ne pas la compter deux fois) ;
  - `role` seulement quand la rangée n'est pas une donnée : `groupe` (intitulé sans montant), `dont`.
  Les valeurs par défaut sont omises.
- **`colonnes_chemins`** : l'arbre des colonnes. Pour chaque colonne, les libellés d'en-tête du plus général au plus précis (« Autorisations d'engagement » couvre trois colonnes : il est en tête du chemin des trois). `null` pour une colonne de libellés. Cela demande l'étendue des cellules d'en-tête fusionnées, que la couche structure garde.
- **`calculs`** : les relations entre cellules, explicites et typées, sur une rangée (toutes les colonnes de montants) ou sur une colonne (toutes les rangées) :
  - `somme` : la rangée (ou colonne) vaut la somme des rangées (ou colonnes) citées. Elle couvre le total, le sous-total, le parent qui vaut la somme de ses enfants, le total général (somme des sous-totaux), le total cumulé (« Total des crédits ouverts » = total voté + ouvertures) ;
  - `difference` : la première moins la seconde (« Écart (b) – (a) », « Crédits consommés - crédits ouverts ») ;
  - un total sans calcul est un chiffre rapporté (« Total dépense constatée INDI ») : on ne le vérifie pas.
  Un simple arbre de parents ne suffirait pas : le total cumulé, la différence et les colonnes de total sortent d'un arbre. HiTab fait le même choix.
- **`titre`** : la légende imprimée juste au-dessus quand il y en a une, sinon rien. Le chemin du tableau dans le plan du document (`plan.json`) est déjà connu par `id` ; l'API peut le joindre.

Un tableau à deux volets (Charges | Produits) est deux tableaux abstraits côte à côte : `volets`, chacun avec ses colonnes, ses `rangees` et ses `calculs`.

Un nombre se lit alors sans décoder la grille : `valeurs[3][5]` = consommation, crédits de paiement, titre 2, de l'action 06, en euros, pas un agrégat. Une forme à plat (une ligne par nombre) se calcule à partir de ces champs (`lpa38 voir --a-plat`) ; elle deviendra le produit publié, au standard Frictionless : voir « Les observations : le format long ».

Réponse aux questions de la première version :

- **Une rangée sur deux lignes** reste deux rangées dans `lignes` (telles qu'imprimées) ; `rangees` leur donne le même `chemin` et deux `ligne`. On a les deux lectures sans recopier de texte dans `lignes`.
- **Les positions** (bbox de rangée, de cellule) ne sont pas publiées. Elles restent dans la couche structure. La provenance publiée s'arrête à la rangée (document, page, tableau, rang). Le site les demandera le jour où il surlignera une rangée dans le PDF.

### Les schémas de famille (publiés)

*Fait pour la première famille (étape 5) ; le format publié est dans `docs/format.md`, section 7. Écarts avec ce plan : la famille a trois formes (la récapitulation de la mission, où le programme est une rangée, porte les enregistrements ; la présentation de chaque programme par action et titre, où il est dans l'en-tête de page, porte dix fois plus de nombres), et chaque forme plusieurs lectures, selon le document et l'en-tête.*

Un schéma déclare, une fois pour une famille de tableaux, comment le tableau abstrait se range dans un cube : dimensions, mesure, attributs, avec les noms du Fiscal Data Package quand il en a. Par exemple, crédits par action en PAP et RAP :

```json
{
  "famille": "credits-par-action",
  "reconnaitre": {"colonnes": ["intitulé de l'action", "titre 2", "autres titres"]},
  "dimensions": {
    "administrative": {"programme": "rangee.niveau-0.code", "action": "rangee.code", "sous_action": "rangee.code"},
    "economique": {"titre": "colonne[1]"},
    "nature": "colonne[0]",
    "phase": {"rangee.ligne": {"Prévision LFI": "voté", "Consommation": "exécuté"}}
  },
  "mesure": "montant",
  "attributs": {"unite": "€"},
  "attendu": {"lignes_par_rangee": ["Prévision LFI", "Consommation"], "niveaux": "code"}
}
```

Il sert quatre fois :

1. **au lecteur** : des données nommées et stables d'une édition à l'autre, dans un vocabulaire connu, là où les 111 façons d'écrire l'en-tête deviennent une seule famille ;
2. **au parseur** : `attendu` dit ce que la structure doit être (deux lignes par rangée, niveaux par les codes). Un tableau de la famille qui ne s'y range pas a un défaut de structure : une devinette de moins, une erreur de plus vue tout de suite. C'est le coût réglé par collection, pas par document ;
3. **aux séries** : `credits-budgetaires` part des observations typées, au lieu d'un parseur écrit à la main ;
4. **au rapprochement** avec les données ouvertes de l'État, quand elles existent pour l'année.

Les schémas généralisent les enregistrements : `credit-budgetaire` est aujourd'hui un schéma écrit en code (`_classify_credit_row`, `_credit_action_table_schema`). On ne les écrit que pour les familles qui portent beaucoup de nombres ou qui nourrissent une série, une à une, et chacune doit remplacer du code existant ou servir une série. On commence par les crédits par action, qui remplacent le code de `pap_rap`.

Hors de ces familles, le tableau abstrait suffit : chemins, calculs et agrégats, sans noms de dimensions.

## Les observations : le format long

*Fait (étape 4) ; le format publié est dans `docs/format.md`, section 7. Ci-dessous, la proposition telle qu'écrite avant.*

### Pourquoi deux formats

Le corpus compte 2 506 358 cellules non vides, dont 1 586 159 nombres. Les 37 % restants sont du texte : libellés, commentaires, « nc », pourcentages, codes. Beaucoup de tableaux ne sont pas des cubes de données (listes de mesures, tableaux d'application outre-mer, tableaux de texte).

Deux besoins, deux formats :

| | `tableaux.jsonl` (large) | les observations (long) |
| --- | --- | --- |
| Ce que c'est | la grille telle qu'imprimée, et sa structure (`rangees`, `colonnes_chemins`, `calculs`) | une ligne par nombre, avec ce qu'il mesure |
| Pour qui | relire, citer, corriger ; le contrôle de couverture ; les tableaux sans nombres | analyser : pandas, DuckDB, R, un tableur, un agent |
| Format | JSON propre au projet, décrit par un JSON Schema | un fichier JSON par tableau (lecture d'un tableau) ; un **Parquet par collection**, décrit par un `datapackage.json` **Frictionless** (analyse) |
| Rôle | la preuve | le produit |

Le long se calcule entièrement à partir du large (`structure.observations`) : rien n'est lu deux fois, et les deux ne peuvent pas diverger. Une clé relie chaque observation à sa cellule, donc à la page du PDF.

### Pourquoi Frictionless

- C'est le standard le plus répandu de l'open data pour des tableaux de données : un CSV ordinaire, plus un fichier JSON qui dit le type, le sens et l'unité de chaque colonne, la clé primaire et les clés étrangères. Un humain lit le CSV dans un tableur ; un programme valide le tout (`frictionless validate`). Le schéma vaut pour d'autres formats que le CSV : ici, il décrit un Parquet (les outils Frictionless le lisent par une extension).
- Le **Fiscal Data Package**, fait pour les budgets publics, en est un profil : les schémas de famille (crédits par action) s'y rangent sans changer de format.
- Les autres options : SDMX (la norme des instituts statistiques, trop lourde ici), RDF Data Cube (web sémantique, trop de friction pour l'usage courant), CSV on the Web (W3C, proche, moins utilisé). Parquet n'est pas une norme de sens, mais un format de fichier compact et rapide : le `datapackage.json` en décrit le schéma.
- Pour le large, il n'existe pas de norme répandue d'un « tableau de PDF fidèle, avec sa structure » : les sorties de Docling ou de Table Transformer décrivent la mise en page, pas la structure logique. Il reste propre au projet, mais décrit par un JSON Schema publié.

### Une observation

Une ligne par cellule numérique de `valeurs`, et par cellule qui dit qu'un nombre manque (« nc », « nd », « ε », « - ») :

| Colonne | Type | Sens |
| --- | --- | --- |
| `doc` | string | identifiant du document (`plr-2008-rap-defense`) |
| `tableau` | string | identifiant du tableau (`p127-t113`) |
| `rangee` | integer | rang de la rangée dans `lignes` |
| `colonne` | integer | rang de la colonne |
| `page` | integer | page du PDF où la rangée est imprimée (un tableau sur plusieurs pages a sa `suite`) |
| `valeur` | number | le nombre ; vide quand la cellule dit qu'il manque |
| `etat` | string | vide pour un nombre ; sinon ce que la cellule imprime à sa place, normalisé : `nc`, `nd`, `neant` (« - », « ε ») |
| `texte` | string | la cellule telle qu'imprimée (« 370 547 409 ») |
| `unite` | string | l'unité du tableau (`unite`), vide si le tableau ne la donne pas |
| `rangee_libelle` | string | le dernier élément de `chemin` : le libellé complet de la rangée |
| `rangee_chemin` | array | `chemin` de la rangée (clés de groupe, parents, libellé) |
| `ligne` | integer | rang de la ligne d'une rangée imprimée sur plusieurs lignes, vide sinon |
| `ligne_nom` | string | le nom de cette ligne quand l'en-tête le donne (« Consommation »), vide sinon |
| `colonne_libelle` | string | le dernier élément du chemin de la colonne |
| `colonne_chemin` | array | `colonnes_chemins` de la colonne |
| `agregat` | boolean | total, sous-total ou parent : ne pas l'additionner avec ses termes |
| `role` | string | vide pour une donnée ; `dont` (une partie d'une autre rangée), `ecart` (une différence) |
| `controle` | string | ce que `totaux-tableaux` dit de cette cellule : `verifie` (total qui retombe, ou terme d'un total qui retombe), `ecart-structure`, `ecart-source`, `ecart-reconnu` (faute de la source vérifiée et signalée), vide si aucun total ne la couvre |
| `defaut` | string | un invariant de l'extraction que la cellule viole (`deux-montants`, `hors-colonne`), vide sinon |

Clé primaire : (`doc`, `tableau`, `rangee`, `colonne`). Les chemins sont des listes (`array`), natives en JSON comme en Parquet ; `rangee_libelle` et `colonne_libelle` évitent de les parcourir pour l'usage courant.

Exemple (RAP Défense 2008, p. 127), affiché en CSV pour la lecture :

```csv
doc,tableau,rangee,colonne,page,valeur,etat,texte,unite,rangee_libelle,rangee_chemin,ligne,ligne_nom,colonne_libelle,colonne_chemin,agregat,role,controle,defaut
plr-2008-rap-defense,p127-t113,2,2,127,310000000,,310 000 000,,06 Surcoûts liés aux opérations extérieures,"[""06 Surcoûts liés aux opérations extérieures""]",1,,Titre 2 Dépenses de personnel (*),"[""Autorisations d’engagement"",""Titre 2 Dépenses de personnel (*)""]",false,,ecart-structure,
plr-2008-rap-defense,p127-t113,3,2,127,370547409,,370 547 409,,06 Surcoûts liés aux opérations extérieures,"[""06 Surcoûts liés aux opérations extérieures""]",2,,Titre 2 Dépenses de personnel (*),"[""Autorisations d’engagement"",""Titre 2 Dépenses de personnel (*)""]",false,,ecart-structure,
plr-2008-rap-defense,p127-t113,6,2,127,15242481280,,15 242 481 280,,Total des crédits prévus en LFI,"[""Total des crédits prévus en LFI""]",,,Titre 2 Dépenses de personnel (*),"[""Autorisations d’engagement"",""Titre 2 Dépenses de personnel (*)""]",true,,ecart-structure,
```

(Ici `controle` vaut `ecart-structure` : ce tableau n'est pas recollé avec le début de la page 126, et son total ne retombe pas. Un lecteur le voit sans ouvrir `controles.json`.)

Pas d'observation pour une rangée de rôle `groupe`, `entete` ou `suite` (pas de nombre), ni pour un pourcentage ou un code (ils sont `null` dans `valeurs`). Les pourcentages pourront entrer plus tard, avec `unite` = `%`, si un besoin le demande.

### Comment on les lit : un tableau, ou toute une collection

Deux usages, et un format pour chacun :

- **Lire un tableau** : c'est l'usage d'un agent, et de la plupart des lecteurs. Aujourd'hui, il faut lire `plan.json`, y trouver les octets du tableau, puis lire `tableaux.jsonl` avec un en-tête `Range` : deux requêtes, et beaucoup d'outils de lecture web d'agents ne font qu'un simple GET. D'où **une adresse par tableau**, `corpus/<collection>/<doc-id>/tableaux/<tableau>.json`, lue par un simple GET (d'abord un fichier par tableau ; désormais la ligne du tableau dans `tableaux.jsonl`, servie par un Worker : `docs/format.md`, section 2). Il contient le tableau large (`lignes`, `valeurs`, `rangees`, `colonnes_chemins`, `calculs`), ses `observations` au format long (les colonnes ci-dessus, sans `doc` ni `tableau`, redits une fois en tête), et sa provenance (document, pages, `bloc_legende`, contrôle du tableau). C'est l'« endpoint » des agents. `plan.json` et `llms.txt` pointent vers eux. Le CSV d'un tableau reste généré par le site, côté client.
- **Analyser toute une collection** : **un fichier Parquet par collection**, `corpus/<collection>/observations.parquet`, décrit par `corpus/<collection>/datapackage.json` (Frictionless : une ressource `observations`, son schéma, sa clé primaire). Parquet est typé, compressé, et rangé par colonnes : pandas, R ou DuckDB le lisent tel quel, et DuckDB l'interroge à distance par HTTP en ne lisant que les octets utiles (une requête SQL sur toute une collection posée sur R2, sans rien télécharger d'avance, ni serveur).

Pas de CSV par document : personne ne veut le CSV d'un document entier, mais un tableau (JSON, ou CSV du site) ou une collection (Parquet). `tableaux.jsonl` reste la sortie de référence (`diff-corpus`, corrections, `plan.json`) ; son JSON Schema est publié dans le paquet, comme documentation.

Taille : 340 Mo de JSON pour les 1,59 million d'observations, réparties dans les fichiers par tableau ; le Parquet, qui factorise les libellés répétés, est à mesurer à la construction.

Plus tard, et seulement si le besoin se confirme : un index de ce que mesurent les tableaux (chemins de rangées et de colonnes, légendes, codes), pour qu'un agent trouve le bon tableau sans parcourir les `plan.json` ; et une API dynamique (un Worker, par exemple « l'action 06 en exécuté, toutes années »), qui n'a de sens qu'au-dessus des schémas de famille. D'ici là, les séries statiques (`/series/…`) et le Parquet interrogeable couvrent ce besoin.

### Les schémas de famille sur ce format

Un schéma de famille (section précédente) n'ajoute pas un autre format : il ajoute une ressource au paquet de sa collection, par exemple `credits-par-action`, une ligne par observation de la famille, avec les dimensions nommées du Fiscal Data Package (`administrative` : programme, action, sous-action ; `economique` : titre ; `phase` : voté, exécuté ; `exercice`), le montant et l'unité normalisée. Sa clé étrangère (`doc`, `tableau`, `rangee`, `colonne`) renvoie à l'observation générique, donc à la cellule et à la page.

C'est cette ressource, et non l'observation générique, qui permet de croiser les éditions : ses dimensions sont des codes et des noms stables, quand l'observation générique ne porte que des chemins de texte libre (« 06 Surcoûts… », « 178_06 - Surcoûts… »).

### Ce qui a été tranché

Les cellules « nc », « nd », « - », « ε » sont gardées comme observations sans valeur (`etat`) ; Parquet par collection, sans CSV par document ; les quatre améliorations faites avec l'étape 4.

## La couche structure (interne)

### La cellule

*Fait (étape 1).* Une cellule est une `Cellule` (`parseur/modele.py`) : une chaîne, son texte tel qu'il sort, qui porte ses `morceaux`, les lignes du PDF (ou leurs fragments, quand `split_line_by_cols` coupe une ligne, avec `ligne` vers la ligne entière) qui la composent, avec leur style et leur position. Parce que c'est une chaîne, tout ce qui lit le texte d'une cellule le lit sans changement : la sortie est identique octet pour octet. Chaque passe qui fait une cellule à partir de lignes la crée avec elles ; la grille de PyMuPDF (`cellules_pymupdf`) reçoit les lignes dont le centre tombe dans chaque cellule, en gardant le texte de PyMuPDF ; le recollement entre pages joint les morceaux (`joindre`). L'étendue des cellules d'en-tête fusionnées se lit sur leurs morceaux ; le cadre exact de la cellule viendra à l'étape 2 si la structure en a besoin.

### La structure de chaque rangée

`rôle` (`detail`, `total`, `groupe`, `dont`, `sous-ligne`, `calcul`), `niveau`, `parent`, pour une sous-ligne `de` et `rang`, et les indices qui les ont fait lire (style, retrait, cellule fusionnée, valeurs). C'est d'elle que se déduisent `rangees` et `calculs` du tableau abstrait. Elle n'est pas publiée ; ce qui compte pour un lecteur l'est, dans le tableau abstrait.

### Invariants

Avec les morceaux, le parseur vérifie lui-même son extraction, sans relire le PDF :

1. chaque ligne du PDF dans le cadre du tableau va dans une seule cellule (ou dans l'en-tête, l'unité, une note) ;
2. les morceaux d'une cellule tombent dans la bande de sa colonne et de sa rangée ;
3. une cellule de montants porte un seul montant (deux montants sur deux lignes : deux rangées lues en une) ;
4. un tableau qui commence par une sous-ligne, ou par une rangée de niveau 1 sans parent, sous un tableau de la page précédente qui a les mêmes colonnes, n'a pas été recollé.

Une rangée qui viole un invariant porte un défaut (`hors-colonne`, `saute`, `deux-montants`, `non-recolle`). Ces défauts remplacent `lecture_tableau`.

*Mesure de l'étape 1* (`defauts_grille`, comptés dans `lpa38 regles` sous `invariant-…`, sur les 18 046 tableaux de RAP Défense). Trois invariants sont des défauts : `ligne-non-lue` (1), `deux-montants` (3) et `hors-colonne` (2, version « montant hors de l'alignement des autres montants de sa colonne »). Au moins l'un d'eux touche 51 % des 173 tableaux mal extraits, 1,4 % des 214 tableaux fidèles au PDF et 4,6 % des 17 659 tableaux sans écart. `deux-montants` seul : 36 % des mal extraits, aucun fidèle. Les deux autres compteurs disent où l'ancrage des morceaux manque encore, pas un défaut : `cellule-sans-morceaux` (texte PyMuPDF dont aucune ligne n'a son centre dans la cellule) et `texte-hors-morceaux` (texte PyMuPDF coupé entre deux cellules au milieu d'une ligne) touchent 7 à 8 % des tableaux justes. L'autre moitié des mal extraits (84 tableaux : surtout des nombres du PDF sautés ou des cellules absentes du PDF) n'est pas vue : c'est l'objet du 4e invariant et de la structure, à l'étape 2. `lecture_tableau` reste jusque-là.

## Les passes

Les passes calculent déjà leurs cellules à partir de `body_lines` : `_band_row`, `stacked_rows`, `labelled_rows`, `fill_missing_cells`, `split_amount_column`, `nested_cells` assemblent des lignes avant de les joindre en texte. La migration consiste à garder la liste des lignes au lieu de la joindre :

- `table_item` construit la grille de départ à partir de `t.cells` (les rectangles PyMuPDF) et des lignes qui y tombent, au lieu de `t.extract()`. Le texte PyMuPDF et le texte refait sur les lignes peuvent différer : la première étape mesure l'écart (`diff-corpus` doit rester vide, ou ne montrer que des améliorations) ;
- les passes qui écrivent `rows[i][j] = clean_cell(join_lines(...))` écrivent `Cellule(lignes)` ;
- `vertical_grid_rows`, `grid_rows`, `ruled_tables` rendent des grilles de `Cellule` ;
- `merge_tables_across_pages` concatène des grilles de `Cellule` ;
- `make_table` sort les textes dans `lignes`, et donne la grille à la lecture de la structure.

L'étendue des cellules fusionnées en hauteur (une cellule PyMuPDF qui couvre plusieurs rangées) est gardée : c'est elle qui fait les groupes « AE » / « CP ».

## La lecture de la structure

*Fait (étape 2), dans `lpa38/structure.py`, après les corrections.* Un seul module lit la structure, une fois. Le plan d'origine, ci-dessous ; ce qui est fait est dans la docstring de `structure.py` et dans `docs/format.md` (section 10), et chaque écart dit sa lecture :

1. **sous-lignes** : une rangée sans libellé, ou qui ne porte que la fin du libellé (minuscule, même x0 que la ligne précédente du libellé), et des montants dans les mêmes colonnes que la rangée du dessus ; le nom par le style de la légende de l'en-tête ;
2. **rôles par le texte** : « Total », « Sous-total », « S/Total », « dont », « Écart », « en % », formules (« [4] = [1]+[3] ») ;
3. **groupes** : intitulé seul, cellule fusionnée en hauteur ;
4. **niveaux** : profondeur du code, sinon rang du retrait de la première ligne, sinon gras parmi des rangées de même retrait ;
5. **calculs** : un total somme les rangées de plus haut niveau de sa portée (depuis le groupe ou le total précédent du même niveau) ; un total en tête de groupe somme les rangées qui le suivent ; un total général somme les sous-totaux ; un total cumulé (« Total des crédits ouverts ») somme le total précédent et les rangées entre eux ; un total sur sous-ligne somme les sous-lignes de même rang ;
6. **calculs de colonnes et différences** : une colonne « Total » qui vaut la somme des colonnes de son groupe d'en-tête ; une rangée ou une colonne « Écart (b) – (a) » dont la formule est imprimée ;
7. **en dernier recours, par les valeurs** : une rangée de détail égale à la somme des rangées suivantes devient leur parent (ce que fait `_collapse` aujourd'hui), seulement quand aucun indice imprimé ne dit le contraire.

Une collection peut préciser une lecture que le texte générique ne connaît pas, dans son gabarit : par exemple, en PAP et RAP, « Total dépense constatée » n'a pas de calcul.

Les lectures 5 et 7 reprennent les lectures du contrôle actuel. Elles ne disparaissent pas : elles quittent le contrôle pour le parseur, s'appuient sur la géométrie, et leur résultat est publié dans `calculs`, donc relu et corrigeable. La lecture 6 est nouvelle : le contrôle actuel ne vérifie pas les colonnes de total.

## Le contrôle `totaux-tableaux`

Il devient une somme :

```python
for c in calculs:
    for (i, j), termes in cellules(c, valeurs):   # rangée × colonnes de montants, ou colonne × rangées
        if valeurs[i][j] is not None and termes:
            attendu = sum(termes) if "somme" in c else termes[0] - termes[1]
            if not proche(attendu, valeurs[i][j], len(termes)):
                ecart(i, j, cause)
```

Il lit les `calculs` publiés : ce que le contrôle vérifie est ce que le lecteur voit.

Les colonnes de moyennes et de pourcentages restent écartées par leur titre (`MOYENNE`, `RATIO`), comme aujourd'hui.

Chaque écart a une cause, et une seule des deux :

- **`structure`** : une rangée du total ou de ses termes porte un défaut (invariants), ou le calcul vient de la lecture 7 (par les valeurs). C'est le parseur : un agent `metteur-au-point`.
- **`source`** : la structure est lue sur des indices imprimés et les cellules respectent les invariants. C'est une faute probable de la source, à vérifier sur le PDF puis à reconnaître par un signalement `source`, ou une structure mal lue que la relecture renvoie au parseur.

`forme_ecart` peut rester comme aide à la relecture ; `lecture_tableau` disparaît. `_groupes` (`__main__.py`) route les écarts `structure` vers les agents, les écarts `source` vers la revue de collection.

Ce qui sort de `controles.py` : `_formula_rows`, `_key_rows`, `_collapse`, `_paired_rows`, `_detail_prefix`, `_section_rows`, `_without_dont`, la lecture des deux volets, des totaux en tête de groupe, du total cumulé, de la « nomenclature ×2 ou ×3 » (qui n'a plus lieu d'être : les niveaux sont connus). `en_tete_donnees` reste tel quel dans un premier temps.

## Les autres lecteurs

- **`pap_rap`** : d'abord, `_classify_credit_row` lit le rôle, le niveau et le code dans la structure au lieu de les deviner ; `suite` devient une sous-ligne, `merged-actions` un défaut `deux-montants` vu par le parseur. Ensuite, le schéma `credits-par-action` remplace `_classify_credit_row` et `_credit_action_table_schema`. Les enregistrements `credit-budgetaire` gardent leur forme : `enregistrements.jsonl` doit rester identique, ou s'améliorer.
- **Les séries** lisent des enregistrements : rien ne change pour elles. `series/agregats.py` peut lire `agregat` au lieu de reconnaître un total à son libellé, plus tard.

## Effets sur le reste

- **`corrections/`** : les chemins actuels (`lignes[3][1]`, `colonnes[2]`) restent valables. Un calcul ou un chemin mal lu sur un seul document se corrige comme une cellule, dans la surcouche : `calculs[2].somme`, `rangees[6].chemin`.
- **`diff-corpus`** : l'étape qui publie le tableau abstrait change tous les tableaux. `diff-corpus` doit résumer un champ ajouté (« 81 211 tableaux reçoivent `rangees` ») au lieu de le lister, puis, à partir de l'état accepté, montrer chaque changement de `rangees` ou de `calculs` comme un changement de cellule. La relecture se fait sur un tirage de tableaux, rendus à plat.
- **Taille** : `rangees` répète le chemin des parents à chaque rangée. Environ 60 octets par rangée, soit +30 % sur `tableaux.jsonl` (116 Mo aujourd'hui) ; à mesurer à l'étape 3, et à réduire (chemin donné par le rang du parent) seulement si c'est gênant.
- **`texte.md`** : rien ne change d'abord. Plus tard, et seulement si on le décide : totaux en gras, libellés des enfants en retrait, titre en légende.
- **Site et API** : la forme à plat et le titre servent à chercher et télécharger un tableau. Les positions viendront de la couche structure le jour où le site surlignera une rangée.

## Étapes

Chaque étape : `lpa38 build` complet, `lpa38 diff-corpus` lu en entier, `lpa38 accepter` après relecture, `lpa38 regles`, un commit.

1. **Cellules à morceaux.** *Fait.* `Cellule` dans les passes et le recollement ; sortie inchangée ; invariants comptés (mesure plus haut).
2. **Structure interne et contrôle qui somme.** *Fait, en une fois (sans faire tourner l'ancien contrôle à côté).* `lpa38/structure.py` (pas `parseur/` : il lit les cellules après les corrections) dit, pour chaque total, quelles rangées il somme (`calculs`, gardés dans le bloc, pas écrits). Il reprend les lectures de l'ancien contrôle, une par une et nommées, plus le niveau imprimé (code, retrait, gras, sur les morceaux), les rangées « Écart (…) » hors des sommes, « Total dépense constatée » hors des totaux. Pour chaque total, la lecture qui retombe dans le plus de colonnes ; les autres colonnes prennent la lecture qui y retombe (cellule fusionnée sur plusieurs colonnes), sinon la portée. `totaux_tableaux` ne fait plus que sommer, et donne à chaque écart sa lecture, ses rangées, sa forme et sa cause (`structure` ou `source`). `lecture_tableau` et `diagnostic_totaux` sont retirés ; `_groupes` et `resume` lisent la cause.
   *Mesure, tout le corpus (146 documents)* : 119 635 totaux vérifiés au lieu de 108 481 ; 536 tableaux en écart au lieu de 629 (RAP Défense : 314 au lieu de 387), dont 450 de cause `structure` et 86 de cause `source` (RAP Défense : 258 et 56) ; 3 tableaux en écart qui ne l'étaient pas (2 relus : une cellule à deux montants fondus, un total de colonne vide), 96 qui ne le sont plus. Statuts : 2 documents montent (`plr-2010-rap-defense` brut → admis, `plf-2021-vm-t1` admis → conforme), aucun ne descend. Deux signalements `source` de RAP Recherche 2022 ne visaient plus un écart : le total est juste (somme des titres lue par niveau imprimé), c'est le détail d'un titre qui ne retombe pas ; ils visent désormais le tableau, sans contrôle. Limite connue : un écart aux cellules saines qui n'a pas la forme d'une faute de frappe est rangé `structure` (797 écarts de forme `autre`) ; une faute de la source de forme inhabituelle (« 7 000 001 ») part donc à un agent, qui la reconnaît.
3. **Le tableau abstrait publié.** *Fait.* `rangees` (avec `chemin` complet à chaque rangée plutôt qu'un rang de parent : plus simple à lire, et la taille reste gérable), `colonnes_chemins`, `calculs`, `bloc_legende` (l'identifiant du bloc de légende : son texte, déjà compté par la couverture, n'est pas recopié dans `titre`) ; forme à plat dans `lpa38 voir --a-plat`. `groupes` est retiré (les rangées `groupe`). Le format est dans `docs/format.md`, section 7. *Mesure* : sur 563 590 rangées, 154 079 ont un chemin à plusieurs niveaux, 80 410 sont des lignes d'une rangée sur plusieurs lignes, 63 938 sont des agrégats ; 38 393 groupes ; 46 537 calculs ; 60 225 tableaux sur 81 211 ont une légende. `tableaux.jsonl` passe de 116 à 187 Mo (+61 %) : le site et l'API lisent un tableau à la fois par plage d'octets, et `corpus/` n'est pas versionné. Les parents restent prudents : une clé de groupe imprimée au milieu de son bloc sans cadre PyMuPDF, ou un intitulé sans montant que rien ne place au-dessus de la rangée suivante, ne fait pas de parent (un chemin incomplet plutôt que faux). Pas encore fait : corriger `calculs` ou `rangees` par la surcouche, et vérifier qu'un parent vaut la somme de ses enfants dans `totaux-tableaux`.
4. **Les observations (format long).** *Fait.* Un fichier JSON par tableau (`tableaux/<id>.json`, le tableau et ses observations, lu par un simple GET ; `fichier` dans `plan.json`, annoncé par `llms.txt`), un Parquet par collection décrit par un `datapackage.json` Frictionless (écrits après la passe de collection), `pyarrow` ajouté à `requirements.txt`. Avec les quatre améliorations : `code` (121 190 rangées), `ligne_nom` (16 051 lignes), l'unité lue dans l'en-tête d'une colonne, `controle` et `defaut` par cellule (`defauts` et `calculs[].verifiees` publiés dans `tableaux.jsonl`). Les cellules « nc », « nd », « - », « ε » sont des observations sans valeur (`etat`). *Mesure* : 1,59 million d'observations ; Parquet : 18 Mo pour tout le corpus (5,6 Mo pour RAP Défense, 506 947 observations) ; fichiers par tableau : 690 Mo (81 211 fichiers, champs vides omis). Le reste de `tableaux.jsonl` est inchangé (vérifié : sans les champs ajoutés, la sortie est identique à l'état accepté). Limite vérifiée : dans le Parquet de RAP Défense, le code « 06 » avec la ligne « Consommation » renvoie à la fois « 06 Diplomatie de défense » (programme 144) et « 06 Surcoûts liés aux opérations extérieures » (programme 178) : sans le programme, l'observation générique ne fait pas une série ; c'est l'étape 5.
5. **Premier schéma : crédits par action.** *Fait.* `referentiels/schemas/credits-par-action.json`, lu par `lpa38/schemas.py` ; `famille` sur chaque tableau lu, ressource `credits-par-action.parquet` dans le paquet de chaque collection PAP et RAP (clé étrangère vers `observations`) ; `pap_rap` lit les crédits par le schéma (`_credit_records`), `_credit_action_table_schema` et `_classify_credit_row` sont retirés. Le format est dans `docs/format.md`, section 7.
   *Mesure avant* (PAP et RAP Défense et Recherche, toutes éditions) : les enregistrements venaient tous de la récapitulation de la mission (1 à 4 tableaux par édition), pas des présentations par action et titre (20 à 100 par édition, dix fois plus de nombres, programme dans l'en-tête de page pour 3 457 tableaux sur 3 462). Ces dernières retrouvent 90 % des montants d'action des enregistrements, sous le même programme et la même action ; il leur manque l'exécution N-1 des RAP, le PAP 2006 et la RAP Défense 2007 à 2013 : elles ne pouvaient pas remplacer la récapitulation, d'où une famille à trois formes. La structure ne rangeait pas la récapitulation comme le schéma l'attend : au PAP 2006 à 2022, le code du programme lu comme un montant (rangée `groupe` sans code, libellés qui avalent les montants) ; aux RAP, une fin de libellé en majuscule qui casse la paire (« France ») ; aux RAP 2023 à 2025, le tableau coupé entre deux pages, non recollé ; au PAP 2006, des montants à points (« 9.228.962.631 ») et centrés sur un libellé de deux lignes.
   *Réparé dans la structure et le parseur, avant le schéma* : `_colonnes_libelle` lit `valeurs` (un code n'est pas un montant) ; dans une nomenclature codée sur deux lignes, la fin d'un libellé sans code ni montant est la ligne suivante de la rangée ; des montants sans libellé sous un libellé sans montant sont la même rangée (montant centré) ; une suite peut commencer par un guillemet ; `value` lit les milliers à points (au moins deux groupes) ; règle `legende-de-colonne-lue-dans-les-rangees` (`merge_tables_across_pages`, 46 fois). Avec elles, le schéma n'a besoin d'aucune devinette dans la récapitulation.
   *Mesure après* : 4 390 enregistrements `credit-budgetaire` identiques sur 4 573 ; 165 ne changent que de source (le tableau des RAP 2023 à 2025 recollé) ; 18 changent d'intitulé, tous mieux (la légende « Prévision LFI y.c. FDC et ADP » redite en haut de page n'y est plus collée, « socio- économiques » devient « socio-économiques »). Aucun statut ne change. La ressource : 224 211 lignes (PAP Défense 53 865, PAP Recherche 23 369, RAP Défense 95 434, RAP Recherche 51 543), 80 % de la forme `action-et-titre`, aucun programme ni exercice vide. Contrôle croisé : le total tous titres d'une action dans la présentation par action retombe sur la récapitulation dans 98 % (RAP Défense) à 100 % (PAP) des montants communs. Écarts relevés : quelques dizaines dans la récapitulation (`plusieurs-montants` au PAP 2006, `une-ligne` quand la consommation est passée sur la page suivante) ; aux RAP, des milliers dans les présentations par action (`une-ligne` 6 719, `rangee-sans-niveau` 3 836, des montants restés dans les libellés ou des rangées coupées) : ce sont des défauts d'extraction, pour la revue de collection.
   Pas fait : le rapprochement avec les données ouvertes de l'État (la couverture reste à relever).
   *Après l'étape 5* : les fichiers par tableau, jamais publiés, sont retirés. Les observations entrent dans `tableaux.jsonl`, une ligne par tableau, et `tableaux/<id>.json` est servi par un Worker qui lit cette ligne (`tableaux.octets.json`, `worker/`). Raisons et chiffres : `docs/format.md`, section 2, « Servir un tableau ».
6. **Les schémas suivants** : repris dans `docs/schemas-et-series.md`, avec les séries qu'ils nourrissent. Ce qui reste ici de la proposition passe dans `docs/format.md` et `docs/parseur.md`, et ce fichier est supprimé.

Les étapes 1 et 2 ne publient rien de neuf : elles servent quel que soit le format choisi. On peut s'arrêter là et revoir la suite au vu des chiffres.

## À trancher

1. *Tranché (étape 3)* : le format du tableau abstrait publié, avec `chemin` complet et sans positions.
2. *Tranché (étape 4)* : les points de « Les observations : le format long ».
3. *Tranché (étape 5)* : les schémas sont des fichiers déclarés (`referentiels/schemas/<famille>.json`, relus comme les correspondances), lus par un seul interpréteur (`lpa38/schemas.py`) ; une famille peut avoir plusieurs formes ; les dimensions portent des noms français, aux valeurs alignées sur le Fiscal Data Package (`propose`, `vote`, `execute`).
