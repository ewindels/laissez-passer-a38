# Ce qui reste à faire

*Des idées, pas le format. Rien de ce fichier n'existe dans le code : `docs/format.md` ne décrit que ce qui est produit.*

## Corpus

- **D'autres collections**, par ordre de priorité. On classe par questions débloquées pour l'effort : une série longue au format stable d'abord. Même forme d'identifiant (`plf-2026-ep`, `ccomptes-2025-neb-travail`, `plfss-2026-a5`).
  1. **PAP et RAP**, mission par mission (sur dix ans avant toutes les missions sur deux ans) : **indicateurs de performance** (`series/indicateurs-performance/`, déjà en place) et **crédits par mission, programme et action (AE/CP)** (`series/credits-budgetaires/`, déjà en place sur Recherche 2006–2027 et générique pour toutes les futures missions `pap-rap@2006`). Seuls les PDF officiels annexés au PLF/PLR font foi : on extrait les crédits directement de ces PDF (avec ancre géométrique vérifiable), pas de tableurs tiers. Reste à étendre à d'autres missions et à publier les pages HTML des programmes et crédits sur le site.
  2. **Notes d'exécution budgétaire de la Cour des comptes**, une par mission et par an : l'avis indépendant, rattaché aux mêmes missions.
  3. **Jaunes à tableaux récurrents** : opérateurs, aides publiques aux entreprises, associations, relations avec l'Union européenne, État actionnaire, collectivités, pensions. Qui reçoit l'argent.
  4. **Annexe du PLFSS sur les exonérations sociales** : les niches sociales, absentes des dépenses fiscales. Format proche du VM tome II.
  5. **Contexte** : RESF, rapport sur la dette, budget vert, documents de politique transversale (oranges).
  - Plus tard : projet de loi face à la loi votée (ce qu'a changé le Parlement). Les revues de dépenses de l'IGF et les rapports du Conseil des prélèvements obligatoires se rangent dans les dossiers thématiques, pas en collections. Dossiers de presse, chiffres clés et discours : archivés, non ingérés.
- **Sources HTML** : certains documents n'existent qu'en HTML (rapports parlementaires, Insee). On archiverait un instantané daté, avec son empreinte ; les blocs auraient une adresse par section (`s04-b12`) et un sélecteur CSS à la place de la page et de la position.

## Publication

- **Un site public**, avec une adresse stable par passage (`…/d/plf-2026-vm-t2/#p061-y124`) ; `/llms.txt`, `/catalogue.json` et `plan.json` (avec plages d'octets HTTP `Range:`) sont générés.
- **Un statut `relu`** : un humain a comparé l'extraction au PDF. Le site connaît le libellé ; rien ne le produit.
- **Des schémas JSON** de chaque fichier du format.
- **Le rapprochement avec les données ouvertes de l'État.** Le ministère publie, pour certaines années, les crédits par mission, programme, action et titre, votés et exécutés (par exemple [PLF 2017](https://data.economie.gouv.fr/explore/dataset/projet-de-loi-de-finances-pour-2017-plf-2017), [PLF 2025 par destination](https://www.data.gouv.fr/datasets/plf-2025-depenses-2025-selon-destination), [PLR 2013](https://www.data.gouv.fr/en/datasets/execution-du-budget-de-letat-2013-en-autorisations-dengagement-ae-et-des-credits-de-paiement-cp-plr-2013/), [PLR 2018](https://www.data.gouv.fr/datasets/projet-de-loi-de-reglement-2018-plr-2018), [PLR 2020](https://www.data.gouv.fr/datasets/projet-de-loi-de-reglement-2020-plr-2020)). Un contrôle de plus pour `credits-par-action`, contre une source extérieure ; la couverture année par année reste à relever. Notre apport reste ailleurs : la provenance jusqu'à la cellule, et la moitié des nombres qui ne sont dans aucun jeu de données.
- **Corriger le tableau abstrait par la surcouche** (`calculs[2].somme`, `rangees[6].chemin`), et vérifier dans `totaux-tableaux` qu'un parent vaut la somme de ses enfants : pas encore fait.
- **Fond grisé des rangées de tableau** : limite connue du format, non conservée (par exemple les modalités de calcul de l'impôt grisées dans la table de correspondance juridique des VM tome II).

## Entités et liens

L'idée d'ensemble : une encyclopédie du budget. Une page par document, mais aussi par collection, par mission, par impôt, par dépense fiscale, par article de loi évalué, avec les liens de l'une à l'autre. Chaque affirmation d'une page renvoie à son bloc.

### Faisable avec le corpus actuel

État au 1er décembre 2026 : trois collections (VM tome I, 22 éditions ; VM tome II, 21 ; évaluations préalables, 18), toutes `admis` ou `conforme`. Le site a une page par document, et des pages tirées des séries (`lpa38/site_series.py`, `docs/format.md` section 3) : une par dépense fiscale (923), mission (67), impôt (24) et collection (3). Par ordre d'effort :

1. **Fait : les pages tirées des séries.** Ce qui reste :
   - `mission:transports`, la mission de 18 fiches des PLF 2006 et 2007, n'a pas de ligne dans `depenses-fiscales-par-mission` (pas de tableau agrégé avant 2009) : ces fiches nomment leur mission en texte, sans lien. Une page faite des seules fiches serait possible, sans chiffre agrégé ;
   - les fiches dont l'impôt n'a pas de ligne (`impot.cle` null, 1 004 états, surtout PLF 2006 à 2008) ne sont rattachées à aucune page d'impôt ;
   - les pages ne listent que la mission principale d'une fiche, pas ses `missions_subsidiaires` ;
   - pas encore de lien d'une page de collection vers les séries qu'elle nourrit, ni de page par programme (le code `P123` des états, depuis le PLF 2009), sans série agrégée qui la chiffre ;
   - les sommaires de 13 documents (12 VM tome I, `plf-2026-ep`) ont une entrée vers `#page-0` : un tableau lu comme sommaire. `lpa38 site` les compte parmi les liens cassés.
2. **Fait : les évaluations préalables découpées par article.** Un enregistrement `evaluation-prealable` par article (`docs/format.md` section 8) : 998 articles dans les 18 éditions, chacun avec son dispositif, ses sections du plan et les tableaux de sa section 4.2.1. Le contrôle `coherence-sommaire` ne trouve plus aucun écart avec le sommaire. L'écart entre titres d'article et sections 4.2.1 (2018 : 26 titres pour 48 sections ; 2019 : 30 pour 70) venait surtout des titres encadrés, lus comme des tableaux d'une cellule (règle `titre-encadre`), des titres de quatre lignes ou plus (`titre-long`) et des sommaires mal lus (fin de sommaire, numéro sous le libellé ou collé à lui) ; le reste est fait de sous-sections « 4.2.1.1 », qui restent dans leur section 4.2.1. Ce qui reste :
   - des intertitres du plan lus comme paragraphes : une trentaine levés par `intertitres-numerotes`, treize qu'il ne voit pas (numéro à un rang, intertitre collé à « 1.1 Situation actuelle » ou à sa première phrase), signalés sous l'étiquette `intertitre-du-plan-en-paragraphe`. La section manque alors à l'enregistrement. Une règle, en revue de collection ;
   - l'article 82 du PLF 2027 a six plans, un par sous-mesure : seul le premier est lu (signalé, `plusieurs-plans-dans-un-article`) ;
   - le sommaire du PLF 2027 renvoie à une autre pagination (signalé, `sommaire-autre-pagination`) ; ses liens mènent au titre de même libellé (règle `sommaire-cible-ailleurs`) ;
   - pas encore de page du site par article.
3. **Fait : le lien entre une évaluation préalable et les dépenses fiscales qu'elle touche.** Les enregistrements `evaluation-prealable` extraient de manière déterministe les références juridiques (`cgi:`, `cibs:`, `cdouanes:`) modifiées, créées ou abrogées dans le dispositif (hors guillemets) et la section 3.2, ainsi que les numéros de dépenses fiscales cités dans les sections 3.2, 4.2.1 et 4.3. `lpa38 series` les range dans `evaluations`, sur chaque ligne de `series/depenses-fiscales/entites.jsonl` (937 liens, 352 dépenses fiscales reliées à 254 articles sur 18 éditions PLF 2010–2027), avec ancres exactes vers le titre, le dispositif, la section 4.2.1 et ses tableaux. Le site (`lpa38/site_series.py`) expose ces liens dans les deux sens (pages `df/<cle>/` et pages `d/plf-*-ep/`). Ce qui reste : extraire les montants annoncés des tableaux `4.2.1` pour les comparer automatiquement au coût constaté.
4. **Une page par article du CGI** (`cgi:`) : les fiches qui le citent, les évaluations qui le modifient. Sans Légifrance : l'identifiant reste le nôtre.
5. **Les annexes d'un même PLF** (VM tome I et II, évaluations préalables du même millésime) se lient entre elles. Le site peut le calculer depuis l'identifiant ; rien à stocker.

### Plus tard

- **Un référentiel de la nomenclature budgétaire** : missions, programmes et actions, avec leurs renommages, écrits à la main avec leur source. Il part des renommages de missions déjà écrits dans `indicateurs-depenses-fiscales.json`, sans les recopier. Il ne devient nécessaire qu'avec les collections 1 à 3 : sans lui, elles ne se croisent pas entre années.
- **Des référentiels** d'émetteurs (Cour des comptes, DGFiP…) et de collections, quand un second émetteur entre.
- **D'autres entités reconnues dans le texte**, avec un identifiant commun d'un document à l'autre : institutions (`org:`), dispositifs (`dispositif:`, alignés sur Service après-vote), lois (`loi:`). Une mention sûre (motif exact) se distinguerait d'une mention devinée par un modèle. Aujourd'hui, seules les références juridiques des fiches ont une `entite`.
- **Les identifiants Légifrance** : ils demandent l'API Légifrance (PISTE), avec inscription.
- **Les citations entre documents** : un rapport qui en cite un autre (« l'annexe Voies et moyens tome II »), une loi votée et son évaluation.
- **Les recettes par impôt** du VM tome I : la série `series/recettes-fiscales/` (22 éditions, PLF 2006–2027, 146 entités, 6 488 points) est construite ; reste à l'afficher sur la page HTML de chaque impôt.

## Séries

- Les chiffres cités dans le texte (« 93,4 Md€ en 2017 »), avec leur bloc.
- Un contrôle `somme-mission`, comme `somme-impot`, par la mission de chaque fiche.
- Le tableau du PLF 2009 qui répartit le coût et le nombre de mesures selon leur origine (existantes, créées, proposées, modifiées), imprimé une seule fois : non repris.
- **Ce que les séries lisent encore elles-mêmes**, à faire passer dans le schéma quand on acceptera de changer `corpus/` :
  - l'année du tableau d'écart par mission, et la preuve de l'année d'une colonne « Coût en millions d'euros », lues dans le paragraphe au-dessus (`indicateurs.lire`, `series.tableaux` avec `avant`) : le contexte du schéma (`contexte`) saurait les lire et les écrire dans `famille` ;
  - ce que vaut une cellule d'indicateur (`indicateurs_performance._parse_valeur` : durées, seuils, intervalles, précisions imprimées) : une lecture de cellule de `schemas.py`, qui enrichirait `indicateurs-performance.parquet` ;
  - une seule lecture de cellule pour toutes les séries (`schemas.cellule`) : 65 cellules des crédits (des décimales dans des tableaux en euros, `autre` aujourd'hui) et 5 des indicateurs agrégés (« 506* », « ε ») changeraient ;
  - le secours des actions du PAP 2006 (`credits_budgetaires._secours_actions`), qui lit encore son tableau : à régler dans l'extraction (signalé, `presentation-par-action-2006`), puis une forme du schéma.
- **Les points tirés d'une fiche** (`depenses-fiscales`) n'ont pas de `cellule` : la grille de chiffrage d'une fiche est un tableau, mais l'enregistrement ne garde que la source.
- **Pas relu sur le PDF** : la somme des titres d'une entité de `credits-budgetaires` ne retombe pas sur la récapitulation dans 97 cas sur 14 038 (RAP Défense 2010 à 2016 et 2025 surtout), et 64 `somme-actions-programme` restent ouverts. Défaut de lecture ou faute de la source : à trier en revue de collection.
- **Le poids d'une série** : la liste des clés pèse 346 Ko dans `serie.json` pour `depenses-fiscales` et 361 Ko pour `indicateurs-performance` (intitulés longs et anciens intitulés) ; lisible par un GET, mais au-delà de ce que gardent certains outils de lecture web. Une ligne de `credits-budgetaires` pèse 131 / 557 Ko (médiane / au plus), avec le détail par titre et `cellule`. À alléger si un usage le demande (la liste des clés à part, `cellule` en tableau `[tableau, rangee, colonne]`).
- **Signalé, non lu par les séries** (`lpa38 signalements --etiquette …`) : les présentations par action et titre des PAP 2007 (`presentation-par-action-et-titre-2007`) et des PAP 2025 à 2027, montants restés dans les libellés (`presentation-par-action-et-titre-2025`) ; les colonnes décalées du premier euro des RAP 2023 à 2025 Recherche (`premier-euro-colonnes-decalees`) ; les synthèses en Md€ des PLF 2015, 2016 et 2018 (`synthese-md-en-tete-fondu`) ; les indicateurs hors section performance (`indicateurs-hors-section-performance`) ; deux montants dans une cellule au RAP 2018 Défense (`deux-montants-dans-une-cellule`, lus comme un seul) ; la rangée « A. Recettes fiscales » du PLF 2006 lue comme un groupe (`rangee-groupe-avec-montants`). Non signalé, faute de règle sûre : « 5.283 » à côté de « +66,7 » (RAP 2006 Recherche, des millions écrits avec un point) reste non lu.
