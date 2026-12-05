# Format commun des documents

*Brouillon v0. Ce document décrit comment un PDF officiel devient un document Laissez-passer A38 : où il est rangé, comment on le cite, ce qu'on garde de sa provenance, et comment on en tire des données.*

*Les exemples montrent la forme des fichiers. Seule la fiche 110256 reprend des valeurs réellement lues dans l'édition PLF 2026 ; les dates, positions, résultats de contrôle et identifiants de blocs sont illustratifs.*

## 1. Principes

1. **Le PDF d'origine fait foi.** Il n'est jamais modifié. On enregistre son empreinte SHA-256 : tout ce qu'on publie en dérive et y renvoie.
2. **Une seule source structurée, plusieurs vues.** La source canonique d'un document, ce sont ses **blocs** (`blocs.jsonl`). Le Markdown (pour les agents) et le HTML (pour les humains) sont générés à partir des blocs, jamais retouchés à la main.
3. **Tout passage a une adresse.** Chaque bloc et chaque tableau a un identifiant stable, qui renvoie à une page du PDF.
4. **Toute donnée a une source.** Une valeur extraite (un coût, une date, un nombre de bénéficiaires) porte toujours l'adresse du passage qui la contient.
5. **On garde le brut.** « ε », « nc », « nd », « - » ne sont pas des zéros. On conserve la valeur telle qu'imprimée à côté de sa version normalisée.
6. **On publie le texte le plus juste qu'on puisse établir, pas une copie des erreurs.** Toute erreur de la source dont on est sûr se corrige : sinon, qui cherche dans le corpus doit deviner les fautes que son `grep` a manquées. Aucune correction n'est silencieuse : chaque bloc corrigé garde ce que le PDF imprime, et renvoie à sa page. On ne corrige jamais le fond (section 11).

### Vocabulaire

Un mot, un sens, dans la doc comme dans le code :

| Mot | Sens | Exemple |
| --- | --- | --- |
| **document** | Un PDF publié, et ce qu'on en tire. | `plf-2026-vm-t2` |
| **édition** | Un document d'une collection, pour un millésime. | l'édition PLF 2026 |
| **collection** | Les documents de même nature d'un émetteur, le plus souvent les éditions successives d'une publication annuelle. Une **revue de collection** traite ensemble ses éditions. | `plf/voies-et-moyens-t2` |
| **parseur de collection** | Ce qu'une collection ajoute au parseur générique (`lpa38/parseur/`) : ses fiches, ses contrôles. Inscrit dans `lpa38/collection/`, désigné par `parseur` dans le catalogue, avec la mise en page qu'il lit. | `voies-et-moyens-t2@2021` |
| **fiche**, **enregistrement** | Une fiche est imprimée dans le document ; son enregistrement en donne les champs typés (section 8). | la fiche 110256 |
| **observation** | Une cellule d'un tableau d'une édition : sa valeur, le chemin de sa rangée et de sa colonne, son contrôle (section 7). | `plf-2026-vm-t2`, `p015-t107`, rangée 17, colonne 4 |
| **schéma de famille** | Ce que valent les cellules d'une famille de tableaux, en dimensions nommées, dans une édition (section 7). Le mot « famille » ne désigne que lui. | `credits-par-action` |
| **série** | Une donnée suivie d'un document à l'autre, recalculée à partir des enregistrements et des tableaux qu'un schéma a lus (section 9). Jamais un ensemble de documents. | le coût de la mesure 110256, de 2004 à 2026 |

Les valeurs du format (statuts, natures, états, noms de contrôle) s'écrivent en ASCII, en minuscules, avec des tirets : `non-chiffre`, `rapprochement-editions`. On les tape dans un shell, on les cherche avec `grep`. On choisit donc des mots qui se lisent sans leurs accents : `admis`, `conforme`, pas « accepte » ni « controle », qu'on lirait comme des verbes.

### Les données, en quatre couches

Un nombre publié passe par quatre couches, une par travail :

1. **L'observation** (section 7) : une cellule d'une édition, avec sa valeur, sa rangée et sa colonne, son contrôle. Tout tableau en a, sans rien savoir de sa famille.
2. **Le schéma de famille** (section 7) : ce que vaut une cellule *dans une édition*, en dimensions nommées. Tout ce qui se lit dans un tableau d'une famille connue passe par un schéma déclaré, et seulement par lui.
3. **L'enregistrement** (section 8) : ce qui ne se lit pas dans un tableau (fiches, listes lues par la position des lignes, articles, sous-sections en texte). Il garde le lecteur de sa collection.
4. **La série** (section 9) : qu'une cellule d'une édition et une cellule d'une autre sont *la même chose*. Elle donne la clé, suit les renumérotations et les renommages (`referentiels/entites/`), garde l'état de l'entité édition par édition, et lance les contrôles d'une édition à l'autre. Elle ne lit aucun tableau : elle lit des lignes à dimensions nommées, venues d'un schéma (`doc`, `tableau`, `rangee`, `colonne`, dimensions, montant, état, unité) ou d'un enregistrement (avec l'identifiant de sa source), sous une même forme.

Schéma et série restent deux choses : l'un range une édition, l'autre relie les éditions. Un point de série tiré d'un schéma nomme sa cellule (`cellule`) : on vérifie un chiffre de série jusqu'à sa cellule, donc jusqu'à sa page.

## 2. Arborescence

```
corpus/
  <collection>/
    datapackage.json     paquet Frictionless de la collection : le schéma des observations (section 7)
    observations.parquet les observations de tous les tableaux de la collection, une par nombre
    <doc-id>/
      document.json      métadonnées, provenance, état de vérification
      blocs.jsonl        source canonique : un bloc de texte par ligne
      texte.md           vue Markdown, générée depuis les blocs
      tableaux.jsonl     un tableau par ligne : cellules, en-têtes, position, et ses observations
      tableaux.octets.json la plage d'octets de chaque ligne de tableaux.jsonl ; sert tableaux/<id>.json
      enregistrements.jsonl données structurées propres au type de document (optionnel)
      plan.json          carte légère du document : sections, tableaux et plages d'octets UTF-8 (HTTP Range)
      controles.json     détail des contrôles : couverture page par page, écarts, règles appliquées
referentiels/
  entites/              correspondances entre numéros et libellés, écrites à la main (section 9)
series/
  <serie>/              données suivies d'un document à l'autre, recalculées (lpa38 series, section 9)
corrections/
  <doc-id>.jsonl        corrections à la main (section 11)
signalements/
  <doc-id>.jsonl        ce qu'on a vu et qu'aucun autre fichier ne garde : défaut non réglé, incohérence
                        ou écart reconnu de la source, question pour l'humain (section 11)
```

`corpus/` et `series/` sont entièrement générés : on n'y modifie rien à la main. Ce que les humains écrivent (corrections, écarts reconnus, signalements, référentiels) vit à côté dans git, et survit à chaque reconstruction.

Les sorties générées (`corpus/`, `series/`, site HTML) et les PDF (`archive/`) sont publiés dans un même stockage objet (Cloudflare R2, synchronisé par `lpa38 sync` / `lpa38 publier`). Git ne garde que le code, les fichiers écrits à la main, et **`etat-corpus.jsonl`** (une ligne par document et par série : statut, avertissements, empreinte SHA-256). Chaque poste garde un miroir local de référence (`.cache/ref/`), contre lequel `lpa38 diff-corpus` vérifie chaque modification du parseur (section 11). Un fichier par sorte de contenu. Le CSV de chaque tableau est généré côté client depuis le HTML.

### Servir un tableau

Un agent lit un tableau par un simple GET, à `corpus/<collection>/<doc-id>/tableaux/<id>.json` (`fichier` dans `plan.json`). Beaucoup d'outils de lecture web n'envoient pas d'en-tête `Range`. Ils ne peuvent pas lire `tableaux.jsonl` en entier : 4,9 Mo en moyenne par document, trop pour leur contexte. Certains résument aussi une grande page, ce qui abîme les nombres. Chaque tableau a donc son adresse.

**Une adresse par tableau, pas un fichier par tableau.** Rien n'est stocké à cette adresse. La ligne du tableau dans `tableaux.jsonl` est exactement la réponse : `doc`, le tableau, ses observations (section 7). `tableaux.octets.json` donne la plage d'octets de chaque ligne. Le Worker Cloudflare de `worker/` lit cette plage dans R2 et la rend telle quelle. `lpa38 servir` fait la même chose en local.

Pourquoi pas un fichier par tableau :

- **Le nombre de fichiers.** 81 163 tableaux aujourd'hui, environ 800 000 avec toutes les RAP et tous les PAP. Un changement de format, ou une règle du parseur qui touche tous les tableaux, réécrit chaque fichier.
- **Le coût d'une écriture.** R2 facture chaque écriture (4,50 $ le million) : 3,60 $ pour 800 000 fichiers. C'est peu. Le vrai coût est ailleurs : des heures d'envoi par `rclone` à chaque changement, et des gigaoctets en double dans chaque copie locale (`corpus/`, `.cache/ref/`, l'état accepté), que `diff-corpus` et `publier` parcourent fichier par fichier.
- **Le double.** Un fichier par tableau redisait tout `tableaux.jsonl` (713 Mo à côté de 205 Mo).

Par document, un changement réécrit un fichier par document (146 aujourd'hui, environ 1 500 attendus), et chaque tableau n'existe qu'une fois.

Pourquoi `tableaux.octets.json` à côté de `plan.json`, qui donne déjà les mêmes plages : `plan.json` pèse 460 Ko en médiane (900 Ko au plus). Le lire et le décoder à chaque requête est trop lourd pour un Worker. L'index des octets ne pèse que quelques dizaines de Ko.

**Une seule règle, pour les tableaux et les séries.** `<dossier>/<nom>/<id>.json` est la ligne de `<dossier>/<nom>.jsonl` dont `<dossier>/<nom>.octets.json` donne les octets (`{id: [debut, fin]}`). Elle sert `corpus/…/<doc-id>/tableaux/<id>.json` et `series/<serie>/entites/<clé>.json` (section 9). L'id s'écrit encodé, comme par `encodeURIComponent` : une clé de série contient `:` et parfois `/` (`impot:impot-sur-le-revenu/dont-credit-d-impot` → `impot%3Aimpot-sur-le-revenu%2Fdont-credit-d-impot.json`). Le Worker découpe le chemin avant de décoder l'id, pour qu'un `%2F` reste dans l'id. Sans index `<nom>.octets.json`, ou sans cet id dans l'index, le chemin est un objet ordinaire.

**Le Worker ne met rien en forme.** Il découpe, c'est tout : la mise en forme reste dans la construction (`sortie.write_tables`, `series.ecrire`). Changer le format d'un tableau ou d'une série, c'est reconstruire et publier, sans redéployer le Worker. Il sert tout le bucket, avec `Range` et les en-têtes conditionnels, pour ne dépendre d'aucune règle de routage. Une seule règle y calcule un chemin. Coût : deux lectures R2 par ligne servie (0,36 $ le million), trois pour un `.json` ordinaire à au moins deux niveaux (l'index cherché en vain) ; Workers est gratuit jusqu'à 100 000 requêtes par jour.

Ce qu'on accepte : c'est le seul code du projet qui tourne en ligne, et tout le domaine passe par lui. Il tient en une page et ne garde aucun état. `lpa38 servir` reproduit son comportement, pour le tester avant de le déployer.

**Déployer le Worker** (seulement quand `worker/index.js` change, ou à la première mise en place) : depuis `worker/`, `npx wrangler deploy`. La première fois, on retire le domaine public du bucket (R2 › Settings › Custom Domains), puis on le donne au Worker (`routes` dans `worker/wrangler.toml`). Quand un document n'a pas de `tableaux.octets.json`, le Worker sert le fichier stocké à ce chemin, s'il y en a un : le déployer avant de publier ne casse rien.

### Les fichiers d'origine

Les PDF ne sont pas versionnés dans git : ils sont lourds, binaires et ne changent jamais. Ils sont rangés dans `archive/<famille>/<millesime>/<fichier>.pdf` (`fichier_local` du catalogue, ex. `archive/plf/2027/vm-t2.pdf`, `archive/plr/2025/rap-recherche-enseignement-superieur.pdf`), synchronisés avec R2. Chacun est cité par son lien officiel, et vérifié par son empreinte SHA-256.

Le site sert directement les PDF depuis `archive/` et les fichiers de données depuis `corpus/`, sans les dupliquer. À côté du texte, il dessine la page d'où vient un passage, avec PDF.js, et surligne le passage grâce à la position du bloc. On ne produit pas d'images des pages.

## 3. Identifiants

### Documents

Un `doc-id` est court, lisible, en minuscules, et ne change jamais :

| Document | `doc-id` | Collection |
| --- | --- | --- |
| PLF 2026, Voies et moyens tome 2 | `plf-2026-vm-t2` | `plf/voies-et-moyens-t2` |
| PLF 2026, Voies et moyens tome 1 | `plf-2026-vm-t1` | `plf/voies-et-moyens-t1` |

Forme générale : `<emetteur>-<millésime>-<sujet>`. Pour une collection annuelle, le millésime est celui du texte (PLF 2026), pas l'année de publication (octobre 2025).

### Blocs et tableaux

- Bloc : `p<page sur 3 chiffres>-y<ordonnée arrondie>`, par exemple `p061-y124` (avec `-x<abscisse>` uniquement si deux blocs démarrent au même `y` sur la page).
- Tableau : `p<page>-t<ordonnée arrondie>`, par exemple `p021-t137`. Un tableau qui continue sur plusieurs pages garde l'identifiant de sa première page et liste ses pages.

Comme le PDF est figé, une adresse liée à sa géométrie reste stable même si le parseur fusionne ou découpe des blocs au-dessus. Même si un bloc fusionne dans celui du dessus, l'ancre `#p061-y124` encode encore la page et la hauteur verticale, et permet au lecteur d'ouvrir la page au bon endroit sans table de redirection.

### Citer un passage

```
plf-2026-vm-t2#p061-y124
```

Sur le site : `d/plf-2026-vm-t2/#p061-y124`.

### Les pages tirées des séries

Le site a aussi une page par clé de série (section 9), à une adresse dérivée de la clé : `df/<numéro-clé>/` (`df:920301-2020` → `df/920301-2020/`), `mission/<libellé>/`, `impot/<libellé>/` (une ligne « dont » garde son `/` : `impot/impot-sur-le-revenu/dont-credit-d-impot/`), et une page par collection, `c/<collection>/`. Comme la clé, l'adresse d'une dépense fiscale peut changer quand le référentiel relie une renumérotation. Chaque chiffre de ces pages renvoie à son tableau ou à son bloc dans la page du document ; chaque fiche du VM tome II renvoie à sa dépense fiscale, sa mission et son impôt ; chaque page de dépense fiscale renvoie aux articles d'évaluations préalables qui la créent ou la modifient (titre, dispositif, section 4.2.1 et ses tableaux), et réciproquement. `lpa38 site` vérifie, à la fin, que chaque lien interne mène à un fichier et à une ancre qui existent.

## 4. `document.json`

```json
{
  "id": "plf-2026-vm-t2",
  "collection": "plf/voies-et-moyens-t2",
  "titre": "Évaluation des voies et moyens, tome II : dépenses fiscales",
  "sous_titre": "Annexe au projet de loi de finances pour 2026",
  "emetteur": "gouvernement",
  "millesime": 2026,
  "type": "annexe-budgetaire",
  "date_publication": "2025-10-14",
  "langue": "fr",

  "provenance": {
    "page_publication": "https://www.budget.gouv.fr/…",
    "url_pdf": "https://www.budget.gouv.fr/….pdf",
    "recupere_le": "2025-11-02",
    "sha256": "…",
    "octets": 3912345,
    "pages": 252,
    "producteur_pdf": "Acrobat Distiller 25.0 (Windows)"
  },

  "reutilisation": {
    "regime": "information-publique",
    "licence": "licence-ouverte-2.0",
    "texte_integral": true
  },

  "extraction": {
    "parseur": "voies-et-moyens-t2@2021",
    "version": "0.1.0",
    "outils": ["pymupdf 2.2"]
  },

  "verification": {
    "statut": "conforme",
    "controles": [
      { "nom": "couverture-texte", "resultat": "ok", "detail": "99,7 % des caractères du PDF retrouvés dans les blocs" },
      { "nom": "pagination", "resultat": "ok" },
      { "nom": "totaux-tableaux", "resultat": "avertissement", "detail": "2 tableaux sur 41 ne retombent pas sur le total imprimé" }
    ]
  },

  "liens": [
    { "type": "edition-precedente", "cible": "plf-2025-vm-t2" }
  ],

  "a_completer": ["date_publication"]
}
```

**`reutilisation.regime`** :
- `information-publique` : document d'une administration, librement réutilisable (CRPA, art. L321-1 et suivants). Publié en entier.
- `sous-licence` : document publié par son éditeur sous une licence libre (CC BY…). Publié en entier, avec la licence indiquée.
- `cite-seulement` : document protégé (étude universitaire, think tank sans licence libre). On publie les métadonnées et les courts extraits nécessaires à une citation, pas le texte intégral.

**`verification.statut`**, du plus faible au plus fort :
- `brut` : extrait ; au moins un contrôle en avertissement au-dessus de son seuil (section 10).
- `admis` : les contrôles en avertissement restent sous leur seuil (section 10). Publiable : le défaut est rare, et son détail reste dans `document.json` pour la revue de collection.
- `conforme` : tous les contrôles automatiques passent (les écarts de la source reconnus sont listés).

**`liens`** : les éditions précédente et suivante de la même collection, dans `corpus/` (millésimes adjacents). Calculés par la passe de collection (section 10), jamais écrits à la main.

**`a_completer`** : les champs de provenance encore inconnus, repris du catalogue.

## 5. `blocs.jsonl`

Une ligne par bloc, dans l'ordre de lecture :

```json
{"id": "p061-b03", "page": 61, "type": "titre", "niveau": 3, "texte": "110256 – Réduction d'impôt au titre des investissements effectués dans le secteur du logement social dans les collectivités d'outre-mer et en Nouvelle-Calédonie", "bbox": [57.0, 96.2, 538.4, 121.0]}
{"id": "p061-b04", "page": 61, "type": "paragraphe", "texte": "Finalité : Aider certains espaces géographiques (Outre-mer)", "bbox": [57.0, 124.5, 402.1, 134.3]}
{"id": "p061-t1", "page": 61, "type": "tableau", "tableau": "p061-t1", "bbox": [57.0, 137.0, 538.4, 220.6]}
```

- `type` : `titre`, `paragraphe`, `liste`, `tableau`, `champs`, `sommaire`, `note`, `entete-page`, `pied-page`.
- Un bloc `liste` est un élément de liste. Sa `puce` est le signe imprimé (« • », « ▪ », « – », « - »…), retiré de `texte`. Un tiret n'est une puce que s'il est suivi d'une espace et ouvre une ligne qui ne continue pas une phrase (« -0,6 Md€ » reste du texte).
- `bbox` : position en points PDF `[x0, y0, x1, y1]`, origine en haut à gauche. C'est elle qui permet de surligner le passage sur la page.
- Les en-têtes et pieds de page répétés sont gardés avec leur type, pour pouvoir les masquer dans les vues.

### Mise en forme dans le texte : `marques`

`texte` reste du texte brut, pour la recherche et les agents. La mise en forme qui porte du sens (une phrase en gras qui résume un paragraphe, un titre d'ouvrage en italique, un appel de note en exposant) est notée à part, par positions dans `texte` :

```json
{"id": "p007-b06", "type": "paragraphe", "texte": "… le premier rapport sur les dépenses fiscales1. Depuis 1980, …",
 "marques": [{"type": "exposant", "debut": 268, "fin": 269, "note": "p011-b17"},
             {"type": "gras", "debut": 271, "fin": 362}]}
```

- `type` : `gras`, `italique`, `exposant`.
- Un `exposant` qui est un appel de note porte `note` : l'identifiant du bloc de la note.
- Les titres n'ont pas de marques : leur style est déjà dit par leur niveau.

### Notes : `note`

```json
{"id": "p011-b17", "page": 11, "type": "note", "numero": "1", "texte": "[1] Quatrième rapport au Président de la République …", "appels": ["p007-b06"]}
```

Une note peut être en bas de page ou regroupée en fin de partie, quelques pages après son appel. `appels` liste les blocs qui y renvoient.

### Sommaire : `sommaire`

Le sommaire n'est pas un tableau : c'est une liste de renvois vers des parties du document.

```json
{"id": "p003-b02", "page": 3, "type": "sommaire", "entrees": [
  {"texte": "Présentation générale", "page": 5, "niveau": 1, "page_pdf": 5, "cible": "p005-b01"},
  {"texte": "Introduction", "page": 6, "niveau": 2, "page_pdf": 6, "cible": "p006-b02"}]}
```

- `page` : le numéro imprimé dans le sommaire. `page_pdf` : la page correspondante du PDF. Le décalage entre les deux est lu dans les numéros des en-têtes et pieds de page, et noté dans `document.json` (`extraction.decalage_pages`).
- `cible` : le titre visé, retrouvé par son libellé sur cette page ; sinon, le titre de même libellé ailleurs dans le document, s'il est unique (un sommaire qui renvoie à une autre pagination) ; sinon, `page-<n>`.
- `niveau` : la profondeur de l'entrée, lue d'après son retrait.

### Paragraphe coupé par un changement de page : `suite`

Un paragraphe qui commence sur une page et finit sur la suivante reste un seul bloc. Il garde l'identifiant de sa première page et note où il continue :

```json
{"id": "p012-b09", "page": 12, "type": "paragraphe", "texte": "…", "bbox": [79.3, 690.0, 551.0, 748.0],
 "suite": [{"page": 13, "bbox": [79.3, 60.1, 551.0, 95.4]}]}
```

On rattache un bloc au précédent quand celui-ci ne finit pas par une ponctuation finale et que le suivant commence par une minuscule. La même règle sert à recoller un paragraphe que la mise en page coupe au milieu d'une page.

### Champs : `champs`

Une fiche de formulaire (libellé et valeur) se transcrit en couples, dans l'ordre de la page :

```json
{"id": "p061-b04", "type": "champs", "champs": [{"libelle": "Création", "valeur": "2009"}, {"libelle": "Bénéficiaires", "valeur": "891 Ménages"}]}
```

## 6. `texte.md`

Markdown courant (CommonMark + tableaux GFM). Il sert d'abord aux agents : on le lit tel quel, ou on y cherche avec `grep`. Il ne porte que ce qui aide à le lire. Les adresses des blocs sont dans `blocs.jsonl`.

```markdown
---
id: plf-2026-vm-t2
titre: "Évaluation des voies et moyens, tome II : dépenses fiscales"
emetteur: direction-legislation-fiscale
millesime: 2026
source: https://www.budget.gouv.fr/….pdf
sha256: …
statut: conforme
---

<!-- page 61 -->

### 110256 – Réduction d'impôt au titre des investissements effectués dans le secteur du logement social dans les collectivités d'outre-mer et en Nouvelle-Calédonie

Finalité : Aider certains espaces géographiques (Outre-mer)

| | Réalisation 2024 | Prévision 2025 | Prévision 2026 |
| --- | --- | --- | --- |
| Impact budgétaire (M€) | 15 | 12 | 12 |
```

- Les marqueurs `<!-- page N -->` signalent les changements de page.
- Les blocs n'ont pas d'identifiant. Seul un tableau porte le sien, dans sa légende (`Tableau p015-t1`) : il mène à sa ligne de `tableaux.jsonl` (`grep '"id": "p015-t1"'`, ou `lpa38 voir <doc-id> p015-t1`). Les chiffrages des fiches n'en ont pas : leurs valeurs sont dans `enregistrements.jsonl`, sous le numéro de la fiche.
- Pour citer un bloc précis, on cherche son texte dans `blocs.jsonl`.
- Pas de liens internes : ils servent à la lecture en HTML, et le site les construit à partir des blocs.
- Les en-têtes et pieds de page répétés sont retirés de cette vue.
- Les marques deviennent `**gras**`, `*italique*` et `<sup>1</sup>`. Le sommaire devient une liste (`Introduction — p. 6`), et une note une citation (`> [1] …`). Un appel de note reste en exposant : sa note porte le même numéro, parfois plusieurs pages plus loin, et un numéro peut resservir dans le document.

## 7. Tableaux

Une ligne de `tableaux.jsonl` (extrait, mise en forme pour la lecture) :

```json
{
  "id": "p015-t1",
  "pages": [15, 16],
  "bbox": [79.3, 107.3, 559.4, 745.5],
  "suite": [{"page": 16, "bbox": [63.4, 106.8, 543.4, 269.0]}],
  "titre": null,
  "unite": "millions d’euros",
  "unite_brut": "(en millions d’euros)",
  "unite_position": {"page": 14, "bbox": [469.8, 745.9, 542.7, 756.3]},
  "colonnes": ["Missions", "Prévision PLF 2025", "Exécution PLF 2026", "Évolution spontanée", "Changement de méthode", "Commentaire"],
  "en_tetes": [["", "Prévision", "Exécution", "Évolution", "Changement", ""],
               ["Missions", "", "", "", "", "Commentaire"],
               ["", "PLF 2025", "PLF 2026", "spontanée", "de méthode", ""]],
  "lignes": [
    ["Action extérieure de l’État", "0", "0", "0", "0", ""],
    ["Agriculture, alimentation, forêt et affaires rurales", "2 542", "3 391", "184", "665", "Évolution spontanée principalement pour la 060201. …"]
  ]
}
```

- **Les cellules restent du texte brut**, tel qu'imprimé : « 6589 » reste « 6589 » même si ses voisines écrivent « 1 289 ». On ne corrige pas une espace de millier.
- **`valeurs`** : le reflet numérique de `lignes`, rangée par rangée et cellule par cellule. Une cellule faite d'un seul nombre (« 1 289 », « 6589 », « -0,5 », « 9.228.962.631 ») donne ce nombre ; « 340.289 » vaut 340 289 seulement dans un tableau qui sépare ainsi les milliers (une autre cellule à plusieurs points, ou une unité monétaire, et aucune décimale imprimée), sinon `null` ; tout le reste donne `null` : « nc », « ε », « - », un pourcentage, du texte, les codes (colonne « Numéro… », ou nombre à zéro de tête comme « 040101 »), et deux montants lus comme un seul nombre de cinq groupes de chiffres ou plus (`defauts`, `deux-montants` : aucun montant n'atteint 10^12). L'unité est celle du tableau (`unite`). On lit donc les montants dans `valeurs`, sans réinterpréter le texte. Un chemin peut désigner une rangée par sa clé : `valeurs[0=Total][3]`.
- **`colonnes`** : un libellé par colonne, à utiliser pour lire le tableau. Quand l'en-tête imprimé tient sur plusieurs rangées (un libellé coupé en deux lignes, par exemple), elles sont fusionnées colonne par colonne.
- **`en_tetes`** : les rangées d'en-tête telles qu'imprimées, pour vérifier la fusion. Une rangée fait partie de l'en-tête tant qu'elle ne contient aucune valeur, et qu'elle n'est pas une rangée de regroupement.
- **`unite`** et **`unite_brut`** : la mention « (en millions d'euros) » imprimée au-dessus du tableau, rattachée au tableau, même quand elle est restée en bas de la page précédente (`unite_position` dit où elle est imprimée). `unite` est la forme courte, `unite_brut` le texte exact.
- **`rangees`** : ce que mesure chaque rangée de `lignes`, une entrée par rangée (lue par `structure.py`, après les corrections). Les valeurs par défaut sont omises.
  - `chemin` : ses clés de groupe (une colonne de clés fusionnée en hauteur : « AOP »), les libellés de ses parents, puis son libellé complet (code compris, et la fin du libellé imprimée sur la ligne suivante). Un parent : l'intitulé de groupe au-dessus (rangée sans montant imprimée plus haut que la suivante), ou la rangée de niveau imprimé plus haut qui la précède (code « 06 » au-dessus de « 06-83 », retrait, gras), si elle vaut la somme de ses enfants. Un total n'a pas de parent, et clôt le groupe en cours.
  - `ligne` : pour une rangée imprimée sur plusieurs lignes (Prévision LFI puis Consommation, chacune avec ses montants), le rang de la ligne, à partir de 1 ; toutes ses lignes ont le même `chemin`.
  - `agregat` : `true` pour un total, un sous-total, un chiffre rapporté (« Total dépense constatée »), ou un parent qui somme ses enfants : à ne pas additionner avec ses termes.
  - `role`, pour une rangée qui n'est pas une donnée : `groupe` (intitulé sans montant), `dont`, `entete` (rangée d'en-tête restée dans les lignes), `ecart` (« Écart (d-c) »), `suite` (fin du libellé de la rangée du dessus, sans montant).
- **`colonnes_chemins`** : pour chaque colonne, ses libellés d'en-tête du plus général au plus précis. Une cellule d'en-tête fusionnée sur plusieurs colonnes (« Autorisations d'engagement ») est en tête du chemin de chacune.
  ```json
  "rangees": [{"chemin": ["06 Surcoûts liés aux opérations extérieures"], "ligne": 1},
              {"chemin": ["06 Surcoûts liés aux opérations extérieures"], "ligne": 2},
              {"chemin": ["Total des crédits prévus en LFI"], "agregat": true}],
  "colonnes_chemins": [["Numéro et intitulé de l’action / sous-action"], [],
                       ["Autorisations d’engagement", "Titre 2 Dépenses de personnel (*)"]]
  ```
  Un nombre se lit alors sans décoder la grille : `valeurs[3][2]` est la consommation (ligne 2) de l'action 06, en autorisations d'engagement, titre 2. `lpa38 voir <doc-id> <tableau> --a-plat` en donne une ligne par nombre.
- **`calculs`** : les rangées que somme chaque total, telles que le contrôle `totaux-tableaux` les vérifie (section 10) : `rangee` (le total), `termes` (les rangs des rangées sommées ; un objet pour un terme retranché, `"signe": -1`, pour les cellules d'une rangée sous une cellule du total fusionnée sur plusieurs colonnes, `"etendue"`, ou pour une rangée d'un autre tableau, `"tableau"`), `colonnes` (où ce calcul vaut), `lecture` (comment la structure l'a lu : `portee`, `niveau-imprime`, `paires`, `sous-totaux-implicites`, `total-cumule`…), et `diviseur` (2 ou 3) pour une nomenclature à niveaux complets. Absent d'un tableau sans total.
- **`bloc_legende`** : l'identifiant du bloc qui sert de légende au tableau : un titre, ou un paragraphe de 200 caractères au plus, imprimé juste au-dessus (moins de 40 points) sur la même page. Le texte reste dans ce bloc.
- **`defauts`** : les cellules qui violent un invariant de l'extraction, `[rangée, colonne, défaut]` (`deux-montants` : deux montants lus dans une cellule, imprimés à deux hauteurs, ou côte à côte et lus comme un seul nombre de cinq groupes de chiffres ou plus, quand aucun montant n'atteint 10^12 ; un montant coupé sur deux lignes, « 163 788 » puis « 024 », est aussi signalé ; `hors-colonne` : un montant hors de l'alignement des autres montants de sa colonne). Absent d'un tableau sans défaut.
- Dans `rangees`, deux champs encore : **`code`**, le code en tête du libellé (« 06 », « 05-83 », « 11.01 », « 178_06 » ; « Action n° 02 : … » donne « 02 ») ; **`ligne_nom`**, le nom d'une ligne d'une rangée sur plusieurs lignes, quand l'en-tête des libellés l'imprime en légende (« Prévision LFI », « Consommation »). Dans `calculs`, **`verifiees`** : les colonnes où le contrôle a pu sommer (le total et ses termes y sont lisibles).
- **`notes`** : les lignes de note propres au tableau (« * Un signe positif représente une économie… »), sorties des lignes. Une note « * … » imprimée juste sous le tableau, hors de sa grille, y va aussi, si elle est sur la dernière page du tableau et si le tableau porte l'appel avec le même nombre d'étoiles (« SOLDE** » pour « ** … »).
- **`famille`** : pour un tableau d'une famille qui a un schéma, ce que mesurent ses rangées et ses colonnes en dimensions nommées (plus bas, « Schémas de famille »).

### Observations : le format long

Chaque tableau donne aussi ses **observations** : une par nombre de `valeurs`, et une par cellule d'une colonne de montants qui dit qu'un nombre manque (« nc », « nd », « - », « ε »). Elles se calculent entièrement à partir du tableau et de `controles.json` (`structure.observations`) : elles ne peuvent pas diverger de la grille. On les lit à deux endroits :

- dans **`tableaux.jsonl`**, sur la ligne de leur tableau (`observations`, un champ vide y est omis), servie seule à `tableaux/<id>.json` (son chemin est `fichier` dans `plan.json` ; section 2, « Servir un tableau ») ;
- dans **`observations.parquet`**, toutes les observations d'une collection, décrites par son **`datapackage.json`** (Frictionless Data Package : schéma, clé primaire, licence, sources). Parquet est typé, compressé et rangé par colonnes : pandas, R ou DuckDB le lisent tel quel, et DuckDB l'interroge à distance par HTTP.

| Champ | Type | Sens |
| --- | --- | --- |
| `doc`, `tableau` | texte | le document et le tableau (dans le Parquet ; une fois en tête de la ligne d'un tableau) |
| `rangee`, `colonne` | entier | la cellule dans `lignes` ; avec `doc` et `tableau`, la clé de l'observation |
| `page` | entier | la page du PDF où la rangée est imprimée |
| `valeur` | nombre | le nombre ; vide quand la cellule dit qu'il manque |
| `etat` | texte | `nc`, `nd` ou `neant` (« - », « ε ») quand le nombre manque |
| `texte` | texte | la cellule telle qu'imprimée |
| `unite` | texte | l'unité du tableau, ou celle que l'en-tête de la colonne imprime (« (en millions d'euros) ») |
| `rangee_code`, `rangee_libelle`, `rangee_chemin` | texte, texte, liste | le `code` et le dernier élément du `chemin` de la rangée, puis le `chemin` entier |
| `ligne`, `ligne_nom` | entier, texte | la ligne d'une rangée imprimée sur plusieurs lignes, et son nom |
| `colonne_libelle`, `colonne_chemin` | texte, liste | le dernier élément du chemin de la colonne, puis le chemin entier |
| `agregat` | booléen | total, sous-total ou parent : ne pas l'additionner avec ses termes |
| `role` | texte | `dont` (une partie d'une autre rangée) ou `ecart` (une différence), vide pour une donnée |
| `controle` | texte | ce qu'en dit `totaux-tableaux` : `verifie` (un total qui retombe, ou un de ses termes), `ecart-structure`, `ecart-source`, `ecart-reconnu` (faute de la source vérifiée et signalée) ; vide si aucun total vérifiable ne couvre la cellule |
| `defaut` | texte | l'invariant de l'extraction que la cellule viole (`defauts`) ; deux montants lus comme un seul nombre n'ont pas de valeur, donc pas d'observation |

Pas d'observation pour une rangée de rôle `groupe`, `entete` ou `suite`, ni pour un pourcentage ou un code (ils sont `null` dans `valeurs`).

Une observation générique ne suffit pas à croiser des éditions : son chemin est du texte libre, et un même code désigne des rangées différentes selon le programme (« 06 Diplomatie de défense » au programme 144, « 06 Surcoûts liés aux opérations extérieures » au programme 178). C'est le rôle des schémas de famille.

**D'où vient ce modèle.** Le problème a trois couches de maturité inégale. La structure physique (où sont les cellules) a ses outils, imparfaits (`find_tables` de PyMuPDF, Camelot, Docling). La structure logique suit le *tableau abstrait* de Xinxin Wang ([thèse, Waterloo, 1996](https://uwspace.uwaterloo.ca/handle/10012/10962)) : un arbre pour les rangées, un pour les colonnes, chaque valeur désignée par un chemin dans chacun (`rangees`, `colonnes_chemins`), avec les calculs explicites entre cellules de HiTab ([Cheng et al., ACL 2022](https://aclanthology.org/2022.acl-long.78) ; `calculs`). La sémantique est réglée par des normes : une observation par ligne (*tidy data*), des dimensions, une mesure et des attributs comme un cube SDMX ou RDF Data Cube, et pour les budgets le [Fiscal Data Package](https://specs.frictionlessdata.io/fiscal-data-package/) (classifications, phase `propose`, `vote`, `execute`), dont les schémas de famille reprennent les noms. Pourquoi des observations pour tous les tableaux et des schémas seulement pour certains : les familles sont nombreuses mais concentrées. Sur 81 211 tableaux (mesure de 2026), en regroupant ceux dont l'en-tête a les mêmes mots, 3 007 groupes ; 28 portent la moitié des nombres, 299 en portent 90 %, et la plus grosse (crédits par action, 8 % des nombres) s'écrit de 111 façons. Un schéma par famille ne couvrira jamais tout ; le reste se lit sans schéma.

### Schémas de famille : des dimensions nommées

Un **schéma de famille** dit, une fois pour une famille de tableaux, comment ses rangées et ses colonnes se rangent en dimensions nommées et stables d'une édition à l'autre, avec les noms du [Fiscal Data Package](https://specs.frictionlessdata.io/fiscal-data-package/) quand il en a. C'est un fichier déclaré, écrit à la main avec ses sources et relu comme les correspondances : `referentiels/schemas/<famille>.json`. Il nomme les parseurs de collection dont il lit les documents (`parseurs`) : `build` l'applique à chacun, après la structure (`lpa38/schemas.py`), sans relire la grille ; il lit `rangees` (`code`, `ligne`, `chemin`), `colonnes` et le texte des cellules. Chaque forme d'un schéma se reconnaît (`reconnaitre` : le titre au-dessus du tableau, sa première colonne `colonne_0`, et `colonnes`, un motif ou une liste de motifs que doit chacun imprimer l'une des colonnes suivantes), puis se lit de l'une de deux façons :

- **par niveaux** (`niveaux`, `lectures`) : la rangée se nomme par son code (programme, action…), la colonne par son rang dans un groupe ou par son libellé ;
- **par libellé** (`libelle`) : chaque rangée est l'entité que nomme sa première colonne (sans marque d'appel de note : « Total* » donne « Total » ; telle qu'imprimée avec `libelle_brut`), sous le nom de dimension que donne `libelle` ; chaque colonne est nommée par le premier de ses `colonnes` dont le `motif` reconnaît son libellé : une `grandeur` et ses dimensions fixes (`nature`, `unite`), celles que le libellé imprime (`lus` : un motif par dimension, son premier groupe lu dans le libellé tel qu'imprimé), et `exercice` quand elle en a un (l'année imprimée dans le libellé, hors des mentions `lus` ; sinon celle du document, `N`, ou aucune, `imprime`). Une colonne de texte (`dimension`) n'est pas une mesure : son texte devient une dimension de la rangée (le numéro d'une mesure, un commentaire, une unité). Quand la première colonne est elle-même une colonne de texte, la rangée n'a pas de libellé. Une rangée par libellé non vide, ou par ligne non vide (`"rangees": "toutes"`), ou seulement par libellé que reconnaît l'un des `motifs` de la forme, qui donne ses dimensions à la rangée (`"rangees": "motifs"` : les totaux d'un tableau ; un tableau qui n'en imprime aucun n'est pas de la forme).

Une forme lue par ligne peut dire, par une colonne de texte (`suite` : l'unité des indicateurs), qu'une ligne n'est pas une rangée. Une ligne qui redit l'en-tête (`en_tete_repete` : cette colonne imprime son propre libellé, « Unité », et chaque cellule lue un libellé de colonne de la forme) n'est pas lue. Une ligne où cette colonne est vide n'est pas lue sans valeur ; avec des valeurs qui ne tombent que sous des cellules de la rangée du dessus vides ou sans valeur, elle continue cette rangée : elle garde ses dimensions et porte son rang (`ligne`, à partir de 2). Une cellule dit une valeur quand elle imprime un nombre (suivi ou non d'un appel de note, « 84,8* »), ou un état que le schéma déclare (`etats` : « sans objet », « ns », « nd »…) ou que disent les observations.

**Le contexte d'un tableau** (`contexte`) : ce que le tableau n'imprime pas, mais que disent les blocs autour de lui (titres de partie, titre au-dessus et sa numérotation, en-tête de sa première colonne, blocs de texte qui le suivent), en dimensions nommées dans `famille.contexte`. Le schéma le déclare par des règles, lues dans l'ordre sur chaque bloc (hors `ignores` : en-têtes et pieds de page), sans nom de document (`lpa38/schemas.py`, `contexte_tableaux`) :
- **ce qu'une règle lit** : sa source (`blocs` : un type de bloc, `texte` pour tout bloc de texte, `cadre` pour un tableau que le schéma ne lit pas, tout son texte, `en-tete` pour l'en-tête de la première colonne d'un tableau qu'il lit, quand elle porte le libellé des rangées), ce qu'elle exige du contexte (`si`), sa longueur (`longueur`), le bloc précédent (`precedent`), son motif (`motif`, au début du texte ou partout avec `cherche`), ce qu'elle exclut (`sauf`), les groupes qui doivent être lus (`plein`). Une seule règle d'un `groupe` agit sur un bloc ;
- **ce qu'elle fait** : elle efface (`efface`), pose des dimensions (`pose`, par des modèles : « {1} » un groupe du motif, « {texte} » le texte du bloc, « {id} » son identifiant, « P{1} »), les lit dans le bloc suivant (`suivant`), coupe une dimension devant un motif (`coupe`), met en attente ce que prendra le prochain tableau lu (`attend` : le titre d'un indicateur ; `extrait` en retire le point de vue), le complète (`complete`), commente le tableau courant (`commente` : le premier bloc de précisions méthodologiques), et arrête la lecture du bloc (`arret`) ;
- **ce que reçoit un tableau lu** : les dimensions gardées (`garde`) et celles qui l'attendent ; sans rien qui l'attende, il continue le tableau courant (`"suite": true`) ; sinon son contexte est vide (`{}`). Un tableau sur lequel une règle s'arrête (hors de la partie qu'elle lit) n'a pas de contexte.

`reconnaitre` dit aussi `libelles` : un motif sur l'en-tête entier, ses libellés de colonnes (normalisés) dans l'ordre, joints par « | ». Il fixe le rang d'une colonne (« Unité » parmi les trois premières). Et encore `unite`, un motif sur l'unité du tableau (« millions », « milliers »), et `rangee`, un motif que doit imprimer l'une des rangées dans l'une de ses trois premières cellules (un code de ligne budgétaire).

Une colonne reconnue sans grandeur ni dimension n'est pas lue : c'est ainsi qu'on écarte « Écarts… », « Mesures nouvelles… ». Son exercice peut être `requis` : une seule année imprimée, sinon la colonne n'est pas lue (aucune année, ou deux en-têtes fondus, « Prévision 2019 Prévision 2020 »). `selon_exercice` fixe des dimensions par l'écart de l'exercice à l'année du document (« Prévision 2025 » au PLF 2026 est la prévision révisée : `"N-1": {"reference": "revise"}`). `unite_colonne_0` lit l'unité dans l'en-tête de la première colonne (« En Md€ ») : c'est celle de toutes les colonnes lues (`unite`).

Quand une rangée tient sur plusieurs lignes, la forme les assemble (`"rangees": "assemblees"`) :
- **le libellé** est le texte des colonnes avant la première colonne lue ; une ligne sans montant dans les colonnes lues, dont le libellé ne commence pas une rangée (`nouvelle`, un motif sur le texte imprimé), en finit le libellé ;
- **une colonne empilée** (`empilee`) imprime deux montants de la rangée l'un sous l'autre (LFI, puis LFI+LFR) : la rangée s'étend sur les lignes suivantes qui n'ont de montant que dans cette colonne, et le second montant prend les dimensions d'`empilee` (`"reference": "lfi-lfr"`) ;
- **chaque ligne lue** porte son rang dans la rangée (`ligne`, à partir de 1) : une rangée commence à sa ligne 1 ;
- **puis le libellé se lit** : son code en tête (`code`, le premier groupe du motif ; `libelle` est ce qui suit), son intitulé (`intitule` : les motifs qu'on en retire, un rang « A. », une formule « (A.1 – B.1) »), ses dimensions par motif (`sections` : la première qui reconnaît le libellé vaut pour sa rangée et les suivantes, à partir de `defaut` ; `motifs` : pour elle seule) et son groupe (`groupe` : le libellé de la dernière rangée sans code au-dessus). Une rangée sans libellé ni code n'est pas lue ;
- **une colonne qui redit les dimensions d'une précédente** n'est pas lue : un en-tête qui déborde sur la suivante (« évaluations révisées pour 2005 », sous « Écarts entre les évaluations… »).

Les schémas :


- **`credits-par-action`** (PAP et RAP). Cinq formes : la récapitulation de la mission par programme et action (`programme-et-action` : le programme est une rangée), la même par programme et titre (`programme-et-titre` : seul le total de la mission est lu), la présentation de chaque programme par action et titre (`action-et-titre` : le programme est dans l'en-tête de page, AE ou CP et l'exercice souvent dans le titre au-dessus du tableau), sa reprise dans la justification au premier euro (`premier-euro` : « Éléments transversaux au programme », « Éléments de synthèse du programme » depuis 2019 ; titre 2 et autres titres), et, aux RAP, les totaux de la récapitulation des crédits et des emplois par programme (`total-mission`, lue par libellé : les rangées « Total exécution » et « Total prévision » seules, `"rangees": "motifs"` ; « AE Loi de règlement » et l'écart AE LR / AE RAP ne sont pas lus). Chaque forme a ses lectures, choisies par le document (PAP ou RAP), par l'en-tête et par les titres au-dessus : une rangée par entité et les exercices en colonnes (PAP 2006 à 2022, RAP 2006), ou chaque rangée sur deux lignes (LFI N-1 puis PLF N aux PAP depuis 2023 ; prévision puis consommation aux RAP depuis 2007). Il se lit par niveaux.

  Les deux présentations par action et titre :
  - **Reconnues** à leur première colonne (« Numéro et intitulé de l'action », ou « Action / Sous-action LFI N-1 » aux PAP depuis 2023 ; « Action / Sous-action » seul pour la justification au premier euro) et à une colonne de titre. La justification au premier euro se reconnaît d'abord, à l'un des trois derniers titres au-dessus (`reconnaitre.contexte`) ; ses tableaux ne sont pas des présentations. Les tableaux de la justification par action (« Action / Sous-action Prévision LFI y.c. FdC et AdP Réalisation », RAP depuis 2023) ne sont pas lus : leurs colonnes sortent décalées.
  - **Le titre d'une colonne** se lit dans toutes les lignes de son en-tête (« Titre 2 / Dépenses / de personnel »). Une colonne dont l'en-tête nomme plusieurs titres (« Titre 2 Autres titres Total », fondus dans une cellule) ou imprime des montants, dont une cellule d'une rangée lue tient deux montants (« 0 3 088 167 542 » : une colonne vide a pris ceux de sa voisine), et deux colonnes du même titre, de la même grandeur et de la même référence, ne sont pas lues : on ne sait ce qu'elles mesurent (écart `en-tete-fondu`).
  - **La phase** : celle de la lecture, ou de chaque ligne de la rangée. Au RAP 2006, la justification au premier euro imprime un tableau par phase, que dit le dernier titre au-dessus (« Loi de finances initiale », « Crédits ouverts », « Consommation ») ; « Crédits ouverts » n'a pas de phase dans le schéma : il n'est pas lu (`"colonnes": []`). Aux RAP depuis 2007, les totaux du bas du tableau sont chacun sur une ligne : leur libellé dit leur phase (`totaux` : « … prévus en LFI » votés, « … consommés » exécutés ; « … ouverts » n'est pas lu).
  - **Les rangées** : une rangée dont le libellé imprime des montants (sortis de leur colonne) n'est pas lue (`plusieurs-montants`), ni deux rangées aux mêmes dimensions (`rangee-double` : deux tableaux fondus, une légende de lignes perdue).
  - **Le total** est celui du programme (niveau `programme`), pas de la mission.
- **Les tableaux récapitulatifs des *Voies et moyens* tome II**, imprimés dans la présentation générale de chaque édition depuis le PLF 2009 : un schéma par série d'indicateurs agrégés (section 9, du même nom). Leur intitulé et leurs colonnes changent d'une édition à l'autre : on les reconnaît à leurs colonnes, sans nommer de document. Ils se lisent par libellé.

  | Schéma | Forme : colonnes reconnues | Rangée | Colonnes |
  | --- | --- | --- | --- |
  | `depenses-fiscales-par-impot` | `par-impot` : Impôt · Coût N-2 · Coût N-1 · Coût N (une liste de mesures, « Impôt · Numéro · … · 2024 », n'imprime pas « Coût ») | `impot` (une ligne « dont » aussi) | `cout` |
  | `depenses-fiscales-par-mission` | `par-mission` : Mission · Coût (« Coût en millions d'euros », « Coût N » ou « N ») · Nombre ; depuis le PLF 2023 : · CP · Ratio | `mission` | `cout`, `nombre` (`mesures`), `credits-paiement` (`nature` : `prevision`), `ratio` (`%`) |
  | | `ecart-mission`, depuis le PLF 2023 : Mission · Prévision PLF N-1 · Exécution PLF N · Évolution spontanée · Changement de méthode · Commentaire | `mission`, `commentaire` | `cout` (`nature` : `prevision`, `realisation`), `ecart-evolution-spontanee`, `ecart-changement-methode`, sans `exercice` |
  | `depenses-fiscales-par-fiabilite` | `par-fiabilite` : Fiabilité · PLF N | `fiabilite` | `nombre` (`mesures`) |
  | `depenses-fiscales-plus-couteuses` | `plus-couteuses` : Ordre · Numéro de la mesure · Mesure · Chiffrage pour N | `rang`, `numero`, `intitule` | `cout` |

  L'exercice d'une colonne est l'année que son libellé imprime, sinon celle du PLF (« Coût en millions d'euros », « Nombre »). Le tableau d'écart n'en a pas : ses coûts sont ceux de l'année N-2, que seul le paragraphe au-dessus imprime (« L'évaluation de l'année 2024… »). La nature d'un coût n'est une dimension que si l'en-tête l'imprime. Ce que le tableau ne dit pas, la série le lit ailleurs, et le prouve (section 9, « Les indicateurs agrégés »).
- **`indicateurs-performance`** (PAP et RAP, 2006 à aujourd'hui, niveaux mission et programme) : le tableau d'un indicateur de performance. Une forme, `indicateur`, reconnue à une colonne « Unité » parmi les trois premières, suivie d'une colonne qui imprime une année ou « Cible » (`libelles`), où qu'il soit dans le document. Elle se lit par libellé, une rangée par ligne non vide : `intitule` (le sous-indicateur, tel qu'imprimé, marques d'appel comprises), `unite`, et aux RAP récents `atteinte_cible` (colonnes de texte). Quand l'unité est la première colonne, la rangée n'a pas d'`intitule` : c'est l'indicateur, dont le titre est au-dessus du tableau. Chaque colonne datée a la grandeur `valeur`, sa `nature` quand l'en-tête l'imprime (`realisation`, `realisation-provisoire`, `prevision`, `prevision-actualisee` — « actualisée », ou « Prévision mi 2008 » —, `cible`), sa `reference` (« PAP 2025 », « mi 2008 », « LFI 2008 ») et son `exercice`, l'année imprimée hors de la référence (`imprime` : « Prévision PAP 2025 » n'en a pas). Une colonne qui n'imprime ni nature ni année n'est pas lue (« Périmètre »). Une ligne sans unité qui complète les cellules vides ou sans valeur de la rangée du dessus la continue (`suite`, `ligne`) ; une ligne qui redit l'en-tête, ou sans unité ni valeur, n'est pas lue. Ce que le tableau ne dit pas, le schéma le lit autour de lui (`famille.contexte`) : la partie (`niveau` : `mission` ou `programme` ; `programme`), l'objectif (`objectif_numero`, `objectif`), l'indicateur dans le titre au-dessus sous toutes ses formes (`indicateur_numero`, `indicateur`, `point_de_vue`), le premier bloc de précisions méthodologiques et d'analyse qui suit (`methodologie`, `analyse`), ou `suite` pour un tableau qui continue l'indicateur du précédent ; seuls les tableaux d'une partie performance ont un contexte. Ce que vaut une cellule (un nombre, une durée « 5h05 », « nd », un seuil, une précision « (p) ») reste dans la série (section 9, « La série `indicateurs-performance` »).

- **`recettes-fiscales`** (*Voies et moyens* tome I, PLF 2006 à aujourd'hui) : les tableaux des recettes de l'État. Quatre formes, lues par libellé, aux rangées assemblées (une rangée peut tenir sur plusieurs lignes). Chaque colonne lue a la grandeur `recette`, sa `nature` (`realisation` pour l'exécution, `prevision` sinon), sa `reference` (`execution`, `lfi`, `lfi-lfr`, `lfr`, `revise`, `plf`) et son `exercice`, l'année imprimée (une seule ; une LFR qui n'en imprime pas, « LFR 1 », vaut pour N-1). Les colonnes d'écart, de variation et de mesures ne sont pas lues.

  | Forme | Reconnue à | Rangée | Colonnes |
  | --- | --- | --- | --- |
  | `synthese` : le tableau récapitulatif des recettes du budget général, PLF 2006 à 2022 | l'unité « millions » et une colonne « Désignation des recettes » | `libelle`, `intitule` (sans le rang « A. », « 3bis », ni la formule), `categorie` par section : A. brut, B. (ou « A déduire ») `remboursements-degrevements`, C. (ou A'.) `net`, D. `non-fiscal`, E. `prelevement`, F. et totaux `autre` ; « … net des restitutions » est net | Exécution N-2 (depuis 2009), Évaluation initiale ou LFR N-1, révisée N-1, proposée N ; LFI et LFI+LFR empilés aux PLF 2021 et 2022 (`empilee`) |
  | `synthese-md` : la synthèse des recettes nettes, depuis le PLF 2020 | « Md€ » en tête, des colonnes « Exécution », « Révisé AAAA », « PLF », une rangée « Recettes fiscales nettes » (les tableaux fondus des PLF 2015 à 2018 ne sont pas lus) | `libelle`, `categorie` (`net` ; `non-fiscal`, `autre` pour les recettes de l'État) | Exécution N-2, LFI N-1, LFR N-1, Révisé N-1, PLF N ; `unite` lue en tête (« En Md€ ») |
  | `sous-tableau` : le détail d'un impôt (IR, TICPE ou accises, TVA…), depuis le PLF 2019 | « En Md€ » ou « en M€ » en tête, des colonnes « Exécution » et « Prévision » | `libelle`, `categorie` par le libellé (brut, net, remboursements) | Exécution N-2, Prévision N-1 (`revise`), Prévision N (`plf`) ; `unite` lue en tête |
  | `ligne` : les recettes par ligne budgétaire, PLF 2006 à 2022 | l'unité « milliers », une colonne « Désignation des recettes » ou « Évaluation », une rangée de code 1xxx | `code` (la ligne budgétaire), `libelle`, `intitule` (sans ce que la cellule a pris de la rangée suivante, « Remboursements et dégrèvements… »), `groupe`, `categorie` `brut` | comme `synthese` |

  Les montants du PLF 2006 s'impriment avec un point de milliers (« 340.289 ») : `valeurs` les lit (section 7, `valeurs`), et la série lit `valeurs`. Ce que le tableau ne dit pas (quelle clé suit une rangée d'une édition à l'autre, quelles lignes d'un tableau de détail la série retient) est dans la série (section 9, « La série `recettes-fiscales` ») ; les sous-sections en texte des éditions depuis le PLF 2023 restent des enregistrements (section 8).

Un tableau lu par un schéma reçoit **`famille`** :

```json
"famille": {"nom": "credits-par-action", "forme": "programme-et-action", "lecture": "rap-deux-lignes", "mission": "Défense",
  "rangees": [[1, {"niveau": "programme", "intitule": "Environnement et prospective de la politique de défense",
                   "programme": "P144", "phase": "vote", "reference": "lfi-yc-fdc"}], …],
  "colonnes": [[1, {"grandeur": "ae", "titre": "total", "exercice": 2014}], …],
  "ecarts": [[96, "une-ligne"]]}
```

Et, lu par libellé :

```json
"famille": {"nom": "depenses-fiscales-plus-couteuses", "forme": "plus-couteuses",
  "rangees": [[0, {"rang": "1", "numero": "200302", "intitule": "Crédit d’impôt en faveur de la recherche"}], …],
  "colonnes": [[3, {"grandeur": "cout", "exercice": 2026}]], "ecarts": []}
```

- **`rangees`** et **`colonnes`** : ce que chaque rangée et chaque colonne nommées mesurent. La cellule `[i, j]` est dans la famille quand sa rangée et sa colonne le sont ; ses dimensions sont celles de sa colonne, complétées par celles de sa rangée (une colonne « Total y.c. FdC et AdP » fixe la `reference` de la phase votée).
- Les niveaux se lisent aux codes : trois chiffres pour un programme (`P178`), deux pour une action (`P178-06`, aussi « 178_06 »), deux et deux pour une sous-action (`P178-06-83`, « 06-83 » ou « 06.83 ») ; un « Total » est le niveau `mission` dans une récapitulation, `programme` dans une présentation par action et titre. Le programme d'une action vient de la rangée du programme au-dessus (forme `programme-et-action`, même dans un tableau qui en continue un autre) ou de l'en-tête de page (formes `action-et-titre`, `premier-euro`).
- **`ecarts`** : ce que le schéma attend et que la structure ne donne pas, rangée par rangée : `rangee-sans-niveau` (une rangée chiffrée sans code ni total), `une-ligne` (une ligne là où il en faut deux, aux RAP, hors action « (ancien) » ou « (nouveau) »), `trop-de-lignes`, `sans-programme`, `plusieurs-montants` (des rangées fondues en une cellule : rien n'en est lu), `en-tete-fondu` (des colonnes dont on ne sait quel titre elles mesurent : elles ne sont pas lues), `rangee-double` (deux rangées d'une présentation aux mêmes dimensions : aucune n'est lue). Un écart est un défaut de structure, à régler dans le parseur ; il n'est jamais deviné. Ils sont comptés dans `lpa38 regles` (`schema-credits-par-action-<ecart>`).

Le paquet de la collection reçoit une ressource par famille, **`<famille>.parquet`** (`credits-par-action.parquet`, `indicateurs-performance.parquet`, `depenses-fiscales-par-impot.parquet`…), une ligne par observation de la famille, avec les champs que le schéma déclare (`champs`, repris dans `datapackage.json`). Sa clé (`doc`, `tableau`, `rangee`, `colonne`) est aussi une clé étrangère vers `observations` : elle renvoie à la cellule, donc à la page. L'unité : celle que la colonne ou la rangée déclare (`mesures` ; l'unité d'un sous-indicateur), sinon celle de l'observation, sinon celle du schéma (`unite`). Pour `credits-par-action` :

| Champ | Sens |
| --- | --- |
| `doc`, `tableau`, `rangee`, `colonne` | la clé de l'observation générique |
| `forme` | `programme-et-action`, `programme-et-titre`, `premier-euro`, `action-et-titre` ou `total-mission` |
| `exercice` | l'année budgétaire du montant (FDP : *fiscalPeriod*) |
| `phase` | `propose` (PLF), `vote` (LFI), `execute` (consommation) (FDP : *proposed*, *approved*, *executed*) |
| `reference` | le montant précis : `plf`, `lfi` (hors fonds de concours), `lfi-yc-fdc` (y compris fonds de concours et attributions de produits), `prevision-rap` (prévision totale en gestion rappelée au RAP), `execution` |
| `grandeur` | `ae` ou `cp` |
| `niveau` | `mission` (total d'une récapitulation), `programme` (aussi le total d'une présentation par action et titre), `action`, `sous_action` : ne pas additionner deux niveaux |
| `mission`, `programme`, `action`, `sous_action` | la classification administrative : la mission telle que le document la nomme, puis `P178`, `P178-06`, `P178-06-83` (les clés `programme:P178` et `action:P178-06` de la nomenclature budgétaire et des séries) |
| `titre` | la classification économique : `T2` (personnel), `T3`, `T5`, `T6`, `T7`, `hors-T2` (« Autres titres »), `total` (tous titres) |
| `intitule` | l'intitulé imprimé de la rangée, sans son code |
| `montant`, `etat`, `unite` | le montant (vide quand la cellule dit qu'il manque : `etat`), son unité (`€`) |

Pour suivre une action d'une édition à l'autre : `SELECT exercice, phase, reference, montant FROM 'credits-par-action.parquet' WHERE action = 'P178-06' AND grandeur = 'cp' AND titre = 'total' AND forme = 'programme-et-action'` (la présentation par action et titre et la justification au premier euro redisent ces montants). La série `credits-budgetaires` (section 9) lit les formes `programme-et-action`, `programme-et-titre`, `total-mission`, `action-et-titre` et `premier-euro` de ce schéma.

### Tableau coupé par un changement de page

Un tableau qui continue sur la page suivante reste **un seul tableau**. Il garde l'identifiant de sa première page, liste ses `pages` et note où il continue dans `suite`. On recolle deux morceaux quand le second ouvre la page suivante, a le même nombre de colonnes, et n'a pas d'en-tête, ou le même en-tête répété (gardé dans `repetes`, plus bas).

Si la première rangée de la page suivante ne remplit qu'une cellule, et pas la première, c'est la fin d'une cellule commencée en bas de la page précédente : elle est recollée à cette cellule (`rangees_recollees` les compte).

### En Markdown

Un tableau devient un tableau GFM. La légende (identifiant, titre, unité, pages) passe en italique au-dessus, et l'en-tête vient de `colonnes`. Les colonnes de nombres sont alignées à droite, une rangée de regroupement est en gras, et les notes suivent le tableau :

```markdown
_Tableau p015-t1 · (en millions d’euros) · tableau sur les pages 15 à 16_

| Missions | Prévision PLF 2025 | Exécution PLF 2026 | Évolution spontanée | Changement de méthode | Commentaire |
| --- | ---: | ---: | ---: | ---: | --- |
| Action extérieure de l’État | 0 | 0 | 0 | 0 |  |
```

### Ce qui est réimprimé en haut de page

Quand un tableau continue sur une autre page, le PDF réimprime souvent son en-tête et son unité, parfois aussi la légende qui le précède (« Augmentation (+) ou diminution (-) des recettes fiscales… (en M€) »). On les retire des lignes et du corps de la page, mais on les garde, page par page, dans `repetes` (`en_tetes`, `unite_brut`, `legende`) : rien de ce qui est imprimé ne disparaît sans trace. Une légende ne compte comme réimprimée que si elle reprend mot pour mot le paragraphe qui précède le tableau sur sa première page.

```json
"repetes": [{"page": 215, "en_tetes": [["Numéro", "Dépense fiscale", "Chiffrage 2026"]], "unite_brut": "(en millions d'euros)"}]
```

### Tableau à filets horizontaux

Certains tableaux n'ont pas de filets verticaux : des filets horizontaux de même largeur séparent les rangées, sous un bandeau de fond qui porte l'en-tête. Ils sont reconnus à partir d'au moins trois filets empilés. Chaque bande entre deux filets est une rangée ; le bandeau, s'il touche le premier filet, est l'en-tête ; la dernière rangée, sans filet en dessous, va jusqu'à la fin du texte qui suit. Les colonnes viennent des blancs verticaux du texte.

### Un en-tête ambigu dans le PDF même

Page 17, le PDF imprime « Fondement juridique » sous « Dépenses fiscales », au-dessus de la troisième colonne. Pourtant, ce libellé chapeaute logiquement les colonnes Nature, Article et Texte. L'extraction est fidèle à la page : c'est la source qui est ambiguë. Ce cas relève d'une correction à la main (section 11), pas d'une règle du parseur.

## 8. Enregistrements : les données propres à un type de document

**Blocs et enregistrements ne jouent pas le même rôle.** Les blocs disent *ce qui est écrit*, dans l'ordre, pour tout document. Les enregistrements disent *ce que valent les champs*, pour un type de document connu. Ils sont tirés des blocs par un parseur dédié et renvoient toujours à eux. Une erreur de transcription se corrige dans les blocs ; une erreur d'interprétation (une valeur rangée dans la mauvaise année, un « nc » lu comme un zéro) se corrige dans le parseur ou dans l'enregistrement.

Certains documents sont des suites de fiches de même forme. Leur parseur en tire des **enregistrements** typés, chacun avec ses sources. Premier type : la fiche de dépense fiscale de *Voies et moyens* tome 2.

```json
{
  "type": "depense-fiscale",
  "numero": "110256",
  "intitule": "Réduction d'impôt au titre des investissements effectués dans le secteur du logement social dans les collectivités d'outre-mer et en Nouvelle-Calédonie",
  "rubriques": ["Impôt sur le revenu", "Calcul de l'impôt", "Réductions d'impôt et crédits d'impôt"],
  "finalite": "Aider certains espaces géographiques (Outre-mer)",
  "chiffrages": [
    { "annee": 2024, "nature": "realisation", "brut": "15", "valeur": 15, "etat": "chiffre", "unite": "M€" },
    { "annee": 2025, "nature": "prevision",   "brut": "12", "valeur": 12, "etat": "chiffre", "unite": "M€" },
    { "annee": 2026, "nature": "prevision",   "brut": "12", "valeur": 12, "etat": "chiffre", "unite": "M€" }
  ],
  "creation": 2009,
  "derniere_modification": 2024,
  "fin_fait_generateur": 2029,
  "fin_incidence_budgetaire": 2030,
  "beneficiaires": { "brut": "891 Ménages", "nombre": 891, "unite": "Ménages" },
  "fiabilite": "tres-bonne",
  "norme_reference": "Absence de réduction d'impôt",
  "methode_chiffrage": "Simulation",
  "references": [{ "brut": "code général des impôts 199 undecies C", "texte": "code général des impôts", "article": "199 undecies C", "entite": "cgi:199-undecies-C" }],
  "mission_programme": { "brut": "Outre-mer/ P123 Conditions de vie outre-mer", "mission": "Outre-mer", "programme": "P123", "intitule_programme": "Conditions de vie outre-mer" },
  "sources": { "titre": "plf-2026-vm-t2#p061-b02", "finalite": "plf-2026-vm-t2#p061-b03", "chiffrages": "plf-2026-vm-t2#p061-t1", "champs": "plf-2026-vm-t2#p061-b04" },
  "page": 61
}
```

**`etat` d'une valeur** :

| Imprimé | `etat` | `valeur` |
| --- | --- | --- |
| `15` | `chiffre` | `15` |
| `ε` | `epsilon` (moins de 0,5 M€) | `null` |
| `nc` | `non-chiffre` | `null` |
| `nd` | `non-disponible` | `null` |
| `-` | `sans-objet` | `null` |
| `_` (PLF 2006 à 2008, à la place du « - » des éditions suivantes ; la légende ne le définit pas) | `sans-objet` | `null` |

Au PLF 2006, une police symbole mal encodée dessine « ε » mais le texte brut porte « đ » : la fiche lit `epsilon` (`brut` : « ε »), et la coquille `epsilon` corrige la cellule (section 11).

Un champ absent d'une édition (la finalité avant 2021, par exemple) est simplement omis : il ne vaut pas « inconnu ».

**`sources`** : le bloc d'où vient chaque partie de la fiche, par rôle : `titre`, `finalite`, `chiffrages` (la grille du coût), `champs` (les couples libellé / valeur). Une fiche coupée par un changement de page (PLF 2020) finit en haut de la page suivante : ses derniers champs forment un bloc `champs` sur cette page, et leurs valeurs vont dans la fiche commencée plus haut. Ce bloc est sa source `champs_suite` (et `autres_suite` pour des lignes qu'il n'a pas reconnues).

**Références juridiques.** Quand une fiche cite plusieurs articles d'un même code (« 244 quater B, 199 ter B, 220 B, 223 O-1-b », « L. 312-48 et L. 312-54 »), la liste est découpée en une entrée par article (`brut` garde le texte imprimé entier, `article` l'article découpé) ; les subdivisions d'un même article restent ensemble (« 150 VJ-1°, 2° et 3° », « 81-4° (a, b, c, d et e) »). `brut` et `article` gardent le texte imprimé, même d'une forme inhabituelle (« 31-I-1°o »). Seul `entite` est normalisé, pour rapprocher les éditions et les fiches : espaces et tirets deviennent un tiret, un point-virgule une virgule, et un tiret sépare « 1° » de la lettre qui suit (`cgi:31-I-1°-o`). On ne corrige donc jamais une citation pour la rendre comparable : c'est le rôle d'`entite`.

### L'évaluation préalable d'un article (`evaluation-prealable`)

Deuxième type : un article du projet de loi de finances et son évaluation préalable (annexe « Évaluations préalables des articles du projet de loi », PLF 2010 et suivants, parseur `evaluations-prealables@2010`). Le document est lu par le parseur générique, comme un document sans fiches ; ses enregistrements sont tirés ensuite de ses blocs, après les corrections (`lpa38/collection/evaluations_prealables.py`). Un titre ou une section mal lu se corrige donc dans les blocs (règle du parseur ou `corrections/`), jamais dans l'enregistrement.

```json
{
  "type": "evaluation-prealable",
  "numero": "4",
  "article": "Article 4",
  "intitule": "Aménagement de l'assiette de taux réduit de TVA applicable aux services de presse en ligne",
  "dispositif": ["p026-b03", "p026-b04", "p026-b05", "p026-b06"],
  "sections": [
    { "numero": "1", "titre": "Diagnostic des difficultés à résoudre et objectifs de la réforme envisagée", "blocs": ["p026-b08"] },
    { "numero": "1.1", "titre": "Situation actuelle", "blocs": ["p026-b09", "p026-b10", "p026-b11", "p026-b12"] },
    …
    { "numero": "4.2.1", "titre": "Incidences budgétaires (coûts/économies nets de la mesure proposée)", "blocs": ["p029-b11", "p029-b12", "p029-t1"] },
    …
    { "numero": "6.3", "titre": "Modalités de suivi de la disposition (durée d’application, évaluation)", "blocs": ["p030-b04", "p030-b05"] }
  ],
  "incidences_budgetaires": ["p029-t1"],
  "references": [{ "entite": "cgi:298-septies", "zones": ["dispositif", "3.2"], "source": "plf-2018-ep#p026-b03" }],
  "depenses_fiscales": [],
  "sources": { "titre": "plf-2018-ep#p026-b02", "dispositif": "plf-2018-ep#p026-b03", "incidences_budgetaires": "plf-2018-ep#p029-b11" },
  "page": 26
}
```

- **`numero`** : le numéro de l'article, normalisé (« Article 1er » donne `1`), unique dans le document : corrections et signalements visent l'enregistrement par lui. **`article`** garde le texte imprimé (« Article 4 », « ARTICLE 4 » depuis le PLF 2023). Un numéro d'article ne suit pas une entité d'une édition à l'autre : l'article 4 du PLF 2018 n'a rien à voir avec celui du PLF 2019.
- **Le titre** : « Article n : intitulé », au niveau de titre le plus fréquent pour cette forme dans le document. Quand le titre n'imprime que « Article 30 : », l'intitulé est dans les titres de même niveau qui suivent (PLF 2010) : `sources.titre_suite` désigne le dernier.
- **`dispositif`** : les blocs du texte de l'article, entre son titre et le titre « Évaluation préalable de l'article ».
- **`sections`** : les sections du plan fixé par l'article 51 de la LOLF, dans l'ordre : `1` à `1.4`, `2` à `2.3`, `3` à `3.4`, `4`, `4.1` et ses `4.1.x`, `4.2`, `4.2.1`, `4.2.2`, `4.3`, `5` à `5.2`, `6` à `6.3` (les éditions anciennes en ont moins). Une section est un titre numéroté à un ou deux rangs, ou à trois sous `4.1` et `4.2`, dont le numéro suit celui de la section précédente : un « 1. » ou un « 1.1.1 » à l'intérieur d'une section reste un de ses blocs. `titre` est le titre imprimé, sans son numéro. `blocs` : du titre de la section (compris) jusqu'à la section suivante, sans en-têtes ni pieds de page. Un article sans plan (évaluation renvoyée à une autre annexe, article 1er obligatoire) a une seule section, de `numero` `null`, qui commence au titre « Évaluation préalable de l'article ».
- **`incidences_budgetaires`** : les tableaux de la section 4.2.1, désignés et non interprétés : on n'en tire aucun montant.
- **`references`** : les articles juridiques (`cgi:`, `cibs:`, `cdouanes:`, même forme d'`entite` que les fiches) modifiés, créés ou abrogés dans le dispositif (hors texte cité entre guillemets `« … »`, sauf en-têtes `« Art. X. »`, et hors ancres positionnelles « Après/Avant l'article X, il est inséré… ») ou dans la section « Liste des dispositions… » (`3.2`, ou `3.1` au PLF 2010, hors indexations induites et versions consolidées). Chaque entrée porte `entite`, `zones` (`dispositif`, `3.2`) et `source` (le premier bloc `doc-id#bloc-id`).
- **`depenses_fiscales`** : les numéros de dépenses fiscales (6 chiffres) explicitement cités dans un bloc ou tableau à contexte explicite (« dépense fiscale », « DF », « VMT2 »…) des sections `3.2` (Liste des dispositions), `4.2.1` (Incidences budgétaires) ou `4.3` (Méthode d'évaluation), avec `numero`, `section` et `source`.
- **`sources`** : `titre`, `dispositif` (son premier bloc), `incidences_budgetaires` (le titre de la section 4.2.1). `page` est la page du titre.

Le contrôle propre à ce type, `coherence-sommaire` (section 10), compare les articles lus à ceux du sommaire du document.

### La recette fiscale du *Voies et moyens* tome I (`recette-fiscale`)

Troisième type : une ligne budgétaire de recette fiscale de l'État que seul le texte imprime (collection `plf/voies-et-moyens-t1`, parseur `voies-et-moyens-t1@2006`). Les tableaux du tome I sont lus par le schéma `recettes-fiscales` (section 7) ; depuis le PLF 2023, l'édition n'imprime plus de tableau par ligne budgétaire, mais une sous-section structurée par ligne, « <Intitulé> (ligne XXXX) », en trois parties (RETOUR SUR N-2, LA RÉVISION… POUR N-1, L'ÉVALUATION PROPOSÉE POUR N). Comme les évaluations préalables, le document est lu par le parseur générique ; ses enregistrements sont tirés ensuite de ses blocs, après les corrections, et seulement quand aucun tableau par ligne budgétaire n'est lu (`lpa38/collection/vm_t1.py`).

```json
{
  "type": "recette-fiscale",
  "numero": "ligne:1406",
  "niveau": "ligne",
  "categorie": "brut",
  "code_ligne": "1406",
  "groupe": "Autres impôts directs et taxes assimilées",
  "intitule": "Impôt sur la fortune immobilière",
  "unite": "M€",
  "unite_brut": "texte",
  "extraction": "texte",
  "valeurs": [
    { "annee": 2024, "nature": "realisation", "reference": "execution", "brut": "2 739 M€", "valeur": 2739, "etat": "chiffre", "source": "plf-2026-vm-t1#p023-y196" },
    { "annee": 2025, "nature": "prevision", "reference": "revise", "brut": "2 965 M€", "valeur": 2965, "etat": "chiffre", "source": "plf-2026-vm-t1#p023-y252" },
    { "annee": 2026, "nature": "prevision", "reference": "plf", "brut": "3 095 M€", "valeur": 3095, "etat": "chiffre", "source": "plf-2026-vm-t1#p023-y308" }
  ],
  "sources": { "titre": "plf-2026-vm-t1#p023-y153" },
  "page": 23
}
```

- **`numero`** : `ligne:<NNNN>`, la ligne budgétaire à quatre chiffres que le titre de la sous-section imprime ; une sous-section de deux lignes (« (lignes 1705-1706) », donations et successions) en donne deux.
- **`groupe`** : le titre de niveau 1 ou 2 au-dessus (« Autres impôts directs et taxes assimilées »).
- **`valeurs`** : le premier montant de chaque partie (« 2 739 M€ », « 4,9 Md€ »), en millions d'euros ; `brut` garde le montant tel qu'imprimé, `source` le bloc qui l'imprime. Chaque point porte **`annee`** (celle du titre de la partie), **`nature`** (`realisation` pour le retour sur N-2, `prevision` sinon) et **`reference`** (`execution`, `revise`, `plf`). Une partie qui dit le montant « au même niveau » que la précédente le reprend (`brut` : « =… »).
- **`sources`** : `titre`, le titre de la sous-section.
- Le contrôle `ordre-lecture` avertit quand aucun tableau récapitulatif (formes `synthese` ou `synthese-md` du schéma) n'est lu.

## 9. Séries : agréger d'un document à l'autre

Une série suit une donnée d'un document à l'autre. Elle n'est jamais saisie à la main : `lpa38 series` la recalcule à partir de `corpus/` (les enregistrements, ou les tableaux qu'un schéma de famille a nommés, section 7) et d'un référentiel écrit à la main. Comme `corpus/`, elle est publiée sur R2 et suivie par empreinte dans `etat-corpus.jsonl`.

```
series/<serie>/
  serie.json           ce que vaut chaque colonne, édition par édition, et la preuve dans le PDF ;
                       `cles` : chaque clé, son intitulé courant et ses anciens intitulés, une par ligne
  entites.jsonl        une ligne par entité suivie : clé, numéros, intitulés, éditions, ruptures ;
                       `etats` (si la série en a), `evaluations` (depenses-fiscales), `points`
  entites.octets.json  la plage d'octets de chaque ligne ; sert entites/<clé>.json
  points.parquet       tous les points de la série, une colonne par champ
```

Les mêmes quatre fichiers pour chaque série, écrits par `lpa38/series/__init__.py` (`ecrire`). **Une adresse par clé, pas un fichier par clé** (section 2, « Servir un tableau ») : `series/<serie>/entites/<clé>.json`, clé encodée, est la ligne de l'entité, lue par un simple GET. C'est la question la plus courante (une entité dans le temps), et une ligne pèse quelques dizaines de Ko. `cles`, dans `serie.json`, sert à trouver la clé ; `adresse_entite` rappelle comment l'écrire. `points.parquet` sert aux questions sur toutes les clés à la fois (une année, un classement), en SQL. Dans une ligne, les `etats` et `evaluations` gardent l'ordre de la construction, les `points` sont rangés par année, grandeur, nature, référence, édition ; aucun ne redit la `cle`, que porte la ligne. Un dossier n'a qu'un type de clé : un impôt, une mission ont chacun le leur (plus bas, « Les indicateurs agrégés »).

**D'où vient un point.** `source` cite le passage : le tableau (`doc-id#pXXX-tYYY`) ou le bloc. Un point lu dans un tableau par un schéma (section 7) porte aussi `cellule`, la clé de son observation dans l'édition (`edition`) : `{"tableau": "p015-t107", "rangee": 17, "colonne": 4}`, la cellule `lignes[17][4]` de ce tableau. On vérifie ainsi un chiffre jusqu'à sa cellule, et jusqu'à sa page (`page` de l'observation). Le tableau de `cellule` est en général celui de `source` ; pour un indicateur de performance imprimé sur plusieurs tableaux, `source` cite le premier, `cellule` celui qui imprime le chiffre. Une rangée imprimée sur plusieurs lignes nomme la ligne qui imprime le nombre ; un montant resté en fin de libellé (PAP 2006, `_secours_actions`), la cellule du libellé. Dans `points.parquet`, `cellule` est une colonne composée (`cellule.rangee` en SQL). Les points tirés d'un enregistrement (fiches de `depenses-fiscales`, sous-sections en texte de `recettes-fiscales`) n'ont que leur `source`. Une cellule peut porter un point sans avoir d'observation : la série lit ce que `valeurs` laisse vide (un pourcentage, une durée « 4h27 », un nombre suivi d'un appel « 84,8* » ou d'une précision « 75,6 (**) »). Jamais deux montants lus comme un seul nombre (ceux que `valeurs` laisse vides) : la série lit leur cellule vide (`series.tableaux`).

### La série `depenses-fiscales`

Le coût de chaque dépense fiscale, et son nombre de bénéficiaires, d'une édition des *Voies et moyens* tome II à l'autre (PLF 2006 à 2026). Une ligne de `entites.jsonl`, sans ses `etats`, `evaluations` et `points` :

```json
{"serie": "depenses-fiscales", "cle": "df:110256",
 "intitule_courant": "Réduction d'impôt au titre des investissements effectués dans le secteur du logement social dans les collectivités d'outre-mer et en Nouvelle-Calédonie",
 "rubrique": "Impôt sur le revenu",
 "numeros": [{"numero": "110256", "de": 2010, "a": 2026}], "anciens_numeros": [],
 "editions": {"premiere": 2010, "derniere": 2026, "presentes": [2010, 2011, …, 2026], "trous": []},
 "intitules": [{"intitule": "Réduction d’impôt sur le revenu à raison des investissements dans le logement social et intermédiaire …", "editions": [2010]}, …]}
```

Les trois points de l'année 2024 (valeurs lues dans les éditions 2024, 2025 et 2026), avec leur `cle` comme dans `points.parquet` ; dans `points` de la ligne de l'entité, ils ne la redisent pas :

```json
{"cle": "df:110256", "grandeur": "cout", "annee": 2024, "nature": "prevision",   "nature_lue": "imprimee", "etat": "chiffre", "valeur": 17, "brut": "17", "unite": "M€", "edition": "plf-2024-vm-t2", "millesime": 2024, "numero": "110256", "source": "plf-2024-vm-t2#p066-t2"}
{"cle": "df:110256", "grandeur": "cout", "annee": 2024, "nature": "prevision",   "nature_lue": "imprimee", "etat": "chiffre", "valeur": 17, "brut": "17", "unite": "M€", "edition": "plf-2025-vm-t2", "millesime": 2025, "numero": "110256", "source": "plf-2025-vm-t2#p057-t3"}
{"cle": "df:110256", "grandeur": "cout", "annee": 2024, "nature": "realisation", "nature_lue": "imprimee", "etat": "chiffre", "valeur": 15, "brut": "15", "unite": "M€", "edition": "plf-2026-vm-t2", "millesime": 2026, "numero": "110256", "source": "plf-2026-vm-t2#p061-t1"}
```

- **On garde tous les points.** Une année reçoit en général trois points, de trois éditions : la prévision (`millesime` = année), la prévision révisée (`millesime` = année + 1), la réalisation (`millesime` = année + 2). L'écart entre ce qui était prévu et ce qui a été constaté est une information en soi.
- **`grandeur`** : `cout`, ou `beneficiaires` (plus bas).
- **`numero`** : le numéro imprimé dans cette édition. Après une renumérotation, il diffère de la clé.

**Nature d'un point.** Depuis le PLF 2020, la grille de chaque fiche imprime la nature de chaque année (`nature_lue` : `imprimee`). Avant, l'enregistrement garde `nature: null`, puisque la grille n'imprime rien. La série applique alors cette table, avec, pour chaque édition, le bloc qui la prouve (`serie.json`, `editions[].preuve`) :

| Éditions | Ce que dit le PDF | `nature_lue` |
| --- | --- | --- |
| PLF 2006 à 2008 | L'en-tête de colonnes imprime « Résultat estimé pour N-2 », puis « Évaluation » (2008 : « Chiffrage ») « pour N-1 » et « pour N ». | `en-tete` |
| PLF 2009 à 2017 | L'en-tête n'imprime que les années ; le texte dit seulement « Les montants indiqués sont soit des résultats constatés, soit des estimations ». | `interpretee` |
| PLF 2018 et 2019 | L'en-tête n'imprime que les années ; les chiffres-clés appellent le total de N-2 « montant définitif ». | `texte` |
| depuis le PLF 2020 | La grille imprime « Réalisation », « Prévision ». | `imprimee` |

N-2 vaut `realisation`, N-1 et N `prevision`. Pour 2009 à 2017, c'est une **interprétation**, par analogie avec les éditions qui l'impriment : `nature_lue` le dit sur chaque point. Le PLF 2006 nomme N-2 « résultat estimé » : la réalisation de ces années est elle-même une estimation.

### Le nombre de bénéficiaires

Chaque fiche donne un point de grandeur `beneficiaires`, parmi les mêmes `points` :

```json
{"cle": "df:100101", "grandeur": "beneficiaires", "annee": 2022, "nature": null, "annee_lue": "texte", "etat": "chiffre", "valeur": 124000, "brut": "124 000 Ménages", "unite": "Ménages", "categorie": "menages", "edition": "plf-2024-vm-t2", "millesime": 2024, "numero": "100101", "source": "plf-2024-vm-t2#p052-b07"}
```

- **Une édition, un point.** Le nombre vaut pour l'année N-2 de l'édition, sauf aux PLF 2006 à 2008. Chaque année reçoit donc un seul point, et non trois comme le coût.
- **`unite`** : la catégorie imprimée (« Ménages », « entreprises et ménages », « Locaux »). **`categorie`** : la même, sans typographie (`menages`, `entreprises`, `entreprises-et-menages`, `locaux`, `parcelles`, `vehicules`). Aux PLF 2006 à 2008, elle vient du champ « Bénéficiaires », imprimé à part du champ « Nombre de bénéficiaires ».
- **`etat`** : `chiffre` ; `non-determine` (« nd », « (nombre non déterminé) », « Non déterminé ») ; `sans-nombre` (la catégorie seule) ; `vide` (libellé imprimé sans valeur, PLF 2020) ; `absent` (pas de champ « Nombre de bénéficiaires », PLF 2006 à 2008). Un autre état est une anomalie `etat-autre`.
- **L'année**, prouvée édition par édition dans `serie.json` (`editions[].preuve_beneficiaires`) :

| Éditions | Ce que dit le PDF | `annee_lue` | `annee` |
| --- | --- | --- | --- |
| PLF 2006 à 2008 | Le libellé « Nombre de bénéficiaires » n'imprime pas d'année, et le texte ne la dit pas. | `non-imprimee` | `null` |
| PLF 2009 à 2019 | Le libellé l'imprime : « Bénéficiaires 2017 : ». Toujours N-2. | `libelle` | celle du libellé |
| depuis le PLF 2020 | La méthodologie dit : « Ce nombre concerne la dépense fiscale pour la première année chiffrée ». | `texte` | N-2 |

- **Le fond reste tel quel.** Quelques nombres s'écartent de leurs voisins d'un facteur 100 ou plus. Tous ceux qu'on a vérifiés sont imprimés ainsi. Quand une seule édition s'écarte, c'est signalé (`beneficiaires-isole`). On ne recopie rien, et il n'y a pas de contrôle `aberrant` pour cette grandeur.

### L'état d'une mesure, édition par édition

`etats`, dans la ligne de chaque mesure, a un état par édition : ce que la fiche imprime, sous une forme commune d'une édition à l'autre. Il est fait pour croiser les éditions sans relire 21 fichiers d'enregistrements.

```json
{"millesime": 2024, "edition": "plf-2024-vm-t2", "numero": "100101", "perimetre": "depense-fiscale",
 "intitule": "Déduction des versements effectués en vue de la retraite mutualiste du combattant",
 "impot": {"cle": "impot:impot-sur-le-revenu", "libelle": "Impôt sur le revenu"},
 "rubriques": ["Impôt sur le revenu", "Déductions et abattements pratiqués sur le revenu global", "Déductions"],
 "finalite": {"texte": "Aider les anciens combattants", "libelle": "finalite"},
 "mission": {"cle": "mission:monde-combattant-memoire-et-liens-avec-la-nation", "libelle": "Anciens combattants, mémoire et liens avec la Nation", "programme": "P169", "intitule_programme": "Reconnaissance et réparation …"},
 "missions_subsidiaires": [], "fiabilite": "bonne",
 "methode_chiffrage": "Reconstitution de base taxable à partir de données autres que fiscales", "changement_methode": false,
 "norme_reference": "Impôt sur le revenu au barème progressif sans application de la déduction",
 "creation": 1941, "derniere_modification": 2001,
 "fin_fait_generateur": {"annee": null, "bornee": false}, "fin_incidence_budgetaire": {"annee": null, "bornee": false},
 "references": [{"entite": "cgi:156-II-5°", "texte": "code général des impôts", "article": "156-II-5°"}],
 "categorie_beneficiaires": "menages", "observations": null, "source": "plf-2024-vm-t2#p052-b05"}
```

- **`perimetre`** : `depense-fiscale`, ou `modalite-calcul` pour une fiche de l'annexe « Chiffrages des mesures considérées comme des modalités de calcul de l'impôt » (PLF 2009 à 2019). Une modalité n'est pas une dépense fiscale : elle est hors des totaux. Ses points de coût et de bénéficiaires portent aussi `"perimetre": "modalite-calcul"` (le champ n'existe que sur eux), et la mesure liste ces éditions (`modalite_calcul`). Aux PLF 2006 à 2008, les modalités sont des tableaux ; depuis le PLF 2020, des lignes grisées de la table de correspondance : jamais des fiches.
- **`impot`** : `libelle`, la première rubrique imprimée (la casse varie d'une édition à l'autre) ; `cle`, la ligne de `depenses-fiscales-par-impot` qui reçoit la fiche, comme le contrôle `somme-impot` : la rubrique la plus fine qui est une ligne, ou la correspondance du référentiel, renommages suivis jusqu'au dernier libellé. `cle` vaut null quand aucune ligne ne convient : 162 états des PLF 2006 à 2008 (« Impôts locaux » sans sous-rubrique, « Autres impôts directs », « Autres droits indirects »). `impot` vaut null pour une modalité : l'annexe n'imprime que la sous-rubrique.
- **`mission`** : la mission principale. `cle` est celle de `depenses-fiscales-par-mission`, renommages suivis. Le référentiel relie aussi les missions des PLF 2006 à 2008 (réorganisations de 2008 et 2009, lues sur les fiches). `programme` vaut null aux PLF 2006 à 2008, qui n'impriment pas le code. `missions_subsidiaires` : même forme (PLF 2006 à 2019).
- **`fiabilite`** : `tres-bonne`, `bonne`, `ordre-de-grandeur` ; le masculin des PLF 2006 à 2008 (« bon ») est ramené au féminin. null quand la fiche ne l'imprime pas.
- **`finalite`** : le texte et le libellé qui le précède (`objectif` aux PLF 2009 à 2017, `finalite` depuis le PLF 2021). Les autres éditions ne l'impriment pas.
- **`changement_methode`** : `true` quand la fiche signale un changement de méthode de chiffrage (PLF 2008 : « Oui » ; PLF 2009 à 2019 : le libellé seul ; depuis le PLF 2020 : « x »), `false` sinon, null aux PLF 2006 et 2007 (« Depuis le PLF 2008, les dépenses concernées … sont signalées »).
- **`fin_fait_generateur`**, **`fin_incidence_budgetaire`** : `{annee, bornee}`. « non borné », « dépense fiscale non-bornée » donnent `bornee: false`. Une forme non lue garde son `brut`, avec `bornee: null` (« NB », non défini dans le texte).
- **`creation`**, **`derniere_modification`** : l'année, ou null.
- **`categorie_beneficiaires`** : celle du point `beneficiaires` de la même édition. Le nombre reste dans les `points`.

Rien n'y est interprété au-delà de la forme : `methode_chiffrage` et `norme_reference` restent le texte imprimé (« données DGI » aux PLF 2006 à 2008, « données déclaratives fiscales » ensuite : on ne les identifie pas).

### Liens avec les évaluations préalables

`evaluations`, dans la ligne de chaque dépense fiscale, la relie aux articles des évaluations préalables (`plf/evaluations-prealables`) qui la créent ou la modifient, par deux motifs déterministes tirés des enregistrements `evaluation-prealable` :
- **référence juridique** (`type: "reference"`) : un article `cgi:`, `cibs:` ou `cdouanes:` modifié, créé ou abrogé dans le dispositif ou la section `3.2` qui correspond à une fiche de la mesure sur l'article entier (dès lors qu'au plus 5 mesures du corpus le citent, ce qui écarte les articles-conteneurs comme `cgi:81`, `cgi:223-O`, `cgi:157`, `cgi:261`), ou sur un article subdivisé lorsqu'une seule mesure du corpus le cite ;
- **numéro de dépense fiscale** (`type: "numero"`) : un numéro à 6 chiffres explicitement cité dans les sections `3.2`, `4.2.1` ou `4.3`, résolu vers sa clé au millésime de l'évaluation.

```json
{"millesime": 2015, "edition": "plf-2015-ep", "numero": "44", "article": "Article 44",
 "intitule": "Taux majoré de crédit d’impôt recherche en faveur des entreprises exposant des dépenses de recherche dans les départements d’outre-mer",
 "motifs": [{"type": "reference", "entite": "cgi:244-quater-B", "zones": ["dispositif", "3.2"], "source": "plf-2015-ep#p255-y229"}],
 "sources": {"titre": "plf-2015-ep#p255-y129", "dispositif": "plf-2015-ep#p255-y229", "incidences_budgetaires": "plf-2015-ep#p257-y298", "tableaux_incidences": ["plf-2015-ep#p257-t330"]}}
```

### Identité d'une mesure

**Un numéro n'est pas une identité.** Une mesure est une suite d'occurrences d'un numéro, d'une édition à l'autre. La suite se coupe (rupture) quand, entre deux occurrences, il y a les trois à la fois :
- les intitulés normalisés (`_norm_text`, celle de `CHAMPS_STABLES` : la typographie s'efface, pas l'orthographe) se ressemblent à moins de 50 % ;
- les références n'ont aucune `entite` commune ;
- le numéro a sauté au moins une édition, ou l'année de création imprimée diffère.

Sans trou ni création différente, l'intitulé et les références changent souvent ensemble pour une simple recodification (TICPE au PLF 2019, accises au PLF 2023) : la suite continue. Quand l'année de création manque d'un côté (PLF 2006 à 2008), le cas est listé à vérifier.

**Clé** : `df:<numéro courant>`, le dernier numéro de la mesure. Si une autre mesure a porté ce numéro avant elle, la clé prend le millésime où la mesure le reçoit : `df:920301` (2010 à 2014), puis `df:920301-2020`. Une clé peut donc changer quand le référentiel relie une renumérotation : c'est une sortie recalculée, comme un identifiant de bloc.

**Le référentiel** `referentiels/entites/correspondances-depenses-fiscales.json` est écrit à la main. Chaque entrée a sa `source` (un bloc, ou deux fiches) et son `pourquoi` :

| Clé | Ce qu'elle dit | Effet |
| --- | --- | --- |
| `renumerotations` | `ancien` devient `nouveau` au `millesime` ; `origine` : `tableau` (tableau « Reclassement de dépenses fiscales par renumérotation » de l'édition), `image` (le même tableau, imprimé en image : lu sur la page), `rapprochement` (l'édition ne le dit pas : même intitulé, même référence, un numéro disparaît quand l'autre apparaît) | les deux suites n'en font qu'une ; `anciens_numeros` |
| `ruptures` | `numero`, entre `avant` et `apres` : deux mesures que la règle ne sépare pas | coupe la suite |
| `continuites` | la même mesure, que la règle ou la liste à vérifier séparerait | annule la rupture |
| `fusions` | `absorbee` fusionnée `dans` une autre, au `millesime` | annotation des deux mesures, rien ne se recopie |
| `scissions` | `numero` décomposé, au `millesime`, en `nouveaux` numéros | idem |
| `ecarts_reconnus` | une anomalie vérifiée sur le PDF, qui est le fond : un `trou` réel (`annees`), un point `aberrant` imprimé tel quel (`annee`) | l'anomalie est comptée « reconnue » |

Un numéro du tableau de renumérotation qui ne désigne pas la bonne fiche ne se corrige pas (c'est un code) : il se signale, et le référentiel suit la fiche (PLF 2017 : 230302 → 210204, le tableau imprime 220104).

### Ce que la construction fait apparaître

`lpa38 series --anomalies` liste ce qui demande un examen :
- `aberrant` : une année dont les points s'écartent d'un facteur 10 ou plus (au-dessus de 5 M€), et dont un point s'écarte aussi, du même facteur, des autres années de sa propre fiche. C'est la forme d'un chiffre mal lu ; on le vérifie sur la ligne du PDF ;
- `trou` : une mesure absente d'une édition, présente avant et après, sans être citée dans la section « Déclassements » (2009 a déclassé 37 mesures : `editions.trous[].declassee`) ;
- `rupture-a-verifier`, `renumerotation-candidate`, `doublon`, `etat-autre`, `referentiel-introuvable`.

Pour information, sans examen : `revision-forte` (une édition révise d'un facteur 10 toute l'estimation d'une fiche, qui reste cohérente avec elle-même : le fond) et `rupture-regle` (les ruptures que la règle a faites).

Chaque anomalie se traite comme une autre erreur (section 11) : un défaut de lecture qui revient devient une règle du parseur ; un accident, une correction ; une faute de la source prouvée par une autre édition, une correction `orthographe-source` ; le fond, une entrée `ecarts_reconnus` du référentiel ; le reste, un signalement. On ne recopie jamais une valeur d'une édition dans une autre.

### Les indicateurs agrégés

Chaque édition depuis le PLF 2009 imprime, dans sa présentation générale, des tableaux récapitulatifs. Ils sont lus par leur schéma de famille (section 7, « Schémas de famille ») : chaque série lit les rangées et les colonnes nommées des tableaux de son schéma (`famille` dans `tableaux.jsonl`), dans son dossier. `familles`, dans `serie.json`, donne les formes lues.

| Série | Formes | Clé | Grandeurs |
| --- | --- | --- | --- |
| `depenses-fiscales-par-impot` | `par-impot` | `impot:<libellé>` ; une ligne « dont » : `impot:<impôt>/<ligne>` | `cout` (N-2, N-1, N) |
| `depenses-fiscales-par-mission` | `par-mission` ; depuis 2023, `ecart-mission` | `mission:<libellé>` | `cout` (N), `nombre`, `credits-paiement`, `ratio` ; pour l'année N-2 : `cout` prévu (`rappel`) et exécuté (`commentaire`), `ecart-evolution-spontanee`, `ecart-changement-methode` |
| `depenses-fiscales-par-fiabilite` | `par-fiabilite` | `fiabilite:<libellé>` | `nombre` |
| `depenses-fiscales-plus-couteuses` | `plus-couteuses` | `df:<numéro courant>` (la clé de `depenses-fiscales`) | `cout` (N), avec `rang` et le numéro imprimé |

- **Ce que vaut une colonne** est prouvé dans `serie.json`, édition par édition. Une colonne de coût sans année (« Coût en millions d'euros ») vaut pour l'année du PLF : `preuve_annee` cite le titre qui le dit (« COÛT DES DÉPENSES FISCALES POUR 2009 »). L'année du tableau d'écart vient du paragraphe qui le précède (« L'évaluation de l'année 2024 est ainsi présentée »). La nature d'un coût suit la table des natures plus haut ; depuis le PLF 2021, le tableau n'imprime que « Coût N », et la nature est celle que la grille des fiches de la même édition imprime (`nature_lue` : `grille-des-fiches`). Le tableau d'écart imprime la sienne (`imprimee`).
- **Périmètre.** Les coûts N-2 et N-1 du tableau par impôt sont calculés au périmètre des mesures de l'édition N (note sous le tableau) : ce ne sont pas les totaux publiés les années précédentes. Jusqu'au PLF 2019, le tableau par mission liste toutes les missions du budget, même sans dépense fiscale ; depuis le PLF 2021, seulement celles qui en ont.
- **Identité d'une entité** : son libellé imprimé, sans typographie (ni accents, ni casse, ni marque d'appel). Un changement de libellé ne relie deux entités que si le référentiel `referentiels/entites/indicateurs-depenses-fiscales.json` le dit, avec sa source et son pourquoi : `renommages` (`de`, `vers`, `millesime` ; la clé prend le dernier libellé), `fusions` (annotation seulement : les points restent à leur entité), `distinctes` (deux libellés qu'aucun candidat ne doit plus relier). La construction propose les candidats (`renommage-candidat`) : une entité disparaît, une autre apparaît, et la plupart des fiches de la première sont rattachées à la seconde dans l'édition suivante (par la série `depenses-fiscales`, leur rubrique ou leur mission).
- **Trous.** Les PLF 2006 à 2008 n'impriment aucun tableau agrégé, et ceux du PLF 2020 sont des images sans couche texte : `trou-edition`, reconnu dans le référentiel. On ne comble rien.

**Contrôles entre séries** (`lpa38 series --anomalies`) :
- `somme-impot` : pour chaque édition, impôt et année, la somme des chiffrages des fiches de l'édition rattachées à cet impôt est comparée au coût imprimé. Une fiche se rattache par sa rubrique la plus fine qui est une ligne du tableau (« Impôts locaux » › « Taxe d'habitation »), ou par une correspondance du référentiel (`impots.rubriques` : « Électricité », sous « Accise sur les énergies », est la ligne « Accise sur l'électricité »). Les mesures considérées comme des modalités de calcul de l'impôt sont hors du total. Tolérance : une demi-unité par fiche. Le tableau retient, pour une fiche « nc », son **dernier chiffrage connu** : la règle n'est écrite qu'aux PLF 2009 et 2010, mais toutes les éditions la suivent. `serie.json` dit, édition par édition, combien de lignes retombent sur chacune des deux sommes (`somme_des_fiches`). Une fiche qu'aucune ligne ne reçoit : `rubrique-sans-ligne` ;
- `total-impot-mission` : le total du tableau par impôt et celui du tableau par mission, pour l'année du PLF ;
- `ecart-fiche` : le coût d'une mesure parmi les plus coûteuses et le chiffrage de sa fiche (une fiche « nc » qui a un chiffrage connu plus tôt est acceptée, et le point le dit : `fiche`) ; `numero-introuvable` : un numéro imprimé qui n'est celui d'aucune fiche. Un tel numéro est un code : il ne se corrige pas, il se signale, et le référentiel désigne la fiche (`plus_couteuses.numeros`) ;
- `trou-edition`, `annee-sans-preuve`.

Un écart se règle comme une autre anomalie : un défaut de lecture devient une règle du parseur (la ligne de l'impôt sur le revenu et ses lignes « dont », imprimées dans une seule rangée de la grille, a été la première), le fond se reconnaît dans `ecarts_reconnus` (`serie`, `type`, `cle` ou `numero`, `edition` ou `editions`, `annee`), et jamais on ne recopie une valeur.

### La série `indicateurs-performance` et la nomenclature budgétaire

Les indicateurs de performance des PAP et des RAP (parseur `pap-rap@2006`) nourrissent une série globale unique `series/indicateurs-performance/` (avec `etats`), filtrable par mission et par programme. Elle n'a pas d'enregistrement et ne lit aucun bloc : elle lit les tableaux que le schéma `indicateurs-performance` a nommés, leurs rangées et le contexte que le schéma a lu autour d'eux (section 7, `famille.contexte` ; `lpa38/series/indicateurs_performance.py`, `indicateurs`) :

- **L'indicateur** : un tableau dont le contexte nomme un indicateur l'ouvre (son numéro imprimé, `1.1`, `MRA.1.1`, `P150.1.1`, son intitulé et son point de vue, `citoyen`, `usager`, `contribuable`) ; un tableau qui le continue (`suite`) y ajoute ses sous-indicateurs. `numero` est unique dans l'édition (`P150:1.1`, ou `mission:1.1` au niveau mission) ; il change d'une édition à l'autre dès qu'un objectif est déplacé.
- **Le niveau, le programme, l'objectif** : ceux du contexte. Quand un indicateur de mission reprend un indicateur de programme (`P150.1.1`, `150-1.1`), `repris_de` le désigne (`P150:1.1`). Seuls les tableaux d'une partie performance sont lus. La mission : celle que le document nomme en tête, ajoutée au tableau par le parseur (`famille.mission`).
- **Les sous-indicateurs** : une rangée du tableau (son `intitule`, sinon l'intitulé de l'indicateur) ; une rangée sur plusieurs lignes (`ligne`) joint leurs libellés et le texte de leurs cellules.
- **Ce que vaut une cellule** : `etat` (`chiffre`, `vide`, `non-determine`, `non-connu`, `non-disponible`, `sans-objet`, `non-significatif`, `renvoi` : les `etats` du schéma ; `seuil`, `intervalle`, `autre`), `valeur` (les durées `HhMM`, « 5h05 », en heures décimales), `precision` (`provisoire`, `semi-definitif`, `estime`, `prevision`, `simulation`, `renvoi`, `autre` : ce que la cellule imprime autour du nombre) ; `brut` garde le texte imprimé. Aux RAP récents, `atteinte_cible` rend la colonne qualitative (`cible-atteinte`, `amelioration`, `absence-amelioration`, `non-renseignee`, `non-retenue`).
- **Les blocs liés** : `methodologie` (le premier bloc de précisions méthodologiques ou de commentaires techniques après le tableau) et `analyse` (le premier bloc d'analyse des résultats, aux RAP), dans les `etats`.

Le contrôle `couverture-indicateurs` de la construction (section 10) lit le même contexte (`collection/pap_rap.py`, `couverture`).


- **Clé d'un sous-indicateur** : `ind:<programme|mission>:<slug>`, où `<programme>` est `p150`, `p172`… (ou le slug de la mission au niveau mission) et `<slug>` le libellé normalisé du sous-indicateur. Une clé correspond à une courbe unitaire (prévisions/cibles PAP face aux réalisations RAP).
- **Nomenclature budgétaire partagée** : `referentiels/entites/nomenclature-budgetaire.json` recense les programmes (`programme:P150`, `programme:P172`…), leurs anciens intitulés et leur mission (`mission:<slug>`, sans dupliquer les renommages de missions de `indicateurs-depenses-fiscales.json`). Les séries `depenses-fiscales` et `indicateurs-performance` partagent ainsi les mêmes clés de mission et de programme.
- **Nature d'un point** : `nature_lue` vaut `imprimee` quand l'en-tête de colonne nomme la nature (`Réalisation`, `Prévision`, `Cible`…), et `interpretee` quand l'en-tête n'imprime que l'année (PAP récents : toute année antérieure au millésime vaut `realisation`).
- **Correspondances et contrôles** (`referentiels/entites/correspondances-indicateurs-performance.json`, `lpa38 series --anomalies`) :
  - `rapprochement-pap-rap` : pour un millésime N présent en PAP et en RAP, compare la prévision/cible N imprimée dans le PAP N à celle rappelée dans le RAP N ;
  - `migration-candidate` : signale un même sous-indicateur repéré à la fois au niveau programme et au niveau mission (candidat pour `migrations`) ;
  - `valeurs-non-lues` : regroupe par motif structurel (`<N>`, `<AAAA>`) les cellules restées en `etat: "autre"` tout en contenant un chiffre, dès qu'un motif revient au moins 5 fois dans la série. Un motif assumé non typé peut être reconnu dans `ecarts_reconnus` (`type: "valeurs-non-lues"`, `cle: "<motif>"`). `serie.json` publie aussi `etats_points` (décompte par `etat`).

### La série `recettes-fiscales`

Les recettes fiscales de l'État extraites des 22 éditions de *Voies et moyens* tome I (PLF 2006 à 2027, parseur `voies-et-moyens-t1@2006`) nourrissent `series/recettes-fiscales/` (avec `etats`). Elle lit les tableaux que le schéma `recettes-fiscales` a nommés (section 7, `series.tableaux`) et les enregistrements tirés des sous-sections en texte (section 8), sous la même forme (`lpa38/series/recettes_fiscales.py`, `lignes_tableaux`) :

- **D'où viennent les points.** Le premier tableau récapitulatif en M€ (forme `synthese`) ; à défaut (depuis le PLF 2023), la synthèse en Md€ (`synthese-md`) et, des tableaux de détail d'un impôt (`sous-tableau`), les seules lignes que la synthèse n'imprime pas : impôt brut sur le revenu, « R&D IR », TICPE (ou accise sur les carburants) brute État et ses remboursements, TVA brute et nette totales et ses remboursements (`SOUS_TABLEAUX`). Puis les tableaux par ligne budgétaire (`ligne`), une ligne par code, la première imprimée ; à défaut (depuis le PLF 2023), les sous-sections en texte. Le montant d'une cellule est celui que dit le schéma (`schemas.cellule` : `valeurs`, ou le nombre devant un appel de note, « 84,8* » ; une cellule « - » est `sans-objet`, du texte `autre`), ramené en M€ par l'unité imprimée (`facteur`). Chaque point cite son tableau (`doc-id#pXXX-tYYY`) et sa `cellule`, ou, pour le texte, son bloc.
- **La clé d'un agrégat** se tire de son intitulé, avec ce qu'il ne dit pas : `rd-` pour un remboursement, `-brut` pour un grand impôt de la section A, et au PLF 2021 « Impôt net sur le revenu » imprimé à la place du brut en section A ; un second agrégat du même intitulé prend `-2`.

- **Clés** : `recette:<slug>` pour un agrégat de synthèse (renommages suivis : `recette:recettes-fiscales-nettes`, `recette:impot-net-sur-le-revenu`, `recette:impot-net-sur-les-societes`, `recette:taxe-sur-la-valeur-ajoutee-nette`, `recette:accises-sur-les-energies-nettes`, etc.), et `recette:ligne-<NNNN>` pour une ligne budgétaire à 4 chiffres (`recette:ligne-1406` ISF/IFI, `recette:ligne-1706` droits de succession, `recette:ligne-1705` donations, etc.).
- **Unité et natures** : toutes les valeurs sont converties en `M€` (`brut` et `unite_brut` conservent l'unité imprimée) ; `nature` distingue `realisation` (`reference: "execution"`) et `prevision` (`reference`: `lfi`, `lfi-lfr`, `lfr`, `revise`, `plf`).
- **Référentiel et contrôles** (`referentiels/entites/correspondances-recettes-fiscales.json`, `lpa38 series --anomalies`) :
  - `renommages` (TIPP → TICPE → Accises sur les énergies, « Impôt sur le revenu net » → « Impôt net sur le revenu », etc.) et `changements_perimetre` (ISF → IFI sur la ligne 1406 au PLF 2018, TICPE nette → Accises sur les énergies nettes au PLF 2026, réutilisations de codes à 4 chiffres) ;
  - `somme-recettes-fiscales` : vérifie par édition, année et référence que la somme des grands impôts nets retombe sur « Recettes fiscales nettes » (2009–2027) et que « Brut − Remboursements et dégrèvements » retombe sur « Net » (2006–2022) ;
  - `coherence-ligne-synthese` : compare les lignes détaillées uniques (`1101`, `1501`, `1601`) à la synthèse brute (2006–2022) ;
  - `rupture-intitule` : signale tout changement brusque d'intitulé (similarité < 0,5) sur un même code à 4 chiffres hors `changements_perimetre` ;
  - `aberrant` / `revision-forte` et `etat-autre` : mêmes principes que pour `depenses-fiscales`.

### La série `credits-budgetaires`

Les crédits budgétaires de toutes les collections PAP et RAP (`pap-rap@2006`) nourrissent une série globale unique `series/credits-budgetaires/` (avec `etats`), filtrable par mission, programme et action. Elle n'a pas d'enregistrement : elle lit les tableaux que le schéma `credits-par-action` a nommés (section 7, `famille` dans `tableaux.jsonl`), ce que font aussi les indicateurs agrégés (`series.tableaux`).

- **D'où viennent les points** (`lpa38/series/credits_budgetaires.py`, `lignes_credits`). La récapitulation de la mission par programme et action (forme `programme-et-action`) d'abord : une ligne par entité nommée dans les rangées d'un tableau (mission, programme, action ; les sous-actions `NN-MM` des PAP depuis 2023 ne sont pas retenues, pour éviter tout double compte et rester homogène avec les RAP), ses montants dans les cellules de la famille. Ce qu'elle n'imprime pas vient d'ailleurs : le total de la mission, au PAP dans la récapitulation par programme et titre (forme `programme-et-titre`), au RAP dans « Total Exécution » et « Total Prévision » de la récapitulation des crédits et des emplois par programme (forme `total-mission`) ; en secours, les actions d'un programme que la récapitulation fond dans son total (PAP 2006), dans la « Présentation par action des crédits demandés » du programme. Ce dernier tableau sort mal de l'extraction (en-tête fondu dans les libellés, montants restés en fin de libellé) : aucun schéma ne le lit, la série le lit elle-même (`_secours_actions`), et ce secours partira quand l'extraction le donnera juste.
- **Le détail par titre budgétaire** (`_lignes_titres`), qui n'existe que dans la présentation de chaque programme par action et titre (forme `action-et-titre`, PAP et RAP depuis 2006). Ses points s'ajoutent aux clés existantes (`action:PNNN-NN`, et `programme:PNNN` pour le total du tableau) ; ils portent `titre` : `T2` (personnel), `T3`, `T5`, `T6`, `T7`, `hors-T2` (« Autres titres »). Un point sans `titre` vaut tous titres : ne pas additionner les deux. La colonne du total tous titres n'est pas lue (la récapitulation le donne). Ils ne créent ni entité ni état, et n'entrent pas dans les contrôles de somme (la somme des titres d'un tableau est déjà vérifiée par `totaux-tableaux`). La justification au premier euro (forme `premier-euro`, titre 2 et autres titres) redit la présentation : elle ne sert que pour une entité (action ou programme), une grandeur, un exercice et une référence qu'aucune présentation lue de l'édition n'imprime (elle n'est pas lisible au PAP 2007, ou le programme n'a pas de présentation par titre). Ce que le schéma ne sait pas lire ne donne aucun point (section 7 : en-têtes fondus, totaux « ouverts »). `serie.json` compte ces points (`points_titres` par édition ; `points_titres_sans_entite`) et les points doubles (`points_doubles`).
- **Clés** (alignées sur `nomenclature-budgetaire.json`, `depenses-fiscales` et `indicateurs-performance`) : `mission:<slug>`, `programme:PNNN`, `action:PNNN-NN`.
- **Grandeurs, natures et unité** : `grandeur` vaut `ae` (autorisations d'engagement) ou `cp` (crédits de paiement) ; `unite` vaut `€` (euros exacts, l'unité du schéma) ; `nature` vaut `prevision` pour les phases `propose` et `vote` du schéma, `realisation` pour `execute`. `reference` dit quel montant : `plf` (crédits demandés au PAP N, hors FdC et AdP), `lfi` (LFI N-1 rappelée au PAP N), `lfi-yc-fdc` (prévision LFI y.c. FdC et AdP rappelée au RAP), `prevision-rap` (prévision totale en gestion, au tableau par programme du RAP), `execution` (consommation constatée au RAP). `brut` garde la cellule imprimée, `etat` vaut `chiffre`, `sans-objet` (« - ») ou `autre`. Chaque point porte son ancre PDF exacte `doc-id#pXXX-tYYY` et sa `cellule`.
- **Référentiel et contrôles** (`referentiels/entites/correspondances-credits-budgetaires.json`, `lpa38 series --anomalies`) :
  - `somme-actions-programme` : vérifie par édition, programme, année, grandeur et référence que la somme des actions retombe sur le montant du programme (à une demi-unité par terme près, pour l'arrondi à l'euro des comptes exécutés en centimes) ;
  - `somme-programmes-mission` : vérifie que la somme des programmes retombe sur le total imprimé de la mission ;
  - `point-double` : signale deux points aux mêmes coordonnées (clé, édition, grandeur, année, nature, référence, titre) : une cellule lue deux fois, ou deux cellules lues pour un montant. Aucun point n'est écarté : la lecture est à reprendre dans le schéma ;
  - `rupture-intitule` : signale tout changement brusque d'intitulé (similarité < 0,5, hors mentions `(ancien)`, `(nouveau)`, `(libellé modifié)`) sur un même code programme ou action, hors `changements_perimetre` déclarés ;
  - `etat-autre` : signale toute cellule non reconnue.

## 10. Contrôles automatiques

Un document passe en `conforme` quand toutes ces vérifications passent, en `admis` quand celles qui échouent restent sous leur seuil (plus bas) :

| Contrôle | Ce qu'il vérifie |
| --- | --- |
| `couverture-texte` | Page par page, avant tout recollement : les caractères des blocs couvrent ceux du PDF (seuil de 99 %). |
| `couverture-finale` | Sur tout le document, après les recollements de paragraphes et de tableaux : aucun caractère du PDF n'a disparu, aucun n'a été ajouté. C'est lui qui attrape ce qu'un recollement perdrait. |
| `corrections` | Toutes les corrections à la main s'appliquent (aucune obsolète ni introuvable). Le détail compte les coquilles corrigées d'office. |
| `pagination` | Chaque page du PDF a au moins un bloc, ou est blanche dans le PDF. Une page dont le contenu n'est pas extractible (un tableau en image, sans couche texte) se reconnaît par un écart reconnu (section 11) ; le détail cite ces pages, dont le contenu manque à la sortie. |
| `ordre-lecture` | Aucun libellé n'est séparé de sa valeur (contrôle propre à chaque parseur de fiches ; pour les évaluations préalables, un article lu deux fois). |
| `totaux-tableaux` | Quand un total est imprimé, la somme des rangées qu'il couvre retombe dessus, à l'arrondi près (une demi-unité par terme). Quelles rangées il couvre, c'est la structure du tableau qui le dit (`calculs`, lus une fois par `structure.py`, après les corrections) ; le contrôle ne fait que sommer. La structure retient, pour chaque total, la lecture qui retombe dans le plus de colonnes, parmi : une formule (« Total pour l'État : CP [4] = [1]+[3] ») ; les rangées qui partagent sa catégorie (« Total période » | « IR », « Total des subventions… ») ; son détail « dont » dessous ; les rangées de sa portée, depuis le dernier groupe ou le dernier total, sans les lignes « dont » (et leurs sous-lignes à tiret), les lignes en pourcentage, une rangée « Écart (…) » ni une rangée d'en-tête restée dans les lignes ; parmi elles, celles de plus haut niveau imprimé (code « 06 » au-dessus de « 06-83 », retrait, gras) ; les premières lignes de rangées en paires ou en trios (Prévision / Consommation) ; les rangées qui ne sont pas les lignes d'un sous-total implicite (une rangée égale à la somme des suivantes : nomenclature « 200 / 11 / 01 ») ; le total précédent plus les rangées qui suivent (total cumulé : « Total des crédits ouverts », y compris sous une cellule fusionnée sur plusieurs colonnes) ; le total précédent plus le dernier sous-total ; la moitié ou le tiers de la somme (nomenclature à deux ou trois niveaux complets) ; la somme moins un total apparié (« Total AE » et « Total CP » sous les mêmes lignes) ; les sous-totaux au-dessus ; les rangées sous un total en tête de groupe ; les lignes de même rang des rangées imprimées sur plusieurs lignes ; les intitulés de section en capitales des tableaux précédents. Les colonnes où la lecture retenue ne retombe pas prennent celle qui y retombe le plus ; celles où aucune ne retombe gardent la portée, et font un écart. « Total dépense constatée » est un chiffre rapporté, pas une somme. Une colonne avec « nc » ou « nd » n'est pas vérifiable, ni une colonne de moyennes (« Gain moyen ») ou de pourcentages ; « Aucun » compte pour zéro. Les écarts sont dans `controles.json` (`totaux`), avec la lecture, les rangées sommées, la forme de l'écart (`arrondi`, `un-chiffre`, `chiffres-intervertis`, `un-signe`, `une-ligne-en-trop`, `une-ligne-en-moins`, `une-ligne-sur-deux`, `multiple`, `autre`) et sa **cause** : `structure` quand une cellule du total ou de ses termes viole un invariant de l'extraction (deux montants dans une cellule, un montant hors de l'alignement de sa colonne) ou que l'écart n'a pas la forme d'une faute de frappe (le parseur, ou une structure que la lecture ne connaît pas : un agent `metteur-au-point`) ; `source` quand les cellules sont saines et l'écart a la forme d'une faute (`arrondi`, `un-chiffre`, `chiffres-intervertis`, `un-signe`) : à vérifier sur le PDF, en revue de collection. Un total faux dans la source, vérifié sur le PDF, se reconnaît par un écart reconnu (section 11). |
| `intertitres-numerotes` | Un intertitre numéroté (« 3.1 Rattachement au domaine de la loi de finances », « 4.1.2. Coûts… ») est un `titre`, pas un `paragraphe`. Parmi les blocs qui commencent par un numéro à deux niveaux au moins suivi d'une majuscule (ni un montant « 1.500 », ni une date, ni une liste « 1. »), un paragraphe est un intertitre manqué s'il en a l'air (120 caractères au plus, sans ponctuation finale), ou si son plus proche frère (« n.n-1 » avant lui, « n.n+1 » après) est un titre et qu'il ne finit pas par « ; » ou « : » (un alinéa de loi numéroté) : ce second cas attrape l'intertitre collé à sa première phrase. Le détail cite les blocs. |
| `en-tete-tableaux` | L'en-tête d'un tableau n'est pas une rangée de données (tableau sans en-tête imprimé, suite d'un tableau de la page précédente). Un en-tête d'une seule rangée est une rangée de données quand chacune de ses cellules, hors de la première colonne et hors unité (« En milliers d'euros »), a la forme la plus fréquente de sa colonne (millésime, nombre ou texte) et le même premier mot qu'une cellule de cette colonne, sur une rangée dont l'intitulé est autre (« Mayotte \| NON » au-dessus de « Saint-Barthélemy \| NON »). Un en-tête redit en suite de tableau (même intitulé, ou sur une rangée de chiffres) n'est pas levé. Le détail cite les tableaux. |
| `coherence-sommaire` | (Évaluations préalables.) Chaque article du sommaire du document a un enregistrement, et chaque enregistrement est au sommaire, numéro par numéro. Un écart vient d'un titre d'article mal lu, d'une entrée de sommaire mal lue, ou de la source (un sommaire qui omet un article, ou le numérote autrement que le corps) : celle-ci se reconnaît par un écart reconnu (`controle`, `numero` ; section 11). Les écarts sont dans `controles.json` (`sommaire`). |
| `couverture-indicateurs` | (PAP et RAP.) Chaque tableau que le schéma `indicateurs-performance` a lu en section performance (mission ou programme) est rattaché à un indicateur (un titre au-dessus, ou le tableau qui le précède), d'après le contexte que le schéma lit autour du tableau (`famille.contexte`, section 7). Un tableau non rattaché (absence de titre `INDICATEUR` dans la source, ou tableau hors indicateur) se reconnaît par un écart reconnu (`controle`, `tableau` ; section 11). Les écarts sont dans `controles.json` (`indicateurs`). |
| `coherence-chiffrages` | Le chiffrage de chaque fiche est celui des tableaux récapitulatifs (« Chiffrage 2025 »), numéro par numéro. Un écart est soit une erreur d'extraction, soit une incohérence de la source ; celle-ci se reconnaît par un écart reconnu (section 11). Les écarts sont dans `controles.json` (`chiffrages`). |
| `continuite-collection` | Pour une collection annuelle : les numéros apparus et disparus depuis l'édition précédente (pour information, dans `controles.json`, `continuite`). Avertissement si un code de tableau n'est un numéro de la collection qu'avec un zéro de tête (« 40101 » pour « 040101 »), si un numéro de fiche n'a pas la longueur habituelle, ou si l'édition lit moins de 80 % des fiches de ses voisines (le parseur ne reconnaît pas ses fiches : jamais admis). Non lancé pour une collection sans champ suivi d'une édition à l'autre (pas de `CHAMPS_STABLES` : les évaluations préalables, dont les numéros d'article sont propres à chaque édition), comme `rapprochement-editions`. |
| `rapprochement-editions` | Pour une collection annuelle, l'édition comparée à la précédente et à la suivante. Deux défauts : une **fiche absente** (la mesure est dans les deux voisines, le document cite son numéro, mais aucune fiche n'est lue ; une mesure citée dans la section « Déclassements » du document est sortie de la liste cette année-là : elle est comptée à part, pour information) et un **champ isolé** (un champ stable, donné par la collection dans `CHAMPS_STABLES`, diffère ici alors que les deux voisines s'accordent). Les intitulés se comparent sans leur typographie (casse, accent d'une majuscule, apostrophes, « oe », ponctuation, espaces), mais avec leur orthographe : une lettre ou un accent qui diffère est un écart. Un écart mal lu se règle dans le parseur, jamais en recopiant la valeur des voisines. Une faute de la source dans un texte, quand les voisines impriment la bonne forme, se corrige (section 11) : l'écart disparaît. Le fond (une année, un programme) et un vrai changement d'une seule édition ne se corrigent pas : ils se reconnaissent par un écart reconnu (`numero`, `champ`, `"fiche"` pour une fiche absente). Une édition au bout de la collection n'est pas contrôlée. Les écarts sont dans `controles.json` (`rapprochements`). |

**Admettre un avertissement rare.** Un document n'attend pas d'être parfait pour entrer : un défaut rare se note, et se règle plus tard avec ceux des autres éditions (revue de collection, skill `revue-collection`). Un contrôle en avertissement est admis s'il reste strictement sous son seuil (`lpa38/admission.py`, `SEUILS`) :

| Contrôle | Mesure | Seuil |
| --- | --- | --- |
| `couverture-texte` | caractères du PDF manquants / caractères du PDF | 0,1 % |
| `couverture-finale` | caractères manquants ou en trop après recollements / caractères du PDF | 0,1 % |
| `pagination` | pages sans bloc non reconnues / pages | 1 % |
| `ordre-lecture` | avertissements de lecture / fiches | 1 % |
| `totaux-tableaux` | tableaux dont un total ne retombe pas / tableaux | 1 % |
| `continuite-collection` | codes sans zéro de tête et numéros de longueur inhabituelle / fiches | 1 % |
| `intertitres-numerotes` | intertitres numérotés lus comme paragraphes / blocs `titre` et `paragraphe` numérotés « n.n » | 1 % |
| `en-tete-tableaux` | tableaux dont l'en-tête est une rangée de données / tableaux | 1 % |
| `coherence-chiffrages` | écarts non reconnus / fiches | 1 % |
| `coherence-sommaire` | articles du sommaire sans enregistrement, et enregistrements hors du sommaire, non reconnus / articles | 1 % |
| `couverture-indicateurs` | tableaux d'indicateurs en section performance non rattachés, non reconnus / tableaux d'indicateurs | 1 % |
| `rapprochement-editions` | fiches absentes citées et champs isolés non reconnus / fiches présentes dans les trois éditions | 1 % |

**Un défaut isolé.** Pour `intertitres-numerotes` et `en-tete-tableaux`, un seul défaut est toujours admis, quelle que soit la base : un document qui n'a que 26 intertitres numérotés ou 30 tableaux passerait sinon `brut` pour un seul intertitre ou un seul en-tête mal lu, sans gêner sa lecture. Les autres contrôles touchent le texte ou les chiffres : ils n'ont pas cette marge.

**La passe de collection.** La construction d'un document ne lit que son PDF et sa surcouche (`corrections/`, `signalements/`), jamais les autres documents : sa sortie ne dépend pas de l'ordre des constructions. `continuite-collection` et `rapprochement-editions` comparent les éditions entre elles : ils viennent après, dans la passe de collection (`rapprochements.passe`), que `lpa38 build` lance à la fin sur chaque collection touchée. Elle lit toutes les éditions construites de la collection dans `corpus/`, et écrit dans chacune ces deux contrôles, les `liens` et le statut. Les voisines d'une édition : même collection, millésimes adjacents ; une édition sans fiche lue ne sert pas de repère, on passe à la suivante.

`corrections` et `signalements` ne s'admettent jamais : ils gardent la surcouche du dépôt. Le statut se calcule à chaque construction (passe de collection comprise), à partir des seuils seuls : rien à écrire pour admettre un contrôle. Le contrôle `admission` résume ce qui est admis, et ce qui ne l'est pas ; le détail de chaque contrôle dit ce qui reste.

`controles.json` donne aussi la couverture page par page. Quand une page perd ou gagne des caractères, `manquants_car` et `en_trop_car` les listent (« é×3 1×2 ) »), pour trouver le passage sans script.

## 11. Corrections, référence et relecture

### Corriger au fil de l'eau

On ne lance pas de relecture pour chercher les fautes de la source. On corrige celles qu'on croise : en construisant un document, en revue de collection, en rapprochant deux éditions. Celui qui en voit une la règle sur place, de l'une de deux façons :
- **une règle**, si l'erreur revient (même forme dans plusieurs passages ou plusieurs éditions) et se décrit sans nommer le document. Elle s'applique d'office à chaque construction, comme les coquilles de forme (plus bas). Une règle de portée large se vérifie sur tous les documents : on l'écrit plutôt en revue de collection ;
- **une correction à la main**, si le cas est précis. Elle coûte une commande, autant qu'un signalement : on la fait tout de suite, même dans une session d'entrée.

Croiser les éditions est la meilleure preuve : quand l'édition 2015 imprime correctement l'intitulé que l'édition 2016 écorche, la correction est sûre. Ce qu'on n'est pas sûr de corriger se signale.

### Règle du parseur ou correction à la main ?

On se pose une question : **ce cas reviendra-t-il dans un autre document ?**

- **Règle du parseur** quand le défaut vient d'une convention : une convention typographique générale (gras dans un paragraphe, tableau coupé par une page, notes entre crochets), ou la mise en page de toute une collection (les fiches des *Voies et moyens*). Le test : on peut décrire la règle sans nommer le document.
- **Correction à la main** quand c'est un accident propre à un document : une cellule mal rangée, un en-tête ambigu dans la source, un défaut d'extraction sur une page. Si la règle ne se justifie que par « page 17 de ce PDF… », c'est une correction.
- **Entre les deux**, un cas vu une seule fois mais qui pourrait revenir : on le corrige à la main, et on en fait une règle la deuxième fois qu'on le croise.

**Un défaut déjà vu se règle, il ne se reconduit pas, mais en revue de collection.** À l'entrée d'un document, un défaut sous les seuils se signale, et on passe au suivant : c'est moins cher de régler un défaut une fois pour dix éditions que dix fois. La revue de collection (skill `revue-collection`) reprend les signalements de tout le corpus : « même défaut qu'en 2022 » y est la preuve qu'il revient, donc qu'il faut une règle. On la vérifie sur tous les documents qu'elle touche, et on relit tout ce qu'elle change (`lpa38 diff-corpus`), et on met à jour ce qui cite un identifiant qui a bougé (corrections, signalements). Changer la sortie d'un document déjà entré est normal, si c'est pour l'améliorer. Un défaut qu'on ne sait pas régler maintenant (trop gros, ou qui demande un choix de format) ne disparaît pas dans un rapport : il devient un signalement `defaut`, dans **chaque** document touché, et on le retire quand il est réglé.

Une règle du parseur ne s'accompagne pas d'un test : la sortie de référence fait foi, et tout changement se relit (plus bas).

### Les corrections : une surcouche

Les corrections vivent hors du dossier généré, dans `corrections/<doc-id>.jsonl`, une par ligne. Elles sont appliquées après le parseur, à chaque construction :

```json
{"id": 1, "bloc": "p017-t1", "champ": "colonnes[2]", "avant": "Dépenses fiscales Fondement juridique", "apres": "Dépenses fiscales", "motif": "…", "auteur": "…", "date": "2026-11-29"}
```

- `bloc` (un identifiant) ou `enregistrement` (un numéro de fiche) : la cible.
- `champ` : un chemin dans la cible (`texte`, `niveau`, `colonnes[2]`, `lignes[3][1]`, `entrees[4].texte`, `chiffrages[0].valeur`). Pour un tableau, le chemin part du tableau. Une rangée peut aussi se désigner par le contenu d'une de ses cellules : `lignes[1=040101][2]` est la troisième cellule de la rangée dont la colonne 1 vaut « 040101 ». Cette forme survit à une règle du parseur qui ajoute ou retire des rangées au-dessus ; elle doit désigner exactement une rangée, sinon la correction est `introuvable`.
- `avant` : **le garde-fou.** La correction ne s'applique que si le parseur produit encore exactement cette valeur. Sinon elle est déclarée `obsolete` (le parseur a changé, ou réglé le cas) ou `introuvable` (le bloc n'existe plus), et le contrôle `corrections` le signale. Une correction n'est jamais appliquée à l'aveugle.
- Un bloc corrigé porte la liste de ses corrections (`corrections`), et le site l'affiche.
- Une correction du `texte` d'un titre de fiche (la source `titre` d'un enregistrement) vaut aussi pour l'`intitule` de la fiche, qui en est tiré : le même passage y est remplacé, s'il y apparaît une seule fois. L'enregistrement note la correction, avec `report_de` (le bloc corrigé). On ne corrige donc pas l'`intitule` à part.
- **Remplacement ciblé** : pour une coquille au milieu d'un long texte, on ne remplace qu'un passage, avec `chercher` et `remplacer` au lieu de `avant` et `apres`. Le garde-fou devient : le passage doit apparaître **exactement une fois**. Les marques (gras, italique…) sont recalées sur le nouveau texte. Remplacer un `texte` en entier, en revanche, retire ses marques.
  ```json
  {"id": 16, "bloc": "p007-b09", "champ": "texte", "chercher": "dépenes", "remplacer": "dépenses", "nature": "orthographe-source", "motif": "Lettre absente dans le PDF."}
  ```
- **`nature`** :
  - `extraction` quand l'outil s'est trompé ;
  - `coquille-source` quand le PDF imprime une coquille de forme (virgule décimale perdue, numéro de la collection sans son zéro de tête, en-tête ambigu) et qu'on la corrige pour la lecture ;
  - `orthographe-source` quand le PDF imprime une faute de frappe évidente, et qu'on la corrige pour la lecture (voir plus bas).

**Ce qu'une `coquille-source` ne touche pas :**
- **la ponctuation** : une espace absente après une virgule, un point ou « n° » reste telle qu'imprimée ;
- **un nombre sans espace de millier** : la cellule garde « 6589 », et sa valeur est dans `valeurs` (section 7). Ce n'est pas une erreur, c'est une notation ;
- **une notation constante de la source** : une forme imprimée de la même façon à deux endroits (le tableau et la fiche), ou dans toutes les éditions (« 31-I-1°o »), est la notation du document. Elle reste ; pour rapprocher deux formes, c'est `entite` qui est normalisé (section 8) ;
- **un signe dont la place n'est pas sûre** : une parenthèse orpheline dont on ne sait pas où elle s'ouvre reste telle quelle, et se signale. Quand la place est sûre (le passage voisin ou l'autre édition la montre), on la corrige.

Une citation juridique se corrige comme le reste, quand l'erreur est sûre : un numéro d'article écorché que le même document ou une autre édition imprime correctement. Une variante qui n'a pas de forme correcte prouvée reste telle quelle.

**La mise en forme du PDF n'est pas une erreur d'extraction.** Un passage que le PDF imprime en exposant, en gras ou en italique, même sans raison apparente, garde sa marque. Une correction de nature `extraction` ne vaut que si la sortie s'écarte de ce que le PDF imprime.

Pour enregistrer une correction, sans recopier la valeur actuelle à la main :

```bash
python -m lpa38 corriger plf-2026-vm-t2 p017-t1 'colonnes[2]' 'Dépenses fiscales' --motif "…"
python -m lpa38 corriger plf-2026-vm-t2 p007-b09 texte --chercher "dépenes" --remplacer "dépenses" --nature orthographe-source --motif "…"
python -m lpa38 corriger plf-2026-vm-t2 --lot corrections-a-ajouter.jsonl   # plusieurs d'un coup, tout ou rien
python -m lpa38 corriger plf-2026-vm-t2 --retirer 6,7
```

Une ligne de `--lot` a les mêmes clés : `{"cible": "p026-t1", "champ": "lignes[1=220107][2]", "chercher": "…", "remplacer": "…", "nature": "coquille-source", "motif": "…"}` (ou `apres` au lieu de `chercher` et `remplacer`). L'auteur vaut `$LPA38_AUTEUR`, sinon « agent ».

**Corriger les erreurs de la source fait partie de la valeur ajoutée**, à une condition : la correction n'est jamais silencieuse. Le bloc garde la liste de ses corrections, avec le texte imprimé (`avant`) et le texte retenu (`apres`), et le site affiche « le PDF imprime « -0 1 Md€ », on lit « -0,1 Md€ » ». Le lecteur qui compare au PDF voit donc l'écart, et sa raison, à côté de la page du PDF. Dans `texte.md`, chaque bloc corrigé est suivi d'un commentaire par correction (`<!-- corrigé (coquille-source) texte : le PDF imprime « … », on lit « … » -->`), sous le commentaire de sa page. On ne corrige pas le fond : une valeur étonnante mais imprimée telle quelle reste telle quelle.

### Les coquilles corrigées d'office

Deux coquilles de forme sont corrigées **à chaque construction**, comme une règle du parseur (`lpa38/coquilles.py`), juste avant les corrections à la main : un numéro de fiche du document imprimé sans son zéro de tête dans un tableau (`zero-de-tete`), et un « œ » ou un « ε » imprimés avec le glyphe d'une police mal encodée (`oe`, `epsilon`). Rien n'est écrit dans `corrections/`. Une coquille n'est corrigée que si le texte brut du PDF imprime bien le passage (sinon, c'est l'extraction). Le bloc la note comme une autre correction, de nature `coquille-source`, avec le nom de la règle (`"regle": "coquilles/oe"`) au lieu d'un numéro. Elles portent sur le texte, les cellules des tableaux et les champs des fiches. Ces règles sont étroites : un faux positif se règle dans la règle elle-même.

**Une correction d'un champ de fiche** (à la main ou d'office) vaut aussi pour l'enregistrement qui en est tiré : le passage changé est remplacé dans chaque texte de la fiche qui le contient (`beneficiaires.brut`, `references[0].article`…), et la fiche note la correction, avec `report_de`. Ce qui dérive du texte se recalcule (`rederiver` du parseur de collection) : l'`entite` d'une référence suit son article corrigé, elle ne se corrige pas.

### Les fautes de frappe de la source

**Une faute apparente se signale toujours**, car elle vient souvent de l'extraction : une ligature perdue (« ecace » pour « efficace »), un accent perdu par l'encodage d'une police, une coupure de fin de ligne restée (« dé-penses »), deux mots collés. On regarde le texte brut du PDF. Si le PDF imprime bien le mot correct, c'est l'extraction : une règle du parseur, ou une correction de nature `extraction`.

Si le PDF imprime bien la faute, on la corrige (`--nature orthographe-source`) **dès qu'elle est sûre** :
- le mot imprimé n'existe pas (« dépenes », « fiscalles »), ou un mot est répété (« de de ») ;
- il n'a qu'une correction possible, et le sens ne change pas.

Cela vaut aussi pour un intitulé officiel (le nom d'un dispositif, d'un programme), un nom propre ou une citation juridique, **quand la forme correcte est prouvée** : imprimée ailleurs dans le document, ou dans une autre édition de la collection. C'est là que la correction sert le plus : on cherche ces intitulés, on les compare d'une édition à l'autre, et une faute casse le rapprochement. Sans forme prouvée, ils restent tels quels, et se signalent.

On ne touche jamais :
- au style, à une tournure, à la ponctuation discutable ;
- à un sigle ou à un code : sa forme fait foi, même étonnante (c'est `entite` qui rapproche) ;
- au fond (plus bas).

Une faute d'accord évidente peut se corriger, mais on ne la cherche pas : elle gêne rarement une recherche.

Le site affiche « le PDF écrit « dépenes », on lit « dépenses » ». La nature distincte permet de compter ces corrections, de les afficher à part, ou de les retirer si la règle change.

### Les incohérences de la source

Le document peut se contredire. Par exemple, le tableau des dépenses les plus coûteuses imprime 1 836 M€ pour une mesure dont la fiche imprime « nc ». Le contrôle `coherence-chiffrages` compare ainsi le chiffrage de chaque fiche avec les tableaux « Chiffrage <année> ». Un écart vient de l'extraction (on la répare) ou de la source. **Une incohérence de la source ne se corrige pas** : c'est le fond. On la reconnaît par un signalement `source` qui porte le nom du `controle`, pour que le contrôle la liste sans en faire un avertissement :

```json
{"id": 4, "nature": "source", "etiquette": "coherence-chiffrages", "controle": "coherence-chiffrages",
 "numero": "130201", "tableau": "p023-t1", "constat": "Le tableau imprime 1 836 (réalisation n-2), la fiche « nc »."}
```

Une page sans bloc parce que la source n'a pas de texte à extraire (un tableau imprimé en image, sans couche texte) se reconnaît de même, par sa liste de pages, quand l'humain a choisi de ne pas faire d'OCR :

```json
{"id": 5, "nature": "source", "etiquette": "pagination", "controle": "pagination", "pages": [17, 18, 19],
 "constat": "Tableaux en image, sans couche texte : contenu non extrait."}
```

Seules les pages listées sont reconnues : une autre page sans bloc reste un avertissement. Le contrôle `pagination` les cite (« contenu non extrait, absent de la sortie »), et un signalement `defaut` dit ce qui manque. Comme tout écart reconnu, une page listée qui a retrouvé un bloc ne lève rien ; le détail la cite comme écart sans objet, à retirer.

Un total imprimé qui ne retombe pas sur ses lignes, alors que toutes sont bien lues (vérifié sur le PDF : aucune case vide ni déplacée à l'extraction), est le fond : il se reconnaît par son tableau, sa ligne et sa colonne (sans `colonne`, toute la ligne) :

```json
{"id": 6, "nature": "source", "etiquette": "totaux-tableaux", "controle": "totaux-tableaux",
 "tableau": "p193-t1", "ligne": 25, "colonne": 6,
 "constat": "Total TVA : le PDF imprime 316 678 ; la somme des tranches fait 316 378."}
```

Pour `rapprochement-editions` : `numero` et `champ` (`"fiche"` pour une fiche absente).

Le détail du contrôle compte les écarts reconnus à part, et cite ceux qui ne correspondent plus à rien. Un tableau mal lu ne se reconnaît jamais : c'est un défaut d'extraction.

Le champ `controle` ne vaut que pour un écart qu'un contrôle a levé. Une incohérence qu'aucun contrôle ne voit (un texte qui annonce − 0,6 Md€ quand ses parties font − 1,6 Md€, deux dates d'une fiche dans le désordre) est un signalement `source` sans `controle`.

### Les signalements : ce qui ne rentre nulle part ailleurs

Ce qu'on a vu dans un document, et qu'aucune correction ni écart reconnu ne garde, va dans `signalements/<doc-id>.jsonl`, un par ligne. Rien ne reste seulement dans le rapport d'une session.

```json
{"id": 3, "trouver": "à hauteur de - 0,6 Md€", "type": "liste", "nature": "source",
 "etiquette": "total-different-de-la-somme",
 "constat": "Le texte annonce - 0,6 Md€, ses composantes font - 1,6 Md€. Le PDF imprime bien ces chiffres.",
 "auteur": "agent", "date": "2026-11-29"}
```

- La cible : `trouver` (avec `type`), `bloc` ou `enregistrement`. Préfère `trouver` : un identifiant change dès qu'une règle fusionne un bloc au-dessus. Une rangée de tableau se désigne par sa clé (`lignes[0=Total][3]`). Elle est facultative pour un constat sur tout le document.
- `nature` dit ce qu'on en fera :
  - `defaut` : la sortie s'écarte du PDF, et ce n'est pas encore réglé (défaut d'extraction, ou information que le format ne rend pas : un fond grisé, une couleur qui a un sens). À retirer quand c'est réglé.
  - `source` : le PDF se contredit. On ne corrige pas le fond. Avec `controle`, c'est un écart reconnu (plus haut).
  - `question` : une décision qui revient à l'humain (un choix de format, une politique de correction). On ne l'attend pas pour finir le document : la question est notée ici, et tranchée en revue de collection.

  Ce que le PDF imprime d'inhabituel et que la sortie rend fidèlement ne se signale pas.
- `etiquette` est libre, en minuscules et tirets (`tableaux-superposes`). Avant d'en créer une, regarde celles qui existent (`lpa38 signalements`) et reprends-la si le cas est le même : c'est elle qui regroupe les cas d'un document à l'autre.

```bash
python -m lpa38 signaler <doc-id> '{"trouver": "…", "type": "tableau", "nature": "defaut", "etiquette": "tableaux-superposes", "constat": "…"}'
python -m lpa38 signaler <doc-id> --lot signalements.jsonl     # plusieurs d'un coup, tout ou rien
python -m lpa38 signaler <doc-id> --retirer 4
python -m lpa38 signalements [<doc-id>…] [--nature …] [--etiquette …]   # tout le corpus, regroupé
```

`signaler` refuse une cible introuvable, une nature inconnue ou un constat vide. À chaque construction, le contrôle `signalements` vérifie que chaque cible existe encore : une cible perdue veut dire qu'un identifiant a bougé, ou que le défaut est réglé. Le contrôle passe alors en avertissement, jusqu'à ce qu'on mette le signalement à jour ou qu'on le retire. Les signalements et leur cible sont recopiés dans `controles.json`.

**Les reclasser en revue de collection** (skill `revue-collection`). `lpa38 signalements` regroupe les cas par nature, puis par étiquette, avec le nombre de documents. Une étiquette qui revient dans plusieurs documents demande mieux qu'un signalement :
- un `defaut` récurrent : une règle du parseur, ou un champ du format ;
- une incohérence `source` d'un même genre : un contrôle déterministe, avec ses écarts reconnus.
On retire alors les signalements que le nouvel outil couvre.

### La sortie de référence fait foi

Le dernier état publié, synchronisé en local dans `.cache/ref/` (`lpa38 sync`), est la référence (et `etat-corpus.jsonl` en garde les statuts et empreintes dans git). **Tout changement de la sortie se relit** : on ne laisse passer aucune régression, qu'un test la couvre ou non.

Entre deux publications, la sortie relue se garde comme **état accepté** (`lpa38 accepter`, dans `.cache/accepte/`, pour les seuls documents qui diffèrent de la publication) : `diff-corpus` compare à cet état, sinon à la publication. Ainsi chaque modification du parseur se relit seule, même quand d'autres, relues avant elle, ne sont pas encore publiées, et même dans une édition nouvelle : `lpa38 ingerer` accepte sa première construction. `diff-corpus --publie` compare tout à la publication. `lpa38 publier` et `lpa38 sync` effacent l'état accepté : la référence le remplace.

Pour itérer vite sur une règle du parseur, on commence par les documents repères du catalogue (`"repere": true`) : `lpa38 build --repere` puis `lpa38 diff-corpus --repere`. Avant de publier, on reconstruit tout, puis on lit `lpa38 diff-corpus --publie` **en entier**. La commande apparie les blocs par leur contenu, pas par leur identifiant : un bloc qui change d'identifiant sans autre changement est seulement compté. Il ne reste que les vrais changements, bloc par bloc et cellule par cellule. Chacun doit améliorer la sortie ; sinon, on resserre la règle. En cas de doute, `lpa38 page <doc-id> <n> --pdf` montre le texte du PDF. Une fois validé, `lpa38 publier` pousse les deltas sur R2 et met à jour `.cache/ref/` et `etat-corpus.jsonl`.

```bash
python -m lpa38 diff-corpus [<doc-id>…] [--repere] [--max n] [--publie]
python -m lpa38 accepter [<doc-id>…]
```

La relecture d'un échantillon de pages se fait en revue de collection (skill `revue-collection`).
