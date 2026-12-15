# Ce qui reste à faire

*Des chantiers à venir, pas le format. Rien dans ce fichier n'est encore implémenté : `docs/format.md` et `docs/collections.md` décrivent l'existant. L'ordre des chantiers et ses raisons sont dans [orientation.md](orientation.md) ; le jeu de questions qui le guide est `evaluation/questions.jsonl`.*

## Corpus

- **Étendre les collections**, par ordre de priorité (séries longues au format stable d'abord) :
  1. **PAP et RAP** : étendre `indicateurs-performance` et `credits-budgetaires` à d'autres missions, toujours depuis les PDF officiels annexés aux PLF/PLR, et publier les pages HTML des programmes et crédits sur le site.
  2. **Notes d'exécution budgétaire de la Cour des comptes**, une par mission et par an, rattachées aux mêmes missions.
  3. **Jaunes budgétaires à tableaux récurrents** : opérateurs, aides publiques aux entreprises, associations, relations avec l'UE, État actionnaire, collectivités, pensions.
  4. **Annexe du PLFSS sur les exonérations sociales** (format proche du VM tome II).
  5. **Contexte** : RESF, rapport sur la dette, budget vert, documents de politique transversale (oranges) ; plus tard, projet de loi face à la loi votée.
- **Tableurs de budget.gouv.fr** (67 fichiers dans `archive/gouvernement/plf/` et `plr/`, PLF 2019–2027 et PLR 2023–2025 ; aucun avant 2019) : les faire entrer comme le VM t2 (`lpa38/tableur.py`, une collection `…-tableur` par annexe), dans cet ordre :
  1. **Zip « données chiffrées » des PLR 2023–2025** (CSV : crédits par mission × programme × titre à l'euro, recettes, dépenses fiscales constatées) : contrôle des crédits lus dans les RAP. Il faut lire le CSV dans le zip (`tableur.py` ne lit que `.xlsx` et `.xls`).
  2. **VM t1** (recettes du budget général 2023–2027, taxes affectées 2020–2027, mesures nouvelles 2023) : contrôle de `recettes-fiscales` (à ±0,05 Md€ : les classeurs sont en Md€ à virgule flottante) et série des taxes affectées.
  3. **VM t2 « Top 8 » et déciles de revenu** (2022–2027) : répartition par revenu, absente du PDF.
  4. **Jaune associations** (2019–2027, une ligne par subvention avec SIREN, plus de 100 000 rangées) : à publier en Parquet, pas en texte. Budget vert (2023–2027), cabinets ministériels (2024–2027), maquette de performance (2024–2025), tableaux du RESF 2024.
  - Leur provenance (URL `fid-download`, page, SHA-256, nom d'origine) est dans `archive/gouvernement/sources-tableurs.tsv` : la reporter dans `catalogue.json` au moment d'ingérer chaque fichier.
- **Sources HTML** : pour les documents sans PDF (rapports parlementaires, Insee), archiver un instantané daté avec SHA-256, adresse par section (`s04-b12`) et sélecteur CSS.

## Publication et format

- **Site public** à domaine stable (`…/d/plf-2026-vm-t2/#p061-y124`), avec `/llms.txt` et `/catalogue.json` (accès des agents : section suivante).
- **Statut `relu`** : un humain a comparé l'extraction au PDF (le site connaît le libellé, rien ne le produit).
- **Schémas JSON** de chaque fichier du format.
- **Rapprochement avec les données ouvertes de l'État** : contrôle extérieur supplémentaire pour `credits-par-action` contre les jeux de données ministériels PLF/PLR publiés sur data.gouv.fr et data.economie.gouv.fr.
- **Correction du tableau abstrait par la surcouche** (`calculs[2].somme`, `rangees[6].chemin`) et vérification dans `totaux-tableaux` qu'un parent vaut la somme de ses enfants.
- **Fond grisé des rangées de tableau** (`mise-en-forme-grisee`) : information visuelle non conservée par le format (par exemple les modalités de calcul de l'impôt grisées dans la table de correspondance juridique des VM tome II).

## Accès des agents (après mise en ligne)

L'interface HTTP existante couvre déjà le HTML sans JavaScript par section (`sitemap.xml`), la lecture par identifiant bornée (`sommaire/<id>.md`, `texte/<id>.md`, `tableaux/<id>.json`), les résumés de séries (`resume/<cle>.md`), `/series/index.json` et l'endpoint `/recherche` unifié sur SQLite/D1 FTS5 BM25 (catalogue, clés de séries, plein texte intra-document et inter-documents). Restent, si le besoin se confirme après la mise en ligne :

- **Recherche sémantique** (en complément de FTS5 BM25, si nécessaire).
- **Pages d'entité de série sans JavaScript** : `s/entite.html` reste dessiné en JavaScript ; les écrire en HTML statique si les moteurs de recherche ne les indexent pas.
- **Tableaux en CSV et requêtes SQL** : `/corpus/…/<doc-id>/tableaux/<tableau-id>.csv` (à produire au build si utile) et `/requete?sql=…` en lecture seule sur les observations avec provenance (aujourd'hui possible seulement avec DuckDB à distance sur `observations.parquet`).
- **Serveur MCP** (`chercher`, `sommaire`, `lire`, `tableau`, `requete`) : mince enveloppe des mêmes endpoints HTTP, une fois le site en ligne.
- **Retirer `plan.json` de la publication** : le sommaire en morceaux le remplace ; garder en local uniquement ce qui sert encore au build (`pages_tailles`).

## Pages d'entités et liens

- **Compléter les pages de séries existantes** :
  - pages de mission sans chiffre agrégé (ex. `mission:transports` sur 2006–2007), rattachement des fiches sans `impot.cle` (2006–2008), affichage des `missions_subsidiaires` ;
  - liens d'une page de collection vers ses séries, pages par programme (`P123`), pages par article d'évaluation préalable, et affichage de `series/recettes-fiscales/` sur les pages d'impôt ;
  - pages par article du CGI (`cgi:`) reliant fiches et évaluations préalables ; liens calculés entre annexes d'un même PLF.
- **Évaluations préalables** :
  - extraire les montants annoncés des tableaux `4.2.1` pour les comparer au coût constaté ;
  - traiter en revue de collection les derniers intertitres du plan lus comme paragraphes (`intertitre-du-plan-en-paragraphe`) et les articles à plusieurs plans (ex. article 82 du PLF 2027).
- **Plus tard** :
  - référentiels d'émetteurs et de collections quand d'autres émetteurs entrent ;
  - reconnaissance d'autres entités dans le texte (`org:`, `dispositif:`, `loi:`), citations entre documents, et alignement Légifrance (API PISTE).

## Revue de la reconstruction du 2026-12-13

- 90 documents ont un contrôle qui compte plus de défauts qu'à la publication, sans baisse de statut ; ils ne sont pas acceptés (`lpa38 diff-corpus --groupes` les montre) : `totaux-tableaux` 49 (souvent un seul total en écart sur un tableau restructuré), `couverture-finale` 20, `couverture-texte` 8 (CCSS 2020 et 2023 : +74 et +66), `en-tete-tableaux` 7 (évaluations préalables 2025–2027), `frontieres` 6, `coherence-credits` 4, `gabarit` 4, `signalements` 2, `forme-titres` 1, `intertitres-numerotes` 1. Surtout PAP et RAP Recherche, Défense, Justice, Engagements financiers. À régler ou justifier par classe de défaut, puis `lpa38 accepter`. Exemple de cas mixte : PAP Défense 2007 p. 420, tableau mieux découpé mais titre « 4.2 - Echéancier » fondu avec des bribes d'en-tête.

## Séries

- Regrouper les séries par structure plutôt que par thème (le thème devient un champ `domaine`) :
  - ramener `recettes-fiscales` et les 4 `depenses-fiscales-par-*` dans les chroniques (`series/chroniques.py`) et leurs schémas dans `montants` (lecteurs `vm_t1_schemas` et `vm_t2`), avec `domaine` ;
  - rapprocher les codes proches du catalogue (`reference` : `constate`, `execution`, `comptes-clos`) et séparer les deux sens de `categorie` ;
  - nouvelles familles en lecteurs déclaratifs de `montants` (fait : taxes affectées aux opérateurs) ; autres tableaux récurrents du Jaune opérateurs (masse salariale, équilibre financier par opérateur), Jaunes culture et Union européenne, projets de loi (recettes du budget général, comptes spéciaux), RBDE et RALFSS ; crédits des DPT (23 collections, forme `programme-et-action` de `credits-par-action`, champ `politique`), dépense de formation professionnelle (financeur × public, dispositifs France compétences et OPCO, dont le CPF), fiscalité environnementale du Budget vert (une ligne par taxe, dont la composante carbone ; éditions 2022–2025 à télécharger).
- Extraire les chiffres cités dans le texte (« 93,4 Md€ en 2017 ») avec leur bloc.
- Faire passer dans les schémas de famille ce que les séries lisent encore elles-mêmes :
  - année du tableau d'écart par mission et preuve d'année des colonnes sans millésime (via `contexte`) ;
  - lecture unifiée des valeurs de cellules (`schemas.cellule`, durées/seuils/intervalles d'`indicateurs-performance`) ;
  - remplacer le lecteur de secours des actions du PAP 2006 par une extraction propre puis une forme du schéma.
- Ajouter `cellule` aux points de `depenses-fiscales` tirés de la grille de chiffrage des fiches.
- Trier en revue de collection les écarts ouverts de `credits-budgetaires` (somme des titres vs récapitulation et `somme-actions-programme`).
- Série `emplois` : la première lettre des libellés manque dans les tableaux d'évolution des emplois d'environ 35 RAP 2015–2018 (« otal », « itulaires ») ; 34 écarts `somme-categories` ouverts, surtout des tableaux aux colonnes mal découpées (RAP 2008, 2015) ; une catégorie renommée change de clé (pas encore de table de correspondance des catégories).
