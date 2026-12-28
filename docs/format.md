# Le corpus en Markdown — format v2

*Version 2, 28 décembre 2026. Un fichier Markdown par document, qui fait foi. Le lecteur strict est
`outils/format.py`. L'annexe dit comment la v1 a été éprouvée.*

## 1. Principe

- **Un document = un fichier `.md`, et il fait foi.** On ne revient jamais au PDF pour le reconstruire : le
  document entre une fois (l'import), puis s'améliore par des modifications du fichier, relues.
- **Verbatim structuré : le texte imprimé ne change pas, la structure se normalise.** Toute modification doit
  pouvoir se vérifier en ouvrant la source à la bonne page, sans rien d'autre :
  - *Touchable (structure et composition)* : les conteneurs de blocs (`tableau`, `figure`, `encadre`, `champs`),
    le rattachement des titres et pieds de tableau/figure à leur bloc, la hiérarchie du plan (`#`), les artefacts
    purement mécaniques de composition (tableaux coupés entre pages, colonnes vides, en-têtes répétés, césures
    de fin de ligne, lettrines, puces typographiques converties en `- `), et le retrait du chrome de page
    répétitif (pieds de page, numéros de page imprimés).
  - *Intouchable (contenu imprimé)* : les mots, l'orthographe (une erreur sûre de la source va dans `errata`,
    section 3.2, jamais dans le corps), les nombres et leurs formats (`1 234,5`, `n.d.`, `12 %`), les
    formulations exactes des titres, unités, sources et notes, la casse imprimée. La normalisation sémantique
    (unités canoniques, facteurs, grandeurs, périmètres) est le rôle de `points/*.tsv`.
- **Les balises HTML ne portent que des métadonnées techniques** (`id`, `pages` ou `feuille`/`plage`, `lignes`).
  Tout texte imprimé sur le PDF vit dans le corps Markdown de sa région, jamais dans un attribut HTML.
- **Un seul lecteur**, `lire`, sert à la CI pour refuser un fichier et à tous les outils pour le lire. Un
  fichier qu'il refuse n'entre pas. Le mode `--strict` (`lire(texte, strict=True)`) impose en outre toutes les
  règles v2 sur les fichiers migrés ou nouveaux.
- **Tout le reste est dérivé** (HTML, JSON, SQLite, séries), par des outils qui ne lisent que le Markdown.

## 2. Le dépôt

```
documents/<fonds>/<série ou année>/<id>.md   un fichier par document
referentiels/                                correspondances écrites à la main (unités, nomenclatures, émetteurs)
docs/format.md                               cette spécification
outils/format.py                             le lecteur strict, sans autre dépendance que PyYAML
outils/verifier.py                           la vérification de la CI
README.md  CONTRIBUTING.md  LICENSE  LICENCE-DOCUMENTS.md
```

Les sources (PDF, tableurs) ne sont pas dans le dépôt : l'en-tête de chaque document donne leur adresse
officielle et leur SHA-256. Les séries ne sont pas versionnées dans le dépôt : elles se calculent depuis les
documents et se publient en versions (*releases*).

Trois choses sont séparées : ce qu'est un document (son `id`), où on le range (son dossier), et ce qui le relie
aux autres (`serie`, `relations`).

### 2.1 L'identifiant

L'`id` nomme un document pour toujours. Il ne change jamais, même quand le document change de dossier ou que son
émetteur change de nom, et il n'est jamais repris par un autre. On cite un document par son `id`, un tableau par
`id#id-du-tableau` (`plf-2025-pap-defense#p012-t243`).

Il s'écrit `<préfixe>-<année>-<objet>`, en minuscules, chiffres et tirets :

| Partie | Règle | Exemples |
| --- | --- | --- |
| préfixe | Le nom sous lequel le document est connu : son émetteur, ou la procédure pour un texte budgétaire ou législatif. Le nom en vigueur à la publication. | `cour-des-comptes`, `insee`, `plf`, `plfss`, `lfi` |
| année | Le millésime (`millesime`) : l'année dont le document porte le nom (le PLF *pour* 2025, le CPF *en* 2024), sinon son année de publication. C'est la première partie de quatre chiffres de l'`id`. | `2025` |
| objet | Quelques mots qui distinguent le document des autres du même préfixe et de la même année. Une partie d'un document reprend l'objet du tout et y ajoute la sienne. | `pap-defense`, `pinel`, `pinel-synthese`, `r276-t2` |

L'`id` est aussi le nom du fichier. Il est unique dans tout le corpus. Les identifiants officiels (ELI, NOR,
numéro d'un rapport parlementaire…) ne le remplacent pas : ils s'écrivent à côté, dans `identifiants`.

### 2.2 Le rangement

Un document est rangé en `documents/<fonds>/<série ou année>/<id>.md` :

- le **fonds** est le premier niveau : un émetteur (`cour-des-comptes`, `insee`) ou une procédure (`plf`, `plr`,
  `plfss`) ;
- le second niveau est le dossier de sa **série** s'il en a une (`plf/pap-defense/`), sinon son **année**
  (`cour-des-comptes/2024/`) ;
- un dossier de série ne tient qu'une série, et une série n'a qu'un dossier ; un dossier d'année ne tient que des
  documents sans série de ce millésime.

Le rangement sert à parcourir le corpus. Aucun outil n'en tire de sens : un dossier peut se renommer, un fonds se
réorganiser, sans changer un `id` ni casser une citation.

### 2.3 Les séries et les relations

Une **série** est la suite des éditions d'un même document, une par millésime (le PAP Défense, le rapport annuel
de la Cour sur la Sécurité sociale). Le document le dit dans `serie` ; ses éditions précédente et suivante sont les
documents de la même série aux millésimes voisins. Une série n'a qu'une édition par millésime : deux documents de
la même année (le PLFSS et le PLACSS d'une même année) font deux séries.

Le nom d'une série suit les règles d'un `id`, sans année : `plf-pap-defense`, `cour-des-comptes-ralfss`. Il ne
change pas non plus.

Les autres liens s'écrivent dans `relations`, vers l'`id` d'un autre document :

| Relation | Sens |
| --- | --- |
| `partie-de` | Le document est une partie d'un autre : tome, annexe, synthèse, cahier, rapport particulier. |
| `remplace` | Le document remplace un autre, publié à part (lettre rectificative, nouvelle version). Un fichier que l'éditeur remplace sous le même titre reste le même document : seul `source.sha256` change. |

## 3. Le fichier

### 3.1 L'en-tête

Le fichier commence par un en-tête YAML entre deux lignes `---`.

```yaml
---
id: plr-2018-rap-defense
titre: "Rapport annuel de performances : mission Défense"
sous_titre: "Annexe au projet de loi relative aux résultats de la gestion […] de l'année 2018"
emetteur: gouvernement
millesime: 2018
serie: plr-rap-defense
type: annexe-budgetaire
date_publication: null
langue: fr
source:
  page_publication: https://www.budget.gouv.fr/documents-budgetaires/…
  url: https://www.budget.gouv.fr/sites/performance_publique/files/…/RAP2018_BG_Defense.pdf
  recupere_le: 2026-12-04
  sha256: e48f58d1d3eef1021aab4d59dcd9d5be658f4f93ec1aac6799db1ca84a438698
  octets: 4450452
  pages: 495
reutilisation:
  regime: information-publique
  licence: etalab-2.0
errata: []
---
```

| Clé | Règle |
| --- | --- |
| `id`, `titre`, `millesime` | Obligatoires (section 2.1). |
| `source` | Obligatoire, avec `sha256` au moins : la source exacte qu'on a lue. `url` (le fichier) et `page_publication` (la page où il se télécharge) s'écrivent dès qu'on les connaît ; une source sans adresse connue se signale en *issue*. |
| `serie` | Le nom de sa série, s'il en a une (section 2.3). |
| `relations` | Ses liens vers d'autres documents : une liste de `partie-de: <id>` ou `remplace: <id>` (section 2.3). |
| `identifiants` | Ses identifiants officiels, s'il en a : `eli`, `nor` (textes officiels), `ecli` (décisions de justice), `an`, `senat` (numéro d'un document parlementaire), `doi`. |
| `sous_titre`, `emetteur`, `type`, `date_publication`, `langue` | Facultatives. `langue` en code BCP 47 (`fr`), les dates en ISO 8601. |
| `reutilisation` | Le régime de réutilisation et la licence de la source, en identifiant SPDX (`etalab-2.0`, `ODbL-1.0`, `CC-BY-4.0`). |
| `errata` | Facultative : les erreurs de la source (section 3.2). |

Toute autre clé est refusée. Les clés suivent le vocabulaire Dublin Core, en français : `titre` (*title*),
`emetteur` (*publisher*), `date_publication` (*issued*), `langue` (*language*), `source` (*source*),
`reutilisation.licence` (*license*), `relations` (*relation*), `identifiants` (*identifier*).

### 3.2 Les errata

Une erreur **sûre** de la source (coquille évidente, total qui ne fait pas la somme de ses termes, numéro
d'article faux) ne se corrige pas dans le texte : elle s'écrit ici. Le texte reste tel qu'imprimé ; une
édition corrigée s'obtient en appliquant les errata.

```yaml
errata:
  - page: 12
    imprime: "dépences"
    correct: "dépenses"
    motif: coquille
  - page: 31
    tableau: p031-t244
    cellule: [Total, "CP › 2024"]
    imprime: "1 245"
    correct: "1 254"
    motif: total incohérent
```

- `page` (ou `feuille` pour un tableur), `imprime`, `correct` et `motif` sont obligatoires.
- `tableau` et `cellule` (libellé de la rangée, chemin de la colonne) situent une erreur dans un tableau.
- Une erreur douteuse ne va pas ici : elle s'ouvre en *issue*.

## 4. Le flux

Les blocs se séparent par une ligne vide. Dans l'ordre du document :

| Bloc | Écriture | Règle |
| --- | --- | --- |
| Page | `<!-- p. 12 -->` | Avant le premier bloc de chaque page. Numéro de page du PDF. |
| Titre courant | `<!-- entete-page: Programme 178 -->` | Juste après le marqueur de page, **uniquement** s'il porte un contexte absent du flux (mission, programme de la page). Le chrome répétitif (numéro de page, titre du rapport, URL, pieds de page) est omis. Pas de `--` dans le texte. (`<!-- pied-page: … -->` est obsolète en v2.) |
| Titre | `## Texte` | De `#` à `######`. Réservé **exclusivement au plan logique** du document (ni page de couverture redondante avec l'en-tête YAML, ni titre de tableau, figure ou encadré). Le niveau est continu (pas de saut de `#` à `###`). Une source qui a plus de six niveaux de titre fond les niveaux en trop dans le sixième (section 9). |
| Paragraphe | lignes de texte | Les lignes d'un paragraphe se suivent sans ligne vide. Les artefacts purement mécaniques (césures de fin de ligne, lettrines) sont recollés. Une ligne qui commencerait comme un autre bloc (`#`, `- `, `\|`, `<!--`, `[^`, `1. `, `> `, `\`) s'échappe par `\`. |
| Liste | `- texte` | Un élément par ligne. Les puces typographiques du PDF (`●`, `❑`, `▪`, `➢`) se convertissent en `- `. |
| Note de bas de page | `[^3]: texte` | Le numéro imprimé, appelé `[^3]` dans le texte. La portée d'une note est **la page courante** : pas deux définitions `[^n]:` de même numéro sur une même page (signal d'erreur de parsing). |
| Tableau | région `<!-- tableau … -->` … `<!-- /tableau -->` | Section 5. |
| Figure / Graphique | région `<!-- figure … -->` … `<!-- /figure -->` | Section 5.7. |
| Encadré | région `<!-- encadre … -->` … `<!-- /encadre -->` | Section 5.8. |
| Champs (fiche) | région `<!-- champs id=… [pages=…] -->` … `<!-- /champs -->` | Une ligne par champ : `- **Libellé** : valeur` (l'ancienne forme `- **Libellé** valeur` reste lue en compatibilité). `id` obligatoire, unique dans le document (même espace que tableaux, figures et encadrés, section 7). |
| Sommaire | région `<!-- sommaire -->` … `<!-- /sommaire -->` | `- Titre — p. 12`, deux espaces de retrait par niveau. Conservé en tête de document (fusionné en un seul bloc s'il s'étale sur plusieurs pages) : sert de table d'orientation et de contrôle croisé avec les titres `#`. |

Tout autre commentaire HTML est refusé. La provenance d'un passage est sa page et le titre sous lequel il est ;
un paragraphe n'a pas d'identifiant.

## 5. Les tableaux, figures et encadrés

### 5.1 Exemple

```markdown
<!-- p. 12 -->
<!-- entete-page: PLR 2018 Programme 144 -->

<!-- tableau id=p012-t243 pages=12-13 -->
- **Titre** : RÉCAPITULATION DES CRÉDITS PAR PROGRAMME ET ACTION
- **Unité** : (en euros)

| Numéro et intitulé du programme ou de l'action | Autorisations d'engagement › 2017 | Autorisations d'engagement › 2018 | Crédits de paiement › 2017 | Crédits de paiement › 2018 |
| --- | --- | --- | --- | --- |
| 144 – Environnement et prospective de la politique de défense | 1 531 865 350 | 1 443 246 886 | 1 336 042 806 | 1 395 781 759 |
| + | 1 429 203 446 | 1 435 018 485 | 1 370 203 609 | 1 394 974 330 |
| › 03 – Recherche et exploitation du renseignement intéressant la sécurité de la France | 324 157 024 | 320 457 661 | 257 457 024 | 309 698 117 |
| + | 329 538 819 | 375 403 432 | 322 697 040 | 364 985 663 |
| Total | 11 352 120 900 | … | … | … |

- **Note** : (*) Hors fonds de concours.
- **Source** : Direction du budget.
<!-- /tableau -->
```

### 5.2 La région et ses champs fermés

- Elle s'ouvre par `<!-- tableau attributs -->` et se ferme par `<!-- /tableau -->`. Tout ce qui est entre les
  deux appartient au tableau.
- **Jeu fermé de champs** : tout le texte imprimé rattaché au tableau (hors la grille) s'écrit en champs
  `- **Clé** : valeur`, avec le texte imprimé **verbatim** après `:` :
  - **Avant la grille** :
    - `- **Titre** : …` (0 ou 1 fois) — le titre ou la légende imprimé du tableau (jamais dupliqué en `#` juste au-dessus).
    - `- **Unité** : …` (0 ou 1 fois) — la mention d'unité imprimée à part (ex. `(en millions d'euros)`), telle qu'imprimée, sans la réécrire ni l'extraire du titre si elle y figure déjà.
  - **La grille** : une seule, sans ligne vide.
  - **Après la grille** :
    - `- **Champ** : …` (0 ou 1 fois) — périmètre géographique, temporel ou populationnel.
    - `- **Lecture** : …` (0 ou 1 fois) — exemple de lecture imprimé.
    - `- **Note** : …` (0 à N fois) — notes et renvois de bas de tableau (`(*) …`, `(1) …`, `p : provisoire`, note méthodologique).
    - `- **Source** : …` (0 ou 1 fois) — source(s) imprimée(s).
- Toute autre clé de champ, tout champ hors de sa position (avant/après la grille) ou dupliqué (sauf `Note`)
  est refusé par `outils/format.py`. En mode strict (`--strict`), tout texte libre non rattaché à un champ
  connu dans `<!-- tableau -->` est également refusé (en mode par défaut, les paragraphes libres v1 hérités
  restent lus sans dégradation le temps de leur migration).

### 5.3 Les attributs

Les attributs de `<!-- tableau … -->` sont **strictement techniques** :

| Attribut | Valeur |
| --- | --- |
| `id` | Obligatoire, unique dans le document, stable (section 7). |
| `pages` | `12` ou `12-13` : les pages du PDF où le tableau est imprimé. |
| `feuille`, `plage` | Pour un tableur, à la place de `pages` : le nom de l'onglet et la plage (`A3:H469`). |
| `lignes` | Quand une rangée imprime plusieurs lignes de montants : les termes de la légende qui dit le sens de chaque ligne, tels qu'imprimés et dans l'ordre, séparés par `\|` (`lignes="Prévision LFI 2025\|Consommation 2025"`, `lignes="2026\|2027\|2028"`). Voir section 5.5. |

Les anciens attributs v1 `unite` et `titre` sont **obsolètes** (remplacés par les champs `- **Unité** : …` et
`- **Titre** : …` dans le corps de la région) : ils restent lus en compatibilité sur le corpus v1, refusés en
mode `--strict`, et ne peuvent pas être combinés avec le champ correspondant.

Tout autre attribut est refusé. Une valeur s'écrit entre guillemets dès qu'elle a une espace (`&quot;` pour un
guillemet).

### 5.4 L'en-tête

- **Une seule rangée d'en-tête**, puis la rangée `| --- | --- |` (une par colonne, `:` d'alignement admis).
- Un en-tête sur plusieurs niveaux s'écrit en **chemin** : `Autorisations d'engagement › 2018`, du plus général
  au plus précis, séparés par ` › `. Les cellules fusionnées sont les préfixes communs : rien ne se perd.
- Le libellé d'une colonne est son chemin entier. Un libellé imprimé au-dessus de deux colonnes est dans le
  chemin des deux.
- Un intitulé que la largeur de la cellule coupe sur plusieurs lignes imprimées est **un seul niveau** :
  `Autorisations d'engagement`, pas `Autorisations › d'engagement`. ` › ` ne sépare que des cellules distinctes.
- **Un libellé imprimé en deux colonnes** sous un seul en-tête (le code et l'intitulé d'une action, sous
  « Numéro et intitulé de l'action ») : la deuxième colonne a pour en-tête `+`, seul. Elle continue la première,
  comme une ligne `+` continue la rangée du dessus (section 5.5). Son chemin est celui de la première colonne ; les
  deux ne font qu'un libellé. `+` ne suit que la première colonne, ou un autre `+` ; `\+` pour un en-tête qui
  serait « + ».

  ```markdown
  | Numéro et intitulé de l'action | + | 2014 | 2015 |
  | --- | --- | --- | --- |
  | 1 | Recherche duale en sciences du vivant | 11 508 299 | 11 808 299 |
  | TOTAL |  | 192 074 745 | 192 074 745 |
  ```
- Deux colonnes n'ont jamais le même en-tête : chacune a son chemin, ou continue la première par `+`.
- Une cellule d'en-tête qui coiffe toutes les colonnes n'est pas un en-tête : c'est la légende.
- Un tableau sans en-tête imprimé a une rangée d'en-tête vide.
- La légende qui dit le sens des lignes d'une rangée (« Prévision LFI / Consommation » des PAP et RAP,
  « 2026 / 2027 / 2028 ») ne s'écrit pas dans l'en-tête : elle va dans l'attribut `lignes` et dans la colonne
  des termes (section 5.5).

### 5.5 Les rangées

- **Une ligne de montants = une ligne Markdown.** Une rangée que la source imprime sur plusieurs lignes de
  montants a autant de lignes Markdown.
- **Le libellé s'écrit entier, sur la première ligne de la rangée.** Un libellé que la largeur de la cellule
  coupe sur plusieurs lignes imprimées se joint : cette coupure est de la mise en page, pas du contenu. Un
  retour à la ligne voulu par la source s'écrit `<br>` dans la cellule (section 5.6).
- **Niveau** : un `›` par niveau sous le premier, en tête de la première cellule, suivi d'une espace
  (`› 03 – …`, `›› 03-31 – …`). Un niveau ne saute pas : une rangée est au plus un niveau sous celle du dessus.
  C'est ce que la source dit par le retrait, le gras ou le code.
  Une marque de niveau porte toujours un libellé : `›` seul dans la première cellule n'est pas une rangée.
- **Cellule fusionnée en hauteur** : une cellule que la source étend sur plusieurs rangées se répète dans
  chacune, comme une cellule fusionnée de l'en-tête se répète dans le chemin de chaque colonne (section 5.4).
  Chaque rangée dit ainsi tout son sens par elle-même.

  ```markdown
  | Opérations | Évènements | Dates |
  | --- | --- | --- |
  | SCORPION | Lancement du stade de réalisation | octobre 2014 |
  | SCORPION | Livraison du premier Griffon | juillet 2019 |
  ```
- **Ligne suivante d'une même rangée** : `+`, seul dans la première cellule. Elle ne porte pas de libellé :
  seulement ses montants, et son terme (ci-dessous). C'est la forme des PAP et RAP qui impriment deux lignes de
  montants par action.
- **Terme de chaque ligne** : quand la source imprime plusieurs lignes de montants par rangée et dit leur sens
  une fois, par une légende, chaque ligne écrit son terme dans une colonne à elle, la **colonne des termes**.
  Le tableau donne la légende dans son attribut `lignes`. La colonne des termes a un en-tête vide : c'est la
  première colonne, après celle des libellés, dont l'en-tête est vide et dont chaque cellule est vide ou un des
  termes. Ainsi, chaque ligne dit son sens par elle-même, comme une cellule fusionnée de l'en-tête se répète
  dans le chemin de chaque colonne.
  - Dans une rangée de plusieurs lignes, une ligne qui a des montants a son terme. Une ligne dont la source
    laisse les montants en blanc garde le sien.
  - Une rangée d'une seule ligne peut n'avoir aucun terme : son libellé dit seul ce qu'elle mesure (« Total des
    AE consommées »), ou l'import n'a pas su laquelle des lignes la source imprimait.
  - Dans une rangée, les termes suivent l'ordre de `lignes`, chacun une fois au plus. Une rangée a moins de
    lignes que de termes quand la source n'imprime pas les autres : le terme écrit dit laquelle est là.
  - La légende ne s'écrit nulle part ailleurs : ni en rangées de texte, ni dans l'en-tête de la colonne des
    libellés.

  ```markdown
  <!-- tableau id=p010-t225 pages=10 lignes="2026|2027|2028" -->
  | Section / Programme |  | Recettes | Autorisations d'engagement | Crédits de paiement | Solde |
  | --- | --- | --- | --- | --- | --- |
  | Section : Prêts à des États étrangers pour consolidation de dettes envers la France | 2026 | 42 805 044 | 211 793 211 | 211 793 211 | -168 988 167 |
  | + | 2027 | 38 556 184 | 11 018 639 | 11 018 639 | \+27 537 545 |
  | + | 2028 | 33 072 390 | 0 | 0 | \+33 072 390 |
  | › 852 - Prêts à des États étrangers pour consolidation de dettes envers la France | 2026 |  | 211 793 211 | 211 793 211 |  |
  | + | 2027 |  | 11 018 639 | 11 018 639 |  |
  | + | 2028 |  | 0 | 0 |  |
  <!-- /tableau -->
  ```
- Le libellé d'une rangée est ce que ses cellules de texte impriment (code et intitulé, même en deux colonnes) ;
  ses parents sont ceux que donnent les `›`.
- Une rangée sans montant n'est un groupe que si la rangée suivante est un niveau sous elle.
- Le rôle (total, sous-total, « dont »), le code (« 03 », « P144 ») et le fait qu'une rangée somme ses enfants
  ne s'écrivent pas : ils se dérivent du libellé et des montants.

### 5.6 Les cellules

- Le texte **tel qu'imprimé** : `1 234,5`, `(12 000)`, `–`, `n.d.`, `ε`, `1 000 (a)`, `12 %`. Le nombre se lit
  par un seul lecteur, partagé par tous les outils.
- Une cellule tient un seul montant. Deux montants lus comme un seul nombre se séparent.
- Échappements : `\|` pour une barre, `\\` pour une barre oblique inverse, `\›` ou `\+` pour un libellé qui
  commencerait par ces signes, `<br>` pour un retour à la ligne dans la cellule.
- Toutes les rangées ont le nombre de cellules de l'en-tête.

### 5.7 Les figures et graphiques (`figure`)

Un graphique, schéma ou carte imprimé dans le PDF vit dans une région `<!-- figure id=… pages=… -->` …
`<!-- /figure -->` (jamais dans un `<!-- tableau -->` rempli de graduations d'axes).

- **Attributs** : `id` (obligatoire, unique dans le document) et `pages` (ou `feuille`/`plage`), plus `lignes`
  si la figure comporte une grille à lignes multiples.
- **Champs** : exactement le même jeu fermé que `tableau` (`- **Titre** : …`, `- **Unité** : …` avant ;
  `- **Champ** : …`, `- **Lecture** : …`, `- **Note** : …`, `- **Source** : …` après).
- **Contenu** : facultatif — une grille Markdown si les valeurs des séries sont explicitement étiquetées sur le
  graphique, ou rien si le graphique ne porte pas de valeurs lisibles (seuls ses champs `Titre`, `Unité`,
  `Champ`, `Lecture`, `Note`, `Source` sont alors consignés). Tout texte libre non rattaché à un champ connu
  est refusé.

```markdown
<!-- figure id=p003-f01 pages=3 -->
- **Titre** : Graphique 1 – Évolution de la prime mensuelle pour un assuré de référence, entre 2019 et 2021
- **Unité** : En euros

- **Champ** : Ensemble des assurés de contrats de complémentaire santé hors CMU-C, ACS et C2S, France entière.
- **Lecture** : En 2019, la prime moyenne d'un assuré de référence ayant souscrit un contrat individuel est de 36 euros à 20 ans.
- **Source** : DREES, enquête OC 2019 et 2021.
<!-- /figure -->
```

### 5.8 Les encadrés (`encadre`)

Un encadré (focus, zoom, point méthodologique, définition) vit dans une région `<!-- encadre id=… pages=… -->`
… `<!-- /encadre -->`, qui marque explicitement son début et sa fin et l'isole du plan principal (`#`).

- **Attributs** : `id` (obligatoire, unique dans le document) et `pages` (facultatif).
- **En-tête** : un champ facultatif `- **Titre** : …` en première ligne de la région.
- **Contenu** : tout bloc normal du flux (paragraphes, listes, sous-titres internes, tableaux, figures, champs,
  notes propres à l'encadré), sauf un autre encadré ou un sommaire.

```markdown
<!-- encadre id=p003-e01 pages=3 -->
- **Titre** : Encadré 1 – L'enquête auprès des organismes offrant une couverture complémentaire santé

L'enquête réalisée par la DREES permet de connaître les principales caractéristiques des organismes…
<!-- /encadre -->
```

## 6. Les tableurs

Un classeur est un document, donc un fichier.

- Chaque onglet commence par un titre à son nom, au plus haut niveau du document, suivi de ses régions de
  tableau.
- Une région porte `feuille` et `plage` au lieu de `pages`. Il n'y a pas de marqueur de page.
- Une cellule porte la valeur enregistrée dans le classeur, pas son affichage arrondi.
- Les rangées et colonnes masquées ne sont pas écrites.

## 7. Les identifiants de bloc

L'`id` d'un tableau (`p004-t251`), d'une figure (`p003-f01`), d'un encadré (`p003-e01`) ou d'une région `champs`
(`p096-c01`) est un nom, pas une position. Une fois écrit, il est figé. Tous partagent le même espace
d'identifiants au sein du document.

| Modification | `id` |
| --- | --- |
| Un tableau manqué est ajouté | Un `id` neuf, de la même forme. Aucun autre ne change. |
| Un faux tableau est retiré (un encadré pris pour un tableau) | Son `id` disparaît et n'est jamais repris. |
| Un tableau est coupé en deux | Le premier garde l'`id`, le second en reçoit un neuf. |
| Deux tableaux sont réunis (un tableau coupé entre deux pages) | Le tableau réuni garde le premier `id` ; le second disparaît. |

La CI vérifie qu'un `id` est unique dans son fichier. Qu'un `id` retiré ne revienne pas relève de la relecture.

## 8. Ce que fait la CI

`outils/verifier.py` refuse une *pull request* qui laisse une erreur. Il lit en entier les documents qu'elle
change (tous, si elle change le lecteur), et les en-têtes de tout le corpus.

- **Dans un document**, `lire` lève `ErreurFormat` avec le numéro de la ligne, entre autres pour : un en-tête
  YAML mal formé, une clé inconnue ou une clé obligatoire absente, un `id` ou une `serie` mal formés, un `id` dont
  l'année n'est pas le millésime, une relation ou un identifiant inconnus, un erratum incomplet ; une grille hors
  d'une région, une région non fermée, un attribut inconnu, un `id` de bloc absent ou employé deux fois, `pages`
  mal formé ou avec `feuille` ; dans `tableau` ou `figure`, un champ inconnu, mal placé (avant/après la grille) ou
  répété (hors `Note`), ou un attribut obsolète `unite`/`titre` combiné avec son champ ; dans `figure`, du texte
  libre hors champ connu ; une rangée qui n'a pas le nombre de cellules de l'en-tête, une rangée de séparation mal
  formée, un niveau qui saute, un `+` sans rangée au-dessus ; avec `lignes`, moins de deux termes ou un terme
  répété, aucune colonne des termes, une ligne à montants sans terme dans une rangée de plusieurs lignes, des
  termes hors d'ordre ou répétés dans une rangée ; un commentaire inconnu ; un caractère de contrôle (sauf la
  tabulation), qui n'est que du bruit d'extraction.
- **En mode strict** (`python3 -m outils.verifier --strict …`, soit `lire(texte, strict=True)`), `lire` refuse en
  outre les formes v1 obsolètes : texte libre non rattaché à un champ connu dans `<!-- tableau -->`, attributs
  `unite`/`titre` sur `<!-- tableau -->`, `<!-- pied-page: … -->`, définitions `[^n]:` en doublon sur une même
  page, et sauts de niveau dans les titres `#`.
- **Dans le corpus** : un fichier qui ne porte pas le nom de son `id` ou n'est pas rangé selon la section 2.2 ;
  un `id` employé deux fois ; une série dans plusieurs dossiers, ou un dossier qui mêle plusieurs séries ; deux
  éditions d'une série au même millésime ; une relation vers un `id` qui n'existe pas.

La CI ne dérive rien dans le dépôt. Les dérivations (valeurs, codes, totaux, rôles des rangées, noms des
tableaux, éditions voisines, séries) sont celles des outils qui lisent le corpus.

## 9. L'import et les nettoyages

L'import (le parseur de l'atelier, lancé une fois par document) écrit le premier état du fichier, proposé en
*pull request*. Il applique ces règles, qui changent la mise en page sans changer le texte :

- un tableau coupé entre plusieurs pages est réuni, ses en-têtes répétés retirés ;
- une cellule d'en-tête qui coiffe toutes les colonnes devient la légende ;
- une colonne vide, sans en-tête ni cellule, est une colonne d'espacement de la mise en page : elle est retirée
  (69 577 colonnes dans 24 422 tableaux à l'export du corpus) ;
- le niveau de chaque rangée vient de la structure qu'il a lue (retrait, gras, codes, totaux) ;
- les niveaux de titre se classent dans l'ordre, et ceux au-delà du sixième se fondent dans le sixième
  (475 documents du corpus actuel). Seul le nom dérivé d'un tableau (le chemin des titres au-dessus de lui) en
  est raccourci ;
- les titres courants des pages intérieures d'un tableau sur plusieurs pages ne sont pas gardés ; le marqueur
  de la dernière page se réécrit après la région, avec ses titres courants.

Une amélioration qui touche beaucoup de documents (encadrés pris pour des tableaux, par exemple) est un
script qui lit et réécrit le Markdown, lancé une fois et proposé en *pull request* : jamais une règle rejouée sur
les sources.

## 10. Ce que le format ne garde pas

| Perdu | Conséquence |
| --- | --- |
| Positions sur la page, retrait, gras | La structure ne se devine plus de la géométrie : les niveaux `›`, les lignes `+` et leurs termes la disent. |
| Identifiants des paragraphes | Un renvoi se fait à la page et au titre. |
| Défauts d'extraction attachés aux cellules | Le fichier se corrige : une cellule = un montant. |
| Plus de six niveaux de titre | Les niveaux en trop se fondent dans le sixième. |

## Annexe : comment le format a été éprouvé

Avant d'arrêter la v1, la sortie de l'ancien parseur (3 738 documents) a été convertie dans ce format, relue par
le lecteur strict, puis passée par les mêmes dérivations qu'avant (valeurs, totaux, rangées, noms, schémas de
famille, enregistrements), sans aucune géométrie. Les séries ont été recalculées des deux côtés et comparées
point par point.

Sur les 26 documents repères (5 274 tableaux, 15,1 Mo de Markdown) :

| Mesure | Résultat |
| --- | --- |
| Documents lus sans erreur | 26 / 26 |
| Texte des cellules | identique pour les 5 274 tableaux |
| Étiquetages de famille identiques | 474 / 481 |
| Série `credits-budgetaires` | 4 884 / 4 884 points identiques |
| Série `emplois` | 612 / 612 points identiques |
| Série `indicateurs-performance` | 3 387 / 3 412 points identiques, 25 absents (deux tableaux à en-tête coiffant) |
| Série `chroniques` | 870 / 1 181 points identiques ; les autres sont rapprochés de la série des dépenses fiscales, absente ici |
| Série `depenses-fiscales` | 0 / 3 548 : ses enregistrements se lisent aujourd'hui de la géométrie des fiches. Leur texte est dans le Markdown (100 % des intitulés, chiffrages et champs) ; il manque le code qui les relit. |

Sur tout le corpus (3 738 documents, 446 692 tableaux, 1,55 Go de Markdown ; séries non recalculées), tous les
documents se lisent sans erreur, et 83 911 étiquetages de famille sur 84 801 sont identiques (98,95 %). Les 890
autres :

| Cause | Étiquetages | Effet |
| --- | --- | --- |
| Action ou sous-action codée sans montant : la lecture actuelle en faisait un groupe sans enfant, le Markdown une action | 714 (crédits) | Amélioration ; sans effet sur la série dans les repères. |
| En-tête qui coiffe plusieurs colonnes : le libellé de colonne devient le chemin entier | 110 lus autrement, 12 perdus | Mêlé. Les schémas doivent lire les chemins. |
| Objectif d'un indicateur : le titre d'objectif manque à l'extraction | 42 | Mêlé : sur un échantillon, 2 mieux, 1 pire. À corriger dans le Markdown. |
| Divers | 12 | À relire un par un. |

Une première version de l'import remontait la fin d'un libellé sur la première ligne de sa rangée : elle fondait
des rangées distinctes (« numérateur » / « dénominateur ») et faisait 408 étiquetages différents de plus. D'où la
règle de la section 5.5.
