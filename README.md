# Laissez-passer A38

**Les documents publics français, enfin trouvables, lisibles et vérifiables.**

Rapports de la Cour des comptes, annexes au projet de loi de finances, études de l'Insee, rapports d'inspection… Ces documents fondent le débat public, mais ils sont éparpillés en PDF sur des dizaines de sites, difficiles à lire, à citer et à comparer d'une année à l'autre.

Laissez-passer A38 les récupère, les met dans un format commun et les publie :

- **pour les humains** : une version web claire, avec une ancre pour chaque paragraphe et chaque tableau ;
- **pour les agents** : du Markdown et du JSON structurés, faciles à lire par une machine ;
- **avec leur provenance** : l'URL officielle, la date de récupération et l'empreinte du PDF d'origine, pour vérifier chaque passage en un clic.

Au-delà du texte, le projet relie ce qui est dispersé :

- les **séries de données** qui courent d'un document à l'autre (par exemple, le coût de chaque niche fiscale d'une édition à l'autre de l'annexe *Voies et moyens*) ;
- les **liens entre documents** (un rapport qui en cite un autre, une loi et son évaluation) ;
- les **entités** reconnues dans les textes : institutions (Cour des comptes, Insee…), dispositifs, textes de loi.

## Principes

1. **Fidélité à la source.** Le texte publié reproduit le document officiel. Chaque passage renvoie à sa page dans le PDF d'origine. On n'ajoute aucun commentaire.
2. **Contrôles automatiques.** Avant qu'un document soit marqué comme vérifié, on contrôle que tout le texte a été extrait, que les totaux des tableaux tombent juste et que la pagination ne saute pas.
3. **Ouvert à la correction.** Tout est public et versionné. Chacun peut signaler une erreur, et chaque correction est consignée.
4. **Neutralité.** Le projet ne note, ne classe ni ne commente aucune politique publique. Il rend les documents accessibles.
5. **Réutilisation libre uniquement.** On ne reproduit en entier que des documents librement réutilisables (informations publiques des administrations, au sens des articles L321-1 et suivants du Code des relations entre le public et l'administration).

## État du projet

Démarrage. Le format commun est décrit, à l'état de brouillon, dans [docs/format.md](docs/format.md). Premier périmètre : l'annexe *Voies et moyens* tome 2 (dépenses fiscales), éditions PLF 2006 à PLF 2027.

## Construire

```bash
python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m lpa38 build plf-2026-vm-t2   # PDF -> corpus/
.venv/bin/python -m lpa38 site plf-2026-vm-t2    # corpus/ -> dist/site/
.venv/bin/python -m http.server 8038 --bind 127.0.0.1 --directory dist/site
```

Les documents à construire sont décrits dans `catalogue.json`. Les PDF sources sont attendus dans `archive/` (non versionné).

## Vérifier et corriger

- `corpus/` est entièrement généré : on n'y modifie rien à la main.
- **Corrections à la main** : `corrections/<doc-id>.jsonl`, appliquées après le parseur. Chacune ne s'applique que si le parseur produit encore la valeur `avant` ; sinon elle est signalée comme obsolète.
  ```bash
  .venv/bin/python -m lpa38 voir plf-2026-vm-t2 p017-t1 colonnes
  .venv/bin/python -m lpa38 corriger plf-2026-vm-t2 p017-t1 'colonnes[2]' 'Dépenses fiscales' --motif "…"
  ```
- **Attentes** : `attentes/<doc-id>.json`, les faits du PDF (nombre de fiches, sommaire) et les écarts reconnus de la source. Contre les régressions, la sortie commitée fait foi : tout changement se relit (`lpa38 diff-corpus`).
- **Après un changement du parseur** : tout reconstruire, puis relire `git diff corpus/`.
- **Faire entrer un document ou une collection** : `.venv/bin/python -m lpa38 ingerer plf-{2006..2019}-vm-t2`, sans modèle (chaque édition prend pour modèle l'édition construite la plus proche). Le document finit `conforme`, `admis` (ses avertissements restent sous des seuils, et sont signalés) ou `brut` (il faut écrire une règle du parseur). Procédure complète : skill `.claude/skills/nouveau-document/`.
- **Revue de collection** : le skill `.claude/skills/revue-collection/` règle ensemble les défauts signalés dans plusieurs documents, et fait relire un échantillon de pages par des agents légers. Les constats vont dans `revues/<doc-id>.jsonl`.

Règle de partage, détaillée dans `docs/format.md` (section 12) : un défaut qui reviendra dans d'autres documents devient une règle du parseur, en revue de collection ; un accident propre à un document devient une correction ou un signalement.

## Licences

- **Code** : [MIT](LICENSE).
- **Documents et données dérivés** : [Licence Ouverte / Open Licence 2.0](LICENCE-DOCUMENTS.md), avec mention de l'éditeur d'origine de chaque document.

## Le nom

Un clin d'œil au laissez-passer A38 des *Douze Travaux d'Astérix* : le document introuvable de la « maison qui rend fou ». Ici, on essaie de rendre chaque document public facile à trouver. Le projet n'a aucun lien avec les ayants droit d'Astérix.
