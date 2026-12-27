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
  `edition` (le millésime) et `publication` (`plf`, `plr`, `plfss`).

Jamais `etape` avec `edition` ou `publication`, et toujours `edition` et `publication` ensemble. Une prévision ou
un objectif sans `etape` a toujours une `edition` et une `publication`.

## Un fichier par clé

```yaml
cle: etape
sens: l'étape du cycle budgétaire à laquelle la valeur est arrêtée
absent: valeur hors cycle budgétaire        # ce que veut dire l'absence de la clé
valeurs:
  lfi:
    nom: Loi de finances initiale           # nom canonique
    motifs: ['^lfi\b']                      # facultatif : ce qui la reconnaît dans un libellé
    implique: {statut: prevision}           # facultatif : ce qui s'en déduit
```

- **Un total s'écrit par l'absence de la clé.** Un point sans `titre` vaut pour tous les titres, sans `action`
  pour tout le programme. Il n'y a pas de valeur `total`. `absent` le dit pour chaque clé.
- **Une clé `ouvert`** ne liste pas ses valeurs, qui viennent d'un code imprimé (programme, ligne de recette). Elle
  donne la `forme` de ses ids.
- **Une `regle`** déduit des tags d'un code : `motif`, `implique`, `pourquoi`. Si elle est `reciproque`, elle vaut
  aussi dans l'autre sens : un point qui porte tous les tags que le code implique reçoit le code.
  Avec `remplace-par`, elle remplace un code renuméroté par son dernier code : le `.tsv` garde le code imprimé.
- **Les motifs** se lisent sur le libellé sans accents ni casse, ancrés au début (`^impot sur le revenu`).

## Les ids

- L'id est le slug du nom canonique, sans rien retirer : « Accise sur l'électricité » donne
  `accise-sur-l-electricite`. Clés au singulier.
- Trois exceptions : les sigles officiels (`plf`, `lfi`, `ae`, `cp`), les sigles d'unités (`etpt`), les codes
  d'une nomenclature (`t2`, `p105`, `1101`).
- Le nom canonique est le nom officiel actuel, sans parenthèse d'histoire (« ex-TICPE » va dans les motifs).

Les ids sont faits pour durer. Tant que le vocabulaire se cherche, ils peuvent encore changer. Le vérificateur
(`outils/vocabulaires.py`) ne contrôle que la forme des fichiers et que chaque `implique` vise une valeur qui existe.
