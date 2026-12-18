# Carte du parseur

*À lire avant de modifier `lpa38/`. Elle indique où vit chaque règle pour aller droit à la bonne fonction (`grep -rn "^def nom" lpa38/`).*

## Par contrôle : où regarder d'abord

*Pour un agent qui part d'un contrôle au-dessus de son seuil : lis seulement cette section (`sed -n '/^## Par contrôle/,/^## Organisation/p' docs/parseur.md`), puis la ligne de la fonction choisie (`grep -n "nom_de_fonction" docs/parseur.md`).*

| Contrôle | D'abord | Puis, selon ce qu'on voit |
| --- | --- | --- |
| `totaux-tableaux` | `resume <doc>… --controle totaux-tableaux`, puis `voir <doc> <tableau>` | **Cellules justes** : `calculs` (`totaux.py`), `totaux_tableaux` (`controles.py`), ou faute de la source (signalement `source`). **Cellules fausses** : grille (`vertical_grid_rows`, `grid_rows`, `snap_separators` : `parseur/passes/tableaux_filets.py`), rangées (`band_rows`, `labelled_rows`, `stacked_rows` : `parseur/passes/tableaux_rangees.py`), cellules (`nested_cells`, `fill_missing_cells`, `split_amount_column` : `parseur/passes/tableaux_cellules.py`), multipage (`merge_tables_across_pages` : `parseur/recollement.py`) |
| `couverture-texte`, `couverture-finale` | `resume <doc>… --controle couverture-finale`, puis `page <doc> <n>` | **Manquants** dans un tableau : `nested_cells`, `fill_header_cells`, `fill_missing_cells` (`parseur/passes/tableaux_cellules.py`) ; hors tableau : `generic_page` (`parseur/page.py`), `mark_running_header` (`parseur/zones.py`). **En trop** : `read_tables`, `table_item` (`parseur/passes/tableaux.py`), `nested_cells`, `generic_page` |
| `intertitres-numerotes` | `resume <doc>… --controle intertitres-numerotes`, puis `page <doc> <n> --spans` | `HeadingStyles.minor_level`, `minor_prefix`, `is_heading_line` (`parseur/titres.py`), `block_items` (`parseur/blocs.py`) ; contrôle : `intertitres_numerotes` (`controles.py`) |
| `en-tete-tableaux` | `resume <doc>… --controle en-tete-tableaux`, puis `voir <doc> <tableau>` | `header_row_count`, `merge_header`, `codes_programme` (rangée des numéros de programme sous « Programme », `parseur/tableaux.py`), `repeats_in_body` (dont la suite de liste sans en-tête, même premier mot par colonne), `intitules_article` (en-tête d'un tableau comparatif, admis par le contrôle), `liste_datee` (`parseur/tableaux.py`) ; contrôle : `en_tete_donnees` (`controles.py`) |
| `pagination` | `page <doc> <n>` sur les pages sans bloc | `mark_running_header`, `page_offset` (`parseur/zones.py`) ; `extraire_pdf` (`parseur/extraction.py`, champ `seulement_entete`) |
| `ordre-lecture`, `continuite-collection`, `rapprochement-editions` | `resume <doc>… --controle <nom>` | parseur de collection (`collection/<collection>/`) ; passe de collection : `passe` (`rapprochements.py`) |
| `couverture-indicateurs` | `resume <doc>… --controle couverture-indicateurs` | `couverture` (`collection/pap_rap/__init__.py`) ; `contexte_indicateurs` (`collection/pap_rap/indicateurs.py`) et `referentiels/schemas/indicateurs-performance.json` |
| `coherence-credits` (non bloquant) | `resume <doc>… --controle coherence-credits`, puis `voir <doc> <tableau>` | contrôle : `coherence_credits` (`collection/pap_rap/coherence.py`) ; cellules lues par `lire_niveaux` (`collection/pap_rap/credits.py`) et `referentiels/schemas/credits-par-action.json` |

## Organisation

- `lpa38/parseur/` : parseur générique, indépendant des collections :
  - `source.py` (PyMuPDF, filets, cache des tableaux), `modele.py` (`Grille`, `Cellule`), `gabarits.py` (mesures de mise en page surchargeables par `profil`), `pipeline.py` (passes ordonnées `Passe` et comptage `compte()`), `geometrie.py`, `texte.py`, `zones.py`, `titres.py`, `blocs.py`, `sommaire.py`, `tableaux.py`, `page.py`, `recollement.py`, `liens.py` ;
  - `passes/` : `tableaux.py` (`PASSES_CELLULES` et moteurs), `tableaux_cellules.py`, `tableaux_rangees.py`, `tableaux_filets.py`, `tableaux_cases.py`.
- `lpa38/tableur.py` : lecture d'un tableur (`.xlsx` par openpyxl, `.xls` par xlrd) en blocs et tableaux du format commun, à la place du parseur générique (`produire_tableur` dans `build.py`). Il découpe chaque onglet en zones séparées par plus d'une rangée vide (`_zones`), sépare dans chaque zone les notes, l'en-tête et le corps (`decouper`), et affiche chaque cellule selon son format (`afficher` ; `affichee` ramène la valeur exacte dans l'unité de l'affichage). Règles comptées : `tableur-unite` (l'unité d'un tableau, lue dans la note au-dessus de lui ou dans son en-tête), `tableur-csv` (un CSV, seul ou dans un zip), `tableur-fusion-corps` (une fusion verticale ou d'un nombre ne fait pas l'en-tête), `tableur-suite-texte` (une rangée d'une seule cellule continue le corps), `tableur-entete-repete` (une rangée qui redit les intitulés de l'en-tête, unité entre parenthèses mise à part, ouvre un autre tableau : les répartitions empilées du Top 8, les tableaux du RESF), `tableur-nombre-corps` (une rangée qui porte des montants est du corps, même avec du texte dans une colonne de nombres, comme « Inexistant en 2020 » ; une année n'est pas un montant), `tableur-entete-annees` (une rangée qui ne porte que des années, trois au moins, et que deux rangées de données suivent aussitôt est l'en-tête d'une chronique, même si ces années sont des nombres), `tableur-registre` (un tableau plat d'au moins `REGISTRE` rangées sort en Parquet seul : `ecrire_registre`, `build.py`).
- `lpa38/collection/` : parseurs de collection, contrôles et pages de site dédiés (interface dans `lpa38/collection/__init__.py`).
- `lpa38/structure.py`, `lpa38/totaux.py` (motifs de libellés : `totaux_motifs.py` ; totaux dont le libellé dit le calcul : `totaux_formules.py`), `lpa38/schemas.py` : structure logique des tableaux, inférence des totaux, schémas de famille génériques (les lecteurs spécialisés vivent dans `collection/`).
- `lpa38/site.py`, `lpa38/site_series.py`, `lpa38/site_commun.py` : génération du site HTML statique (documents, séries et gabarit commun). Les pages d'entité n'ont qu'un modèle, `s/entite.html`, dessiné par `lpa38/assets/entite.js`. Le lecteur d'un document (`d/<doc>/index.html`) dessine le texte dans le navigateur avec `lpa38/assets/lecteur.js` ; les pages de lecture sans JavaScript (`d/<doc>/<id>.html`) le rendent en Python avec `lpa38/site_sections.py`. Un changement du rendu HTML d'un bloc se fait dans les deux.
- `lpa38/verification.py` : nœud vérification (contrôles et statut sur la sortie de `corpus/`) ; `lpa38/cache.py` : cache d'extraction et empreintes des nœuds.
- `lpa38/depot.py` : chemins des PDF, empreintes, état accepté (`accepter`, `base_doc`), lecture par index d'octets (`servir`), `sync` et `publier` vers R2 (`_rclone` : 32 transferts, 64 vérifications, `--fast-list`, journal JSON lu par `bilan_rclone` ; chaque envoi affiche sa progression toutes les 30 s, et `publier` finit par un bilan : envoyés, supprimés, vérifiés, erreurs, durée).

## Où mettre une nouvelle règle

- **Dans `parseur/`** (ou `parseur/passes/`) : uniquement si la règle se décrit par la géométrie, le style ou les filets, sans nommer de document. Appelle `compte("nom-de-la-passe")` là où elle agit. Vérifie d'abord la donnée brute (`lpa38 page <doc> <n> --spans --filets`).
- **Dans `collection/<collection>/`** : ce qui dépend d'une famille de documents (libellés, fiches, contrôles).
- **Dans un profil (`parseur/gabarits.py`)** : quand seule une mesure de mise en page change (`PROFIL = {...}` dans un parseur de collection, ou `"profil"` dans `catalogue.json`, appliqué par `choisir`).
- **Dans `corrections/`** : pour les cas rares, selon les seuils de `AGENTS.md`.

`lpa38 regles` affiche le nombre d'actions par règle et par document ; une règle marquée `?` (1 ou 2 cas) est candidate au retrait. Une règle nouvelle n'a pas de test unitaire : elle agit dans au moins un document repère (`AGENTS.md`). Une garde gardée sur décision humaine malgré un seul cas perd son compteur et garde son test dans tests/test_gardes.py (`_is_header_row` des listes de voies et moyens : une rangée qui commence par un numéro de mesure n'est jamais un en-tête).

## Le chemin d'une construction

Un document passe par trois nœuds, chacun avec son empreinte (`cache.py`) : un nœud ne rejoue que si ses entrées ou son code ont changé.

| Nœud | Entrées | Sorties | Code (empreinte) |
| --- | --- | --- | --- |
| Extraction (`parseur/extraction.py`) | PDF, profil | `.cache/extraction/` | `parseur/`, parseur de collection |
| Production (`build.produire`) | extraction, `corrections/`, schémas, catalogue | `corpus/<doc>/` sans statut | `cache.MODULES_PRODUCTION` + ce qui précède |
| Vérification (`verification.verifier`) | `corpus/<doc>/`, `signalements/`, lignes du PDF (cache d'extraction) | `controles.json`, statut (`document.json`, en-tête de `texte.md`) | `cache.MODULES_VERIFICATION` + production |

Un changement des contrôles (`controles.py`, `admission.py`, `signalements.py`, `verification.py`, `rapprochements.py`, ou les contrôles d'une collection) ou d'un signalement ne rejoue que la vérification : quelques secondes. Une correction rejoue la production sans l'extraction. Les modules de la production n'importent aucun module de la vérification (test `TestVerificationSeule`).

`build.py` › `produire()` enchaîne quatre étapes nommées :

1. `extraire_pdf` (`parseur/extraction.py`) : `source.redresser` (page tournée à texte perpendiculaire : rotation retirée, tout se lit dans le sens de lecture), `source.page_lines`, `parseur.is_card_page`, `source.prefetch_tables` / `source.page_tables` (cache `dist/cache/tables/`), `titres.heading_styles`, lecture page par page (`parseur.parse_page` ou `page.generic_page`), recollements (`merge_tables_across_pages`, `merge_across_pages`, `attach_table_notes`) et `liens.resolve_links`.
2. `appliquer_surcouches` : coquilles d'office (`coquilles.appliquer`, avec le hook `parseur.coquilles`) puis corrections manuelles (`corrections.apply`).
3. `structurer_tableaux` : valeurs (`structure.table_values`), totaux (`totaux.calculs`, avec `parseur.exclure_colonne_total`), structure logique (`structure.rangees`, `colonnes_chemins`, `totaux.calculs_publies`), légende et nom du tableau (`schemas.legende`, `schemas.noms` : chemin des titres au-dessus), schémas de famille (`schemas.du_parseur`, `schemas.appliquer`), `enrichir_tableaux`, `enregistrements`, puis défauts de grille publiés (`defauts`, `valeurs` vidées pour deux montants lus en un).
4. `ecrire_document` : écriture de `corpus/…` (`sortie.py`, `markdown.py`, `vues.py`) et, dans `controles.json`, ce que la production a mesuré (couverture par page et finale, avertissements, corrections, coquilles, règles).

Puis `verification.verifier` relit cette sortie (`lire`, `calculs_internes`) : contrôles déterministes (`controles.py`), contrôles de collection (`parseur.controles`), signalements et statut (`admission.statut`), en-tête de `texte.md` et octets de `plan.json` (`markdown.reecrire_entete`). Un contrôle ne lit que ce qui est publié ; ce qui lui manque est une donnée à publier par la production.

Les documents se construisent en parallèle (`parallele.construire`), chacun dans une durée maximale (`parallele.duree_max` : 120 s, 0,2 s par page au-delà, si ses tableaux sont en cache ; 15 min ou 10 s par page sinon). Un document qui la dépasse, ou dont le processus est tué alors qu'il tournait seul, est en échec et reçoit un signalement `defaut / build-rate` (`signalements.bilan_build_rate`) ; `build` le saute ensuite tant que ce signalement reste (`build --forcer <doc-id>` pour essayer). Celui qui règle le problème retire le signalement. Un document qui lève une exception n'en reçoit pas : c'est un bogue du code, pas du document.

Après les constructions, `lpa38 build` lance `rapprochements.passe` sur chaque collection touchée (`continuite-collection`, `rapprochement-editions`, `liens`, statut final).

## Où vit chaque règle

### Texte, titres, sommaire et notes

| Symptôme | Fonction | Fichier |
| --- | --- | --- |
| Gras ou rangée hors grille pris pour un titre ; aucun titre reconnu ; numéro « 2.1 » détaché de son libellé lu comme un montant (`numero-intertitre-aligne`) | `heading_styles`, `HeadingStyles`, `amount_row` | `parseur/titres.py`, `parseur/blocs.py` |
| Aucune ligne de texte courant aussi large que le profil (colonne étroite, petit format) : la taille du corps se mesure sur ce qui approche la largeur de la colonne (`corps-colonne-etroite`) | `heading_styles`, `BODY_LINE_NARROW_RATIO` | `parseur/titres.py` |
| Titre rendu comme paragraphe ou inversement | `block_items`, `HeadingStyles.is_heading_line` | `parseur/blocs.py`, `parseur/titres.py` |
| Paragraphe en gras ou en couleur du texte courant (bleu d'une présentation stratégique) pris pour un titre | `heading_styles`, `HeadingStyles.body_prose`, `line_color` | `parseur/titres.py`, `parseur/blocs.py` |
| Page en deux colonnes lue ligne à ligne (`deux-colonnes`) ; suite d'une puce ou d'un paragraphe énuméré (« a) », « 2. », alinéa numéroté en marge « (123) », `ENUMERE`) à retrait suspendu, mesurée sur la première ligne de la suite, ou haut de la colonne droite qui continue la gauche, restée en paragraphe | `gutter`, `column_order` ; `merge_within_page` | `parseur/page.py`, `parseur/blocs.py` |
| Intertitre fondu sans blanc dans le paragraphe qui le suit (en tête de bloc ou après une fin de phrase ; en gras, en capitales, en retrait ou numéroté) | `colle`, appelé par `block_items` (règle `intertitre-gras-colle`), `ENUMERATED` | `parseur/blocs.py`, `parseur/titres.py` |
| Titre en petites capitales (`titre-petites-capitales`) | `_small_caps_size`, `HeadingStyles.is_heading_line`, `level` | `parseur/titres.py` |
| Titre long de 4 à 6 lignes (`titre-long`), compté à l'œil (`rows`) s'il est numéroté | `block_items`, `SENTENCE_END` | `parseur/blocs.py`, `parseur/titres.py` |
| Titre encadré lu comme tableau d'une cellule (`titre-encadre`) | `framed_heading` (dans `generic_page`) | `parseur/page.py` |
| Gras, italique, exposants mal placés | `join_rich`, `_line_chars` | `parseur/texte.py` |
| Année verticale ou lettres espacées (« A N N E X E ») | `_attach_vertical_year`, `_close_letter_spacing` | `parseur/source.py` |
| Page paysage tournée (`page-tournee`, texte lu à la verticale et en double) ; son en-tête ou pied imprimé dans le sens d'origine (`page-tournee-gabarit`) | `redresser`, `redresser_page`, `_gabarit_d_origine` | `parseur/source.py` |
| Puces, tirets de liste, notes `[n]` groupées | `block_items`, `BULLETS`, `is_dash_item`, `DASH_ITEM` | `parseur/blocs.py` |
| Récapitulatif des objectifs et indicateurs (PAP, RAP) fondu en un bloc : un titre par ligne « OBJECTIF n : » ou « INDICATEUR n.m : », suite de ligne recollée (règle `objectif-indicateur-separes`) | `block_items`, `OBJECTIF_LIGNE`, `continues_heading` | `parseur/blocs.py` |
| Paragraphe ou titre long coupé sur la page ou entre pages | `merge_within_page`, `continues`, `continues_heading`, `merge_across_pages` | `parseur/blocs.py`, `parseur/recollement.py` |
| Sommaire : reconnaissance (six numéros distincts au moins : pas un tableau de petits effectifs), fin de sommaire, liens (`sommaire-cible-ailleurs`, `sommaire-decalage-appris`, `sommaire-cible-voisine`, `fin-de-sommaire`, `zero-pas-un-numero-de-page`, numéros collés ou sous le libellé) | `is_toc_page`, `toc_items`, `page_number_rows`, `TRAILING_NUMBER`, `LEADER_ENTRY`, `resolve_links` | `parseur/sommaire.py`, `parseur/page.py`, `parseur/liens.py` |
| Appels de note non reliés ou `[1]` au corps du texte | `resolve_links`, `BRACKET_CALL` | `parseur/liens.py` |
| En-tête courant multiligne, éléments de gabarit répétés à position fixe (en-têtes, pieds, numéros de page : `gabarit-repete`) ou décalage de pagination | `mark_running_header`, `zone`, `page_offset`, `extraire_pdf` | `parseur/zones.py` ; `parseur/extraction.py` |
| Rendu Markdown (alignement, légende, liens de note, en-tête YAML) | `render_markdown`, `update_frontmatter`, `reecrire_entete`, `_table`, `table_caption` | `markdown.py` |
| Sommaire et vues `texte/<id>.md` (index, vue bornée, ancre résolue vers sa section ou son sommaire parent) | `sommaires`, `vues_texte`, `rendre_vue_texte`, `resoudre_sommaire_parent` | `vues.py` |

**Intertitres au corps du texte (`parseur/titres.py`, `parseur/source.py`, `parseur/blocs.py`) :**
- `HeadingStyles.minor_level` reconnaît les intertitres soulignés (`_mark_underlined`), numérotés sur ≥ 2 rangs en italique ou en romain suivi d'une majuscule sans ponctuation finale ni deux-points, ou sur ≥ 3 rangs en romain, au corps principal ou secondaire (`heading_styles`, `others`).
- `HeadingStyles.minor_prefix` détache un intertitre souligné ou italique collé à sa première phrase ; `rows` compte les lignes à l'œil ; `continues` recolle un titre coupé.

### Tableaux (extraction et géométrie)

| Symptôme | Fonction | Fichier |
| --- | --- | --- |
| Morceaux PDF des cellules et invariants (`invariant-…`) | `cellules_pymupdf`, `table_item`, `defauts_grille` | `parseur/modele.py`, `parseur/passes/tableaux.py`, `parseur/tableaux.py` |
| Tableau non détecté ou texte en double (tableau imbriqué, en-tête externe, marge) | `page_tables`, `read_tables`, `table_item`, `generic_page` | `parseur/source.py`, `parseur/passes/tableaux.py`, `parseur/page.py` |
| Colonne vide, colonne fantôme sans filet vertical (`colonne-fantome-fusionnee`) ou montant collé au libellé (`colonne-des-montants-separee`) | `fill_missing_cells`, `merge_ghost_columns`, `split_amount_column` | `parseur/passes/tableaux_cellules.py` |
| Cellule fusionnée recopiée ou englobante | `nested_cells` | `parseur/passes/tableaux_cellules.py` |
| En-tête hors cellule (`entete-hors-cellule-remis`) ; rangée de groupe pleine largeur | `fill_header_cells`, `spanning_group_rows` | `parseur/passes/tableaux_cellules.py` |
| Tableau à filets horizontaux (`filets-sous-un-tableau-voisin`) | `ruled_tables`, `_columns`, `horizontal_rules`, `_merge_h_segments` | `parseur/passes/tableaux_filets.py`, `parseur/source.py` |
| Formulaire en cases séparées par des blancs (échéancier et suivi des crédits de paiement des PAP et RAP), sans tableau PyMuPDF : cadres fermés (deux bords, filet en haut, coupés par leurs filets intérieurs) et bandeaux foncés alignés en colonnes, chaque colonne de cases lue en libellé et montants (au moins la moitié des colonnes et deux colonnes avec un montant) (`tableau-en-cases`) ; petit tableau ouvert en croix sans cadre extérieur (un filet horizontal traversé par ≥ 2 filets verticaux alignés : en-tête au-dessus, rangée de montants au-dessous, `tableau-croix-sans-bordure`) | `cases_tables`, `_cases`, `Cases`, `cross_tables` | `parseur/passes/tableaux_cases.py` |
| Grille reconstruite sur filets verticaux (`grille-filets-verticaux`, `separation-recalee-sur-filet`) | `vertical_grid_rows`, `grid_rows`, `snap_separators`, `thin_segments` | `parseur/passes/tableaux_filets.py`, `parseur/source.py` |
| Rangées empilées ou par montants (`rangees-empilees-separees`, `montant-coupe-meme-rangee`, `rangees-par-montants`, `montants-decales-meme-rangee`, `colonne-commentaire-rangees`, `rangee-sans-filet-separee`, `montants-fusionnes-separes`, `entete-sous-colonnes-separes`, `montants-colles-coupes`, `montant-et-libelle-coupes`) | `band_rows`, `montants_colles` (ligne de montants ou montant et libellé franchissant une séparation, coupée avant le découpage en rangées), `band_row`, `stacked_rows`, `split_stacked`, `labelled_rows`, `_unmerge_numbers`, `comment_col_levels`, `split_header_subcols` | `parseur/passes/tableaux_rangees.py`, `parseur/passes/tableaux_cellules.py` |
| En-tête trop long/court (`premiere-rangee-repetee-sans-entete`, `code-en-premiere-rangee-sans-entete` ; tableau de texte à deux colonnes dont la première rangée a le style, la longueur et les chiffres du corps, glossaire ou liste de personnes : `premiere-rangee-du-style-du-corps` ; sauf si cette rangée est réimprimée en haut de la page suivante (`premiere-rangee-reimprimee-en-tete`, `_entete_reimprime`, `parseur/recollement.py`) ou est l'en-tête d'un autre tableau du document (`premiere-rangee-commune-en-tete`, `entetes_communs`) ; suite de libellé en minuscule sous l'en-tête, « au journal officiel » : `entete-suite-minuscule` ; liste de publications datées, même sous un en-tête imposé par la mise en page : `liste-datee-sans-entete`) | `header_row_count`, `merge_header`, `codes_programme` (rangée des numéros de programme sous « Programme », `parseur/tableaux.py`), `repeats_in_body`, `meme_style_que_le_corps`, `liste_datee`, `make_table` | `parseur/tableaux.py` |
| Intitulé sur plusieurs lignes dont la suite (minuscule, une seule cellule écrite, colonne d'intitulé — un code « 05 » ou « 120114 » en tête n'est pas un montant —, sans montant ni « dont »/énumération) est lue comme une rangée de plus : recollée au-dessus (`intitule-recolle`), et descendue sur la rangée des montants quand ils sont sur sa dernière ligne (`intitule-recolle-sur-montants`), ou recollée depuis une 2e rangée à montants dans les tableaux sur deux lignes (`intitule-recolle-avec-montants`) ; récapitulatif des objectifs et indicateurs : suite d'intitulé lue comme une rangée à colonne 0 vide (`intitule-objectif-indicateur-recolle`) ; forme ancienne à quatre colonnes (« INDICATEUR » | « OBJECTIF » | numéro | intitulé) ramenée à deux | `recolle_intitules`, `objectives_rows`, `_objectifs_quatre_colonnes`, `make_table` (`coupe` : `parseur/texte.py`) | `parseur/tableaux.py` |
| Rangée centrée autour d'un montant coupé sur trois lignes (libellé et début des montants, cellules d'une ligne, fin des montants « 093 » et suite du libellé) : recollée en une (`montant-centre-sur-trois-rangees`) | `recolle_montants_centres`, `_suite_libelle`, `TETE_MONTANT`, `FIN_MONTANT` | `parseur/tableaux.py` |
| Unités (`unite-coupee-en-cellules`) et notes de tableau | `UNIT`, `attach_units`, `set_unit`, `set_notes`, `attach_table_notes` | `parseur/tableaux.py`, `parseur/recollement.py` |
| Tableau sur plusieurs pages ou légende répétée | `merge_tables_across_pages`, `is_continuation_row`, `repeated_caption` | `parseur/recollement.py`, `parseur/tableaux.py` |
| Valeurs numériques et points de milliers (`milliers-points-du-tableau`) | `table_values`, `milliers_points`, `value` | `structure.py` |

### Structure logique des tableaux et schémas de famille

- **Structure et totaux (`structure.py`, `totaux.py`, `sortie.py`)** :
  - `rangees` et `colonnes_chemins` (`structure.py`) : colonnes de libellés (`_colonnes_libelle`) et de clés (`_colonnes_cles`), rangées multilignes (`_noms_de_lignes`, `SUITE`), codes (`CODE_LIBELLE`), groupes et parents validés par somme, en-têtes fusionnés (`Cellule.cadre`).
  - `calculs` et `calculs_publies` (`totaux.py` ; `sans_dont`, dans `totaux_formules.py`, écarte les « dont », leurs sous-lignes à tiret et la suite d'un libellé « dont » coupé, `COUPE`), `legende` et `noms` (`schemas.py`), `observations` (`structure.py`, format long et `ETATS`), écriture en format large `write_tables` (`tableaux.octets.json`) et paquet Frictionless `write_package` (`CHAMPS_OBSERVATIONS`, calcul des observations à la volée pour `observations.parquet` et `<famille>.parquet`).
- **Schémas de famille (`schemas.py`, `sortie.py`, `referentiels/schemas/*.json`)** :
  - `du_parseur` et `appliquer` (`schemas.py`) sélectionnent et appliquent les schémas après `structure.py`, en déléguant aux lecteurs Python des collections (`LECTEURS_SCHEMAS`) quand un schéma dépasse la lecture plate ; un schéma à `lecteurs` (`montants`) est réduit, pour un document, aux lecteurs de sa collection, et `collection/montants.py` délègue à chacun (`LECTEURS`, ou `schemas.appliquer` sur ses formes pour un lecteur déclaratif) puis pose `famille.domaine`. L'empreinte de construction (`cache.empreinte_schemas`) porte sur ce schéma réduit et les modules de ses lecteurs.
  - `reconnaitre_forme` reconnaît la forme (`section`, `colonne_0`, `colonnes`, `libelles`, `unite`, `rangee`).
  - `lire_colonnes` et `lire_libelles` (`schemas.py`) lisent les formes plates par libellé (rangées simples, par motifs ou `_suites`).
  - Les lecteurs spécialisés vivent dans leur collection : `appliquer_credits_par_action`, `lire_niveaux` (`collection/pap_rap/credits.py`), `appliquer_indicateurs_performance`, `contexte_indicateurs` (`collection/pap_rap/indicateurs.py`) et `appliquer_recettes_fiscales`, `assembler_rangees` (`collection/vm_t1_schemas.py`).
  - `dimensions`, `cellule` (`schemas.py`, avec `famille.ecarts`) et `ligne_famille` (`sortie.py`) produisent les ressources `<famille>.parquet`.

### Parseurs de collection

| Collection / parseur | Fonctions clés | Fichier |
| --- | --- | --- |
| `voies-et-moyens-t2@2021` (fiches, références, coupure de page, `trait-bas-sans-objet`, `epsilon-mal-encode`, `vm-reference-multi-articles`) | `_parse_card`, `_rows`, `_left_fields`, `side_titles`, `suite_fiche`, `parse_amount`, `parse_reference`, `split_articles`, `entity_article`, `enrichir_tableaux` | `collection/vm_t2/__init__.py`, `collection/vm_t2/champs.py` |
| `voies-et-moyens-t2-tableur@2020` (tableur des VM t2 : onglets trouvés par leur nom, colonnes par leur en-tête, `tableur-annees-implicites`) | `enregistrements`, `_chiffrages`, `_echeances`, `_references` | `collection/vm_t2_tableur.py` |
| `voies-et-moyens-t2@2009` (listes 2006–2019, en-têtes répétés, tables de correspondance) | `is_card_page`, `parse_page`, `_close`, `_is_header_row`, `LABELS`, `_fill`, `references_tables` | `collection/vm_t2_liste/__init__.py` |
| `evaluations-prealables@2010` (articles, dispositif, sections LOLF, références, dépenses fiscales) | `enregistrements`, `_niveau_article`, `_article`, `_du_plan`, `_references_article`, `coherence_sommaire` | `collection/evaluations_prealables.py` |
| `pap-rap@2006` (détection de la mission, contrôle des indicateurs, exclusion LFI/FDC, schémas crédits et indicateurs, tableau des facteurs d'évolution de la masse salariale : haut resté sur la page d'avant, total = socle + facteurs) | `enrichir_tableaux`, `_detect_mission`, `exclure_colonne_total`, `couverture`, `LECTEURS_SCHEMAS`, `appliquer_credits_par_action`, `appliquer_indicateurs_performance`, `contexte_indicateurs`, `raccorder` et `calculs` (`raccorder_tableaux`, `calculs_tableau`) | `collection/pap_rap/__init__.py`, `collection/pap_rap/credits.py`, `collection/pap_rap/indicateurs.py`, `collection/pap_rap/masse_salariale.py` |
| `voies-et-moyens-t1@2006` (sous-sections en texte depuis PLF 2023, schéma recettes fiscales) | `enregistrements`, `_extract_prose_lines_2023`, `montant`, `LECTEURS_SCHEMAS` ; `appliquer_recettes_fiscales`, `assembler_rangees` | `collection/vm_t1.py`, `collection/vm_t1_schemas.py` |

## Contrôles et outils

| Besoin | Où |
| --- | --- |
| `totaux-tableaux`, `continuite-collection`, `pagination`, `intertitres-numerotes`, `en-tete-tableaux`, et les contrôles non bloquants `frontieres` (lignes du PDF : `ext["lignes"]`, `extraction.extraire_pdf`), `forme-titres`, `gabarit` | `controles.py` |
| `coherence-sommaire`, `couverture-indicateurs`, `coherence-credits` | `collection/evaluations_prealables.py`, `collection/pap_rap/` |
| Passe de collection (`continuite-collection`, `rapprochement-editions`, `CHAMPS_STABLES`, `declassed_codes`) | `rapprochements.py`, `collection/vm_t2/coherence.py` |
| Coquilles d'office (`appliquer`, `row_path`, `coquilles`) et corrections manuelles (`apply`, report sur fiches, `rederiver`) | `coquilles.py`, `corrections.py`, `collection/vm_t2/coherence.py`, `collection/vm_t2/champs.py` |
| Seuils d'admission (`SEUILS`, `NON_BLOQUANTS`, `statut`, `au_dessus`) et signalements (`signaler`, `signalements`, `reconnus`) | `admission.py`, `signalements.py` |
| Nœud vérification (`verifier`, `lire`, `calculs_internes`, `lignes_pdf`) ; empreintes des nœuds (`empreinte_build`, `a_construire`) | `verification.py`, `cache.py` |
| Outils CLI (`page`, `regles`, `ingerer`, `build`, `resume`, `corriger`) | `outils.py`, `__main__.py` |
| `diff-corpus` : changements depuis l'état accepté, barrière des contrôles (`_bilan`), regroupement par sorte (`--groupes`) | `diff.py` |

**Lectures de `totaux-tableaux` (`calculs` dans `totaux.py`, contrôle dans `controles.py`) :**
- Pour chaque total, `calculs` teste dans l'ordre et retient la lecture qui retombe dans le plus de colonnes : formule à repères signés `[1]`, `(a)`, `A.` ou `II -` (`formula_rows`, `totaux_formules.py`), catégorie/clé (`_key_rows`), détail « dont », portée depuis le groupe ou total précédent (`sans_dont`, hors pourcentages, `DIFFERENCE`, `is_header`), portée signée par son libellé (`lectures_signees` : rangée « A déduire » retranchée ou portée après elle, rangée « X » écartée d'un « Total hors X » (renvoi « (1) » ignoré, `RENVOI`), variante « X (hors …) » sous la rangée « X » écartée (`variante-de-rangee`), dernier résultat de formule « (g) = (e) + (f) » de chaque bloc et ce qui le suit), plus haut niveau imprimé (`_top_level`, `niveau`), paires/trios (`_paired`), sous-totaux implicites (`_collapse`), total cumulé (`_etendue`), nomenclature à niveaux complets, total apparié (`_mate`), sous-totaux, total en tête de groupe (`lectures_en_tete` : un seul détail suffit sous « total (M€) » à côté du libellé ou « dont : », sous « dont : » les rangées sans montant n'arrêtent pas le groupe, « Dont : » peut porter le premier détail, les fonds de concours en fin de groupe peuvent être exclus, et une ligne « (compris dans … » ou « (inclus … » ne compte pas ; les colonnes en écart d'un tel total gardent sa lecture, `en_tete_retenue`, plutôt que la portée, s'il somme au moins deux détails et retombe dans au moins autant de colonnes), total suivant qui reprend le total précédent sans ses détails (`details_du_precedent` : lecture retenue du précédent, ou toutes les rangées sous une tête « Dont » isolée, `total-precedent-dont`), sous-lignes de même rang (`_sous_lignes`), section sur plusieurs tableaux (`_section_rows`).
- « Total dépense constatée » (`RAPPORTE`), moyennes et pourcentages (`_cols`, sur le titre de colonne), colonnes d'années d'un tableau entité × année (`colonnes_annees`, `totaux_formules.py` : toutes remplies d'années ; le total d'une année somme les rangées de la même année, `meme_annee`), coûts unitaires, montants maxima et minima (`UNITAIRE`, sur tout le chemin d'en-tête : « Coût en €/m² », « Aide (€/tep) ») sont exclus ; `forme_ecart` classe les écarts en cause `structure` ou `source`.

## Séries

| Série / brique | Où |
| --- | --- |
| CLI `series` et écriture commune (`ecrire`, `tableaux`, `cellule`, `referentiel`, `liens`, `reconnaitre`, `ruptures_intitule`, `ecarts_facteur`, `anomalie`, `editions_collection`, `constructeurs`, `construire_toutes`, `composants`, `codes_inconnus`) | `__main__.py`, `series/__init__.py`, `depot.py`, `worker/index.js` |
| `depenses-fiscales` + référentiel | `series/depenses_fiscales.py`, `referentiels/entites/correspondances-depenses-fiscales.json` ; tableur (modalités, `ecart-tableur`) : `series/depenses_fiscales_tableur.py` ; liens aux évaluations préalables : `series/depenses_fiscales_ep.py` |
| Indicateurs agrégés (`-par-impot`, `-par-mission`, `-par-fiabilite`, `-plus-couteuses`) + référentiel | `series/indicateurs.py`, `referentiels/entites/indicateurs-depenses-fiscales.json` |
| `indicateurs-performance` + nomenclature et correspondances | `series/indicateurs_performance.py`, `referentiels/entites/nomenclature-budgetaire.json`, `referentiels/entites/correspondances-indicateurs-performance.json` |
| `credits-budgetaires` + correspondances | `series/credits_budgetaires.py`, `referentiels/entites/correspondances-credits-budgetaires.json` |
| `recettes-fiscales` + correspondances | `series/recettes_fiscales.py`, `referentiels/entites/correspondances-recettes-fiscales.json` |
| Chroniques (`exonerations-sociales`, `recettes-sociales`, `composante-carbone`, `cpf`) : un constructeur, un flux déclaré par série (`FLUX`) + correspondances | `series/chroniques.py`, `referentiels/entites/correspondances-<serie>.json` |
| Catalogue des composants (codes et libellés courts ; contrôle `code-inconnu` : `composants`, `codes_inconnus`) | `referentiels/composants.json`, `series/__init__.py` |

Une série se recalcule après toute reconstruction : `.venv/bin/python -m lpa38 build`, puis `.venv/bin/python -m lpa38 series --anomalies`.

## Avant de toucher au parseur

- **Indices fiables sur une page** : les libellés « Total », « dont » et les codes disent le niveau ; le gras distingue un parent parmi des rangées de même retrait ; le retrait de la première ligne indique la hiérarchie ; une cellule fusionnée en hauteur a son étendue dans `CachedTable.cells` ; les fonds colorés et filets seuls ne suffisent pas à identifier le rôle d'une rangée.
- `page_tables` renvoie des `CachedTable` (`bbox`, `cells`, `extract()`, `row_count`, `col_count`). Pour ajouter un attribut PyMuPDF, mets à jour `CachedTable.dump` et incrémente `TABLES_CACHE_VERSION`.
- Inspecte la page avec `lpa38 page <doc> <n> --spans --filets [--y 300-520]` (pas de script PyMuPDF ad hoc), et utilise `source.page_tables` (en cache) plutôt que `page.find_tables()`.
- Itère sur les documents touchés (`lpa38 build --passe <nom>` puis `diff-corpus --passe <nom>`, ou `--repere`), puis valide sur tous les documents de la famille, en arrière-plan (`lpa38 build <doc-id>…`, `lpa38 diff-corpus <doc-id>… --groupes`, `lpa38 regles`).
