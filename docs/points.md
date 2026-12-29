# Les points taggés

*Un fichier `.tsv` par document sous `points/`, qui fait foi. Le lecteur et le vérificateur sont dans
`outils/points.py`, appelés par `outils/verifier.py`.*

## 1. Principe

- **On n'écarte ni ne retire jamais un point parce qu'il gêne.** Si la source imprime la valeur, le point entre,
  même s'il provoque une anomalie : elle montre un problème dans le Markdown, le schéma, les tags ou la source, et
  c'est ce problème qu'on règle. Voir la section 4.
- **Un document = un fichier `.tsv`, et il fait foi.** Comme pour le Markdown, les points d'un document
  s'extraient une fois, puis s'améliorent par *pull request* ou par script de migration. On ne les regénère
  jamais aveuglément depuis le code d'extraction.
- **Miroir de `documents/`.** Les points de `documents/<fonds>/<série ou année>/<id>.md` sont rangés dans
  `points/<fonds>/<série ou année>/<id>.tsv`. Un document sans points figés n'a pas de fichier sous `points/`.
- **Fidèle au Markdown.** Chaque point renvoie à une cellule `(tableau, rangee, colonne)` d'un tableau, ou à un
  champ `(champs_id, indice, 0)` d'une région `champs` du document Markdown. Le vérificateur refuse tout fichier
  dont une valeur ne correspond plus au Markdown (errata appliqués).
- **Seulement les tags directs.** Les tags déduits du vocabulaire (`implique`, `regles`, `reciproque`), le
  partage entre `sens` et `rattachement`, l'`id` et la tolérance d'arrondi ne s'écrivent pas dans le `.tsv` :
  ils se recalculent à la lecture à partir de `referentiels/vocabulaires/` et du Markdown.
- **Le code imprimé, puis le dernier code.** Le `.tsv` porte le numéro de la fiche ; à la lecture, une règle
  `remplace-par` du vocabulaire le remplace par son dernier numéro (dépenses fiscales renumérotées). On cherche donc
  une dépense fiscale par son numéro actuel.
- **Factorisation par tableau, colonne et rangée.** Dans un tableau, les tags partagés par tout le tableau,
  par une colonne ou par une rangée s'écrivent une seule fois avec `*` ; les cellules n'ajoutent que leurs
  tags propres.
- **Pas de série stockée.** Une série est un filtre sur les tags. L'export SQLite (`python -m outils.exporter`,
  `.cache/a38.sqlite`) compile `documents/`, `points/` et `referentiels/vocabulaires/` en un fichier unique
  interrogeable par tout consommateur.

## 2. Format du fichier

Un fichier `.tsv` est encodé en UTF-8, avec fins de ligne `LF` (`\n`).

La première ligne est toujours l'en-tête :

```tsv
tableau	rangee	colonne	valeur	facteur	tags
```

Chaque ligne suivante a six colonnes séparées par une tabulation :

| Colonne | Rôle | Exemple |
| --- | --- | --- |
| `tableau` | L'`id` du tableau ou de la région `champs` dans le document Markdown. | `p008-t419`, `p096-c01` |
| `rangee` | Indice de rangée dans le corps du tableau ou indice du champ dans la région `champs` (à partir de `0`), ou `*` pour une ligne de portée. | `0`, `*` |
| `colonne` | Indice de colonne dans le tableau (à partir de `0`), `0` pour une région `champs`, ou `*` pour une ligne de portée. | `1`, `*` |
| `valeur` | Valeur numérique dans l'unité canonique (ex. euros), point décimal si besoin. Vide sur une ligne `*`. | `356400000000` |
| `facteur` | Facteur qui ramène le nombre imprimé à `valeur`. Vide quand il vaut `1` ou sur une ligne `*`. | `1000000000` (pour `Md€`) |
| `tags` | Tags directs `clé:valeur`, séparés par un espace, triés par clé. Peut être vide sur une cellule si tous ses tags viennent de ses lignes `*`. | `etape:lfi exercice:2026` |

### Lignes de portée (`*`)

En tête de fichier (juste après l'en-tête), une ligne optionnelle de portée **Document** (`tableau=*`, `rangee=*`,
`colonne=*`) peut factoriser les tags communs à tous les points de tous les tableaux du fichier.

Puis, au sein de chaque tableau, quatre sortes de lignes se succèdent dans cet ordre strict :

1. **Tableau** (`rangee=*`, `colonne=*`) : tags communs à tous les points du tableau.
2. **Colonne** (`rangee=*`, `colonne=<n>`) : tags communs à tous les points de la colonne `<n>`, triées par `<n>`.
3. **Rangée** (`rangee=<n>`, `colonne=*`) : tags communs à tous les points de la rangée `<n>`, triées par `<n>`.
4. **Cellule** (`rangee=<n>`, `colonne=<m>`) : un point, triées par `(rangee, colonne)`.

Les tags d'un point sont l'union stricte de ses cinq portées (document, tableau, colonne, rangée, cellule) :

- **Aucune clé ne peut apparaître dans deux portées d'un même point** (pas de surcharge silencieuse).
- Sur une ligne `*`, `valeur` et `facteur` sont vides et `tags` est non vide.
- Chaque ligne `*` doit s'appliquer à au moins un point du tableau.

### Règles strictes

- Les tableaux sont triés par `tableau` ; au sein d'un tableau, l'ordre `(portée, rangee, colonne)` est strict
  (aucune portée ni cellule en double).
- `valeur` est un nombre fini. `facteur`, s'il est renseigné, est un nombre strictement positif différent de `1`.
- Dans `tags`, chaque clé respecte la forme d'un identifiant (`[a-z0-9]+(-[a-z0-9]+)*`), n'apparaît qu'une fois,
  et les paires `clé:valeur` sont triées par ordre alphabétique de clé.
- Les clés entières (`exercice`, `edition`, `maquette`) s'écrivent en chiffres (`exercice:2026`).
- Après union des portées, chaque point porte au moins un tag.

### Exemple

```tsv
tableau	rangee	colonne	valeur	facteur	tags
p008-t419	*	*			budget:budget-general unite:euro
p008-t419	*	1			etape:execution exercice:2025
p008-t419	*	2			etape:lfi exercice:2026
p008-t419	0	*			categorie-recette:recettes-fiscales grandeur:recette-nette
p008-t419	1	*			grandeur:recette-nette impot:impot-sur-le-revenu
p008-t419	0	1	356400000000	1000000000	
p008-t419	0	2	367200000000	1000000000	
p008-t419	1	1	92100000000	1000000000	
```

## 3. Ce que vérifie la CI (`outils/verifier.py`)

Pour chaque fichier de `points/` :

1. **Rangement :** extension `.tsv` et existence du document `documents/<même chemin>.md`.
2. **Forme :** UTF-8, en-tête exact, six colonnes, types numériques, ordre strict des tableaux, portées `*` et
   cellules, tags triés et uniques, clés disjointes entre portées, aucune portée orpheline.
3. **Accord avec le Markdown :** la cellule `(tableau, rangee, colonne)` (ou le champ `(champs_id, rangee, 0)`
   d'une région `champs`) existe dans le document Markdown (après application des `errata`), porte un nombre
   (en entier dans une cellule, unité « € », « M€ » ou « Md€ » à part, ou en toutes lettres : « euros », « millions d'euros », ou une durée : « h », « heures », « mois » ; en tête de la valeur dans un champ — éventuellement précédé d'un comparateur `>`,
   `>=`, `<`, `<=` et suivi d'un renvoi, d'une échelle ou d'une catégorie),
   `arrondi(nombre_imprimé × facteur, 6) == arrondi(valeur, 6)`, et le tag `comparateur` correspond exactement au
   comparateur imprimé.
4. **Cohérence des tags :** une fois les tags déduits, un point porte toujours une `unite`, exactement l'un de
   `grandeur` ou `indicateur`, jamais `exercice` avec `periode`, jamais `categorie-exoneration` avec `dispositif`,
   jamais `categorie-recette` avec `impot` ou `ligne-recette`, et `repartition` uniquement avec `calcul:part`.
   Côté temps, il n'a pas à la fois `etape` et `edition` (ou `publication`), `edition` et `publication` vont
   toujours ensemble, une prévision ou un objectif sans `etape` a une `edition` et une `publication`, et une
   `maquette` va toujours avec une `etape` (différente de l'`exercice`).

Les anomalies de fond (`hors-vocabulaire`, `cellules-indiscernables`, `contradiction`, `somme-des-actions`)
sont suivies dans `etat/`.

## 4. Ne jamais écarter un point

Une anomalie est une bonne nouvelle : elle signale un problème qu'on ne voyait pas. Retirer le point qui la
provoque efface le signal et laisse le problème.

**Ne sont jamais des raisons d'écarter ou de retirer un point :**

- il en contredit un autre (deux documents qui donnent autrement la même loi de finances) ;
- il répète une valeur déjà taggée, ou la donne en moins précis ;
- la somme de son tableau est fausse ;
- un de ses tags n'est pas au vocabulaire, ou ses tags ne le distinguent pas d'un autre point ;
- il semble inutile. Choisir entre deux valeurs revient à celui qui s'en sert, pas au corpus.

**Que faire de l'anomalie ?** On fige le point, puis on cherche la cause :

| Cause | Correction |
| --- | --- |
| Le Markdown transcrit mal la page | Corriger le document, puis le point |
| Il manque un tag ou une valeur au vocabulaire | L'ajouter, et tagger les points concernés |
| La source se trompe, et la valeur juste est sûre | Un `errata` avec `correct` dans l'en-tête du document : le point la prend, l'anomalie disparaît |
| La source se contredit, vérifié sur la page, sans valeur juste sûre | Un `errata` sans `correct` : le point garde la valeur imprimée, l'anomalie reste, marquée « venant de la source » |
| La source dit vraiment les deux, sans erreur (un autre périmètre, une autre date) | Rien : les deux points restent, et l'anomalie aussi, tant qu'aucun tag ne les distingue |
| Le détecteur se trompe | Resserrer le détecteur |

Une cause qu'on ne règle pas tout de suite laisse l'anomalie dans `etat/`.

**Un point ne se retire que s'il est faux** : sa cellule n'est pas la valeur que disent ses tags (ligne mal lue,
mauvaise année). On le corrige si on peut. Quand on ne sait pas lire ce que dit une cellule, on ne devine pas ses
tags : on corrige le tableau, ou on ouvre une *issue*. La *pull request* nomme chaque point retiré et sa raison.
