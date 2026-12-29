# Laissez-passer A38

Des documents publics français (rapports, annexes budgétaires, études, tableurs) transcrits en Markdown, un
fichier par document, avec leur provenance. Tout le monde peut les lire, les réutiliser et les corriger.

## Ce qu'il y a ici

```
documents/<fonds>/<série ou année>/<id>.md   les documents
points/<fonds>/<série ou année>/<id>.tsv     les points numériques taggés
referentiels/vocabulaires/                   le vocabulaire des tags
etat/                                        les anomalies détectées sur le corpus
docs/                                        le format des documents et des points
outils/                                      lecteurs, vérificateurs, état et export SQLite
```

Un document a un identifiant qui ne change jamais (`cour-des-comptes-2024-pinel`) : c'est aussi le nom de son
fichier. Il est rangé sous son fonds (l'émetteur, ou la procédure pour les textes budgétaires), puis sous sa
série s'il en a une (`plf/pap-defense/`), sinon sous son année (`cour-des-comptes/2024/`).

Chaque document commence par un en-tête qui dit d'où il vient : son éditeur, l'adresse officielle de la source,
son empreinte SHA-256 et sa date de récupération. Le texte suit, page par page (`<!-- p. 12 -->`), avec ses
titres, ses paragraphes, ses notes et ses tableaux.

## Le principe

- **Le fichier dit ce que dit la source.** La mise en page est normalisée (tableaux réunis, colonnes vides
  retirées) ; le texte imprimé ne change pas. Une erreur avérée de la source se note dans l'en-tête (`errata`),
  pas dans le texte.
- **Chaque modification se vérifie à la source,** en ouvrant le document d'origine à la page indiquée.
- **Les tableaux sont faits pour être lus par des programmes.** Leur forme est stricte (`docs/format.md`,
  section 5) : en-têtes sur plusieurs niveaux, rangées imbriquées, unités. Les points extraits sont taggés dans
  `points/` (`docs/points.md`) et compilés en SQLite via `python -m outils.exporter`.

## Lire un document dans un programme

```python
from outils import format

meta, blocs = format.lire(open("documents/…/….md", encoding="utf-8").read())
tableaux = [b["tableau"] for b in blocs if b["type"] == "tableau"]
```

Le lecteur ne dépend que de PyYAML (`pip install -r requirements.txt`).

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Pour signaler une erreur sans la corriger soi-même, ouvrez une
*issue*.

## Licence

Les documents et les données sont sous [Licence Ouverte 2.0](LICENCE-DOCUMENTS.md), sauf quand l'en-tête d'un
document indique une autre licence. Le code d'`outils/` est sous licence [MIT](LICENSE).
