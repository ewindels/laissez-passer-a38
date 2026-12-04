# Carte du parseur

*À lire avant de modifier `lpa38/`. Elle dit où vit chaque règle, pour aller droit à la bonne fonction au lieu de parcourir tout `lpa38/parseur/`. Les numéros de ligne bougent : cherche le nom de la fonction (`grep -rn "^def nom" lpa38/`).*

## Par contrôle : où regarder d'abord

*Pour un agent qui part d'un contrôle au-dessus de son seuil : lis seulement cette section (`sed -n '/^## Par contrôle/,/^## Organisation/p' docs/parseur.md`), puis la ligne de la fonction choisie dans les tables plus bas (`grep -n "nom_de_fonction" docs/parseur.md`).*

| Contrôle | D'abord | Puis, selon ce qu'on voit |
| --- | --- | --- |
| `totaux-tableaux` | `resume <doc>… --controle totaux-tableaux`, puis `voir <doc> <tableau>` : les cellules sont-elles celles du PDF ? | **Cellules justes** : le contrôle lit mal le tableau (`totaux_tableaux`, `_is_header`, `_key_rows`, `_collapse`, `_without_dont`, `_formula_rows`, `_section_rows`, dans `controles.py`), ou la source se trompe (signalement `source`). **Cellules fausses** : grille (`vertical_grid_rows`, `grid_rows`, `snap_separators` : `passes/tableaux_filets.py`), rangées (`band_rows`, `labelled_rows`, `stacked_rows`, `_extract_value_levels` : `passes/tableaux_rangees.py`), cellules (`nested_cells`, `fill_missing_cells`, `split_amount_column` : `passes/tableaux_cellules.py`), tableau sur plusieurs pages (`merge_tables_across_pages` : `recollement.py`) |
| `couverture-texte`, `couverture-finale` | `resume <doc>… --controle couverture-finale`, puis `page <doc> <n>` sur les pages en tête | **Manquants** dans un tableau : `nested_cells`, `fill_header_cells`, `fill_missing_cells` ; hors tableau : `generic_page`, `mark_running_header` (`zones.py`). **En trop** (texte en double) : `read_tables`, `table_item` (`passes/tableaux.py`), `nested_cells`, `generic_page` (marges) |
| `intertitres-numerotes` | `resume <doc>… --controle intertitres-numerotes` (les blocs en cause), puis `page <doc> <n> --spans` | `HeadingStyles.minor_level`, `minor_prefix`, `is_heading_line` (`titres.py`), `block_items` (`blocs.py`) ; le contrôle : `intertitres_numerotes` (`controles.py`) |
| `en-tete-tableaux` | `resume <doc>… --controle en-tete-tableaux`, puis `voir <doc> <tableau>` | `header_row_count`, `merge_header`, `repeats_in_body` (`tableaux.py`) ; le contrôle : `en_tete_donnees` (`controles.py`) |
| `pagination` | `page <doc> <n>` sur les pages sans bloc | `mark_running_header`, `page_offset` (`zones.py`) ; `seulement_entete` (`build.py`) |
| `ordre-lecture`, `continuite-collection`, `rapprochement-editions` | `resume <doc>… --controle <nom>` | le parseur de collection (`collection/<collection>/`, par ex. `_parse_card`) ; la passe de collection : `passe` (`rapprochements.py`) |
| `couverture-indicateurs` | `resume <doc>… --controle couverture-indicateurs` | `couverture_indicateurs`, `_match_indicateur_bloc` (`collection/pap_rap.py`) |

## Organisation

- `lpa38/parseur/` : le parseur générique. Il ne connaît aucune collection. `source.py` (lecture PyMuPDF, filets, cache des tableaux), `modele.py` (`Grille`), `gabarits.py` (mesures de mise en page et passes désactivées par famille), `pipeline.py` (exécution ordonnée des passes et compteur), `geometrie.py` (rangées, filets verticaux, séparations de colonnes), `texte.py`, `zones.py` (en-tête, pied, décalage des pages), `titres.py`, `blocs.py`, `sommaire.py`, `tableaux.py` (le modèle de tableau), `passes/` (`tableaux.py` orchestre `PASSES_CELLULES` et les moteurs d'extraction ; `tableaux_cellules.py`, `tableaux_rangees.py`, `tableaux_filets.py`), `page.py` (`generic_page`), `recollement.py` (ce qu'un changement de page coupe), `liens.py`.
- `lpa38/collection/` : les parseurs de collection, avec leurs contrôles et leurs pages du site. L'interface est décrite dans `lpa38/collection/__init__.py`. Ce qui ne vaut que pour une famille de documents va ici, pas dans `parseur/`.
- `lpa38/depot.py` : chemins des PDF et empreintes.

## Où mettre une nouvelle règle

- **Dans `parseur/`** (ou une nouvelle passe dans `parseur/passes/`), seulement si elle se décrit par la position, la taille, le style ou les filets, sans nommer un document ni citer son texte. Elle appelle `compte("nom-de-la-passe")` là où elle agit. Avant d'empiler un pansement de plus sur la sortie de `find_tables()`, vérifie la donnée brute (`lpa38 page <doc> <n> --spans --filets`) : si l'extracteur sous-jacent rate la structure, préfère une primitive PDF plus propre ou un extracteur alternatif.
- **Dans `collection/<collection>/`**, si elle tient à une famille de documents : ses libellés, la mise en page de ses fiches, ses contrôles.
- **Dans un gabarit (`parseur/gabarits.py`)**, si seule une mesure change (en-tête plus haut, filets plus courts, autre couleur de texte) ou si une passe du gabarit `defaut` doit être désactivée pour une famille : `GABARIT = "…"` / `PROFIL = {...}` dans le parseur de collection, ou `"gabarit"` / `"profil"` dans l'entrée du catalogue. Jamais une condition sur un document dans le code, jamais une constante changée pour tout le corpus.
- **Dans `corrections/`**, si c'est un accident d'un seul document, ou un cas rare (< 10 documents) qui demanderait une heuristique fragile (> 50 lignes) : préfère alors une correction directe (par exemple en lisant la page en vision), vérifiée automatiquement par `couverture-finale` et `totaux-tableaux`. On ne promeut en passe du parseur que les motifs récurrents constatés en revue de collection.

`lpa38 regles` montre combien de fois chaque règle a agi, par document. Une règle marquée « ? » n'a agi qu'une ou deux fois dans tout le corpus : vérifie qu'elle est bien générale, sinon fais-en une correction.

## Le chemin d'une construction

`build.py` › `build()` fait, dans l'ordre :

1. `source.page_lines` sur chaque page : les lignes, leurs spans et leur style.
2. `parseur.is_card_page` : les pages de fiches (parseur de collection : `vm_t2` pour les fiches depuis le PLF 2020, `vm_t2_liste` pour les listes des PLF 2006 à 2019 ; aucune pour `evaluations_prealables`, qui tire ses enregistrements des blocs à l'étape 7).
3. `source.page_tables` sur les autres pages : les tableaux de PyMuPDF. **C'est l'étape lente** (≈ 0,5 s par page). Elle est gardée en cache sur disque (`dist/cache/tables/`), et `source.prefetch_tables` calcule d'abord en parallèle, un processus par cœur, les pages qui n'y sont pas. Le modèle ONNX que `find_tables` fait tourner est limité à un fil (`_UnFil`) : sinon chaque page prend tous les cœurs sans aller plus vite.
4. `titres.heading_styles` : la taille du corps et les tailles de titres, mesurées sur tout le document.
5. Page par page : `parseur.parse_page` (fiches) ou `page.generic_page` (le reste). Puis `merge_tables_across_pages` et `merge_across_pages` recollent ce qu'un changement de page a coupé.
6. `liens.resolve_links` : le sommaire vers les titres, les appels vers les notes.
7. Les contrôles de couverture, les coquilles de la source (`coquilles.appliquer`, avec le texte brut de chaque page), les corrections à la main (`corrections.apply`), les contrôles déterministes (`controles.py`), puis le statut (`admission.statut`).
   Juste après les corrections, `controles.table_values` calcule les `valeurs` de chaque tableau, puis un parseur de collection sans pages de fiches tire ses enregistrements des blocs (`enregistrements` : évaluations préalables).
8. L'écriture de `corpus/…` : `blocs.jsonl`, `tableaux.jsonl` (`sortie.py`), `enregistrements.jsonl`, `texte.md` (`markdown.py`), `controles.json`, `document.json`.

`build()` ne lit que le PDF et la surcouche, jamais les autres documents. Après les constructions, `lpa38 build` lance la passe de collection (`rapprochements.passe`) sur chaque collection touchée : `continuite-collection`, `rapprochement-editions`, les `liens` et le statut final, réécrits dans `document.json`, `controles.json` et `texte.md` de chaque édition.

## Où vit chaque règle

| Symptôme dans la sortie | Fonction | Fichier |
| --- | --- | --- |
| Tout le texte gras passe pour un titre ; aucun titre reconnu ; une rangée de tableau hors grille en gras (« Évolution spontanée 12 000 », des pourcentages de graphique) lue comme titre | `heading_styles` (taille du corps), `HeadingStyles`, `amount_row` (`parseur/blocs.py`) | `parseur/titres.py` |
| Un titre rendu comme paragraphe, ou l'inverse | `block_items`, `HeadingStyles.is_heading_line` | `parseur/blocs.py`, `parseur/titres.py` |
| Titre en petites capitales (« 2.2. COLLECTIVITÉS LOCALES » : initiales et espaces à la taille nominale, lettres réduites ~80 %) lu comme paragraphe parce que le plus long span est réduit (règle `titre-petites-capitales`) | `_small_caps_size`, `HeadingStyles.is_heading_line`, `HeadingStyles.level` | `parseur/titres.py` |
| Titre long (« Article 14 : » et un intitulé de trois lignes ou plus) resté en paragraphe : de 4 à 6 lignes (`MAX_LONG_HEADING_LINES`) et jusqu'à 450 caractères (`MAX_LONG_HEADING_CHARS`) si toutes ses lignes sont au-dessus du corps, la première en gras, sans phrase terminée à l'intérieur (pas une légende de graphique, ni un paragraphe en gras collé à l'intertitre suivant) (règle `titre-long`) | `block_items`, `SENTENCE_END` | `parseur/blocs.py`, `parseur/titres.py` |
| Titre encadré (« Article 2 : … » dans un cadre, PLF 2016, 2018, 2019) lu comme un tableau d'une cellule : un cadre d'une seule cellule, sans en-tête, dont toutes les lignes ont le style d'un titre, redevient du texte (règle `titre-encadre`) | `framed_heading` (dans `generic_page`) | `parseur/page.py` |
| Intertitre au corps du texte, sans gras : souligné (« 1.1 Situation actuelle », lignes marquées `underlined` par `_mark_underlined`, le numéro de tête pouvant rester hors du soulignement) ou numéroté, sur deux rangs ou plus en italique (« 1.1. Assiette »), sur deux rangs ou plus en romain suivi d'une majuscule sans ponctuation finale ni deux-points (« 5.2 Autorisations… ») ou sur trois rangs ou plus en romain (« 4.1.2 … », « 4.1.1.1.Modernisation », « 1.1.2.1 1er mécanisme… ») ; à la taille du corps ou d'un second corps plus petit (`heading_styles`, `others` : une partie du document en 8 pt, le reste en 9 pt, dont les lignes en gras sont aussi des titres) ; lignes comptées à l'œil (`rows`) ; intertitre souligné ou en italique collé à sa première phrase dans un bloc, détaché (`minor_prefix`) ; un titre coupé par la page ou par PyMuPDF recollé à sa suite (`continues`) | `HeadingStyles.minor_level`, `HeadingStyles.minor_prefix`, `rows`, `_mark_underlined`, `continues` | `parseur/titres.py`, `parseur/source.py`, `parseur/blocs.py` |
| Gras, italique, exposants mal placés | `join_rich`, `_line_chars` | `parseur/texte.py` |
| Année écrite à la verticale au bout d'une ligne (couverture « … POUR 2021 ») | `_attach_vertical_year` | `parseur/source.py` |
| Ligne en lettres espacées (« A N N E X E ») : les mots retrouvés à la position des lettres | `_close_letter_spacing` | `parseur/source.py` |
| Une puce ou une note mal reconnue ; plusieurs notes « [n] » dans un seul bloc | `block_items`, `BULLETS` | `parseur/blocs.py` |
| Tiret de liste « – … » ou « - … » resté en paragraphe | `is_dash_item`, `DASH_ITEM` | `parseur/blocs.py` |
| Un paragraphe coupé en deux sur une page | `merge_within_page`, `continues` | `parseur/blocs.py` |
| Un titre long coupé en deux titres (fin renvoyée à la ligne avec un retrait) | `merge_within_page`, `continues_heading` | `parseur/blocs.py` |
| Un paragraphe coupé par un changement de page | `merge_across_pages`, `continues` | `parseur/blocs.py`, `parseur/recollement.py` |
| Sommaire non reconnu, ou entrées sans cible | `is_toc_page`, `toc_items`, `resolve_links` | `parseur/liens.py`, `parseur/sommaire.py` |
| Entrée de sommaire sans titre à sa page (sommaire d'une autre pagination, numéros décalés) : le titre de même libellé, s'il est unique dans le document (règle `sommaire-cible-ailleurs`) | `resolve_links` | `parseur/liens.py` |
| Dernière page d'un sommaire, avec moins de six entrées (ou des numéros au-delà du nombre de pages) restée en paragraphes : reconnue après une page de sommaire, si ses numéros continuent les siens (règle `fin-de-sommaire` ; `build` passe le dernier numéro de la page précédente) | `is_toc_page` (`suite_de`), `generic_page` (`suite_sommaire`) | `parseur/sommaire.py`, `parseur/page.py` |
| Deux entrées de sommaire fusionnées : numéro imprimé seul sous la fin d'un libellé qui va jusqu'au bord droit (`numero-de-page-sous-le-libelle`), ou collé au libellé dans la même ligne, sans points de conduite ou après un ou deux points (« … développement.188 », `numero-de-page-colle-au-libelle` : la ligne finit au bord droit de la colonne des numéros) | `page_number_rows`, `TRAILING_NUMBER` | `parseur/sommaire.py` |
| Tableau dont la dernière colonne imprime des « 0 » lu comme sommaire (entrées « … — p. 0 », liens vers `#page-0`) : aucune page n'est numérotée 0 (règle `zero-pas-un-numero-de-page`) | `page_number_rows`, `is_toc_page` | `parseur/sommaire.py` |
| Entrée de sommaire « Libellé.....6 » (trois points au moins) en une seule ligne ; niveau des entrées (retrait, puis corps) | `page_number_rows`, `LEADER_ENTRY` (et `_chars` de `build.py`, qui ignore les points de conduite) | `parseur/sommaire.py` |
| Appel de note non relié, appel « [1] » à la taille du corps, deux séries de notes sur une page | `resolve_links`, `BRACKET_CALL` | `parseur/liens.py` |
| Tableau non détecté, ou texte d'un tableau pris pour des paragraphes | `page_tables`, `read_tables`, `generic_page` | `parseur/source.py`, `parseur/passes/tableaux.py`, `parseur/page.py` |
| Colonne vide alors que le PDF y imprime du texte (PyMuPDF borne les rangées par la colonne de gauche, sans cellule à droite) | `fill_missing_cells` | `parseur/passes/tableaux_cellules.py` |
| Montant lu dans la cellule du libellé, ou au milieu d'un libellé sur deux lignes (« à la -1 272 000 suite ») : colonne des montants sans filet vertical, que PyMuPDF n'a pas séparée ; les lignes qui ne sont qu'un montant, alignées sur le bord droit à droite d'un libellé, passent dans une colonne ajoutée (règle `colonne-des-montants-separee`) | `split_amount_column` (dans `PASSES_CELLULES`) | `parseur/passes/tableaux_cellules.py` |
| Texte d'un tableau en double : un tableau PyMuPDF contenu dans un autre ; l'en-tête « externe » de PyMuPDF (lignes au-dessus du cadre : titre, légende, intertitre, rangée d'un autre tableau) n'est jamais gardé, ces lignes sont déjà dans le texte courant | `read_tables`, `table_item` | `parseur/passes/tableaux.py` |
| Ligne de la marge d'en-tête ou de pied lue aussi dans un tableau (en-tête de colonnes haut sur la page, dernière rangée basse) : laissée au tableau ; dans le pied, seulement si ses cellules ont lu toute la ligne | `generic_page` | `parseur/page.py` |
| Texte d'une cellule fusionnée recopié dans une cellule plus petite que PyMuPDF voit dedans (colonne ou rangée voisine), ou cellule englobante recouvrant plusieurs colonnes de sous-cellules remplies (on ne garde dans l'englobante que le texte hors des sous-cellules) | `nested_cells` | `parseur/passes/tableaux_cellules.py` |
| Titres soulignés (filets plus étroits que le texte) pris pour un tableau à filets horizontaux | `ruled_tables` | `parseur/passes/tableaux_filets.py` |
| Rangées d'une grille refaite sur ses filets (bandes, colonnes ; séparation des montants fusionnés `_unmerge_numbers` et des rangées empilées sur toutes les colonnes quand aucune bande n'a été découpée sur filets partiels ; séparation d'en-têtes sans filet vertical dans `_band_row`) | `band_rows`, `band_lines`, `_band_row`, `_unmerge_numbers` | `parseur/passes/tableaux_rangees.py` |
| Tableau sans filets verticaux (filets horizontaux seulement) | `ruled_tables`, `_columns` ; `horizontal_rules` | `parseur/passes/tableaux_filets.py` ; `parseur/source.py` |
| Tableau avec bandeau titre avalé, colonnes vides fantômes (fonds colorés) ou libellés coupés sur deux rangées : grille reconstruite sur les filets verticaux (y compris ceux qui montent dans un sur-en-tête ou descendent dans une rangée récapitulative) et horizontaux fins alignés, hors bandeau et hors commentaires sous la grille (règle `grille-filets-verticaux`) | `vertical_grid_rows`, `_aligned_verticals`, `_full_horizontals` | `parseur/passes/tableaux_filets.py` |
| Rangées mal découpées, groupe pleine largeur qui coupe la grille | `grid_rows`, `_band_row` ; `thin_segments` | `parseur/passes/tableaux_filets.py`, `parseur/passes/tableaux_rangees.py` ; `parseur/source.py` |
| En-tête trop long ou trop court, colonnes mal nommées | `header_row_count`, `merge_header`, `make_table` | `parseur/tableaux.py` |
| Tableau sans valeurs ni en-tête imprimé (application outre-mer) : sa première rangée lue comme en-tête ; elle est une rangée de données quand ses cellules sont redites plus bas, reprises par « Idem », fusionnées à côté de libellés seuls, ou quand elle nomme un territoire d'outre-mer comme les suivantes (règle `premiere-rangee-repetee-sans-entete`) | `repeats_in_body` | `parseur/tableaux.py` |
| Tableau sans valeurs dont la première rangée porte un code (numéro de mesure : liste de mesures, suite d'un tableau) : pas d'en-tête (règle `code-en-premiere-rangee-sans-entete`) | `header_row_count` | `parseur/tableaux.py` |
| Rangée de groupe, note de tableau | `is_group_row`, `set_groups`, `TABLE_NOTE` | `parseur/tableaux.py` |
| Note « * … » imprimée sous le tableau, hors de sa grille, restée en paragraphe | `attach_table_notes`, `STAR_NOTE` (appelé dans `build.py`) | `parseur/recollement.py` |
| Rangée de groupe pleine largeur rangée dans une colonne du milieu, ou restée dans l'en-tête | `spanning_group_rows` | `parseur/passes/tableaux_cellules.py` |
| Plusieurs rangées imprimées dans une seule rangée de la grille, sans filet entre elles (« Impôt sur le revenu / dont crédit d'impôt / dont réduction d'impôt », montants empilés ; « Fiabilité / Très bonne / Bonne… ») : une rangée par hauteur de ligne (règle `rangees-empilees-separees`) ; pas de découpe quand un montant est coupé sur deux lignes dans sa cellule trop étroite, centré sur la rangée (« 1 265 880 » / « 460 ») (règle `montant-coupe-meme-rangee`, `_wrapped_number`) | `stacked_rows`, `split_stacked`, `band_rows` | `parseur/passes/tableaux_rangees.py` |
| Plusieurs rangées dans une seule rangée de la grille, avec des intertitres sans montant (« A. Contrôle sur place », « b. Résultats : »), des libellés sur plusieurs lignes centrés sur leur montant, un tableau à deux volets (Charges / Produits, Dépenses / Recettes), ou un seul libellé en face de plusieurs hauteurs de montants empilés (Prévision / Consommation) : une rangée par hauteur de montant ; l'en-tête pris dans la même cellule devient la première rangée (règle `rangees-par-montants`) ; libellé sur deux lignes dont le pourcentage est sur la première et les montants entre les deux : une seule rangée (règle `montants-decales-meme-rangee`) ; montants de colonnes voisines fondus dans une rangée sans filet vertical séparés (`montants-fusionnes-separes`). `grid_rows` décide de refaire la grille sans elle | `labelled_rows` (appelée par `band_rows` et `split_stacked`) | `parseur/passes/tableaux_rangees.py` |
| Rangée sans montant qui ressemble à une note (« 1 Droits simples rappelés : », « 1409 Taxe sur les salaires ») : une note seulement si aucune rangée à montants ne la suit | `set_groups` | `parseur/tableaux.py` |
| Libellé d'en-tête imprimé dans le cadre mais dans aucune cellule PyMuPDF (« Mission ») : perdu, et le tableau ne se recolle plus à sa suite (règle `entete-hors-cellule-remis`) | `fill_header_cells` | `parseur/passes/tableaux_cellules.py` |
| Séparation de colonnes placée par PyMuPDF à 2-3 points du filet vertical, sur un trait de hachure en travers du texte à côté d'un filet pleine hauteur ignoré, ou en travers de montants à côté d'une gouttière libre (règle `separation-recalee-sur-filet`) | `snap_separators` (dans `grid_rows`) | `parseur/passes/tableaux_filets.py` |
| Unité « (en millions d'euros) » perdue ; unité « (Montants en M€) », ou coupée sur plusieurs cellules de la première rangée (`unite-coupee-en-cellules`) | `UNIT`, `make_table`, `attach_units`, `set_unit` | `parseur/tableaux.py` |
| Tableau sur plusieurs pages non recollé, ou recollé à tort (une rangée dont les cellules commencent par une minuscule finit une cellule de la page précédente) | `merge_tables_across_pages`, `is_continuation_row` | `parseur/recollement.py`, `parseur/tableaux.py` |
| Tableau non recollé parce que sa légende est réimprimée au-dessus, sur chaque page | `repeated_caption`, `merge_tables_across_pages` | `parseur/recollement.py` |
| En-tête courant sur plusieurs lignes resté dans le corps | `mark_running_header`, `zone` | `parseur/zones.py` |
| Numéros de page imprimés décalés | `page_offset` | `parseur/zones.py` |
| Champ de fiche mal lu, libellé séparé de sa valeur | `_parse_card`, `_rows` | `collection/vm_t2/__init__.py` |
| Libellé centré sur une valeur de plusieurs lignes, libellé sur deux lignes | `_left_fields`, `_blocks_by_gap` | `collection/vm_t2/__init__.py` |
| Fiche non reconnue : numéro seul à gauche, intitulé à sa droite (PLF 2022), ou aligné en haut sur un intitulé de plusieurs lignes (PLF 2020) | `side_titles`, `is_title` | `collection/vm_t2/__init__.py` |
| Fiche coupée par un changement de page : ses derniers champs, en haut de la page suivante, restés en paragraphes (PLF 2020) | `_card_continuation`, `suite_fiche` (appelé dans `build.py`) | `collection/vm_t2/__init__.py` |
| Grille du coût : nature imprimée dans une cellule fusionnée sur deux années, ou grille sans rangée de valeurs (PLF 2020) | `_parse_card` | `collection/vm_t2/__init__.py` |
| Montant, année, bénéficiaires mal interprétés ; « _ » des PLF 2006 à 2008 (`sans-objet`, règle `trait-bas-sans-objet`) ; « đ » pour « ε » au PLF 2006 (`epsilon-mal-encode`) | `parse_amount`, `parse_year`, `parse_beneficiaires` | `collection/vm_t2/__init__.py` |
| Référence juridique non reconnue (`entite` absente) ; liste de plusieurs articles d'un même code découpée en une entrée par article (règle `vm-reference-multi-articles`) | `parse_reference`, `split_articles` et `CODES` | `collection/vm_t2/__init__.py` |
| Même article, deux `entite` différentes (dont la subdivision entre parenthèses « 150-0 A (I,§3) », PLF 2006 et 2007) | `entity_article`, `_subdivision` | `collection/vm_t2/__init__.py` |
| Mesures en liste (PLF 2006 à 2019, parseur `voies-et-moyens-t2@2009`) : pages reconnues (un champ « Fiabilité : », « Chiffrage : »… suffit), mesure mal découpée, ligne « non reconnue » | `is_card_page`, `parse_page`, `_close` | `collection/vm_t2_liste/__init__.py` |
| En-tête de colonnes réimprimé (rubrique, années, « N° de la mesure ») : années lues seules ou dans l'intitulé de colonne (PLF 2006 à 2008), rubrique sur deux lignes | `_is_header_row`, `_header` | `collection/vm_t2_liste/__init__.py` |
| Mesure dont les montants ressemblent à des années (« 11 02 14 … 1860 1970 2000 ») lue comme un en-tête réimprimé : une rangée qui commence par un numéro de mesure n'est jamais un en-tête | `_is_header_row` | `collection/vm_t2_liste/__init__.py` |
| Libellé de mesure non reconnu, libellé sur deux lignes (« Missions et programmes / à titre subsidiaire : »), valeur mal interprétée | `LABELS`, `TWO_LINES`, `_fill` | `collection/vm_t2_liste/__init__.py` |
| Mesure dont la fiche n'imprime aucune référence (PLF 2016, modalités de calcul) : articles lus dans les tables de correspondance « Articles du Code… » du document, une référence par liste (lignes tournées fusionnées) ; appelée dans `build.py` | `references_tables` | `collection/vm_t2_liste/__init__.py` |
| Mesure sans méthode ni fiabilité imprimées : note de l'enregistrement, pas un avertissement | `_note_missing`, `_missing_warning` | `collection/vm_t2_liste/__init__.py` |
| Évaluations préalables (parseur `evaluations-prealables@2010`) : article non reconnu ou intitulé incomplet (titre « Article n : » seul, intitulé dans les titres suivants), dispositif, sections du plan (numéro du plan, ordre croissant), tableaux de la section 4.2.1, références juridiques (`cgi:`, `cibs:`, `cdouanes:`) hors guillemets et numéros de dépenses fiscales cités | `enregistrements`, `_niveau_article`, `_article`, `_du_plan`, `_references_article`, `_extraire_refs_zone`, `SECTION` | `collection/evaluations_prealables.py` |
| PAP et RAP (parseur `pap-rap@2006`) : indicateurs de performance (`indicateur-performance`, niveau mission et programme) et crédits budgétaires (`credit-budgetaire`, AE/CP en € par mission, programme et action) | `enregistrements`, `_match_indicateur_bloc`, `_parse_sous_indicateurs`, `extraire_credits`, `_credit_action_table_schema` | `collection/pap_rap.py` |
| Voies et moyens tome I (parseur `voies-et-moyens-t1@2006`) : recettes fiscales de synthèse (tableaux M€ 2006–2022, synthèse Md€ et sous-tableaux 2023–2027) et lignes budgétaires à 4 chiffres (tableaux k€ 2006–2022, sous-sections structurées « (ligne XXXX) » 2023–2027) | `enregistrements`, `_col_specs`, `_merge_logical_rows`, `_extract_recap_me`, `_extract_recap_mde`, `_extract_detail_ke`, `_extract_prose_lines_2023` | `collection/vm_t1.py` |
| Page qui n'imprime que son en-tête courant comptée « sans bloc » | `build` (`seulement_entete`) | `build.py` |
| `valeurs` d'un tableau (nombre ou `null` par cellule) | `table_values` | `controles.py` |
| Rendu Markdown (alignement, légende, liens de note) | `render_markdown`, `_table`, `table_caption` | `markdown.py` |

## Contrôles et outils

| Besoin | Où |
| --- | --- |
| Contrôles `totaux-tableaux` (et ses totaux reconnus), `continuite-collection`, `pagination` (et ses pages reconnues) | `controles.py` |
| Contrôle `intertitres-numerotes` : intertitre « n.n » lu comme paragraphe (court sans ponctuation finale, ou frère d'un titre) | `intertitres_numerotes` dans `controles.py` |
| Contrôle `en-tete-tableaux` : en-tête lu dans une rangée de données (cellules de la forme de leur colonne, même premier mot qu'une autre rangée) ; seuil 1 % des tableaux | `en_tete_donnees`, `en_tete_tableaux` dans `controles.py` |
| `totaux-tableaux` : sous-totaux implicites d'une nomenclature (rangée égale à la somme des suivantes, sur toutes les colonnes ou par colonne en secours), repliés avant de sommer ; sous-lignes à tiret immédiatement sous un « dont … » exclues | `_collapse`, `_without_dont` dans `controles.py` |
| `totaux-tableaux` : total à formule (« CP [4] = [1]+[3] »), lu comme la somme des rangées qui portent ces repères ; rangée d'en-tête de millésimes (y compris espacés « 2 017 … 2 020 » ou millésime répété de l'en-tête) restée dans les lignes, hors de la somme ; total en tête de groupe (« Total civils », « Total militaires ») et total général sommant les sous-totaux plus les rangées finales sans sous-total ; « S/Total » et « - dont » reconnus | `_formula_rows`, `_is_header`, `totaux_tableaux` dans `controles.py` |
| `totaux-tableaux` : total qualifié par une autre cellule de texte (groupe de la première colonne, catégorie « IR ») ou par une catégorie nommée dans son libellé (« Total des subventions… »), lu comme la somme des rangées qui la partagent ; colonnes de moyennes et de pourcentages non vérifiées ; tableaux à deux volets vérifiés par volet ; rangées paires ou triples (Prévision / Consommation) et totaux détaillés dessous (`dont …`) ou préfixés reconnus | `_key_rows`, `_paired_rows`, `_detail_prefix`, `MOYENNE`, `RATIO` dans `controles.py` |
| `totaux-tableaux` : total de section imprimé sur plusieurs pages (« Total Divers »), lu comme la somme des intitulés en capitales des tableaux précédents jusqu'au dernier total | `_section_rows`, `_is_heading` dans `controles.py` |
| Contrôle `coherence-sommaire` (évaluations préalables) : articles lus contre articles du sommaire | `coherence_sommaire` dans `collection/evaluations_prealables.py` |
| Contrôle `couverture-indicateurs` (PAP/RAP) : tableaux d'indicateurs en section performance couverts par un enregistrement | `couverture_indicateurs` dans `collection/pap_rap.py` |
| `continuite-collection` et `rapprochement-editions` non lancés pour une collection sans `CHAMPS_STABLES` (numéros propres à chaque édition) | `passe` dans `rapprochements.py` |
| Contrôle `rapprochement-editions` (fiches absentes, champs isolés entre deux éditions voisines) ; passe de collection, après les constructions : `passe` ; mesures citées sous un titre « Déclassements », comptées à part : `declassed_codes` | `rapprochements.py` ; champs comparés : `CHAMPS_STABLES` du parseur de collection (`collection/vm_t2/coherence.py`) |
| Coquilles de forme (zéro de tête, œ et ε mal encodés), corrigées d'office au build si le PDF imprime le passage | `coquilles.py` (`appliquer`), `build.py` |
| Corrections (surcouche), chemins `lignes[1=040101][2]`, commande `corriger` | `corrections.py`, `__main__.py` (`cmd_corriger`) |
| Correction d'un titre de fiche reportée sur l'`intitule` de l'enregistrement (`sources.titre`) | `corrections.py` (`apply`, `_report_on_records`) |
| Correction d'un champ de fiche reportée sur l'enregistrement (`sources.champs`, `champs_suite`), puis `entite` recalculée | `corrections.py` (`_report_champs`), parseur de collection : `rederiver` (`collection/vm_t2/__init__.py`) |
| Commandes `page`, `diff-corpus`, `regles` ; entrée du catalogue pour `ingerer` | `outils.py` |
| Commande `ingerer` ; sortie courte de `build` (statut comparé à `etat-corpus.jsonl`) ; groupes par contrôle, messages des agents metteur-au-point (`_groupes`) | `__main__.py` (`cmd_ingerer`, `cmd_build`, `_groupes`) |
| Commande `resume`, et `--controle` : un contrôle et ses défauts, pour plusieurs documents | `__main__.py` (`cmd_resume`, `_resume_controle`) |
| Statut (`conforme`, `admis`, `brut`) : seuils des contrôles, contrôle au-dessus de son seuil (`au_dessus`) | `admission.py` |
| Signalements (`signaler`, `signalements`), leur contrôle, écarts reconnus (`reconnus`) | `signalements.py` |

## Séries

| Besoin | Où |
| --- | --- |
| Commande `series` (recalcul de toutes les séries, `--anomalies`, `--serie`, `--type`) | `__main__.py` (`cmd_series`) |
| Série `depenses-fiscales` : lecture des éditions (`charger`), identité et ruptures (`rupture_regle`, `diverge`), clés, points, natures avant 2020 (`NATURES`, `regime`), bénéficiaires (`BENEFICIAIRES`, `point_beneficiaires`, `categorie`), état par édition (`etat`, `modalite`, `_fin`, `_changement_methode`), liens avec les évaluations préalables (`charger_evaluations`, `entite_article_base`, `lier_evaluations`), écriture (`ecrire`) | `series/depenses_fiscales.py` |
| Anomalies : `aberrants` (isolé ou `revision-forte`), trous, `renumerotations_candidates` ; écarts reconnus par le référentiel (`reconnaitre`) | `series/depenses_fiscales.py` |
| Renumérotations, ruptures, continuités, fusions, scissions, écarts reconnus (écrits à la main, avec leur source) | `referentiels/entites/correspondances-depenses-fiscales.json` |
| Tableaux agrégés : reconnaître une famille par ses colonnes (`famille`), lire ses rangées sans les colonnes vides (`rangees`), les tableaux d'une édition avant la première fiche (`tableaux`), clé d'un libellé (`slug`) | `series/agregats.py` |
| Séries `depenses-fiscales-par-impot`, `-par-mission`, `-par-fiabilite`, `-plus-couteuses` : lecture d'un tableau en points (`lire`), renommages (`Renommages`), construction (`construire`), écriture (`ecrire`) | `series/indicateurs.py` |
| Clés de mission et d'impôt d'un état (`cle_mission`, `lignes_impot_des_etats`) | `series/indicateurs.py` |
| Contrôles entre séries : `somme-impot` (rattachement d'une fiche à une ligne d'impôt : `rattacher`), `total-impot-mission`, `ecart-fiche`, `renommage-candidat` (`_candidats`) ; reconnaissance (`reconnaitre`) | `series/indicateurs.py` (`_controles`) |
| Renommages, fusions, correspondances de rubriques, numéros imprimés faux, écarts reconnus des indicateurs | `referentiels/entites/indicateurs-depenses-fiscales.json` |
| Série `indicateurs-performance` (PAP/RAP) : chargement (`charger`), clés `ind:<programme\|mission>:<slug>`, construction (`construire`), contrôles `rapprochement-pap-rap`, `migration-candidate` et `valeurs-non-lues`, écriture (`ecrire`) | `series/indicateurs_performance.py` |
| Série `credits-budgetaires` (PAP/RAP) : chargement (`charger`), clés `mission:<slug>`, `programme:PNNN`, `action:PNNN-NN`, construction (`construire`), contrôles `somme-actions-programme`, `somme-programmes-mission`, `rupture-intitule` et `etat-autre`, écriture (`ecrire`) | `series/credits_budgetaires.py` |
| Nomenclature budgétaire (programmes `programme:PNNN`, missions partagées), correspondances des indicateurs de performance et des crédits budgétaires | `referentiels/entites/nomenclature-budgetaire.json`, `referentiels/entites/correspondances-indicateurs-performance.json`, `referentiels/entites/correspondances-credits-budgetaires.json` |
| Série `recettes-fiscales` (VM tome I) : chargement (`charger`), résolution des renommages, construction (`construire`), contrôles `somme-recettes-fiscales`, `coherence-ligne-synthese`, `rupture-intitule`, `aberrant` et `etat-autre`, écriture (`ecrire`) | `series/recettes_fiscales.py` |
| Renommages d'impôts, changements de périmètre (ISF/IFI, accises, réutilisations de lignes) et écarts reconnus des recettes fiscales | `referentiels/entites/correspondances-recettes-fiscales.json` |

Une série se recalcule après toute reconstruction : `python -m lpa38 build`, puis `python -m lpa38 series`, puis `git diff series/`.

## Avant de toucher au parseur

- `page_tables` renvoie des `CachedTable` : `bbox`, `cells`, `extract()`, `row_count`, `col_count`. Si une règle a besoin d'un autre attribut de PyMuPDF, ajoute-le à `CachedTable.dump` et augmente `TABLES_CACHE_VERSION`.
- Pour voir ce que la règle voit, n'écris pas de script PyMuPDF : `lpa38 page <doc> <n> --spans` donne les lignes avec leur position, leur taille et leur police ; `--filets` donne les traits dessinés (horizontaux par y, verticaux par x) ; `--y 300-520` limite les deux à une bande de la page.
- Pour essayer une règle sur toutes les pages des deux éditions, passe par `source.page_tables` (en cache), pas par `page.find_tables()` (≈ 30 s par document).
- Après la modification : itère sur tous les documents touchés par la passe (`python -m lpa38 build --passe <nom>` puis `diff-corpus --passe <nom>`, ou `--gabarit <nom>` / `--repere`), puis valide sur tout le corpus (`python -m lpa38 build`, `python -m lpa38 diff-corpus` lu en entier, puis `python -m lpa38 regles`).
