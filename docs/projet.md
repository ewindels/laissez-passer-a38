# Ce qui reste à faire

*Des idées, pas le format. Rien de ce fichier n'existe dans le code : `docs/format.md` ne décrit que ce qui est produit.*

## Corpus

- **D'autres collections**, par ordre de priorité. On classe par questions débloquées pour l'effort : une série longue au format stable d'abord. Même forme d'identifiant (`plf-2026-ep`, `ccomptes-2025-neb-travail`, `plfss-2026-a5`).
  1. **Évaluations préalables du PLF** (2010 à 2027, toutes dans `archive/`). Pourquoi une mesure, son coût annoncé. Croisées avec les VM tome II suivants : le coût prévu face au coût constaté.
  2. **Crédits par mission, programme et action**, pris dans les tableurs publiés (data.gouv.fr, data.economie.gouv.fr), pas dans les tableaux des PAP. Où va l'argent, sur toute la période. Années couvertes à vérifier.
  3. **PAP et RAP**, d'abord leurs indicateurs de performance : objectif prévu, puis réalisé. Est-ce que ça marche. Quelques missions sur dix ans avant toutes les missions sur deux ans.
  4. **Notes d'exécution budgétaire de la Cour des comptes**, une par mission et par an : l'avis indépendant, rattaché aux mêmes missions.
  5. **Jaunes à tableaux récurrents** : opérateurs, aides publiques aux entreprises, associations, relations avec l'Union européenne, État actionnaire, collectivités, pensions. Qui reçoit l'argent.
  6. **Annexe du PLFSS sur les exonérations sociales** : les niches sociales, absentes des dépenses fiscales. Format proche du VM tome II.
  7. **Contexte** : RESF, rapport sur la dette, budget vert (déjà en tableur), documents de politique transversale (oranges).
  - Plus tard : projet de loi face à la loi votée (ce qu'a changé le Parlement). Les revues de dépenses de l'IGF et les rapports du Conseil des prélèvements obligatoires se rangent dans les dossiers thématiques, pas en collections. Dossiers de presse, chiffres clés et discours : archivés, non ingérés.
- **Sources HTML** : certains documents n'existent qu'en HTML (rapports parlementaires, Insee). On archiverait un instantané daté, avec son empreinte ; les blocs auraient une adresse par section (`s04-b12`) et un sélecteur CSS à la place de la page et de la position.

## Publication

- **Un site public**, avec une adresse stable par passage (`…/d/plf-2026-vm-t2#p061-b04`) et un `llms.txt` qui liste les collections et chaque `texte.md`.
- **Un miroir des PDF** hors git (publication GitHub ou stockage objet), sous le nom `<doc-id>.pdf`, vérifié par l'empreinte : un secours si le lien officiel casse.
- **Des redirections d'identifiants** (`redirections.json`), quand une version du parseur découpe une page autrement : aucune citation ne doit casser.
- **Un statut `relu`** : un humain a comparé l'extraction au PDF. Le site connaît le libellé ; rien ne le produit.
- **Des schémas JSON** de chaque fichier du format.

## Entités et liens

- **Des référentiels** d'émetteurs (Cour des comptes, DGFiP…) et de collections.
- **Un référentiel de la nomenclature budgétaire** : missions, programmes et actions, avec leurs renommages d'une édition à l'autre, écrits à la main avec leur source, comme `correspondances-depenses-fiscales.json`. Sans lui, les collections 2 à 4 ne se croisent pas entre années.
- **Des entités reconnues dans le texte**, avec un identifiant commun d'un document à l'autre : institutions (`org:`), dispositifs (`dispositif:`, alignés sur Service après-vote), articles de code (`cgi:`, avec leur identifiant Légifrance), lois (`loi:`), nomenclature budgétaire. Une mention sûre (motif exact) se distinguerait d'une mention devinée par un modèle. Aujourd'hui, seules les références juridiques des fiches ont une `entite`.
- **Les identifiants Légifrance** : ils demandent l'API Légifrance (PISTE), avec inscription.
- **Les liens entre documents** : un rapport qui en cite un autre, une loi et son évaluation.

## Séries

- Les chiffres cités dans le texte (« 93,4 Md€ en 2017 »), avec leur bloc.
- Un contrôle `somme-mission`, comme `somme-impot`, par la mission de chaque fiche.
- Le tableau du PLF 2009 qui répartit le coût et le nombre de mesures selon leur origine (existantes, créées, proposées, modifiées), imprimé une seule fois : non repris.

## Questions

- **Taille du dépôt.** Toute la sortie est versionnée. À environ 45 000 pages, quelques centaines de Mo de texte : à surveiller.
