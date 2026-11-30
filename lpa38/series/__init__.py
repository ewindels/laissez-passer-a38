"""Séries : des données suivies d'un document à l'autre, recalculées à partir des enregistrements.

Une série vit dans `series/<serie>/`, en deux fichiers versionnés (docs/format.md, section 9) :
- `mesures.jsonl` : une ligne par entité suivie (sa clé, ses numéros, ses intitulés, ses éditions) ;
- `points.jsonl` : une ligne par point chiffré (clé, grandeur, année, nature, valeur, édition, source).

Un dossier n'a qu'un type de clé. Rien n'y est saisi à la main : `lpa38 series` réécrit tout à partir
de `corpus/` et des référentiels (`referentiels/entites/`).
"""

SERIES = {
    "depenses-fiscales": "lpa38.series.depenses_fiscales",
}
