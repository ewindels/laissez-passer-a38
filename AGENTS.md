# Guide pour les agents (`laissez-passer-a38`)

Ce dépôt contient les documents publics transcrits en Markdown (`documents/`), les points numériques taggés
(`points/`), le vocabulaire des tags (`referentiels/vocabulaires/`), l'état des anomalies (`etat/`) et les
outils de vérification (`outils/`).

## Références à lire avant de modifier

- Format des documents Markdown et `errata` : `docs/format.md`
- Format des points `.tsv` et règle « ne jamais écarter un point » : `docs/points.md`
- Nomenclature, frontières entre clés et règles anti-dérive : `referentiels/vocabulaires/README.md`

## Règles essentielles

1. **Ne jamais modifier le texte d'un document pour corriger la source** : une erreur avérée de la source va dans
   `errata` (en-tête YAML), pas dans le corps Markdown.
2. **Ne jamais écarter ni retirer un point parce qu'il provoque une anomalie** (`docs/points.md`, § 4).
3. **Ne pas modifier `etat/` à la main** : le recalculer via `python3 -m outils.etat --depuis origin/main`.
4. **Consulter puis combiner avant de créer** : avant d'ouvrir un gros YAML ou d'ajouter une valeur au vocabulaire
   (et plus encore une clé), interroger le CLI léger pour éviter de saturer le contexte et prévenir les doublons :
   ```bash
   python3 -m outils.vocabulaires --index                   # toutes les clés en 1 ligne
   python3 -m outils.vocabulaires --chercher <terme>        # chercher dans tous les ids, noms et alias
   python3 -m outils.vocabulaires --cle <cle>               # sens, absent, frontieres et invariants
   ```
   Suivre l'ordre de `referentiels/vocabulaires/README.md` (utiliser `calcul`, `repartition`, les axes démographiques
   dédiés `sexe`/`age`/`diplome`/`categorie-sociale`/`composition-familiale`/`revenu`, `territoire`, `regime`,
   etc., et ajouter un `alias` plutôt qu'un nouvel `id` en cas de synonyme).
5. **Écrire les `.tsv` au format canonique factorisé** via `outils.points.ecrire` (lignes de portée `*`, tags
   triés par clé, pas de tags déduits par `implique`).
6. **Collecter sobrement.** Pour répondre à une demande de données, une courbe essentielle suffit : celle qu'un lecteur
   serait surpris de ne pas voir. Chercher d'abord dans `points/`, puis dans `documents/`, puis l'édition manquante d'une
   collection suivie. Un document nouveau par demande au plus ; au-delà, demander l'accord de l'humain. S'arrêter quand
   la tendance est lisible : des années manquantes ne justifient pas un import. Cela ne limite ni les corrections, ni les
   points d'un tableau qu'on tagge.

## Vérifications obligatoires avant d'ouvrir une PR

```bash
# 1. Vérifier les fichiers modifiés (documents, points, vocabulaires, état)
python3 -m outils.verifier --depuis origin/main

# 2. Lancer les tests unitaires
python3 -m unittest discover -s tests

# 3. Mettre à jour l'état du corpus (incrémental sur les documents modifiés + tous les .tsv)
python3 -m outils.etat --depuis origin/main

# 4. Contrôle arithmétique sur les .tsv modifiés (sommes, parts à 100 %, évolutions, sauts de facteur)
python3 -m outils.verifier_arithmetique --depuis origin/main

# 5. Si `referentiels/vocabulaires/` a été modifié : vérifier l'absence de collisions et quasi-doublons
python3 -m outils.audit_vocabulaire
```
