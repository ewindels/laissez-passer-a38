# Format commun des documents

*Ce document décrit le format commun de Laissez-passer A38 : comment un PDF officiel est rangé, cité, vérifié et transformé en données. Les règles propres à chaque collection (schémas de famille, types d'enregistrements, séries) sont dans [docs/collections.md](collections.md).*

*Les exemples illustrent la forme des fichiers ; les dates, positions et identifiants sont indicatifs.*

## 1. Principes

1. **Le PDF d'origine fait foi.** Il n'est jamais modifié. Son empreinte SHA-256 est enregistrée : tout ce qui est publié en dérive et y renvoie.
2. **Une seule source structurée, plusieurs vues.** La source canonique d'un document est `blocs.jsonl`. Le Markdown (`texte.md`) et le HTML sont générés depuis les blocs, jamais retouchés à la main.
3. **Tout passage a une adresse.** Chaque bloc et chaque tableau a un identifiant géométrique stable qui renvoie à sa page dans le PDF.
4. **Toute donnée a une source.** Une valeur extraite porte l'adresse du bloc ou de la cellule qui l'imprime.
5. **On garde le brut.** « ε », « nc », « nd », « - » ne sont pas des zéros : on conserve le texte imprimé à côté de la valeur normalisée.
6. **On publie le texte le plus juste, jamais en silence.** Toute erreur sûre de la source se corrige avec mention du texte imprimé ; on ne corrige jamais le fond (section 11).

### Vocabulaire

| Mot | Sens | Exemple |
| --- | --- | --- |
| **document** | Un PDF publié et ses sorties générées. | `plf-2026-vm-t2` |
| **édition** | Un document d'une collection pour un millésime. | l'édition PLF 2026 |
| **collection** | Ensemble de documents de même nature d'un émetteur, comparables d'une édition à l'autre (nom : section 2). | `plf/voies-et-moyens-t2` |
| **parseur de collection** | Ce qu'une collection ajoute au parseur générique (`lpa38/collection/`), désigné par `parseur` dans `catalogue.json`. | `voies-et-moyens-t2@2021` |
| **fiche**, **enregistrement** | Données typées propres à un type de document (section 8). | la fiche 110256 |
| **observation** | Une cellule d'un tableau : valeur, chemin de rangée et de colonne, contrôle (section 7). | `plf-2026-vm-t2`, `p015-t107`, rangée 17, colonne 4 |
| **schéma de famille** | Règles déclaratives qui traduisent les cellules d'une famille de tableaux en dimensions nommées dans une édition (section 7). | `credits-par-action` |
| **série** | Donnée suivie d'une édition à l'autre, recalculée depuis `corpus/` et `referentiels/entites/` (section 9). | `depenses-fiscales` |

Les valeurs du format (statuts, natures, états, noms de contrôle) s'écrivent en ASCII, en minuscules, avec des tirets (`non-chiffre`, `rapprochement-editions`).

### Les données, en quatre couches

1. **L'observation** (section 7) : une cellule d'un tableau d'une édition, sans rien savoir de sa famille.
2. **Le schéma de famille** (section 7) : les dimensions nommées d'une cellule *dans une édition*, déclarées dans `referentiels/schemas/`.
3. **L'enregistrement** (section 8) : ce qui ne se lit pas dans un tableau (fiches, articles, sous-sections en texte), extrait par le parseur de collection.
4. **La série** (section 9) : le suivi d'une entité *d'une édition à l'autre* (clés, renommages, contrôles inter-éditions), alimenté par les schémas et les enregistrements.

## 2. Arborescence

```
corpus/
  <collection>/
    datapackage.json       paquet Frictionless de la collection (observations et familles)
    observations.parquet   toutes les observations des tableaux de la collection
    <famille>.parquet      observations typées d'un schéma de famille (optionnel)
    <doc-id>/
      document.json        métadonnées, provenance, état de vérification
      blocs.jsonl          source canonique : un bloc par ligne
      texte.md             vue Markdown générée depuis les blocs
      tableaux.jsonl       un tableau par ligne : cellules, structure, famille
      tableaux.octets.json index d'octets de tableaux.jsonl ; sert tableaux/<id>.json
      enregistrements.jsonl données structurées propres à la collection (optionnel)
      texte.octets.json    octets de chaque section et tableau dans texte.md ; sert texte/<id>.md
      sommaire.md          sommaire en morceaux (un par section détaillée, plus « racine »)
      sommaire.octets.json octets de chaque morceau ; sert sommaire/<id>.md
      plan.json            carte : sections, tableaux et plages d'octets HTTP Range
      controles.json       détail des contrôles : couverture, écarts, règles appliquées
referentiels/
  schemas/                 schémas de famille déclaratifs (JSON)
  entites/                 correspondances entre numéros et libellés, écrites à la main
series/
  <serie>/                 données suivies d'une édition à l'autre (lpa38 series)
corrections/
  <doc-id>.jsonl           corrections à la main (section 11)
signalements/
  <doc-id>.jsonl           défauts non réglés, écarts reconnus, questions (section 11)
```

**Nom d'une collection (`<collection>`).** Il a deux niveaux, `<racine>/<nature>`, et se déclare dans le champ `collection` de `catalogue.json` :

- **Racine** : la série d'archive si le document en a une (`plf`, `plr`, `plfss`, `neb`, `ralfss`, déclarées dans `referentiels/emetteurs.json`), sinon l'émetteur, écrit comme dans `archive/` (`france-strategie`, `cpo`). Un PAP rangé sous `archive/gouvernement/plf/` va donc dans `corpus/plf/`.
- **Nature** : ce qui rend une édition comparable à la suivante, en kebab-case : le nom court du type de document, avec un qualificatif s'il le faut (`voies-et-moyens-t2`, `pap-defense`, `rap-justice`, `cnepi`).
- **Document isolé** : un document sans édition comparable va dans `<racine>/divers`. Il ne reçoit ni parseur de collection, ni schéma de famille. Quand une deuxième édition arrive, il passe dans sa propre collection.

**Un document publié = sa source + ses dérivés.** La source est le fichier officiel rangé dans `archive/` : publiée une fois sur R2 (`archive/…`), jamais modifiée ni copiée, vérifiée par le SHA-256 de `catalogue.json`. Tout le reste en dérive : `corpus/`, `series/` et le site. Aucun dérivé ne recopie la source ; il la lie (le site pointe sur `archive/<fichier_local>`).

`corpus/` et `series/` sont entièrement générés et publiés sur Cloudflare R2 (`lpa38 publier` / `lpa38 sync`), avec `archive/`. `archive/` se copie sans suppression ; `--archive` ne transfère qu'elle. Git ne suit que le code, les fichiers écrits à la main (`catalogue.json`, `referentiels/`, `corrections/`, `signalements/`) et `etat-corpus.jsonl` (statuts, avertissements, empreintes SHA-256).

**Servir un tableau ou une entité.** Un client peut lire un tableau par un simple `GET` à `corpus/<collection>/<doc-id>/tableaux/<id>.json` ou une entité à `series/<serie>/entites/<clé>.json`. Le Worker Cloudflare (`worker/README.md`) — et `lpa38 servir` en local — sert directement la plage d'octets correspondante dans le `.jsonl` grâce à l'index `.octets.json`.

**La source (`archive/`).** Chaque source officielle (PDF, HTML, CSV, XLSX…) est rangée selon une règle unique, gouvernée par `referentiels/emetteurs.json` :

- **Chemin** : `archive/<emetteur>/<millesime>/<fichier>.<ext>`, ou `archive/<emetteur>/<serie>/<millesime>/<fichier>.<ext>` pour une série récurrente déclarée dans `referentiels/emetteurs.json` (`gouvernement/plf/`, `gouvernement/plr/`, `gouvernement/plfss/`, `cour-des-comptes/neb/`, `cour-des-comptes/ralfss/`).
- **Émetteur** : l'institution qui signe la couverture (jamais son ministère de tutelle pour un service ou organisme doté d'un nom propre). Si un nouvel émetteur n'est pas encore dans `referentiels/emetteurs.json`, utiliser son sigle officiel en minuscules s'il est usuel (`insee`, `drees`, `cnam`), sinon son nom complet en kebab-case (`cour-des-comptes`, `senat`), et l'ajouter au registre.
- **Co-signataires** : ranger sous le premier émetteur par ordre alphabétique (ex. IGAS + IGF → `archive/igas/`).
- **Millésime** : année du texte pour une série budgétaire (`plf/2026`), sinon année de publication en couverture.
- **Nom de fichier** : minuscules ASCII, tirets, extension d'origine conservée, sans répéter l'émetteur ni l'année déjà présents dans le chemin ; si le document porte un numéro officiel (`r504`, `ip1994`, `ni-2025-05`), le placer en préfixe.
- **Vérification et affichage** : chaque document catalogué pointe sur sa source par `fichier_local` (chemin dans `archive/`), vérifiée par SHA-256. Le site affiche cette source côté client avec PDF.js et surligne chaque passage via son `bbox`, sans produire d'images de pages.
- **Tableurs** (`.xlsx`, `.xls`, `.csv`, `.zip` de CSV ou de classeurs) : un tableur publié est un document du corpus à part entière, dans sa propre collection (`plf/voies-et-moyens-t2-tableur`, `plr/donnees-chiffrees`…), avec `url_source` au lieu de `url_pdf`. Un fichier d'un zip est un onglet ; `ignorer` (catalogue) en écarte, avec sa raison, reprise dans `provenance.ignores` (la balance des comptes des PLR : 30 à 585 Mo). Un **registre** (un tableau d'au moins 5 000 rangées sans fusion dans le corps, comme la liste des subventions du jaune associations) sort en Parquet seul : toutes ses rangées dans `<tableau>.parquet`, dans le dossier du document (une colonne de texte par colonne, telle qu'affichée, et `rangee_source`) ; `texte.md` et `tableaux.jsonl` n'en gardent qu'un aperçu de 20 rangées, et `registre` (`rangees`, `fichier`). Un registre n'a ni `valeurs`, ni `rangees`, ni totaux. `lpa38/tableur.py` en fait la même sortie qu'un PDF : un onglet est une page (bloc `titre` du nom de l'onglet, puis ses tableaux et ses notes) ; `bbox` est en cellules `[colonne, rangée, colonne de fin, rangée de fin]` (A = 1, rangée 1 = 1). Chaque tableau garde `feuille`, `plage` (`A3:R470`), `rangees_source` (la rangée du classeur de chaque ligne), `exactes` (la valeur stockée quand elle est plus précise que l'affichage, dans l'unité de l'affichage) et `masquees`. Le texte d'une cellule est celui qu'affiche un tableur français avec le format de la cellule (`000000` → `040101`, `#,##0` → `6 420`, `#,##0,,` → `295 738` pour 295 737 741 835 € : chaque virgule finale divise par mille ; « - » pour zéro si le format le dit). L'unité d'un tableau (`unite`, `unite_brut`) est la note juste au-dessus de lui ou la cellule de son en-tête qui la dit (« En millions d'euros », « (en M€) »). Le PDF de la même édition reste la référence d'une série ; le tableur comble ce que le PDF n'imprime pas et le contrôle.

## 3. Identifiants

### Documents

Un `doc-id` est court, en minuscules et stable : `<emetteur>-<millésime>-<sujet>` (ex. `plf-2026-vm-t2`, `plr-2025-rap-recherche`). Pour une collection annuelle, le millésime est celui du texte (PLF 2026), pas l'année de publication.

### Blocs et tableaux

- **Bloc** : `p<page sur 3 chiffres>-y<ordonnée arrondie>`, par exemple `p061-y124` (avec `-x<abscisse>` si deux blocs démarrent au même `y` sur la page).
- **Tableau** : `p<page>-t<ordonnée arrondie>`, par exemple `p021-t137`. Un tableau sur plusieurs pages garde l'identifiant de sa première page et liste ses `pages`.

Une adresse géométrique reste stable même si le parseur fusionne ou découpe des blocs au-dessus.

### Citer un passage et pages de séries

- Passage : `plf-2026-vm-t2#p061-y124` (sur le site : `d/plf-2026-vm-t2/#p061-y124`).
- Page d'un document : `d/<doc-id>/index.html` porte l'en-tête, la provenance, les contrôles et la liste des pages de lecture. `lpa38/assets/lecteur.js` y dessine le texte, le sommaire et les tableaux depuis `blocs.jsonl`, `tableaux.jsonl` et `enregistrements.jsonl` du corpus, plus `d/<doc-id>/liens.json` (liens vers les séries, écrit par `lpa38 site`), à côté de la page du PDF d'origine. `lpa38 site` vérifie les ancres vers ces pages et les liens internes du texte (sommaire, notes) d'après `blocs.jsonl`.
- Pages de lecture : `d/<doc-id>/<id>.html` porte le texte en HTML, lisible sans JavaScript, pour les moteurs de recherche et les agents de recherche web (`lpa38/site_sections.py`). On descend dans une section tant qu'elle dépasse 40 000 octets de Markdown, puis les morceaux se regroupent dans l'ordre sous cette limite : une page prend l'id de sa première section (`debut` pour ce qui précède le premier titre) et son titre va de son premier titre au dernier de même rang. Chaque page donne le fil des titres, le statut, les liens vers le lecteur, le PDF à sa page et la section en Markdown (`texte/<id>.md`), et les pages voisines. Le découpage suit le texte : une reconstruction peut déplacer une limite. On cite donc un passage par le lecteur (`d/<doc-id>/#<bloc>`), pas par une page de lecture.
- Pages fixes : `a-propos.html` (ce qu'est le site, les statuts, la réutilisation, les mentions légales ; corps dans `lpa38/pages/`) et `robots.txt`. Avec `LPA38_URL` (l'adresse publique), `lpa38 site` écrit aussi le plan du site, `sitemap.xml` et `sitemap-<n>.xml`. `LPA38_EDITEUR` donne l'éditeur des mentions légales. Chaque page finit par un pied commun : site non officiel, lien vers `a-propos.html` et « Signaler une erreur », qui ouvre le formulaire `.github/ISSUE_TEMPLATE/erreur.yml` avec l'adresse de la page.
- Pages tirées des séries : `s/<serie>/` (la liste des entités), `s/<serie>/<clé en slug>/` (une entité) et `c/<collection>/`. Aucune page d'entité n'est écrite : le Worker (et `lpa38 servir`) sert à ces adresses un modèle unique, `s/entite.html`, qui lit l'entité dans `series/<serie>/entites/<clé>.json` et la dessine dans le navigateur (`lpa38/assets/entite.js`). Sans JavaScript, il renvoie à la page de la série et à `llms.txt`. Chaque chiffre renvoie à son tableau ou bloc dans le document ; `lpa38 site` vérifie tous les liens internes (une adresse d'entité vaut si la série a cette clé). Sans doc-id, `lpa38 site` vide d'abord `dist/site/` : rien de périmé ne reste publié ; avec des doc-id, il ne réécrit que leurs pages.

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
    "statut": "admis",
    "controles": [
      { "nom": "couverture-texte", "resultat": "ok", "detail": "99,7 % des caractères du PDF retrouvés dans les blocs" },
      { "nom": "pagination", "resultat": "ok" }
    ]
  },
  "liens": [
    { "type": "edition-precedente", "cible": "plf-2025-vm-t2" }
  ],
  "a_completer": ["date_publication"]
}
```

- **`reutilisation.regime`** : `information-publique` (CRPA art. L321-1 et s., texte intégral), `sous-licence` (licence libre indiquée, texte intégral), `cite-seulement` (document protégé : métadonnées et courts extraits uniquement).
- **`verification.statut`** : statut interne d'atelier uniquement (`admis` : passe la porte de publication, publiable ; `brut` : défaut global au-dessus des seuils, bloqué en atelier). Il n'est pas exposé dans l'API HTTP publique (`catalogue.json`, `sommaire/racine.md`, `texte/<bloc-id>.md`, `/recherche`), où seuls les documents `admis` sont publiés avec des bandeaux `⚠` localisés sur les tableaux ou pages en écart résiduel.
- **`liens`** : éditions précédente et suivante dans `corpus/`, calculés par la passe de collection.
- **`a_completer`** : champs de provenance manquants, repris du catalogue.

## 5. `blocs.jsonl`

Une ligne par bloc, dans l'ordre de lecture :

```json
{"id": "p061-y096", "page": 61, "type": "titre", "niveau": 3, "texte": "110256 – Réduction d'impôt au titre des investissements…", "bbox": [57.0, 96.2, 538.4, 121.0]}
{"id": "p061-y124", "page": 61, "type": "paragraphe", "texte": "Finalité : Aider certains espaces géographiques (Outre-mer)", "bbox": [57.0, 124.5, 402.1, 134.3]}
{"id": "p061-t137", "page": 61, "type": "tableau", "tableau": "p061-t137", "bbox": [57.0, 137.0, 538.4, 220.6]}
```

- **`type`** : `titre`, `paragraphe`, `liste`, `tableau`, `champs`, `sommaire`, `note`, `entete-page`, `pied-page`.
- **`bbox`** : position en points PDF `[x0, y0, x1, y1]`, origine en haut à gauche.
- **`liste`** : porte `puce` (signe imprimé, retiré de `texte`). Un tiret n'est une puce que s'il est suivi d'une espace et ouvre une ligne qui ne continue pas une phrase.
- **`marques`** : mise en forme significative (`gras`, `italique`, `exposant`), notée par positions `[debut, fin]` dans `texte` (qui reste brut). Un appel de note `exposant` porte `note` (l'id du bloc `note`). Les titres n'ont pas de marques.
- **`note`** : porte `numero` et `appels` (liste des ids de blocs qui y renvoient).
- **`sommaire`** : liste `entrees` (`texte`, `page`, `niveau`, `page_pdf`, `cible`). `cible` vise le titre sur `page_pdf`, sinon le titre unique de même libellé dans le document, sinon le titre de même libellé avec le décalage du titre précédent trouvé, ou à une page près (deux après), sinon `page-<n>`. « Même libellé » : égal, qui commence ou qui finit le titre (« OPÉRATEUR Ecole navale »). Le décalage entre pagination imprimée et PDF est dans `extraction.decalage_pages`.
- **`suite`** : un paragraphe coupé par un changement de page reste un seul bloc, avec `suite: [{"page": 13, "bbox": [...]}]`.
- **`champs`** : couples ordonnés `[{"libelle": "Création", "valeur": "2009"}, …]`.

## 6. `texte.md`

Markdown courant (CommonMark + tableaux GFM), destiné à la lecture directe et à `grep`.

```markdown
---
id: plf-2026-vm-t2
titre: "Évaluation des voies et moyens, tome II : dépenses fiscales"
emetteur: gouvernement
millesime: 2026
source: https://www.budget.gouv.fr/….pdf
sha256: …
statut: admis
---

<!-- page 61 -->

### 110256 – Réduction d'impôt…

Finalité : Aider certains espaces géographiques (Outre-mer)
```

- Marqueurs `<!-- page N -->` aux changements de page ; en-têtes et pieds de page répétés masqués.
- Seuls les tableaux portent leur identifiant dans leur légende (`_Tableau p015-t107 · …_`) ; les autres blocs se retrouvent dans `blocs.jsonl`.
- Les marques deviennent `**gras**`, `*italique*`, `<sup>1</sup>` ; le sommaire devient une liste et chaque note une citation (`> [1] …`).

**Lire par identifiant.** `texte.octets.json` donne les octets `[debut, fin]` de chaque section (de son titre au titre suivant de niveau égal ou supérieur) et de chaque tableau (légende et grille) dans `texte.md`. Le Worker sert cette plage à `texte/<id>.md`, sans rien stocker à cette adresse. `sommaire.md` met à la suite les morceaux du sommaire : `racine` (le document : deux rangs de sections et le mode d'emploi), puis un morceau par section qui a des sous-sections ou des tableaux (un rang de sous-sections, puis les tableaux rangés directement sous elle, avec le dernier élément de leur `nom`). Chaque ligne de section donne son id, sa page, sa taille dans `texte.md`, son nombre de tableaux et « détail » si elle a son morceau. `sommaire.octets.json` donne les octets de chaque morceau, servi à `sommaire/<id>.md`. Quand le statut change l'en-tête de `texte.md`, la vérification décale les octets de `plan.json` et de `texte.octets.json`.

## 7. Tableaux

Une ligne de `tableaux.jsonl` (extrait) :

```json
{
  "id": "p015-t107",
  "pages": [15, 16],
  "bbox": [79.3, 107.3, 559.4, 745.5],
  "suite": [{"page": 16, "bbox": [63.4, 106.8, 543.4, 269.0]}],
  "titre": null,
  "unite": "millions d’euros",
  "unite_brut": "(en millions d’euros)",
  "unite_position": {"page": 14, "bbox": [469.8, 745.9, 542.7, 756.3]},
  "colonnes": ["Missions", "Prévision PLF 2025", "Exécution PLF 2026"],
  "en_tetes": [["Missions", "Prévision PLF 2025", "Exécution PLF 2026"]],
  "lignes": [["Action extérieure de l’État", "0", "0"]]
}
```

- **`lignes`** : cellules brutes telles qu'imprimées (on ne corrige pas les espaces de milliers).
- **`valeurs`** : reflet numérique de `lignes` (nombre ou `null`). « nc », « ε », « - », pourcentages, textes, codes (colonne « Numéro… » ou zéro de tête) et montants collés (`deux-montants`) donnent `null`. Les points de milliers (« 340.289 ») ne sont lus comme milliers que dans un tableau qui sépare les milliers ainsi, sans décimale imprimée.
- **`colonnes`** et **`en_tetes`** : en-têtes fusionnés colonne par colonne (`colonnes`) et rangées brutes d'en-tête (`en_tetes`).
- **`unite`**, **`unite_brut`**, **`unite_position`** : unité imprimée au-dessus du tableau (même en bas de page précédente).
- **`rangees`** : structure logique de chaque rangée (`chemin`, `code`, `ligne`, `ligne_nom`, `agregat`, `role` parmi `groupe`, `dont`, `entete`, `ecart`, `suite`).
- **`colonnes_chemins`** : hiérarchie des en-têtes par colonne (en-têtes fusionnés en tête).
- **`calculs`** : totaux détectés pour `totaux-tableaux` (`rangee`, `termes`, `colonnes`, `verifiees`, `lecture`, `diviseur`).
- **`bloc_legende`** : id du titre ou paragraphe court (≤ 200 car., < 40 pt au-dessus) qui sert de légende.
- **`nom`** : nom calculé, jamais imprimé, pour trouver le tableau : le chemin des titres au-dessus de lui, séparés par « › » (le dernier titre de chaque niveau, 150 caractères au plus chacun), puis sa légende si c'est un paragraphe court (80 caractères au plus) qui n'est ni une phrase ni un folio. Absent si aucun titre ne précède le tableau. Exemple : « PROGRAMME 101 : Accès au droit et à la justice › Justification au premier euro › Justification par action › ACTION 02 – Développement de l'accès au droit et du réseau judiciaire de proximité › ÉLÉMENTS DE LA DÉPENSE PAR NATURE ». `titre`, lui, ne garde qu'un titre imprimé dans le tableau même (rare : il vaut presque toujours `null`).
- **`defauts`** : cellules violant un invariant d'extraction (`[rangée, colonne, défaut]`, par exemple `deux-montants`, `hors-colonne`).
- **`notes`** : notes propres au tableau (dans la grille ou juste en dessous avec appel `*`).
- **`famille`** : dimensions nommées produites par un schéma de famille (plus bas).
- **`repetes`** : en-têtes, unités et légendes réimprimés sur les pages de suite d'un tableau multipage, retirés du corps mais conservés par page.

Les tableaux coupés par un changement de page restent un seul tableau (`pages`, `suite`). Les tableaux sans filets verticaux (au moins trois filets horizontaux empilés) sont reconstruits par bandes horizontales et blancs verticaux.

### Observations : le format long

Chaque tableau est publié en format large dans `tableaux.jsonl` (servi à `tableaux/<id>.json`) : `lignes`, `valeurs`, `rangees`, `colonnes_chemins`, `calculs` et `famille`. Les **observations** au format long (`structure.observations`) — une par nombre de `valeurs` et par cellule d'une colonne de montants indiquant une absence (`nc`, `nd`, `-`, `ε`) — ne sont pas dupliquées dans `tableaux.jsonl` : elles sont calculées à la volée (`lpa38 voir <doc> <t-id> --a-plat`) et agrégées par collection dans `observations.parquet` (décrit par `datapackage.json`).

| Champ | Type | Sens |
| --- | --- | --- |
| `doc`, `tableau`, `rangee`, `colonne` | texte, texte, entier, entier | clé primaire de l'observation |
| `page` | entier | page du PDF où la rangée est imprimée |
| `valeur`, `etat`, `texte`, `unite` | nombre, texte, texte, texte | valeur numérique ou état (`nc`, `nd`, `neant`), texte brut, unité |
| `rangee_code`, `rangee_libelle`, `rangee_chemin` | texte, texte, liste | code, libellé final et chemin hiérarchique de la rangée |
| `ligne`, `ligne_nom` | entier, texte | rang et nom de ligne d'une rangée multiligne |
| `colonne_libelle`, `colonne_chemin` | texte, liste | libellé final et chemin hiérarchique de la colonne |
| `agregat`, `role` | booléen, texte | indique un total/parent à ne pas sommer ; rôle `dont` ou `ecart` |
| `controle`, `defaut` | texte, texte | verdict `totaux-tableaux` (`verifie`, `ecart-structure`, `ecart-source`, `ecart-reconnu`) ; invariant violé |

Les rangées `groupe`, `entete`, `suite` et les cellules non numériques (hors états) ne produisent pas d'observation.

### Schémas de famille

Un **schéma de famille** (`referentiels/schemas/<famille>.json`) associe une famille de tableaux à des dimensions nommées stables (reprenant la terminologie du [Fiscal Data Package](https://specs.frictionlessdata.io/fiscal-data-package/) pour les budgets). Il s'applique après `structure.py` (`lpa38/schemas.py`) et produit :

- le champ **`famille`** dans `tableaux.jsonl` (`nom`, `forme`, `rangees`, `colonnes`, `contexte`, `ecarts`) ;
- une ressource **`<famille>.parquet`** dans le paquet de la collection (clé étrangère `(doc, tableau, rangee, colonne)` vers `observations.parquet`).

Un schéma reconnaît ses formes par le titre ou le contexte au-dessus, la première colonne, les libellés d'en-tête, l'unité ou une rangée. Deux modes de lecture existent : **par niveaux** (codes hiérarchiques en rangées) ou **par libellé** (rangées simples, filtrées par motifs ou assemblées sur plusieurs lignes). Des règles déclaratives `contexte` lisent au besoin les titres et blocs autour du tableau. Les écarts à la structure attendue sont consignés dans `famille.ecarts` et comptés dans `lpa38 regles`.

Une colonne de texte (`"dimension"`) donne sa cellule à la rangée ; `codes` (`{motif: code}`, groupes de capture permis) la remplace par un code, `brut` garde le texte imprimé sous un autre nom (`credits-par-titre` : le programme « … - 105 » devient `P105`, l'intitulé reste dans `intitule`).

Le détail des 10 schémas actifs est dans [docs/collections.md](collections.md).

## 8. Enregistrements

`blocs.jsonl` dit *ce qui est écrit* ; `enregistrements.jsonl` dit *ce que valent les champs* pour une collection structurée (fiches, articles de loi, sous-sections en texte). Chaque enregistrement renvoie à ses blocs d'origine via **`sources`** et `page`.

Une erreur de transcription se corrige dans les blocs (et se reporte sur l'enregistrement) ; une erreur d'interprétation se corrige dans le parseur de collection ou l'enregistrement. Les champs absents d'une édition sont omis.

Les 3 types d'enregistrements (`depense-fiscale`, `evaluation-prealable`, `recette-fiscale`) sont détaillés dans [docs/collections.md](collections.md).

## 9. Séries

Une série suit des entités d'une édition à l'autre. Elle est recalculée par `lpa38 series` à partir de `corpus/` et des référentiels manuels `referentiels/entites/*.json`. Toutes les séries ont les mêmes fichiers :

```
series/<serie>/
  serie.json           métadonnées, preuves d'en-têtes/années, liste `cles`
  entites.jsonl        une ligne par entité (`cle`, intitulés, éditions, `etats`, `points`…)
  entites.octets.json  index d'octets ; sert entites/<clé>.json
  points.parquet       tous les points de la série en format colonnaire
  cles.md              index des clés en morceaux (cles.octets.json ; sert cles/<id>.md)
  resume.md            chaque entité en bref (resume.octets.json ; sert resume/<clé>.md)
```

**Vues pour les agents** (`lpa38/series/vues.py`). Un agent ne devine pas une clé (`programme:P501` pour l'Élysée) et ne doit pas télécharger `serie.json` (jusqu'à 3 Mo) pour la trouver. `cles/racine.md` liste les groupes du premier rang ; chaque groupe a son morceau (`cles/<id>.md`) : les crédits par mission (chaque programme, puis ses actions), les indicateurs par mission, programme puis indicateur, les dépenses fiscales par rubrique, les emplois par mission (le total de chaque programme, puis ses catégories) ; les petites séries tiennent dans la racine. Chaque ligne d'entité donne son intitulé, sa clé, ses éditions et ses anciens intitulés. `resume/<clé>.md` donne l'entité en quelques Ko : une ligne par année et par colonne (grandeur, nature, référence selon la série), avec la valeur de la dernière édition qui la donne, sa source et le nombre d'éditions (« ≠ n valeurs » si elles ne s'accordent pas). Les points par titre des crédits restent dans `entites/<clé>.json`, qui garde tout.

Chaque point cite sa provenance : **`source`** (`doc-id#pXXX-tYYY` ou bloc) et, lorsqu'il vient d'un tableau lu par un schéma, **`cellule`** (`{"tableau", "rangee", "colonne"}`, clé de son observation). `lpa38 series --anomalies` exécute les contrôles inter-éditions de chaque série.

**Catalogue des composants** (`referentiels/composants.json`). Chaque dimension, mesure ou attribut (`grandeur`, `nature`, `reference`, `unite`, `etat`, `perimetre`…) n'y est défini qu'une fois, avec son type et sa liste de codes (sens et libellé court des vues). Les `champs` d'un schéma de famille sont des composants du catalogue : un nom seul y prend son type et son sens (`schemas.charger`), un triplet `[nom, type, sens]` précise le sens (un alias, comme `impot` pour `libelle`, y est noté). `lpa38 series` signale `code-inconnu` pour tout code d'un point absent de la liste de son composant ; les indicateurs de performance, au vocabulaire imprimé, n'y passent pas. Un code nouveau s'ajoute au catalogue, avec son sens.

Les 19 séries et leurs 6 référentiels sont détaillés dans [docs/collections.md](collections.md).

## 10. Contrôles automatiques

Un document est `admis` si tous ses contrôles bloquants passent ou restent strictement sous leurs seuils (`lpa38/admission.py`), `brut` sinon (bloqué en atelier, exclu de la publication). Les défauts localisés sur un document `admis` (`totaux-tableaux`, `en-tete-tableaux`, page sous 98 % de couverture) s'affichent par un bandeau `⚠` directement dans `texte/<bloc-id>.md` ; les points de `series/` issus d'un tableau en écart non corrigé (`totaux-tableaux` ou `coherence-credits`) sont marqués `non_verifie: true` avec un bandeau `⚠` dans `resume/<clé>.md`.

| Contrôle | Ce qu'il vérifie | Seuil d'admission |
| --- | --- | --- |
| `couverture-texte` | Caractères des blocs face au PDF, page par page avant recollement. | 0,1 % des caractères |
| `couverture-finale` | Caractères manquants ou en trop après recollements, sur tout le document. | 0,1 % des caractères |
| `corrections` | Toutes les corrections manuelles s'appliquent (aucune obsolète ni introuvable). | jamais admis |
| `signalements` | Chaque cible de signalement existe encore dans la sortie. | jamais admis |
| `pagination` | Chaque page du PDF a au moins un bloc, est blanche, en image (seul texte : le gabarit ; citée dans le détail) ou reconnue comme non extractible. | 1 % des pages |
| `ordre-lecture` | Propre aux parseurs de collection (ex. libellé séparé de sa valeur, article en double). | 1 % des fiches |
| `totaux-tableaux` | Chaque total imprimé retombe sur la somme de ses termes (`calculs`), à ±0,5 unité par terme. Distingue cause `structure` (parseur) et `source` (faute probable du PDF). | 1 % des tableaux |
| `intertitres-numerotes` | Aucun intertitre numéroté (`n.n`) n'est resté en paragraphe. | 1 % (ou 1 défaut isolé) |
| `en-tete-tableaux` | Aucune rangée de données n'a été prise pour un en-tête de tableau. | 1 % (ou 1 défaut isolé) |
| `coherence-chiffrages` | Chiffrage de chaque fiche cohérent avec les tableaux récapitulatifs. | 1 % des fiches |
| `coherence-sommaire` | (Évaluations préalables.) Correspondance entre sommaire et articles extraits. | 1 % des articles |
| `couverture-indicateurs` | (PAP/RAP.) Chaque tableau d'indicateur en section performance est rattaché à un indicateur. | 1 % des tableaux |
| `continuite-collection` | Continuité des numéros entre éditions, zéros de tête, volume de fiches (≥ 80 % des voisines). | 1 % (volume : jamais admis) |
| `rapprochement-editions` | Comparaison aux éditions voisines : fiches absentes citées et champs stables isolés. | 1 % des fiches communes |
| `frontieres` | Une limite de bloc tombe sur une limite de texte : pas de phrase coupée entre deux blocs ou deux rangées (`coupure`), pas de ligne courte sans ponctuation suivie d'une majuscule dans un paragraphe (`cachee`). | non bloquant (cas / blocs de texte + rangées) |
| `forme-titres` | Un titre n'est pas une phrase (≥ 12 mots finis par `.!?…`) et ne commence pas par une minuscule. | non bloquant (cas / titres) |
| `gabarit` | Aucun texte court répété à la même hauteur sur ≥ max(5, 5 % des pages) hors `entete-page` (en-tête, pied ou numéro de page dans le corps). | non bloquant (cas / blocs de texte) |
| `coherence-credits` | (PAP/RAP.) Les crédits lus par le schéma `credits-par-action` tiennent leurs identités : sur une rangée, titres = total (une note « Consommations sur le titre N : x » compte comme un titre) et T2 + hors T2 = total au premier euro ; total LFI ≤ total y.c. FdC ; titre 2 : AE = CP ; un même total lu par deux formes (récapitulatif, par action et titre, premier euro) concorde. Tolérance : ½ grain par terme + 1 €. Chaque cas désigne la cellule et les deux valeurs. | non bloquant (identités cassées / vérifiées) |

**Contrôles non bloquants.** `frontieres`, `forme-titres`, `gabarit` et `coherence-credits` (`admission.NON_BLOQUANTS`) mesurent leurs cas et les listent dans `controles.json` (`lpa38 resume <doc> --controle <nom>`), sans effet sur le statut, en attendant un seuil.

**Défaut isolé.** Pour `intertitres-numerotes` et `en-tete-tableaux`, un seul défaut est toujours admis quelle que soit la base.

**Passe de collection.** La construction d'un document ne lit que son PDF et sa surcouche. `lpa38 build` lance ensuite la passe de collection (`rapprochements.passe`) qui calcule `continuite-collection`, `rapprochement-editions`, `liens` et le statut final de chaque édition touchée.

## 11. Corrections, signalements et référence

### Politique éditoriale

- On corrige les erreurs sûres qu'on croise, sans chercher les fautes de la source. Le partage entre règle du parseur et correction manuelle est défini dans `AGENTS.md`.
- **Aucune correction n'est silencieuse** : le bloc garde `avant` et `apres` dans `corrections`, le site affiche l'écart et `texte.md` ajoute un commentaire HTML.
- **Le fond ne se corrige jamais** : une incohérence de la source vérifiée sur le PDF devient un signalement `source` (ou un écart reconnu si un contrôle la lève).
- **Ce qu'on ne corrige pas** : la ponctuation imprimée, les espaces de milliers absentes, une notation constante de la source, le style, les sigles/codes, ni la mise en forme imprimée par le PDF.

### Corrections manuelles (`corrections/<doc-id>.jsonl`)

Appliquées après le parseur, à chaque construction :

```json
{"id": 1, "bloc": "p017-t120", "champ": "colonnes[2]", "avant": "Dépenses fiscales Fondement juridique", "apres": "Dépenses fiscales", "nature": "coquille-source", "motif": "en-tete-ambigu", "auteur": "agent", "date": "2026-11-29"}
```

- **Cible** : `bloc` ou `enregistrement` (numéro).
- **`champ`** : chemin dans la cible (`texte`, `niveau`, `colonnes[2]`, `lignes[3][1]`, `lignes[1=040101][2]`). La sélection par clé (`1=040101`) survit aux ajouts/retraits de rangées.
- **Garde-fou** : `avant`/`apres` (la valeur courante doit égaler `avant`), ou `chercher`/`remplacer` (remplacement ciblé d'une occurrence unique dans un texte, qui préserve `marques`). Si le garde-fou échoue, la correction passe `obsolete` ou `introuvable`.
- **Tableau transcrit (`action: "inserer-tableau"`)** : pour un tableau en image ou vectorisé sans couche texte. Porte `page`, `tableau` (`colonnes`, `lignes`, et facultativement `en_tetes`, `unite`, `notes`, `pages`), et facultativement `apres_bloc` (inséré juste après ce bloc ; passe `obsolete` si le parseur extrait lui-même un tableau à cet endroit). Le bloc inséré porte sa trace `corrections` (`avant: null`).
- **`nature`** :
  - `extraction` : la sortie s'écarte du PDF ;
  - `coquille-source` : erreur matérielle sûre dans le PDF (virgule perdue, zéro de tête manquant, en-tête ambigu) ;
  - `orthographe-source` : faute de frappe évidente dans le PDF (mot inexistant, doublon, ou intitulé officiel prouvé ailleurs dans la collection).
- **Report sur les enregistrements** : une correction sur le titre ou les champs d'une fiche est automatiquement reportée sur l'enregistrement (`report_de`), qui redérive ses champs calculés (`entite`).

```bash
python -m lpa38 corriger plf-2026-vm-t2 p017-t120 'colonnes[2]' 'Dépenses fiscales' --motif "en-tete-ambigu"
python -m lpa38 corriger plf-2026-vm-t2 p007-y312 texte --chercher "dépenes" --remplacer "dépenses" --nature orthographe-source --motif "faute-source"
python -m lpa38 corriger plf-2026-vm-t2 --lot corrections.jsonl
python -m lpa38 corriger plf-2026-vm-t2 --retirer 6,7
```

**Coquilles corrigées d'office** (`lpa38/coquilles.py`) : zéro de tête manquant sur un numéro de fiche dans un tableau (`zero-de-tete`), et « œ » ou « ε » mal encodés (`oe`, `epsilon`), appliquées seulement si le texte brut du PDF imprime le passage (`"regle": "coquilles/..."`).

### Signalements et écarts reconnus (`signalements/<doc-id>.jsonl`)

Tout défaut non réglé, incohérence de la source ou question pour l'humain est enregistré dans `signalements/<doc-id>.jsonl` :

```json
{"id": 3, "trouver": "à hauteur de - 0,6 Md€", "type": "liste", "nature": "source", "etiquette": "total-different-de-la-somme", "constat": "Le texte annonce -0,6 Md€, ses composantes font -1,6 Md€.", "auteur": "agent", "date": "2026-11-29"}
```

- **Cible** : `trouver` (avec `type`, recommandé car indépendant des ids), `bloc`, `enregistrement`, ou omise pour tout le document.
- **`nature`** :
  - `defaut` : la sortie s'écarte du PDF (à retirer une fois réglé) ;
  - `source` : contradiction ou erreur de fond du PDF ;
  - `question` : décision attendue de l'humain.
- **`etiquette`** : libre, en minuscules et tirets ; reprendre une étiquette existante (`lpa38 signalements`) pour regrouper les cas.
- **Écarts reconnus** : un signalement `source` portant `controle` reconnaît une erreur de la source levée par un contrôle automatique, qui la compte alors à part sans avertissement :
  - `coherence-chiffrages` : `numero`, `tableau` ;
  - `pagination` : `pages` (ex. tableaux en image sans couche texte) ;
  - `totaux-tableaux` : `tableau`, `ligne`, `colonne` (facultatif) ;
  - `rapprochement-editions` : `numero`, `champ` (`"fiche"` pour une fiche absente) ;
  - `coherence-sommaire` : `numero` ; `couverture-indicateurs`, `coherence-credits` : `tableau`.

```bash
python -m lpa38 signaler <doc-id> '{"trouver": "…", "type": "tableau", "nature": "defaut", "etiquette": "tableaux-superposes", "constat": "…"}'
python -m lpa38 signaler <doc-id> --lot signalements.jsonl
python -m lpa38 signaler <doc-id> --retirer 4
python -m lpa38 signalements [<doc-id>…] [--nature …] [--etiquette …]
```

### La sortie de référence fait foi

Le dernier état publié (`.cache/ref/`, synchronisé par `lpa38 sync`) sert de référence contre les régressions. Entre deux publications, `lpa38 accepter` enregistre la sortie relue dans `.cache/accepte/` ; `lpa38 diff-corpus` compare à cet état accepté (et `diff-corpus --publie` à la publication). `diff-corpus` apparie les blocs par contenu : les simples renumérotations sont seulement comptées.

```bash
python -m lpa38 build --repere && python -m lpa38 diff-corpus --repere
python -m lpa38 build && python -m lpa38 diff-corpus --publie
python -m lpa38 accepter [<doc-id>…]
```
