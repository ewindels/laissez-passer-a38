# Ce qui reste à faire

*Des idées, pas le format. Rien de ce fichier n'existe dans le code : `docs/format.md` ne décrit que ce qui est produit.*

## Corpus

- **D'autres collections** : rapports de la Cour des comptes, évaluations préalables du PLF, annexes du PLFSS. Même forme d'identifiant (`ccomptes-2025-dpe`, `plfss-2026-a3`).
- **Sources HTML** : certains documents n'existent qu'en HTML (rapports parlementaires, Insee). On archiverait un instantané daté, avec son empreinte ; les blocs auraient une adresse par section (`s04-b12`) et un sélecteur CSS à la place de la page et de la position.

## Publication

- **Un site public**, avec une adresse stable par passage (`…/d/plf-2026-vm-t2#p061-b04`) et un `llms.txt` qui liste les collections et chaque `texte.md`.
- **Un miroir des PDF** hors git (publication GitHub ou stockage objet), sous le nom `<doc-id>.pdf`, vérifié par l'empreinte : un secours si le lien officiel casse.
- **Des redirections d'identifiants** (`redirections.json`), quand une version du parseur découpe une page autrement : aucune citation ne doit casser.
- **Un statut `relu`** : un humain a comparé l'extraction au PDF. Le site connaît le libellé ; rien ne le produit.
- **Des schémas JSON** de chaque fichier du format.

## Entités et liens

- **Des référentiels** d'émetteurs (Cour des comptes, DGFiP…) et de collections.
- **Des entités reconnues dans le texte**, avec un identifiant commun d'un document à l'autre : institutions (`org:`), dispositifs (`dispositif:`, alignés sur Service après-vote), articles de code (`cgi:`, avec leur identifiant Légifrance), lois (`loi:`), nomenclature budgétaire. Une mention sûre (motif exact) se distinguerait d'une mention devinée par un modèle. Aujourd'hui, seules les références juridiques des fiches ont une `entite`.
- **Les identifiants Légifrance** : ils demandent l'API Légifrance (PISTE), avec inscription.
- **Les liens entre documents** : un rapport qui en cite un autre, une loi et son évaluation.

## Séries

- Les chiffres cités dans le texte (« 93,4 Md€ en 2017 »), avec leur bloc.
- Un contrôle `somme-mission`, comme `somme-impot`, par la mission de chaque fiche.
- Le tableau du PLF 2009 qui répartit le coût et le nombre de mesures selon leur origine (existantes, créées, proposées, modifiées), imprimé une seule fois : non repris.

## Questions

- **Taille du dépôt.** Toute la sortie est versionnée. À environ 45 000 pages, quelques centaines de Mo de texte : à surveiller.
