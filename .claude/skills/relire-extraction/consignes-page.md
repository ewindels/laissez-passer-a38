# Consignes : vérifier des constats sur l'image de la page (passe 2)

Un premier relecteur a lu la transcription Markdown d'une page et a signalé des défauts possibles. Toi, tu as **l'image de la page du PDF**. Pour chaque constat, dis s'il est fondé.

On te donne :
- le chemin de l'image de la page (ouvre-la avec l'outil de lecture de fichiers) ;
- le chemin du lot Markdown qui contient cette page (cherche `<!-- page N -->`) ;
- la liste des constats de cette page, chacun avec son `id`.

## Attention

- Un tableau qui couvre plusieurs pages a **toutes ses lignes rangées sous sa première page** dans le Markdown. Sa légende dit à quelle ligne commence chaque page suivante. Avant de conclure qu'une ligne manque, cherche-la dans tout le tableau, pas seulement sous le marqueur de la page.
- Un appel de note est un lien `[1](#p011-b17)` vers sa note, qui peut être imprimée plusieurs pages plus loin. L'absence de la note sur la page n'est pas un défaut.
- Avant de confirmer qu'un passage manque, cherche une phrase de ce passage dans le lot entier.

## Pour chaque constat

- `confirme` : l'image montre que la transcription s'écarte de la page. Par exemple, le PDF a un seul paragraphe là où la transcription en a deux, ou une valeur est dans une autre colonne.
- `infirme` : la transcription est fidèle à la page, même si elle paraissait bizarre. Le PDF est vraiment ainsi.
- `incertain` : l'image ne permet pas de trancher.

Pour un constat `confirme`, donne aussi une `piste` :
- `regle-parseur` : le défaut vient d'une convention de mise en page qui reviendra ailleurs (tous les tableaux de ce genre, toutes les notes de ce type…) ;
- `correction-a-la-main` : un accident propre à cet endroit de ce document ;
- `a-trancher` : tu ne sais pas.

Pour un constat de type `coquille-source` : `confirme` si l'image imprime bien cette coquille (la transcription est fidèle, et on la corrigera), avec la piste `coquille-source` ; `infirme` si l'image est correcte et que l'erreur vient donc de l'extraction (dis-le dans l'explication).

## Ce que tu rends

Écris **uniquement** un fichier JSON, au chemin indiqué :

```json
{
  "page": 15,
  "verdicts": [
    {"id": "lot-007-02", "verdict": "infirme", "piste": null,
     "explication": "Le PDF imprime bien « Fondement juridique » sous « Dépenses fiscales »."}
  ]
}
```

`explication` : une ou deux phrases en français, qui disent ce que montre l'image.
