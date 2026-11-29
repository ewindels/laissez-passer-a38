# Carte du parseur

*À lire avant de modifier `lpa38/`. Elle dit où vit chaque règle, pour aller droit à la bonne fonction au lieu de parcourir les 1 000 lignes de `pdf.py`. Les numéros de ligne bougent : cherche le nom de la fonction (`grep -n "^def nom" lpa38/pdf.py`).*

## Le chemin d'une construction

`build.py` › `build()` fait, dans l'ordre :

1. `pdf.page_lines` sur chaque page : les lignes, leurs spans et leur style.
2. `parseur.is_card_page` : les pages de fiches (parseur de série, par exemple `vm_t2`).
3. `pdf.page_tables` sur les autres pages : les tableaux de PyMuPDF. **C'est l'étape lente.** Elle est gardée en cache sur disque (`dist/cache/tables/`).
4. `pdf.heading_styles` : la taille du corps et les tailles de titres, mesurées sur tout le document.
5. Page par page : `parseur.parse_page` (fiches) ou `pdf.generic_page` (le reste). Puis `merge_tables_across_pages` et `merge_across_pages` recollent ce qu'un changement de page a coupé.
6. `pdf.resolve_links` : le sommaire vers les titres, les appels vers les notes.
7. Les contrôles de couverture, les corrections (`corrections.apply`), les contrôles déterministes (`controles.py`), puis les attentes (`attentes.check`).
   Juste après les corrections, `controles.table_values` calcule les `valeurs` de chaque tableau.
8. L'écriture de `corpus/…` : `blocs.jsonl`, `tableaux/`, `enregistrements.jsonl`, `texte.md` (`markdown.py`), `controles.json`, `document.json`.

## Où vit chaque règle

| Symptôme dans la sortie | Fonction | Fichier |
| --- | --- | --- |
| Tout le texte gras passe pour un titre ; aucun titre reconnu | `heading_styles` (taille du corps), `HeadingStyles` | `pdf.py` |
| Un titre rendu comme paragraphe, ou l'inverse | `_block_items`, `HeadingStyles.is_heading_line` | `pdf.py` |
| Gras, italique, exposants mal placés | `join_rich`, `_line_chars` | `pdf.py` |
| Une puce ou une note mal reconnue ; plusieurs notes « [n] » dans un seul bloc | `_block_items`, `BULLETS` | `pdf.py` |
| Tiret de liste « – … » ou « - … » resté en paragraphe | `is_dash_item`, `DASH_ITEM` | `pdf.py` |
| Un paragraphe coupé en deux sur une page | `merge_within_page`, `continues` | `pdf.py` |
| Un titre long coupé en deux titres (fin renvoyée à la ligne avec un retrait) | `merge_within_page`, `continues_heading` | `pdf.py` |
| Un paragraphe coupé par un changement de page | `merge_across_pages`, `continues` | `pdf.py` |
| Sommaire non reconnu, ou entrées sans cible | `is_toc_page`, `toc_items`, `resolve_links` | `pdf.py` |
| Entrée de sommaire « Libellé.....6 » en une seule ligne ; niveau des entrées (retrait, puis corps) | `page_number_rows`, `LEADER_ENTRY` (et `_chars` de `build.py`, qui ignore les points de conduite) | `pdf.py` |
| Appel de note non relié, appel « [1] » à la taille du corps, deux séries de notes sur une page | `resolve_links`, `BRACKET_CALL` | `pdf.py` |
| Tableau non détecté, ou texte d'un tableau pris pour des paragraphes | `page_tables`, `generic_page` | `pdf.py` |
| Tableau sans filets verticaux (filets horizontaux seulement) | `ruled_tables`, `_horizontal_rules`, `_columns` | `pdf.py` |
| Rangées mal découpées, groupe pleine largeur qui coupe la grille | `grid_rows`, `_band_row`, `_thin_segments` | `pdf.py` |
| En-tête trop long ou trop court, colonnes mal nommées | `header_row_count`, `merge_header`, `make_table` | `pdf.py` |
| Rangée de groupe, note de tableau | `is_group_row`, `set_groups`, `TABLE_NOTE` | `pdf.py` |
| Note « * … » imprimée sous le tableau, hors de sa grille, restée en paragraphe | `attach_table_notes`, `STAR_NOTE` (appelé dans `build.py`) | `pdf.py` |
| Fin d'un titre (« scales par impôt ») prise pour l'en-tête « externe » d'un tableau | `external_header_is_title`, `table_item` | `pdf.py` |
| Rangée de groupe pleine largeur rangée dans une colonne du milieu, ou restée dans l'en-tête | `spanning_group_rows` | `pdf.py` |
| Deux tableaux superposés, de mêmes colonnes, lus comme un seul (filets verticaux interrompus) | `split_at_rule_break` | `pdf.py` |
| Unité « (en millions d'euros) » perdue | `attach_units`, `set_unit`, `merge_tables_across_pages` | `pdf.py` |
| Tableau sur plusieurs pages non recollé, ou recollé à tort | `merge_tables_across_pages`, `is_continuation_row` | `pdf.py` |
| Tableau non recollé parce que sa légende est réimprimée au-dessus, sur chaque page | `repeated_caption`, `merge_tables_across_pages` | `pdf.py` |
| Rangée coupée en deux en haut de page : son début (une seule cellule) pris pour l'en-tête ou recollé à la page précédente | `starts_split_row`, `merge_tables_across_pages` | `pdf.py` |
| En-tête courant sur plusieurs lignes resté dans le corps | `mark_running_header`, `zone` | `pdf.py` |
| Numéros de page imprimés décalés | `page_offset` | `pdf.py` |
| Champ de fiche mal lu, libellé séparé de sa valeur | `_parse_card`, `_rows` | `vm_t2.py` |
| Libellé centré sur une valeur de plusieurs lignes, libellé sur deux lignes | `_left_fields`, `_blocks_by_gap` | `vm_t2.py` |
| Fiche non reconnue : numéro seul à gauche, intitulé à sa droite (PLF 2022) | `side_titles`, `is_title` | `vm_t2.py` |
| Montant, année, bénéficiaires mal interprétés | `parse_amount`, `parse_year`, `parse_beneficiaires` | `vm_t2.py` |
| Référence juridique non reconnue (`entite` absente) | `parse_reference` et sa table de codes (`CODES`) | `vm_t2.py` |
| Même article, deux `entite` différentes | `entity_article` | `vm_t2.py` |
| `valeurs` d'un tableau (nombre ou `null` par cellule) | `table_values` | `controles.py` |
| Rendu Markdown (alignement, légende, liens de note) | `render_markdown`, `_table`, `table_caption` | `markdown.py` |

## Contrôles et outils

| Besoin | Où |
| --- | --- |
| Contrôles `totaux-tableaux`, `continuite-serie` | `controles.py` |
| Coquilles de forme (zéro de tête, virgule, n°, point), avec le passage du PDF | `coquilles.py` (`lpa38 coquilles`) |
| Corrections (surcouche), chemins `lignes[1=040101][2]`, commande `corriger` | `corrections.py`, `__main__.py` (`cmd_corriger`) |
| Commandes `page`, `diff-corpus`, `catalogue-ajouter`, `attentes-proposer`, `attentes-trier`, `attentes-ajouter` | `outils.py` |
| Relecture : lots, constats, verdicts | `revue.py` |
| Signalements (`signaler`, `signalements`) et leur contrôle | `signalements.py` |

## Avant de toucher à `pdf.py`

- `page_tables` renvoie des `CachedTable` : `bbox`, `cells`, `extract()`, `header.external`, `header.names`, `row_count`, `col_count`. Si une règle a besoin d'un autre attribut de PyMuPDF, ajoute-le à `CachedTable.dump` et augmente `TABLES_CACHE_VERSION`.
- Pour voir ce que la règle voit, n'écris pas de script PyMuPDF : `lpa38 page <doc> <n> --spans` donne les lignes avec leur position, leur taille et leur police ; `--filets` donne les traits dessinés (horizontaux par y, verticaux par x) ; `--y 300-520` limite les deux à une bande de la page.
- Pour essayer une règle sur toutes les pages des deux éditions, passe par `pdf.page_tables` (en cache), pas par `page.find_tables()` (≈ 30 s par document).
- Après la modification : `python -m lpa38 build` (quelques secondes avec le cache), puis `python -m lpa38 diff-corpus`.
