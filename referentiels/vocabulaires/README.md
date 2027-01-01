# Vocabulaires des tags

Chaque valeur tirée d'un document devient un point qui porte des tags `clé:valeur`. Une série n'est pas stockée :
c'est un filtre sur les tags, par exemple `{impot:impot-sur-le-revenu, grandeur:recette-nette, etape:plf}`. Ce
dossier fixe les clés et leurs valeurs, pour qu'une même chose n'ait qu'un seul nom.

## Trois sortes d'informations sur un point

- **Les tags de sens** disent ce que représente la valeur. Ils sont dans ce dossier. Deux points qui ont les mêmes
  tags de sens sont la même valeur : ils se confirment ou se contredisent.
- **Les tags de rattachement** servent à chercher, mais n'entrent pas dans l'identité du point. Une clé le devient
  quand le point a aussi l'une des clés de son `rattachement-avec` : la mission d'un programme change d'une édition à
  l'autre, mais on veut pouvoir chercher les crédits d'une mission.
- **La provenance** dit d'où vient la valeur : document, tableau, cellule, texte et libellé imprimés, échelle
  imprimée. Elle n'est pas dans ce dossier.

## Un acte ou une estimation

Trois clés disent de quelle valeur il s'agit dans le temps, chacune pour une seule chose :

- `exercice` : l'année dont parle la valeur ;
- `statut` : une prévision, une réalisation ou un objectif ;
- `etape` **ou** (`edition` + `publication`) : qui l'arrête. Un acte du cycle budgétaire (le PLF 2026, la LFI
  2026, l'exécution) arrête une valeur une fois : `etape`. Une estimation se refait d'une édition à l'autre (la
  prévision de l'année en cours, le chiffrage d'une dépense fiscale, une cible, une réalisation d'indicateur) :
  `edition` (le millésime) et `publication` (`plf`, `plr`, `plfss`, `ccss`, `rapport`).

Jamais `etape` avec `edition` ou `publication`, et toujours `edition` et `publication` ensemble. Une prévision ou
un objectif sans `etape` a toujours une `edition` et une `publication`.

## La maquette budgétaire

La **maquette** est le découpage du budget de l'État en missions, programmes et actions. Elle change d'une année à
l'autre : des programmes fusionnent, des actions changent de numéro. Un PAP ou un RAP redonne aussi les crédits de
l'année d'avant, pour comparer, en général dans sa propre maquette. La même loi de finances a alors deux valeurs,
justes toutes les deux :

| Document | Crédits du programme 203, LFI 2008 (AE) | Tags |
| --- | --- | --- |
| RAP 2008 | 469 279 253 € | `etape:lfi exercice:2008` |
| PAP 2009 | 3 298 256 092 € | `etape:lfi exercice:2008 maquette:2009` |

- **Pour suivre une année telle qu'elle a été votée ou exécutée**, prends les points sans `maquette`.
- **Pour comparer deux années qui se suivent**, prends N dans le document de l'année N et N-1 avec `maquette:N`.
  Vérifie les actions : une action supprimée peut manquer dans la colonne N-1, et le total aussi.
- Le PAP et le RAP d'une même année n'ont pas toujours la même maquette, si elle a changé entre le projet et
  l'exécution. Le tag ne les sépare pas : l'écart reste une contradiction dans `etat/`.
- Le tag vient de l'année du document. Il est là même quand rien n'a changé, et n'explique pas un écart :
  redécoupage, correction ou erreur. Aucun contrôle ne compare deux maquettes.

## Un fichier par clé

```yaml
cle: etape
sens: l'étape du cycle budgétaire à laquelle la valeur est arrêtée
absent: valeur hors cycle budgétaire        # ce que veut dire l'absence de la clé
frontieres: ...                             # facultatif : règle de partage avec les clés proches
valeurs:
  lfi:
    nom: Loi de finances initiale           # nom canonique
    alias: ['LFI']                          # facultatif : synonymes, anciens noms, sigles
    implique: {statut: prevision}           # facultatif : ce qui s'en déduit
```

- **Consultation rapide (sans ouvrir les gros YAML)** :
  - `python3 -m outils.vocabulaires --index` liste toutes les clés sur une ligne ;
  - `python3 -m outils.vocabulaires --chercher <terme>` cherche dans tous les `id`, `nom` et `alias` et affiche les `frontieres` des clés trouvées ;
  - `python3 -m outils.vocabulaires --cle <cle>` affiche la fiche complète (`sens`, `absent`, `frontieres`, invariants).

- **Un total s'écrit par l'absence de la clé.** Un point sans `titre` vaut pour tous les titres, sans `action`
  pour tout le programme. Il n'y a pas de valeur `total`. `absent` le dit pour chaque clé.
- **Une clé `ouvert`** ne liste pas ses valeurs, qui viennent d'un code imprimé (programme, ligne de recette). Elle
  donne la `forme` de ses ids.
- **Une `regle`** déduit des tags d'un code : `motif`, `implique`, `pourquoi`. Si elle est `reciproque`, elle vaut
  aussi dans l'autre sens : un point qui porte tous les tags que le code implique reçoit le code.
  Avec `remplace-par`, elle remplace un code renuméroté par son dernier code : le `.tsv` garde le code imprimé.
- **Les alias** listent en texte clair uniquement les vrais synonymes utiles à la recherche (pour éviter de créer
  un doublon) :
  1. un **ancien nom officiel** ou renommage historique (`TICPE`, `TIPP`, `STIF`, `ZRR`, `ACCRE`) ;
  2. un **sigle ou acronyme usuel absent du `nom`** (`IR`, `IS`, `TVA`, `R&D`, `QF`) ;
  3. un **libellé imprimé réellement différent du `nom`** (`Autres régions métropolitaines`, `CAP ou BEP`,
     `Dégrèvements et restitutions`).
  **Ne jamais ajouter d'alias** pour une variante de pluriel/genre/casse/accents, un préfixe générique
  (`Total …`, `Niveau de …`), ou une reformulation quasi identique au `nom` ou à l'`id`.
- **`exclusif-avec`** et **`avec`** déclarent les invariants inter-clés directement sur la clé (vérifiés par `outils/points.py` et `outils/audit_vocabulaire.py`).

## Les ids

- L'id est le slug du nom canonique, sans rien retirer : « Accise sur l'électricité » donne
  `accise-sur-l-electricite`. Clés au singulier.
- Trois exceptions : les sigles officiels (`plf`, `lfi`, `ae`, `cp`), les sigles d'unités (`etpt`), les codes
  d'une nomenclature (`t2`, `p105`, `1101`).
- Le nom canonique est le nom officiel actuel, sans parenthèse d'histoire (« ex-TICPE » va dans `alias`).

## Arbre de décision pour tagger un point

Pour tagger un point sans hésitation, répondre à ces 5 questions dans l'ordre :

1. **Est-ce un indicateur ou sous-indicateur de performance PAP/RAP ?**
   - **Oui** → utiliser `indicateur` (atomique : il porte son propre périmètre, ne jamais le combiner avec
     `grandeur`, `calcul`, `territoire`, `age`, `dispositif`, etc.), plus temps/statut, `unite`, `comparateur`
     et rattachement (`mission`, `programme`, `point-de-vue`).
   - **Non** → choisir la quantité de base dans `grandeur` (sans `moyen`/`moyenne`, sans préfixe `nombre-de-`,
     et sans recoder une part générique).
2. **Y a-t-il une transformation statistique (part, évolution, variation, moyenne, contribution) ?**
   - **Oui** → la porter dans `calcul` (`part`, `evolution*`, `variation`, `moyenne*`, `contribution-evolution-annuelle`).
     Si `calcul:part` et plusieurs axes peuvent sommer à 100 %, ajouter `repartition` avec le **nom exact de la
     clé** qui somme à 100 % (ou `ensemble` pour une colonne « Total = 100 % » partagée).
   - Garde-fous vérifiés en CI : `calcul:part` / `evolution*` imposent `unite:pourcentage` ;
     `contribution-evolution-annuelle` impose `unite:point` ; `calcul:part` est interdit avec une grandeur en
     `part-*` ou `taux-*`.
3. **Quelle est l'`unite` ?**
   - Mesure physique, monétaire ou ratio : `euro`, `pourcentage`, `point`, `ratio`, `heure`, `jour`, `kilometre`, `etpt`…
   - Comptage d'individus (`tues`, `blesses`, `eleves`, `candidats`, `effectifs`…) : `unite:personne`.
   - Comptage polymorphe (`beneficiaires`, `redevables`, `nouveaux-beneficiaires`, `foyers`, `logements`…) : unité
     d'entité (`allocataire`, `adulte`, `foyer`, `menage`, `foyer-fiscal`, `entreprise`, `logement`, `vehicule`,
     `retraite`, `salarie`, `etablissement`, `unite-legale`, `local`, `parcelle`, `succession`).
   - Autres comptages d'objets ou d'événements (`dossiers`, `entrees-en-formation`, `accidents-corporels`,
     `amendes`, `infractions`, `ecoles`, `radars`…) : `unite:nombre`.
4. **Quel est le repère temporel ?**
   - Une année → `exercice` (jamais avec `periode`) ; plusieurs années → `periode`.
   - Un acte du cycle budgétaire → `etape` (jamais avec `edition`/`publication`) + `maquette` si présentation dans
     une autre maquette.
   - Une estimation / cible / série révisée → `edition` + `publication` (toujours ensemble) + `statut`.
5. **Quels axes de périmètre s'appliquent ?**
   - Utiliser en priorité les axes dédiés avant toute clé générique (`sexe`, `age` avec bornes canoniques
     `moins-de-N` et `N-et-plus` uniquement, `diplome`, `categorie-sociale`, `composition-familiale`, `revenu`,
     `quantile` + `base-quantile`, `territoire`, `regime`, `temps-de-travail`, `employeur`, `taille-d-entreprise`,
     `usage-du-logement`, `type-de-logement`, `statut-d-occupation`, `performance-energetique`).

## Choisir ou ajouter un tag (anti-dérive)

Avant d'ajouter une valeur — et plus encore une clé — suivre cet ordre strict :

1. **Combiner plutôt que composer.** Une transformation statistique (part, évolution, variation, moyenne) va dans
   `calcul` (+ `repartition` si plusieurs axes peuvent sommer à 100 %), jamais dans une nouvelle `grandeur`. Un
   filtre démographique ou géographique va dans son axe dédié, jamais recodé dans `grandeur`, `population`,
   `situation` ou `dispositif`.
2. **Vérifier les synonymes.** Si le concept existe déjà sous un autre libellé, ajouter un `alias` à la valeur
   existante plutôt qu'un nouvel id. Ne jamais dupliquer un id dans deux clés différentes.
3. **Frontières entre clés proches :**
   - `grandeur` vs `calcul` : `grandeur` porte la quantité de base (ou un ratio métier à dénominateur externe fixe
     comme `taux-de-recours`, `part-du-pib`) ; `calcul` porte les parts, évolutions, variations et moyennes.
   - `population` vs `situation` vs axes démographiques : `sexe`, `age`, `diplome` (y compris séries du bac),
     `categorie-sociale` (PCS/métiers/statuts d'emploi, jamais de quantiles), `composition-familiale`,
     `revenu` (tranches en euros ou plafonds Anah) et `quantile` + `base-quantile` (déciles, quintiles, centiles,
     top/bottom X %) portent la démographie ; `population` porte le public cible (éligibilité, recours, santé,
     C2S, AME, statut juridique) ; `situation` porte la modalité du droit ou du parcours (jamais les
     caractéristiques d'un logement ou d'un produit).
   - `usage-du-logement` vs `type-de-logement` vs `statut-d-occupation` : `usage-du-logement` dit l'usage
     (`residence-principale`, `residence-secondaire`, `logement-vacant`) ; `type-de-logement` dit la forme
     (`appartement`, `maison`, `hors-locaux-d-hebergement-collectif`) ; `statut-d-occupation` dit le rapport au
     logement (propriétaire / locataire).
   - `administration` vs `affectation` vs `financeur` : `administration` dit qui porte la recette ou la dépense
     dans les comptes publics ; `affectation` dit l'emploi thématique auquel est affectée une part de recette
     partagée (sans reprendre un slug nu de `budget` ou d'`administration`) ; `financeur` ventile une dépense
     entre plusieurs payeurs (ménages, employeurs, organismes…).
   - `reseau-routier` vs `categorie-de-route` : `categorie-de-route` porte la catégorie administrative pure
     (autoroute, route nationale, route départementale, voie communale) ; `reseau-routier` porte le milieu, la
     géométrie ou le régime de vitesse (agglomération, hors agglomération, 80 km/h…).
   - `methode` vs `scenario` : `methode` dit comment le chiffre est élaboré (`microsimulation`, `enquete`…) ;
     `scenario` porte les hypothèses et bornes (`tendanciel`, `estimation-basse`, `estimation-haute`).
   - `dispositif` vs `categorie-exoneration` vs `prestation` vs `depense-fiscale` : un total de catégorie
     d'exonérations va dans `categorie-exoneration`, une dépense fiscale dans `depense-fiscale`, une prestation
     sociale dans `prestation`, un autre dispositif dans `dispositif`.
4. **Clés structurelles vs catalogues, et grandeurs génériques.**
   - Préférer une grandeur générique (`duree`, `montant`, `depense`, `beneficiaires`) dès que l'objet mesuré est
     déjà porté par un autre tag (`dispositif`, `prestation`, `impot`, `soin`). Garder des grandeurs distinctes
     quand plusieurs mesures de même unité coexistent sur un même contexte ou sur des bases de temps différentes
     (`duree-annuelle-du-travail`, `duree-hebdomadaire-habituelle-du-travail`, `jours-de-conges`).
   - Ne créer une nouvelle clé que si elle a un seul rôle par point (pas de conflit de portée), apporte un gain
     multiplicatif net, et a une valeur `absent` univoque partout.
   - Les clés structurelles (`grandeur`, `calcul`, `repartition`, `unite`, `statut`, `etape`, `publication`,
     `methode`, `scenario`, `serie`, `portee`) sont stables ; les catalogues (`dispositif`, `impot`, `prestation`,
     `soin`, `formation`, `indicateur`, `territoire`) s'étendent au fil des documents.
5. **Diagnostic.** `python3 -m outils.audit_vocabulaire` mesure la réutilisation, la compression d'axes, les
   collisions inter-clés et les quasi-doublons.

Les ids sont faits pour durer. Le vérificateur (`outils/vocabulaires.py`) contrôle la forme des fichiers, la
présence de `absent` (sauf `unite`), et que chaque `implique` vise une valeur qui existe.
