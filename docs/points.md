# Les points taggés — format v1

*Un fichier `.tsv` par document sous `points/`, qui fait foi. Le lecteur et le vérificateur sont dans
`outils/points.py`, appelés par `outils/verifier.py`.*

## 1. Principe

- **Un document = un fichier `.tsv`, et il fait foi.** Comme pour le Markdown, les points d'un document
  s'extraient une fois, puis s'améliorent par *pull request* ou par script de migration. On ne les regénère
  jamais aveuglément depuis le code d'extraction.
- **Miroir de `documents/`.** Les points de `documents/<fonds>/<série ou année>/<id>.md` sont rangés dans
  `points/<fonds>/<série ou année>/<id>.tsv`. Un document sans points figés n'a pas de fichier sous `points/`.
- **Fidèle au Markdown.** Chaque point renvoie à une cellule `(tableau, rangee, colonne)` du document Markdown.
  Le vérificateur refuse tout fichier dont une valeur ne correspond plus à la cellule du Markdown (errata
  appliqués).
- **Seulement les tags directs.** Les tags déduits du vocabulaire (`implique`, `regles`, `reciproque`), le
  partage entre `sens` et `rattachement`, l'`id` et la tolérance d'arrondi ne s'écrivent pas dans le `.tsv` :
  ils se recalculent à la lecture à partir de `referentiels/vocabulaires/` et du Markdown.
- **Pas de série stockée.** Une série est un filtre sur les tags. Les archives Parquet se compilent depuis
  `points/` et se publient en *releases*.

## 2. Format du fichier

Un fichier `.tsv` est encodé en UTF-8, avec fins de ligne `LF` (`\n`).

La première ligne est toujours l'en-tête :

```tsv
tableau	rangee	colonne	valeur	facteur	tags
```

Chaque ligne suivante décrit un point, en six colonnes séparées par une tabulation :

| Colonne | Rôle | Exemple |
| --- | --- | --- |
| `tableau` | L'`id` du tableau dans le document Markdown. | `p012-t243` |
| `rangee` | Indice de la rangée dans le corps du tableau (à partir de `0`). | `0` |
| `colonne` | Indice de la colonne dans le tableau (à partir de `0`). | `1` |
| `valeur` | Valeur numérique dans l'unité canonique (ex. euros), point décimal si besoin. | `2767327545` |
| `facteur` | Facteur qui ramène le nombre imprimé à `valeur`. Vide quand il vaut `1`. | `1000000` (pour `M€`) |
| `tags` | Tags directs `clé:valeur`, séparés par un espace, triés par clé. | `budget:budget-general etape:lfi exercice:2015 grandeur:ae …` |

### Règles strictes

- Les lignes sont triées strictement par `(tableau, rangee, colonne)`. Une même cellule ne peut apparaître
  qu'une fois.
- `valeur` est un nombre fini. `facteur`, s'il est renseigné, est un nombre strictement positif différent de `1`.
- Dans `tags`, chaque clé respecte la forme d'un identifiant (`[a-z0-9]+(-[a-z0-9]+)*`), n'apparaît qu'une fois,
  et les paires `clé:valeur` sont triées par ordre alphabétique de clé.
- Les clés entières (`exercice`, `edition`) s'écrivent en chiffres (`exercice:2015`).

### Exemple

```tsv
tableau	rangee	colonne	valeur	facteur	tags
p012-t243	0	1	2767327545		budget:budget-general etape:lfi exercice:2015 grandeur:ae mission:relations-avec-les-collectivites-territoriales programme:p119 unite:euro
p012-t243	0	2	3567337123		budget:budget-general etape:plf exercice:2016 grandeur:ae mission:relations-avec-les-collectivites-territoriales programme:p119 unite:euro
```

## 3. Ce que vérifie la CI (`outils/verifier.py`)

Pour chaque fichier de `points/` :

1. **Rangement :** extension `.tsv` et existence du document `documents/<même chemin>.md`.
2. **Forme :** UTF-8, en-tête exact, six colonnes, types numériques, tri strict par `(tableau, rangee, colonne)`,
   tags triés et uniques.
3. **Accord avec le Markdown :** la cellule `(tableau, rangee, colonne)` existe dans le document Markdown (après
   application des `errata`), porte un nombre, et `arrondi(nombre_imprimé × facteur, 6) == arrondi(valeur, 6)`.

Les anomalies de fond (`hors-vocabulaire`, `cellules-indiscernables`, `contradiction`, `somme-des-actions`)
continuent d'être suivies dans `etat/`.
