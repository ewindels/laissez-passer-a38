# Contribuer

Une contribution est une *pull request* qui modifie un ou plusieurs fichiers de `documents/` ou de
`referentiels/`. La CI vérifie la forme ; une personne vérifie le fond, en ouvrant la source.

## Corriger un document

1. Ouvrez le document d'origine (l'adresse est dans l'en-tête, sous `source`) à la page du passage
   (`<!-- p. 12 -->` au-dessus de lui).
2. Modifiez le fichier pour qu'il dise ce que dit la page.
3. Dans la description de la *pull request*, donnez la page et ce qui change.

Ce qui se corrige dans le texte :

- une transcription fausse : un mot, un chiffre, une cellule mal lus ;
- une structure fausse : un titre qui n'en est pas un, un tableau coupé en deux, une rangée au mauvais niveau,
  un encadré pris pour un tableau ;
- un passage manquant.

Ce qui ne se corrige pas dans le texte :

- **une erreur de la source** (coquille, total faux), vérifiée sur la page : le texte reste tel qu'imprimé, l'erreur
  s'ajoute à `errata` dans l'en-tête, avec la page et un motif, même si la valeur juste n'est pas connue
  (`docs/format.md`, section 3.2) ;
- **un écart pas encore vérifié**, qu'aucun détecteur de `etat/` ne voit : ouvrez une *issue*. Elle dit une chose à
  faire, et se ferme une fois l'écart vérifié : les *issues* ne sont pas l'inventaire des erreurs des sources ;
- **le fond** : le corpus transcrit ce que disent les documents, il ne les juge pas.

## Ajouter un document

1. Ouvrez une *issue* « Proposer un document » si vous ne voulez pas le transcrire vous-même.
2. Sinon, choisissez son `id` : le préfixe (l'émetteur, ou la procédure), le millésime et quelques mots
   (`cour-des-comptes-2024-pinel`), selon `docs/format.md`, section 2.1. Il ne changera plus.
3. Créez `documents/<fonds>/<série ou année>/<id>.md`. S'il est une nouvelle édition d'une série, il va dans le
   dossier de la série et reprend sa `serie` ; s'il est une partie d'un autre document (synthèse, tome,
   annexe), il le dit dans `relations`.
4. Le document doit être une information publique réutilisable. L'en-tête donne sa licence.

## Les règles qui ne bougent pas

- L'`id` d'un document, le nom d'une série et l'`id` d'un tableau ne changent jamais. Un dossier peut se
  renommer. Un tableau ajouté reçoit un `id` neuf ;
  un tableau retiré ne rend pas le sien (`docs/format.md`, section 7).
- Une modification qui touche beaucoup de documents à la fois (un nettoyage) est un script, décrit dans la
  *pull request* : on doit pouvoir le relire et le relancer.

## Vérifier avant d'envoyer

```bash
pip install -r requirements.txt
python -m outils.verifier documents/…/….md
python -m unittest discover -s tests
```
