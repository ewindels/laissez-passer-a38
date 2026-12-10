# Ce qui reste à faire

*Des chantiers à venir, pas le format. Rien dans ce fichier n'est encore implémenté : `docs/format.md` et `docs/collections.md` décrivent l'existant. L'ordre des chantiers et ses raisons sont dans [orientation.md](orientation.md) ; le jeu de questions qui le guide est `evaluation/questions.jsonl`.*

## Corpus

- **Étendre les collections**, par ordre de priorité (séries longues au format stable d'abord) :
  1. **PAP et RAP** : étendre `indicateurs-performance` et `credits-budgetaires` à d'autres missions, toujours depuis les PDF officiels annexés aux PLF/PLR, et publier les pages HTML des programmes et crédits sur le site.
  2. **Notes d'exécution budgétaire de la Cour des comptes**, une par mission et par an, rattachées aux mêmes missions.
  3. **Jaunes budgétaires à tableaux récurrents** : opérateurs, aides publiques aux entreprises, associations, relations avec l'UE, État actionnaire, collectivités, pensions.
  4. **Annexe du PLFSS sur les exonérations sociales** (format proche du VM tome II).
  5. **Contexte** : RESF, rapport sur la dette, budget vert, documents de politique transversale (oranges) ; plus tard, projet de loi face à la loi votée.
- **Sources HTML** : pour les documents sans PDF (rapports parlementaires, Insee), archiver un instantané daté avec SHA-256, adresse par section (`s04-b12`) et sélecteur CSS.

## Publication et format

- **Site public** à domaine stable (`…/d/plf-2026-vm-t2/#p061-y124`), avec `/llms.txt` et `/catalogue.json` (accès des agents : section suivante).
- **Statut `relu`** : un humain a comparé l'extraction au PDF (le site connaît le libellé, rien ne le produit).
- **Schémas JSON** de chaque fichier du format.
- **Rapprochement avec les données ouvertes de l'État** : contrôle extérieur supplémentaire pour `credits-par-action` contre les jeux de données ministériels PLF/PLR publiés sur data.gouv.fr et data.economie.gouv.fr.
- **Correction du tableau abstrait par la surcouche** (`calculs[2].somme`, `rangees[6].chemin`) et vérification dans `totaux-tableaux` qu'un parent vaut la somme de ses enfants.
- **Fond grisé des rangées de tableau** (`mise-en-forme-grisee`) : information visuelle non conservée par le format (par exemple les modalités de calcul de l'impôt grisées dans la table de correspondance juridique des VM tome II).

## Accès des agents : chercher, puis lire par identifiant

**Constat (mesuré le 2026-12-10 sur 400 PAP et RAP).**
- Pour lire un document sans tout télécharger, un agent doit charger `plan.json` en entier. Il fait 123 Ko en médiane (environ 35 000 tokens) et jusqu'à 750 Ko (environ 210 000 tokens, plus que le contexte d'un agent). Il en tire en général un seul passage.
- Les sections de niveau 1 et 2 tiennent en 1,2 Ko (environ 350 tokens) en médiane.
- Les tableaux n'ont pas de titre : `titre` est `null` pour tous les tableaux du document médian. Un agent ne peut les choisir qu'en lisant leurs colonnes.
- La page d'un document et la page d'une entité sont dessinées en JavaScript. Un agent de recherche web (qui fait un simple GET, sans JavaScript) et un moteur de recherche ne voient que l'en-tête et un lien vers `texte.md`, qui fait jusqu'à plusieurs Mo.

**Principe.** On cherche d'abord, on lit ensuite par identifiant, et les chiffres s'interrogent au lieu de se lire. Le serveur résout l'identifiant : l'agent n'a plus besoin des plages d'octets ni d'une carte complète.

**Trois portes, une seule couche HTTP.**
1. **HTML lisible sans JavaScript**, pour les moteurs de recherche et les agents de recherche web. C'est la porte de découverte la plus courante, et la seule que ces agents savent ouvrir. Une page par section (texte et tableaux, quelques Ko), avec un titre parlant, le fil d'Ariane, la provenance et des liens vers la section voisine et vers le sommaire. La page d'un document devient un sommaire en HTML. Le JavaScript peut enrichir ces pages, mais pas porter le texte.
2. **GET qui renvoient du texte court**, pour tout agent qui sait suivre une URL, sans installation. Tous renvoient du Markdown ou du CSV par défaut :
   - `/recherche?q=…&collection=…&annee=…&doc=…` : 5 à 10 résultats, chacun avec le document, le chemin de sections, la page, un extrait de deux lignes et l'adresse à lire ;
   - le sommaire en morceaux, une section en Markdown et un tableau en Markdown sont faits (`sommaire/<id>.md`, `texte/<id>.md` : `docs/format.md`, section 6) ;
   - `/corpus/…/<doc-id>/tableaux/<tableau-id>.csv` : un tableau en CSV, à produire au build s'il manque aux agents (le Worker ne met rien en forme) ;
   - `/requete?sql=…` : une requête en lecture seule sur les observations (aujourd'hui possible seulement avec DuckDB à distance sur `observations.parquet`), chaque ligne avec sa provenance.
   `llms.txt` décrit ces adresses en quelques lignes, avec un exemple de parcours complet.
3. **Serveur MCP** (`chercher`, `sommaire`, `lire`, `tableau`, `requete`) : une mince enveloppe des mêmes adresses, pour les agents qui l'installent. Il ne fait rien que les GET ne fassent.

**Parcours visés.**
- Texte : une recherche (environ 1 500 tokens), puis une section (1 000 à 3 000 tokens). Deux appels, environ 4 000 tokens, contre au moins 35 000 aujourd'hui avant toute lecture.
- Chiffre : une requête (moins de 500 tokens), puis le tableau en CSV si l'agent veut vérifier.

**Dans l'ordre.**
Faits : le nom de chaque tableau (`nom`), la lecture par identifiant (sections, tableaux et sommaire en Markdown), les pages de lecture HTML sans JavaScript avec `sitemap.xml` (`docs/format.md`, section 3). Restent :
1. Les pages d'entité de série restent dessinées en JavaScript (`s/entite.html`) : les écrire en HTML si les moteurs de recherche ne les indexent pas.
2. **Trouver une clé de série par un mot** (première mesure, `docs/orientation.md`, section 6) : un agent devine les clés (`programme:P501` pour l'Élysée) ou télécharge `serie.json` (0,6 à 3 Mo). Un petit index par série (clé, intitulés, anciens intitulés, adresse), ou la recherche ci-dessous, y répond. Et des entités allégées : `credits-budgetaires/entites/action:P303-02.json` pèse 364 Ko pour une soixantaine de valeurs utiles (points répétés d'une édition à l'autre, titres mêlés aux totaux).
3. **Recherche plein texte par mots-clés** : les agents cherchent des termes exacts (« P157 », « titre 2 », intitulés d'actions). D1 avec FTS5 gère aussi les filtres par collection et par année ; un index statique découpé sur R2 est l'autre option. Une recherche sémantique ne viendrait qu'ensuite, en complément.
4. **Serveur MCP** sur ces adresses.

**Ce qui part.** `plan.json` n'a plus à être publié (le sommaire en morceaux le remplace), ni les plages d'octets annoncées aux agents dans `llms.txt` (`texte.md` et `tableaux.jsonl` restent lisibles en entier). On garde en local ce qui sert encore au build (`pages_tailles`).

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

## Séries

- Extraire les chiffres cités dans le texte (« 93,4 Md€ en 2017 ») avec leur bloc.
- Faire passer dans les schémas de famille ce que les séries lisent encore elles-mêmes :
  - année du tableau d'écart par mission et preuve d'année des colonnes sans millésime (via `contexte`) ;
  - lecture unifiée des valeurs de cellules (`schemas.cellule`, durées/seuils/intervalles d'`indicateurs-performance`) ;
  - remplacer le lecteur de secours des actions du PAP 2006 par une extraction propre puis une forme du schéma.
- Ajouter `cellule` aux points de `depenses-fiscales` tirés de la grille de chiffrage des fiches.
- Trier en revue de collection les écarts ouverts de `credits-budgetaires` (somme des titres vs récapitulation et `somme-actions-programme`).
- Alléger `serie.json` et les lignes de `credits-budgetaires` : la première mesure montre que la taille gêne (liste des clés à part, `cellule` compacte ; voir « Accès des agents »).
- **Série des emplois** (première mesure : q032 enseignants, q052 policiers et gendarmes, échec ou réponse partielle) : plafond d'emplois en ETPT et schéma d'emplois, par programme et par catégorie, édition par édition, sur le modèle de `credits-budgetaires`. Les tableaux sont déjà dans les PAP et RAP du corpus.
