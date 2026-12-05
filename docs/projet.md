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
