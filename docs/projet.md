# Ce qui reste à faire

*Des chantiers à venir, pas le format. Rien dans ce fichier n'est encore implémenté : `docs/format.md` et `docs/collections.md` décrivent l'existant.*

## Corpus

- **Étendre les collections**, par ordre de priorité (séries longues au format stable d'abord) :
  1. **PAP et RAP** : étendre `indicateurs-performance` et `credits-budgetaires` à d'autres missions, toujours depuis les PDF officiels annexés aux PLF/PLR, et publier les pages HTML des programmes et crédits sur le site.
  2. **Notes d'exécution budgétaire de la Cour des comptes**, une par mission et par an, rattachées aux mêmes missions.
  3. **Jaunes budgétaires à tableaux récurrents** : opérateurs, aides publiques aux entreprises, associations, relations avec l'UE, État actionnaire, collectivités, pensions.
  4. **Annexe du PLFSS sur les exonérations sociales** (format proche du VM tome II).
  5. **Contexte** : RESF, rapport sur la dette, budget vert, documents de politique transversale (oranges) ; plus tard, projet de loi face à la loi votée.
- **Sources HTML** : pour les documents sans PDF (rapports parlementaires, Insee), archiver un instantané daté avec SHA-256, adresse par section (`s04-b12`) et sélecteur CSS.

## Publication et format

- **Site public** à domaine stable (`…/d/plf-2026-vm-t2/#p061-y124`), avec `/llms.txt`, `/catalogue.json` et `plan.json`.
- **Statut `relu`** : un humain a comparé l'extraction au PDF (le site connaît le libellé, rien ne le produit).
- **Schémas JSON** de chaque fichier du format.
- **Rapprochement avec les données ouvertes de l'État** : contrôle extérieur supplémentaire pour `credits-par-action` contre les jeux de données ministériels PLF/PLR publiés sur data.gouv.fr et data.economie.gouv.fr.
- **Correction du tableau abstrait par la surcouche** (`calculs[2].somme`, `rangees[6].chemin`) et vérification dans `totaux-tableaux` qu'un parent vaut la somme de ses enfants.
- **Fond grisé des rangées de tableau** (`mise-en-forme-grisee`) : information visuelle non conservée par le format (par exemple les modalités de calcul de l'impôt grisées dans la table de correspondance juridique des VM tome II).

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
- Ajouter un contrôle `somme-mission` analogue à `somme-impot`.
- Faire passer dans les schémas de famille ce que les séries lisent encore elles-mêmes :
  - année du tableau d'écart par mission et preuve d'année des colonnes sans millésime (via `contexte`) ;
  - lecture unifiée des valeurs de cellules (`schemas.cellule`, durées/seuils/intervalles d'`indicateurs-performance`) ;
  - remplacer le lecteur de secours des actions du PAP 2006 par une extraction propre puis une forme du schéma.
- Ajouter `cellule` aux points de `depenses-fiscales` tirés de la grille de chiffrage des fiches.
- Trier en revue de collection les écarts ouverts de `credits-budgetaires` (somme des titres vs récapitulation et `somme-actions-programme`).
- Alléger `serie.json` et les lignes de `credits-budgetaires` si la taille gêne les outils de lecture web (liste des clés à part, `cellule` compacte).
