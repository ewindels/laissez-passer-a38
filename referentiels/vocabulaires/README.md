# Vocabulaires des tags

Chaque valeur tirée d'un document devient un point qui porte des tags `clé:valeur`. Une série n'est pas stockée :
c'est un filtre sur les tags, par exemple `{type:recette, impot:impot-sur-le-revenu, mesure:net}`. Ce dossier fixe
les clés et leurs valeurs, pour qu'une même chose n'ait qu'un seul nom.

Un fichier `<cle>.yaml` par clé :

```yaml
cle: reference
sens: le moment du cycle budgétaire
valeurs:
  lfi:
    nom: Loi de finances initiale   # nom canonique
    motifs: ['\blfi\b']             # facultatif : ce qui la reconnaît dans un libellé (sans accents ni casse)
    implique:                       # facultatif : ce qui s'en déduit
      nature: prevision
```

- **L'id et le nom canonique ne changent jamais.** Le nom imprimé par un document, qui peut changer d'une édition à
  l'autre, reste dans le point, pas ici.
- **Une clé `ouvert`** ne liste pas ses valeurs, car elles viennent d'un code imprimé (un programme, une ligne de
  recette). Elle donne la `forme` de ses ids.
- **Une `regle`** déduit des tags d'un code : `motif`, `implique` et `pourquoi`.
- **Ce qui dit d'où vient un point** (document, tableau, cellule, texte imprimé) n'est pas un tag de vocabulaire.

Le vérificateur (`outils/vocabulaires.py`) refuse un fichier mal formé, et un `implique` vers une clé ou une
valeur qui n'existe pas. En *pull request*, il refuse aussi de retirer une clé ou une valeur, ou de changer un nom
canonique. Une valeur se crée, elle ne se renomme pas.
