# Ce qui reste à faire

*Des idées, pas le format. Rien de ce fichier n'existe dans le code : `docs/format.md` ne décrit que ce qui est produit.*

## Corpus

- **D'autres collections**, par ordre de priorité. On classe par questions débloquées pour l'effort : une série longue au format stable d'abord. Même forme d'identifiant (`plf-2026-ep`, `ccomptes-2025-neb-travail`, `plfss-2026-a5`).
  1. **Crédits par mission, programme et action**, pris dans les tableurs publiés (data.gouv.fr, data.economie.gouv.fr), pas dans les tableaux des PAP. Où va l'argent, sur toute la période. Années couvertes à vérifier.
  2. **PAP et RAP**, d'abord leurs indicateurs de performance : objectif prévu, puis réalisé. Est-ce que ça marche. Quelques missions sur dix ans avant toutes les missions sur deux ans.
  3. **Notes d'exécution budgétaire de la Cour des comptes**, une par mission et par an : l'avis indépendant, rattaché aux mêmes missions.
  4. **Jaunes à tableaux récurrents** : opérateurs, aides publiques aux entreprises, associations, relations avec l'Union européenne, État actionnaire, collectivités, pensions. Qui reçoit l'argent.
  5. **Annexe du PLFSS sur les exonérations sociales** : les niches sociales, absentes des dépenses fiscales. Format proche du VM tome II.
  6. **Contexte** : RESF, rapport sur la dette, budget vert (déjà en tableur), documents de politique transversale (oranges).
  - Plus tard : projet de loi face à la loi votée (ce qu'a changé le Parlement). Les revues de dépenses de l'IGF et les rapports du Conseil des prélèvements obligatoires se rangent dans les dossiers thématiques, pas en collections. Dossiers de presse, chiffres clés et discours : archivés, non ingérés.
- **Sources HTML** : certains documents n'existent qu'en HTML (rapports parlementaires, Insee). On archiverait un instantané daté, avec son empreinte ; les blocs auraient une adresse par section (`s04-b12`) et un sélecteur CSS à la place de la page et de la position.

## Publication

- **Un site public**, avec une adresse stable par passage (`…/d/plf-2026-vm-t2#p061-b04`) et un `llms.txt` qui liste les collections et chaque `texte.md`.
- **Un miroir des PDF** hors git (publication GitHub ou stockage objet), sous le nom `<doc-id>.pdf`, vérifié par l'empreinte : un secours si le lien officiel casse.
- **Des redirections d'identifiants** (`redirections.json`), quand une version du parseur découpe une page autrement : aucune citation ne doit casser.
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
3. **Le lien entre une évaluation préalable et les dépenses fiscales qu'elle touche**, par une mention sûre (motif exact) :
   - l'article du CGI : les fiches du VM tome II ont déjà leur `entite` (`cgi:199-undecies-C`) ; les évaluations citent « l'article 199 undecies C du code général des impôts ». Un premier comptage, grossier, trouve de 5 à 12 articles par édition cités des deux côtés ;
   - le numéro de la dépense fiscale, cité tel quel dans les évaluations des PLF 2019 à 2023 (18 mesures).
   C'est le croisement prévu à l'entrée de la collection : le coût annoncé (section 4.2.1) face au coût constaté dans les VM tome II suivants (série `depenses-fiscales`). L'année de `derniere_modification` d'une fiche désigne le PLF à chercher.
4. **Une page par article du CGI** (`cgi:`) : les fiches qui le citent, les évaluations qui le modifient. Sans Légifrance : l'identifiant reste le nôtre.
5. **Les annexes d'un même PLF** (VM tome I et II, évaluations préalables du même millésime) se lient entre elles. Le site peut le calculer depuis l'identifiant ; rien à stocker.

### Plus tard

- **Un référentiel de la nomenclature budgétaire** : missions, programmes et actions, avec leurs renommages, écrits à la main avec leur source. Il part des renommages de missions déjà écrits dans `indicateurs-depenses-fiscales.json`, sans les recopier. Il ne devient nécessaire qu'avec les collections 1 à 3 : sans lui, elles ne se croisent pas entre années.
- **Des référentiels** d'émetteurs (Cour des comptes, DGFiP…) et de collections, quand un second émetteur entre.
- **D'autres entités reconnues dans le texte**, avec un identifiant commun d'un document à l'autre : institutions (`org:`), dispositifs (`dispositif:`, alignés sur Service après-vote), lois (`loi:`). Une mention sûre (motif exact) se distinguerait d'une mention devinée par un modèle. Aujourd'hui, seules les références juridiques des fiches ont une `entite`.
- **Les identifiants Légifrance** : ils demandent l'API Légifrance (PISTE), avec inscription.
- **Les citations entre documents** : un rapport qui en cite un autre (« l'annexe Voies et moyens tome II »), une loi votée et son évaluation.
- **Les recettes par impôt** du VM tome I, en série, pour compléter la page de chaque impôt : ses tableaux ne donnent pas encore d'enregistrements.

## Séries

- Les chiffres cités dans le texte (« 93,4 Md€ en 2017 »), avec leur bloc.
- Un contrôle `somme-mission`, comme `somme-impot`, par la mission de chaque fiche.
- Le tableau du PLF 2009 qui répartit le coût et le nombre de mesures selon leur origine (existantes, créées, proposées, modifiées), imprimé une seule fois : non repris.

## Questions

- **Taille du dépôt.** Toute la sortie est versionnée. À environ 45 000 pages, quelques centaines de Mo de texte : à surveiller.
