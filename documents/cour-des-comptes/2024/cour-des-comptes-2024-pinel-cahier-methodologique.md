---
id: cour-des-comptes-2024-pinel-cahier-methodologique
titre: 'L''aide fiscale à l''investissement locatif Pinel : cahier méthodologique'
sous_titre: Rapport public thématique, Cour des comptes
emetteur: cour-des-comptes
millesime: 2024
type: rapport-evaluation
date_publication: null
langue: fr
relations:
- partie-de: cour-des-comptes-2024-pinel
source:
  sha256: 05785ac1bbf954f2b76c3fe21af74310cad16eb65faf278f0fdb8fd322edf4a2
  octets: 1831292
  pages: 37
reutilisation:
  regime: information-publique
  licence: etalab-2.0
errata: []
---

<!-- p. 1 -->

### ENTITÉS ET POLITIQUES PUBLIQUES

# L’AIDE FISCALE À L’INVESTISSEMENT LOCATIF PINEL

# Cahier méthodologique

#### Rapport public thématique

#### Évaluation de politique publique

#### Septembre 2024

•

<!-- p. 3 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

# Sommaire

<!-- sommaire -->
- Chapitre I Méthodologie de traitement des bases de données — p. 5
- I - Présentation des bases de données — p. 5
  - A - La base de données issue de la déclaration 2044-EB de la DGFiP — p. 5
  - B - La base POTE de la DGFiP — p. 7
- II - Exploitation des bases de données pour déterminer le profil des investisseurs et des locataires de « logements Pinel » — p. 7
  - A - Récupération des identifiants des locataires et des propriétaires — p. 8
  - B - Analyse des profils des propriétaires et locataires de « logements Pinel » — p. 12
- III - Exploitation des bases de données pour déterminer le nombre de constructions et de rénovations de « logements Pinel » — p. 13
  - A - L’identification précise des logements — p. 13
  - B - L’estimation du nombre de logements du dispositif Pinel — p. 15
- IV - Exploitation des bases de données pour déterminer le loyer moyen des « logements Pinel » et le respect des plafonds — p. 20
  - A - Le délicat calcul des loyers au m² — p. 20
  - B - Comparaison des loyers au m² avec les plafonds de loyer Pinel — p. 21
  - C - Comparaison avec les parcs privés et sociaux — p. 22
- V - Description de l’interface utilisateurs — p. 23
- Chapitre II Résultats de l’enquête réalisée auprès des propriétaires de « logements Pinel » — p. 27
- Chapitre III Résultats de l’enquête réalisée auprès des locataires de « logements Pinel » — p. 33
<!-- /sommaire -->

•

<!-- p. 5 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

# Chapitre I

# Méthodologie de traitement des bases

# de données

L’analyse du dispositif Pinel a principalement été réalisée à partir de l’exploitation de bases de données fiscales.

## I - Présentation des bases de données

### A - La base de données issue de la déclaration 2044-EB de la DGFiP

La DGFiP produit annuellement un fichier issu des déclarations dématérialisées « Formulaire 2044-EB : Engagement de location ».

Pour bénéficier de la réduction d'impôts grâce aux investissements locatifs, les propriétaires doivent remplir l'imprimé 2044-EB, engagement de location, qui les lie à cet investissement pendant une durée limitée et qui est fonction du dispositif choisi. Ce formulaire est à remplir l'année au titre de laquelle ils demandent, pour la première fois, le bénéfice de cette réduction d'impôt. Ils doivent également remplir l'imprimé 2042-RICI avec le montant de l'investissement locatif. La Cour s’est concentrée sur les déclarations 2044-EB qui collectaient déjà le montant de l’investissement locatif.

Au vu du délai de deux années entre la déclaration et la constitution de la base associée au millésime, la Cour a pu obtenir, fin octobre 2022, la déclaration incluant le millésime 2020. La Cour s’est donc appuyée sur une base agrégeant les millésimes antérieurs à 2020.

<!-- p. 6 -->
<!-- entete-page: 6 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

##### Tableau n° 1 : nombre de déclarations par millésime (2044-EB)

<!-- tableau id=p006-t198 pages=6 -->
Tableau n° 1 : nombre de déclarations par millésime (2044-EB)

| Millésime de déclaration | Nombre de ligne au total (tout dispositif confondu) | Nombre de lignes identifiées comme correspondant à une déclaration Pinel |
| --- | --- | --- |
| 2006 | 12 330 | 0 |
| 2007 | 18 351 | 0 |
| 2008 | 19 074 | 0 |
| 2009 | 20 565 | 0 |
| 2010 | 25 421 | 0 |
| 2011 | 32 604 | 0 |
| 2012 | 35 272 | 0 |
| 2013 | 61 805 | 0 |
| 2014 | 35 131 | 3 669 |
| 2015 | 39 605 | 20 064 |
| 2016 | 48 260 | 39 095 |
| 2017 | 59 205 | 52 627 |
| 2018 | 60 759 | 54 070 |
| 2019 | 46 441 | 41 934 |
| 2020 | 37 526 | 32 473 |
<!-- /tableau -->

Source : Cour des comptes d’après les bases de données de la DGFiP

Cette base permet de recueillir chaque année plusieurs dizaines de milliers de déclarations individuelles, réparties en 131 variables, comprenant diverses informations concernant :

- le dispositif fiscal (Duflot, Pinel, Scellier, Robien, Denormandie, etc.) ;

- le logement (surface, loyer, prix d’achat, date d’achat et de construction, modalité d’acquisition, location directe ou indirecte) ;

- le propriétaire (identifiant fiscal, adresse en champ libre, nom, raison sociale) ;

- le locataire (date d’entrée dans le bien, nom en champ libre).

L’analyse de cette base a permis de recueillir des données permettant de géolocaliser les « logements Pinel » et leurs propriétaires, d’observer les dynamiques de construction et d’identifier fiscalement les propriétaires et les locataires. Cependant, la base de données ne regroupe pas l’ensemble des déclarations de « logements Pinel », puisque certaines d’entre elles, notamment en début de dispositif, n’ont pas été numérisées.

<!-- p. 7 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 7 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

La DGFiP n’a pas été en mesure de communiquer à la Cour le volume de déclarations concernées. Par ailleurs, les déclarations de 2021 et 2022 n’ont pas été fournies par la DGFiP.

### B - La base POTE de la DGFiP

La Cour s’est également appuyée sur l’ensemble des déclarations de revenus (formulaire 2042), communément appelées « fichier POTE », effectuées au cours de la période sous revue. Le traitement de ce fichier a permis d’extraire de multiples informations sur la composition du foyer fiscal, sur les revenus fiscaux du foyer ainsi que sur les divers niveaux de défiscalisation liés au dispositif Pinel (pour les propriétaires).

## II - Exploitation des bases de données pour déterminer le profil des investisseurs et des locataires de « logements Pinel »

Deux bases de données de la DGFiP ont été utilisées pour déterminer le profil des investisseurs et des locataires de « logements Pinel » :

- les données de déclaration des revenus fonciers (formulaire 2044) et plus précisément une de ses annexes sur l’engagement de location (formulaire 2044-EB) afin de récupérer les fichiers d’imposition des personnes (FIP) par foyers fiscaux des individus ayant acheté un logement Pinel sur la période d’étude (qui seront par la suite dénommés « propriétaires ») et des individus déclarés comme locataires des « logement Pinel » (dénommés par la suite « locataires ») ;

- la déclaration de revenus (formulaire 2042 - « fichiers POTE ») de laquelle sont extraites de multiples informations sur la composition du foyer fiscal, sur les revenus fiscaux du foyer ainsi que sur les divers niveaux de défiscalisation liés au dispositif Pinel (pour les propriétaires).

Ces deux sources de données ont permis de récupérer uniquement les déclarations de revenus des individus ayant acheté au moins un « logement Pinel » ou ayant été locataire d’un « logement Pinel » au cours de la période sous revue, afin d’étudier les trajectoires de revenus des « individus Pinel ». Il s’est ainsi agi :

- d’identifier les « individus Pinel » (locataires et propriétaires) ;

- de récupérer des adresses précises et utilisables pour ces logements ;

- de récupérer les revenus fiscaux (via les déclarations de revenus

POTE) des locataires et propriétaires Pinel.

<!-- p. 8 -->
<!-- entete-page: 8 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

La Cour a fait le choix de se placer au niveau du foyer fiscal et non au niveau de l’individu pour toute l’étude (rappel : à chaque foyer fiscal est associé un identifiant FIP - fichier d’imposition des personnes ; à chaque individu est associé un numéro d’inscription au fichier de simplification des procédures d’imposition (SPI) ; un FIP est constitué d’un ou deux numéros SPI1). Puisque la Cour s’intéresse aux trajectoires de revenus et qu’elle ne dispose de l’information de revenus qu’au niveau du foyer fiscal (i.e. la répartition des revenus par individu au sein du même foyer fiscal n’est pas connue), il lui a semblé préférable, pour des soucis d’interprétation et de cohérence, de se placer sur cette dimension.

En contrepartie, en cas de changement de composition d’un foyer fiscal (mariage, divorce, veuvage, etc.), la Cour a fait le choix de sortir le foyer fiscal de son champ d’analyse. Il n’est pas possible techniquement de récupérer avec certitude ce qu’il advient de ce foyer fiscal après le changement de composition.

### A - Récupération des identifiants des locataires et des propriétaires

#### 1 - Constitution d’une table de correspondance

Dans un premier temps, la Cour a souhaité récupérer les identifiants des propriétaires et locataires Pinel sur la période donnée (2014-2020).

À partir des déclarations de revenus fonciers (2044-EB), la Cour a pu récupérer les identifiants individuels des propriétaires (qui déclaraient l’achat de leur bien immobilier) : plus précisément, la déclaration est faite au niveau du foyer fiscal (FIP), composé d’un ou deux identifiants individuels (SPI) ; une base est constituée avec l’ensemble des individus déclarant avoir acheté au moins un logement Pinel sur la période.

Sur cette déclaration, les propriétaires doivent renseigner les nom et prénom de leur locataire sur un champ libre : une base composée de ces noms et prénoms a alors été constituée. S’agissant de données déclaratives, leur qualité est relative. La liste de nom/prénom/adresse a ensuite été adressée à la DGFiP, qui a retourné une liste de SPI/FIP correspondant à ces locataires (liste nommée par suite la « boîte noire »). Le nombre de

[^1]: 1 L'application Fichier d'imposition des personnes (FIP) permet la constitution d'une « table de correspondance numéro SPI/numéro FIP », nécessaire à l'interrogation de l'application traitement informatisé de l'impôt sur le revenu, qui fournit les informations disponibles pertinentes relatives à la taxation à l'impôt sur le revenu.

<!-- p. 9 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 9 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

« hits » s’est avéré réduit, tous les locataires n’ayant pas été retrouvés par la DGFiP. Cela a conduit à une sous-population du nombre de véritables « locataires Pinel », nombre qu’il est donc impossible d’estimer.

Un fois ces numéros FIP reçus de la DGFiP, pour chaque individu, la Cour a récupéré les déclarations fiscales pour toutes les années de la période d’étude (2014-2020) afin de retracer les trajectoires de revenus pour les investisseurs Pinel. Il est cependant essentiel que la composition du foyer fiscal reste constante au cours de la période ; un changement de composition du foyer fiscal (d’un individu à deux ou de deux à un) correspondant à des évènements de vie (mariage, PACS, divorce, décès d’un conjoint) s’avère non négligeable en termes de trajectoire de revenus.

En outre, il est techniquement compliqué de travailler avec les fichiers POTE : les fichiers sont lourds et nécessitent donc de diviser, pour chaque année de déclaration, la base POTE en 10 (chiffre arbitraire) via SAS (licence sur une machine virtuelle) puis de charger ces fichiers un par un sur R (ou Python)2 pour les traitements statistiques et économétriques.

#### 2 - La difficile identification des locataires

- Le problème des noms de locataire

La seconde question évaluative retenue par la Cour suppose d’identifier qui sont les locataires des « logements Pinel ». Le nom du locataire (direct ou indirect) est bien un champ de la déclaration, mais il s’agit d’un champ libre, à la qualité et au degré de complétion très variable.

Un grand nombre de lignes de déclaration sont sans nom de locataire (20 % des déclarations Pinel, soit presque 50 000 lignes). Parmi celles-ci, de nombreuses déclarations mentionnent explicitement que le locataire n’a pas encore été trouvé ou que le logement est géré par une agence. D’autres ne précisent pas la raison de la non-complétion.

Pour contourner cette difficulté, la Cour a tenté d’exploiter la base 2044, supposée permettre un suivi des locataires grâce au champ libre « Nom et prénom du locataire », mais elle s’est confrontée à l’impossibilité d’identifier précisément les biens Pinel identifiés dans la base 2044-EB :

- le dispositif Pinel n’est pas identifié parmi les dispositifs proposés ;

- les nom et prénom du locataire ne sont pas systématiquement remplis ;

[^2]: 2 Langages de programmation informatique utilisés, pour le premier, notamment pour l’analyse statistique et de données, et pour le second, pour la conception d’applications ou de sites web.

<!-- p. 10 -->
<!-- entete-page: 10 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

- il est possible d’avoir plusieurs locaux dans un même immeuble et de ne déclarer qu’un nom de locataire ;

- il était impossible d’être certain d’avoir identifié le bon « logement Pinel ».

Cette piste a donc été abandonnée pour se concentrer sur les 80 % de lignes de la 2044-EB où semble avoir été renseigné un nom de locataire. Le nom du locataire était nécessaire pour obtenir par rapprochement son identifiant fiscal, et ainsi l’identifier précisément.

- Le problème des déménagements

La DGFiP a la possibilité de retourner un numéro fiscal à partir d’un nom et d’une adresse en se fondant sur l’ensemble des adresses fiscales (IR, IFI, THP / E / S, TF, TLV, THLV) et de correspondances connues à la date de l'interrogation. Par exemple, pour l’impôt sur le revenu (IR), l'adresse fiscale était celle connue au 1er janvier 2022 et l'adresse de correspondance était soit identique à l'adresse fiscale soit la dernière adresse déclarée par l'usager, en cas de déménagement après le 1er janvier 2022.

Si le locataire recherché a changé d’adresse (quand bien même il en aurait informé l’administration fiscale), il ne sera pas retrouvé par cet appariement. Seul un échantillon de locataires Pinel habitant encore dans leur logement au moment de leur dernier échange avec l’administration est donc obtenu. Si ce n’est pas trop problématique pour les déclarations de 2020, ça l’est davantage pour 2014. En effet, la question se pose de savoir s’ils sont bien restés huit ans dans leur appartement.

- Le problème des noms multiples

Au vu de la volumétrie, la Cour a choisi un traitement générique des champs de noms. Un premier problème relevait des collocations ou déclarations de multiples locataires successifs dans un même champ (faute de l’existence d’un autre champ adapté à ces informations). La Cour a fait le choix de ne pas les exclure. Il n’y a aucune standardisation du format des noms de collocation et la déclaration n’envisage pas ce cas, en demandant seulement le « Nom du locataire ». Or, la Cour a observé un grand nombre de collocations, de couples et de familles déclarées (parfois même jusqu’au détail des prénoms des enfants).

Ainsi, d’une base initiale de 194 689 lignes comprenant des noms de locataires renseignés, la Cour a obtenu 209 666 lignes après découpage des collocations. Ce découpage est de qualité limitée en raison de la faible standardisation du champ (utilisation par exemple de « / », « et », « , », « - »).

<!-- p. 11 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 11 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

- Le problème des noms ne respectant pas la structure « NOM + PRENOM »

Une fois le découpage des collocations (et familles) effectué, il a fallu préparer une colonne « NOM » et une colonne « PRENOM ».

Puisqu’il était impossible de savoir si le propriétaire avait déclaré le prénom ou le nom en premier, la Cour a constitué deux bases de données, fournies à la DGFiP : l’une prenant le premier mot comme prénom, puis la suite comme nom de famille ; et l’autre prenant le premier mot comme nom de famille, et la suite comme prénom.

Sur une telle volumétrie, il a été nécessaire de faire un traitement générique, qui gomme certaines particularités et conduit à voir certains locataires échapper à l’analyse de la Cour.

#### 3 - L’appariement par la DGFiP

La DGFiP s’est elle-même chargée de cet appariement à partir de différentes informations sur le locataire (le code du département, de la voie, de la commune, le nom, le prénom). Une dernière difficulté a été soulevée concernant les données de géolocalisation, bien standardisées pour les adresses dans l’hexagone mais comprenant de nombreuses erreurs pour les logements en outre-mer.

La Cour a fourni les deux bases de données constituées, comprenant chacune 209 666 lignes (prénoms et noms inversés) à la DGFiP, qui a rendu un identifiant fiscal pour 39,4 % des cas (soit 82 679 lignes seulement), résultat néanmoins satisfaisant au vu de la faible qualité des données initiales. Il a cependant été impossible de vérifier la qualité de cet appariement.

La Cour a obtenu une cohorte de 82 679 locataires identifiés fiscalement, dont elle a pu étudier les caractéristiques fiscales sur la base POTE.

Rapporté à la base initiale des 243 931 déclarations Pinel, cela représente 77 478 lignes de déclarations pour lesquelles elle a été en capacité de trouver l’identifiant fiscal d’au moins un locataire du logement, soit 31,8 %. Parmi celles-ci, seules 702 lignes correspondent à un logement en outre-mer et 76 776 dans l’hexagone (les outre-mer représentent moins de 1 % des adresses trouvées, alors que les logements outre-mer correspondent à 1,6 % des déclarations, soit 3 806 lignes contre 240 125 pour l’hexagone).

<!-- p. 12 -->
<!-- entete-page: 12 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

### B - Analyse des profils des propriétaires et locataires de « logements Pinel »

#### 1 - Le profil des investisseurs (propriétaires) Pinel

La Cour a analysé le profil des investisseurs de « logements Pinel » sur la période : revenus, âges et déciles de revenus imposables par rapport à la population totale (au moment de l’achat).

Le revenu et l’âge sont des informations disponibles directement dans POTE. Retrouver le décile de revenus imposables par rapport à la population totale s’est avéré plus compliqué. Pour chaque année, toutes les lignes de la base POTE ont été récupérées et à chaque individu a été attribué son décile de revenus. Un tri a ensuite été effectué sur les individus identifiés propriétaires de Pinel pour les classer au sein des dix déciles de revenus (cf. graphique n°2 du rapport).

#### 2 - Le respect des plafonds de revenus des locataires

Une fois toutes ces informations sur les trajectoires de revenus des individus Pinel obtenues, les informations individuelles ont été croisées avec les plafonds de ressources pour un locataire via l’adresse du logement. Ainsi, pour chaque adresse (précise) obtenue, une zone (A, Abis, B1, B2 et C) a été associée, selon les revenus fiscaux de référence et la composition du couple (personne seule, couple, personne ou couple avec un enfant, personne ou couple avec deux enfants, etc.). Ces plafonds de ressources ont été difficiles à retrouver précisément par année : sauf erreur, il n’existe pas de données publiques qui recensent l’évolution de ces barèmes au cours de la période sous revue. Ces plafonds ont été récupérés « à la main » via des sites non gouvernementaux.

Ainsi, pour chaque foyer fiscal de locataires, la Cour a analysé la composition de ce foyer via POTE (« Couple », « Personne seule », « Avec une personne à charge », « Avec deux personnes à charge », etc.) et l’adresse du logement. Elle a alors pu vérifier si les barèmes de ressources ont été respectés et comparer l’écart entre les revenus fiscaux de référence du foyer et le barème de la zone (96,83 % des individus respectent les barèmes de revenus).

<!-- p. 13 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 13 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

##### Graphique n° 1 : distribution des écarts au plafond des ressources Pinel (en €)

Source : Cour des comptes d’après les bases de données de la DGFiP

## III - Exploitation des bases de données pour déterminer le nombre de constructions et de rénovations de « logements Pinel »

### A - L’identification précise des logements

Le premier enjeu était d’identifier géographiquement les logements déclarés. Si le champ d’adresse du bien Pinel était globalement de bonne qualité (avec un code de département, de la voie, de la commune bien remplis), car probablement reconnu automatiquement par le formulaire, la Cour n’observe pas la même qualité pour les adresses en outre-mer.

La Cour part donc du postulat que la plupart de ces adresses n’ont pas été reconnues automatiquement, ce qui a donné lieu à un champ libre. Cela implique diverses erreurs. Par exemple, au lieu du code Insee de commune, est souvent rempli le code postal (qui correspond à plusieurs villes et complique l’identification précise du logement), ainsi que de nombreuses erreurs et confusions. La Cour constate également de nombreuses fautes d’orthographe, mais aussi des confusions entre quartier et commune (Friar's Bay au lieu de Saint-Martin). Elle observe également des erreurs sur les adresses et un code de voie plus fréquemment non rempli (98 % des codes de rue remplis dans l’hexagone, contre 92 % pour les outre-mer). Cela complique l’identification précise des logements en outre-mer.

<!-- p. 14 -->
<!-- entete-page: 14 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

Les experts de la Cour ont retraité le plus de lignes possibles mais les données pour l’outre-mer, même retraitées, doivent être traitées avec précaution.

La Cour a ensuite mené une opération de standardisation des adresses des propriétaires (champs libres) et des locataires, via l’Application programming interface (API)3 du site Base Adresse Nationale. En face d’une adresse, l’API propose plusieurs adresses standardisées, avec un score de fiabilité et le niveau de précision (précision au niveau du numéro de l’immeuble « housenumber », ou bien seulement de la rue « street », de la commune, etc.).

Les adresses ont ensuite été classées selon leur fiabilité de restitution, permettant de les représenter par la suite sur une carte à la granularité fine. Pour cela, trois conditions se sont avérées nécessaires :

- un score de fiabilité supérieur strictement à 50 % ;

- un résultat au niveau de précision maximal (housenumber) ;

- un code commune du logement identique à celui déclaré.

##### Tableau n° 2 : nombre d’adresses certifiées pour les « logements Pinel »

<!-- tableau id=p014-t455 pages=14 -->
Tableau n° 2 : nombre d’adresses certifiées pour les « logements Pinel »

|  | Nombre de lignes | Pourcentage |
| --- | --- | --- |
| Adresses certifiées | 191 442 | 78,48 % |
| dont outre-mer | 2 161 | 56,78 % |
| dont hexagone | 189 281 | 78,82 % |
| Adresses non certifiées | 52 489 | 21,52 % |
| dont outre-mer | 1 645 | 43,22 % |
| dont hexagone | 50 844 | 21,17 % |
| Total | 243 931 | 100,00 % |
<!-- /tableau -->

Source : Cour des comptes d’après les bases de données de la DGFiP

La distinction outre-mer/hexagone confirme la différence de qualité des déclarations d’adresse. Tandis que 78,82 % des logements dans l’hexagone ont une adresse fiable, ce taux n’est que de 56,78 % pour les logements situés outre-mer.

[^3]: 3 Interface de programmation permettant à deux applications de communiquer entre elles.

<!-- p. 15 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 15 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

Un même travail a été effectué sur les adresses des propriétaires. La localisation exacte du logement du propriétaire n’intéressait pas en soit la Cour, mais elle a permis de calculer la distance entre ces logements et les investissements Pinel.

##### Tableau n° 3 : nombre de lignes correspondant à des adresses certifiées pour les logements des propriétaires

<!-- tableau id=p015-t275 pages=15 -->
Tableau n° 3 : nombre de lignes correspondant à des adresses certifiées pour les logements des propriétaires

|  | Nombre de lignes | Pourcentage |
| --- | --- | --- |
| Adresses certifiées | 205 337 | 84,18 % |
| dont outre-mer | 2 821 | 59,45 % |
| dont hexagone | 202 516 | 84,67 % |
| Adresses non certifiées | 38 594 | 15,82 % |
| dont outre-mer | 1 924 | 40,55 % |
| dont hexagone | 36 670 | 15,33 % |
| Total | 243 931 | 100,00 % |
<!-- /tableau -->

Source : Cour des comptes d’après les bases de données de la DGFiP

### B - L’estimation du nombre de logements du dispositif Pinel

#### 1 - Une première difficulté : les déclarations non éligibles

Pour savoir si le dispositif permet bien d’atteindre les objectifs en termes de construction de logement, il importe d’identifier le nombre d’exact de logements correspondant au dispositif Pinel.

Il importe de souligner que les 243 931 lignes de déclarations n’impliquent pas l’existence de 243 931 logements du dispositif Pinel.

Premièrement, au vu de la faible qualité de remplissage pour un grand nombre de déclarations et de la non-éligibilité manifeste de certains logements au dispositif, il est clair qu’une partie des 243 931 déclarations n’a pas pu donner lieu à l’avantage fiscal associé au dispositif. Sont traitées ici des données déclaratives n’ayant pas fait l’objet de tri (d’éligibilité) ou de correction (en cas d’erreur de remplissage identifié).

De plus, il n’a pas été identifié une correspondance toujours exacte entre les montants et logements déclarés sur la 2044-EB et sur la déclaration d’impôt (POTE).

<!-- p. 16 -->
<!-- entete-page: 16 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

#### 2 - Une seconde difficulté : le cas des sociétés civiles immobilières

En parcourant les données, la Cour a identifié des déclarations correspondant à des sociétés civiles immobilières (ou SCI), c’est-à-dire des parts de logement. Un même appartement peut ainsi donner lieu à de multiples déclarations (et déductions fiscales via le dispositif Pinel)4.

Un champ de la déclaration concerne le nom du propriétaire ou sa raison sociale, et c’est là qu’un certain nombre de déclarants a déclaré la raison sociale de sa SCI. En filtrant, entre autres, sur les mots « SCI », « Société civile immobilière », « Société familiale », « Indivision », et « SCPI », la Cour a identifié 9 485 déclarations.

On peut alors désigner 10 000 comme minorant du nombre de déclarations correspondant à des parts de logement, soit 4 % des déclarations. Ne sera ici évoqué que le terme de minorant car il se peut que de nombreux propriétaires n’aient pas inscrit ces mots précis dans le champ de la raison sociale ou aient simplement noté leur nom et non celui de la SCI.

De plus, lorsqu’on observe la distribution des prix d’achat, un pic se détache sur des petits montants, en particulier entre 1 000 et 2 500 €. En particulier, 10 % des déclarations correspondent à un prix d’achat inférieur à 40 000 € :

- il se peut que l’on retrouve dans ces données de nombreuses déclarations correspondant en fait à des SCI ;

- une autre possibilité serait une confusion de la case prix d’achat avec la case loyer. Une comparaison plus approfondie de ces champs permet d’éloigner cette hypothèse5 ;

- enfin, il peut s’agir d’erreurs déclaratives : oubli d’un zéro, qui fait passer un prix d’achat de 200 000 € à 20 000 €.

[^4]: 4 « La réduction d’impôt (dispositifs « Duflot » et « Pinel ») s’applique également aux contribuables qui acquièrent du 1er janvier 2013 au 31 décembre 2021 des parts de sociétés civiles de placement immobilier (SCPI) réalisant les mêmes investissements. » BOI-IR-RICI-360. 5 À part dans un cas totalement aberrant où le loyer est à 5,7 M€ mensuels, et le prix d’achat à 19 181 €. Pour le reste, seules 15 lignes dépassent les 5 000 € de loyer mensuel, sans atteindre un prix classique d’achat immobilier (maximum 62 000 €).

<!-- p. 17 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 17 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

##### Graphique n° 2 : distribution des prix d’achat déclarés (2014-2020)

Source : Cour des comptes d’après les bases de données de la DGFiP

##### Graphique n° 3 : distribution des prix d’achat déclarés, avec un zoom sur les petits prix (2014-2020)

Source : Cour des comptes d’après les bases de données de la DGFiP

<!-- p. 18 -->
<!-- entete-page: 18 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

Une façon de vérifier la première hypothèse est de s’intéresser aux distributions des prix logements identifié de façon certaine comme des SCI. On en profite également pour étudier comment se répartissent deux autres variables très importantes pour identifier les SCI : les loyers et des surfaces.

##### Graphique n° 4 : distribution comparée des prix d’achat entre les lignes identifiées comme SCI et les autres (2014-2020)

Source : Cour des comptes d’après les bases de données de la DGFiP

##### Graphique n° 5 : distribution comparée des loyers entre les lignes identifiées comme SCI et les autres (2014-2020)

Source : Cour des comptes d’après les bases de données de la DGFiP

<!-- p. 19 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 19 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

##### Graphique n° 6 : distribution comparée des surfaces entre les lignes identifiées comme SCI et les autres (2014-2020)

Source : Cour des comptes d’après les bases de données de la DGFiP

Comme le montrent ces graphiques, la distribution des logements correspondant à des SCI ne diffèrent pas sensiblement des autres logements :

- la présence des logements identifiés comme SCI dans les grands loyers, prix d’achat et de loyers peut s’expliquer par le fait que les propriétaires des SCI déclarent le prix total du bien et non simplement leur tantième ;

- la présence des logements non identifiés comme SCI dans les petits loyers, prix d’achat et de loyer peut s’expliquer par le fait qu’il s’agit en réalité de part de SCI non identifiées, ou bien purement d’erreurs déclaratives (oublis de zéros).

En définitive, il n’est alors pas possible de préciser le nombre de SCI avec ces données. Nous nous contenterons du minorant à 10 000 SCI.

#### 3 - L’estimation du nombre de « logements Pinel »

L’uniformisation des adresses via la Base Adresse Nationale permet de compter le nombre d’adresses distinctes. Si l’on suppose qu’à chaque adresse, il ne peut y avoir qu’un unique logement du dispositif Pinel, on obtient un minorant du nombre de logements Pinel à 42 5226, tandis que le majorant correspond au nombre de déclarations (243 931).

[^6]: 6 Comptage des adresses vérifiées uniques. Notons cependant que rien ne nous permet d’affirmer que ces logements ont effectivement bien donné lieu à un avantage fiscal.

<!-- p. 20 -->
<!-- entete-page: 20 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

Cependant, l’hypothèse d’un unique « logement Pinel » par adresse est réfutée puisque la Cour a observé des immeubles presque entièrement dédiés au dispositif. En moyenne, il existe 4,5 déclarations associées à chaque adresse vérifiée7.

En conclusion, il est impossible d’estimer le nombre de logement acquis ou rénovés grâce au dispositif fiscal Pinel avec la déclaration 2044-EB. Il convient de retenir qu’environ 40 000 adresses distinctes contiennent des « logements Pinel » et 10 000 logements correspondent à des SCI.

## IV - Exploitation des bases de données pour déterminer le loyer moyen des « logements Pinel »

## et le respect des plafonds

### A - Le délicat calcul des loyers au m²

Pour calculer le loyer au m², il faut que les champs du loyer mensuel hors charges et de la surface du logement soient renseignés. Il a donc fallu supprimer, en premier lieu, les lignes où il manquait l’une ou l’autre information. Cela représente 54 194 lignes.

De plus, les graphiques 17 et 18 mettent en évidence la présence de valeurs extrêmes (aussi appelées outliers) présentes autant sur les très petites valeurs (par exemple, un logement ou un loyer à quelques euros, une surface de quelques m²) que sur de très grandes (les plus grandes ont été filtrées sur ces graphiques, car elles réduisent la lisibilité du graphique)8.

Il ne fait aucun doute que certains outliers relèvent d’erreurs. Des loyers mensuels à plusieurs dizaines de milliers d’euros (ou plusieurs millions) sont tout simplement impossibles dans le cadre de ce dispositif. Un travail de retraitement des outliers a donc été effectué, pour éviter de se retrouver avec un calcul de loyer au m² totalement démesuré, à cause d’erreurs déclaratives.

[^7]: 7 Médiane à 1 (ce qui veut dire que l’on a un unique logement par adresse dans la moitié des cas), quantile 75% à 5 et quantile 90% à 12 (c’est-à-dire que 10% des adresses vérifiées ont été renseignées dans au moins 12 déclarations différentes). Le maximal est de 200 déclarations à une même adresse. 8 À titre d’exemple : max (loyer) = 5 700 000 € / mois, max (prix d’achat) = 4 055 253 €, max (surface) = 999 m².

<!-- p. 21 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 21 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

Ainsi, différents critères ont été appliqués, menant à l’exclusion d’un certain nombre de lignes :

##### Tableau n° 4 : critères d’exclusion des valeurs extrêmes, appliqué pour le calcul des loyers mensuel au m² pour les logements Pinel

<!-- tableau id=p021-t246 pages=21 -->
Tableau n° 4 : critères d’exclusion des valeurs extrêmes, appliqué pour le calcul des loyers mensuel au m² pour les logements Pinel

| Critère d’exclusion de la ligne (soupçons d’erreur ou de part de logement) | Nombre de lignes exclues |
| --- | --- |
| Loyer ou surface manquants | 54 194 |
| Loyer HC mensuel < 200 € et > 2 000 € | \+ 645 |
| Surface < 15 m² et > 150 m² | \+ 256 |
| Loyer au m² > 40 € / m² | \+ 13 |
| Les 4 critères cumulés | 55 108 (23 % des déclarations) |
<!-- /tableau -->

Source : Cour des comptes d’après les bases de données de la DGFiP

Un doute persistait sur la qualité des déclarations correspondant à des SCI. En effet, la déclaration ne précise pas s’il faut renseigner la part du loyer perçu ou le loyer total (idem pour la surface). Cependant, les lignes correspondant aux SCI clairement identifiées n’étaient pas trop surreprésentées dans les loyers au m² les plus élevés ou les plus faibles9, ce qui va dans le sens d’une certaine uniformité de remplissage (si la part de loyer a été renseignée, la surface a également été renseignée en tant que part, ce qui ne fausse pas les résultats. Il a donc été décidé de les conserver.

### B - Comparaison des loyers au m² avec les plafonds de loyer Pinel

Pour les lignes restantes (188 823 déclarations), la Cour a comparé les loyers au m² au plafond du dispositif Pinel. Les calculs du plafond de loyer mensuel au m² pour les logements du dispositif Pinel sont issus du site du Service Public10. Pour 417 lignes (qui manquaient d’information sur la zone), la Cour n’a pas pu calculer le plafond. Elle observe des dépassements de plafond pour 25 032 déclarations, soit 13 % des déclarations considérées.

𝑠𝑢𝑟𝑓𝑎𝑐𝑒 𝑙𝑜𝑔𝑒𝑚𝑒𝑛𝑡 ).

[^9]: 9 Les SCI correspondent à 7 248 lignes sur les 188 823 restantes (3,8 %). Or, seules cinq déclarations associées de façon certaine à des SCI sont dans les 100 loyers les plus élevés, soit 5 % (37 dans les 1 000 les plus élevés, soit 3,7 %) et 14 dans les 100 loyers les plus faibles, soit 14 % (87 dans les 1 000 les plus faibles, soit 8,7 %). 10 Calcul : 𝑐𝑜𝑒𝑓𝑓𝑖𝑐𝑖𝑒𝑛𝑡 𝑑𝑒 𝑙𝑎 𝑧𝑜𝑛𝑒 𝑑𝑢 𝑙𝑜𝑔𝑒𝑚𝑒𝑛𝑡∗(0,7 + 19

<!-- p. 22 -->
<!-- entete-page: 22 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

Cependant, il s’agit seulement du loyer déclaré au moment de l’engagement locatif. La Cour ne dispose d’aucun moyen de vérifier le montant réel du loyer appliqué, ni de la possibilité de vérifier la continuité du respect du plafond pour les années suivantes.

### C - Comparaison avec les parcs privés et sociaux

#### 1 - Les bases de données utilisées

Les logements du dispositif Pinel ont vocation à être des logements plus accessibles, et sont soumis à des plafonds de loyers plus stricts que le parc privé. Un premier enjeu était par conséquent de vérifier si les logements du dispositif Pinel respectent bien les plafonds de loyer qui leur sont applicables.

Le second enjeu était de positionner les logements du dispositif Pinel par rapport au parc privé et au parc social. Pour la comparaison, les données ont été collectées sur :

- l’Observatoire des Territoires pour le parc privé (« Loyer d’annonce par m² charges comprises pour un appartement type du parc privé locatif, 2022 » au niveau de la commune), et le nombre de logements par commune en 2018 ;

- le répertoire des logements locatifs des bailleurs sociaux (RPLS) du site des Statistiques développement durable pour le parc social. L'ensemble des statistiques sont calculées sur le champ du parc locatif social, c’est-à-dire les logements locatifs des bailleurs sociaux hors logement non conventionnés appartenant à une société d’économie mixte. La valeur du « Loyer moyen parc récent » par commune a été retenue.

#### 2 - La comparaison

La Cour est ici repartie des calculs de loyer au m² calculés pour la partie précédente, en gardant les mêmes filtres. Par commune puis par EPCI, elle a calculé la différence avec les parcs sociaux et privés, consciente néanmoins des limites d’une telle comparaison. En effet, la principale contrainte relève d’une comparabilité limitée entre un parc privé en 2022 et des « logements Pinel » dont la profondeur de données est comprise entre 2014 et 2020. Une autre limite relève de la difficulté de comparer des chiffres dont la méthodologie de calcul diffère. Enfin, une dernière limite tient du caractère déclaratif des déclarations Pinel, ce qui peut donner lieu à des erreurs qui font varier la moyenne à la hausse ou à la baisse. Pour cela, la Cour encourage à ne considérer que les communes ou les EPCI comprenant au moins cinq déclarations.

<!-- p. 23 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 23 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

## V - Description de l’interface utilisateurs

Pour permettre une analyse simplifiée des principales variables d’intérêt de l’équipe de contrôle, a été mise en place une interface utilisateur sous forme d’application R-Shiny.

##### Carte n° 1 : interface utilisateur de l’application « Pinel_explore »

Source : Cour des comptes

<!-- p. 24 -->
<!-- entete-page: 24 COUR DES COMPTES -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

Cette application permet à l’utilisateur de naviguer à différentes échelles pour localiser géographiquement les logements déclarés sur la déclaration 2044-EB. Les échelles disponibles sont : région, département, EPCI, commune.

À chaque échelle, plusieurs indicateurs clés et statistiques sont calculés : le nombre de déclarations énonçant l’existence d’un logement du dispositif Pinel (au total et par zone), pourcentage de logement neuf11, prix d’achat (moyen, médian, et le nombre de lignes déclarants un prix d’achat supérieur au plafond de défiscalisation de 300 000 €), surface (moyenne, médiane).

À chaque échelle, sont également calculées des statistiques du niveau antérieur en guise de comparaison (ex : 300 déclarations dans l’EPCI, soit 60 % du département).

À partir de l’EPCI et de la commune, est également calculé le pourcentage d’adresses certifiées et sont mises en évidence les adresses où beaucoup de logements ont été déclarés (avec l’indicateur « nombre d’adresses avec plus de cinq logements déclarés »).

À l’échelle de la commune, il est possible de parcourir les logements à l’échelle du quartier. Seules les adresses certifiées sont alors représentées. Cliquer sur un logement donne les informations sur celui-ci (adresse exacte, surface, prix d’achat, millésime de déclaration, année d’achat, modalité d’acquisition, loyer pratiqué).

réhabilitation ou local acquis inachevé, (3) logement que le propriétaire fait construire, (4) local affecté à un autre usage que l’habitation que le propriétaire transforme en logement (5) logement issu de la transformation d’un local affecté à un usage autre que l’habitation qui entre dans le champ de la TVA (6) logement issu de la transformation d’un local affecté à un usage autre que l’habitation qui n’entre pas dans le champ de la TVA (7) logement acquis réhabilité (8) logement qui a fait l’objet de travaux concourant à la production ou à la livraison d’un immeuble neuf au sens de la TVA (9) logement qui fait l’objet de travaux concourant à la production ou à la

livraison d’un immeuble neuf au sens de la TVA Ont ici été considérés comme neufs les logements correspondant aux modalités (1), (2) et (3).

[^11]: 11 Il existe neuf modalités d’acquisition des logements du dispositif Pinel : (1) logement acquis neuf, (2) logement acquis en l’état futur d’achèvement, logement acquis en vue de sa

<!-- p. 25 -->
<!-- entete-page: MÉTHODOLOGIE DE TRAITEMENT DES BASES DE DONNÉES 25 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

##### Carte n° 2 : interface utilisateur de l’application « Pinel_explore », zoom sur Bordeaux

Source : Cour des comptes

Cet outil a permis de détecter des adresses regroupant un très grand nombre de déclarations. Il a alors été observé des adresses associées à des dizaines, voire des centaines de déclarations (200 déclarations à une même adresse à Marseille par exemple)12. Il se peut que certaines correspondent à des SCI.

Cette interface a été réalisée au profit de l’équipe de contrôle. Pour des raisons de respect du secret statistique, son accès a été strictement limité et conditionné à une connexion par mot de passe.

[^12]: 12 8 adresses comptaient plus de 100 déclarations ; 133 adresses entre 50 et 99 déclarations ; et de façon générale, 5 752 adresses citées dans plus de 10 déclarations.

<!-- p. 27 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

# Chapitre II

# Résultats de l’enquête réalisée

# auprès des propriétaires

# de « logements Pinel »

La Cour des comptes a conduit une enquête auprès des propriétaires de « logements Pinel ». Un questionnaire comportant 24 questions a été transmis par l’intermédiaire de l’association EDC et du réseau Citya à 19 354 de leurs adhérents, investisseurs Pinel. Ouverte du 18 novembre 2022 au 19 avril 2023, l’enquête a recueilli 1 807 réponses. Strictement anonymes, ces réponses n’ont pas fait l’objet de redressement. Les résultats de ce questionnaire sont présentés ci-dessous.

<!-- p. 29 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

RÉSULTATS DE L’ENQUÊTE RÉALISÉE AUPRÈS DES PROPRIÉTAIRES DE « LOGEMENTS PINEL »

29

<!-- p. 31 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

RÉSULTATS DE L’ENQUÊTE RÉALISÉE AUPRÈS DES PROPRIÉTAIRES DE « LOGEMENTS PINEL »

31

<!-- p. 33 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

# Chapitre III

# Résultats de l’enquête réalisée

# auprès des locataires

# de « logements Pinel »

Cette enquête a été réalisée par l’intermédiaire de l’association EDC, du gestionnaire de biens Citya et du réseau de la FNAIM. Le sondage portait principalement sur la connaissance du locataire de « logements Pinel », mais également leur parcours et satisfaction. Il a été préparé par la Cour des comptes, puis adressé directement aux locataires par les organismes précités. À aucun moment la Cour n’a eu accès aux données de contact des locataires. Ouverte du 5 janvier 2023 au 31 mars 2023, l’enquête a été envoyée à 5 000 locataires, dont 2 281 ont répondus. Strictement anonymes, ces réponses n’ont pas nécessité de redressement pour être analysées.

<!-- p. 35 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

RÉSULTATS DE L’ENQUÊTE RÉALISÉE AUPRÈS DES LOCATAIRES DE « LOGEMENTS PINEL »

35

<!-- p. 37 -->
<!-- pied-page: L’aide fiscale à l’investissement locatif Pinel - septembre 2024 Cour des comptes - www.ccomptes.fr - @Courdescomptes -->

RÉSULTATS DE L’ENQUÊTE RÉALISÉE AUPRÈS DES LOCATAIRES DE « LOGEMENTS PINEL »

37
