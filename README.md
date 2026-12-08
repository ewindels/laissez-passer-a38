# Laissez-passer A38

**Les documents publics français, enfin trouvables, lisibles et vérifiables.**

Rapports de la Cour des comptes, annexes au projet de loi de finances, études publiques… Ces documents fondent le débat public, mais ils sont éparpillés en PDF sur des dizaines de sites, difficiles à lire, à citer et à comparer d'une année à l'autre.

Laissez-passer A38 les récupère, les met dans un format commun et les publie :

- **pour les humains** : une version web claire, avec une ancre pour chaque paragraphe et chaque tableau ;
- **pour les agents** : du Markdown, du JSON et du Parquet structurés, faciles à lire par une machine ;
- **avec leur provenance** : l'URL officielle, la date de récupération et l'empreinte SHA-256 du PDF d'origine, pour vérifier chaque passage en un clic.

Au-delà du texte, le projet suit les **séries de données** qui courent d'un document à l'autre (dépenses fiscales, recettes fiscales, crédits budgétaires, indicateurs de performance) et relie les entités entre documents (dépenses fiscales, missions, impôts, programmes, articles de loi évalués).

## Principes

1. **Fidélité à la source.** Le texte publié reproduit le document officiel. Chaque passage renvoie à sa page dans le PDF d'origine. On n'ajoute aucun commentaire.
2. **Contrôles automatiques.** Avant qu'un document soit admis ou conforme, on contrôle que tout le texte a été extrait, que les totaux des tableaux tombent juste et que la pagination ne saute pas.
3. **Ouvert à la correction.** Tout est public et versionné. Chacun peut signaler une erreur, et chaque correction est consignée.
4. **Neutralité.** Le projet ne note, ne classe ni ne commente aucune politique publique. Il rend les documents accessibles.
5. **Réutilisation libre uniquement.** On ne reproduit en entier que des documents librement réutilisables (informations publiques des administrations, au sens des articles L321-1 et suivants du Code des relations entre le public et l'administration).

## État du projet

Le corpus couvre **254 documents** répartis en **14 collections** (*Voies et moyens* tomes I et II, évaluations préalables des articles du PLF, PAP et RAP Défense, Justice, Recherche et Solidarité, PAP Économie, rapport CNEPI, rapports CPO) et alimente **8 séries** pluriannuelles.

- Format générique : [docs/format.md](docs/format.md)
- Collections, schémas, enregistrements et séries : [docs/collections.md](docs/collections.md)
- Ce qui reste à faire : [docs/projet.md](docs/projet.md)

## Construire

```bash
python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m lpa38 build plf-2026-vm-t2   # PDF -> corpus/
.venv/bin/python -m lpa38 site plf-2026-vm-t2    # corpus/ -> dist/site/
.venv/bin/python -m http.server 8038 --bind 127.0.0.1 --directory dist/site
```

Les documents à construire sont décrits dans `catalogue.json`. Les sources (PDF officiels) sont attendues dans `archive/` (non versionné, synchronisable via `lpa38 sync`). Un document publié = sa source, publiée une fois et jamais copiée, + ses dérivés (`corpus/`, `series/`, site), qui la lient (`docs/format.md`, section 2).

## Vérifier et corriger

- `corpus/` et `series/` sont entièrement générés : on n'y modifie rien à la main.
- **Corrections à la main** : `corrections/<doc-id>.jsonl`, appliquées après le parseur. Chacune ne s'applique que si le parseur produit encore la valeur `avant` ; sinon elle est signalée comme obsolète.
  ```bash
  .venv/bin/python -m lpa38 voir plf-2026-vm-t2 p017-t120 colonnes
  .venv/bin/python -m lpa38 corriger plf-2026-vm-t2 p017-t120 'colonnes[2]' 'Dépenses fiscales' --motif "en-tete-ambigu"
  ```
- **Après un changement du parseur** : itérer avec `--repere`, puis tout reconstruire et relire `lpa38 diff-corpus`. Contre les régressions, la sortie de référence (`.cache/ref/`) fait foi.
- **Faire entrer un document ou une collection** : `.venv/bin/python -m lpa38 ingerer plf-{2006..2019}-vm-t2` (sans modèle). Procédure complète : `.claude/skills/nouveau-document/SKILL.md`.
- **Revue de collection** : `.claude/skills/revue-collection/SKILL.md` traite les défauts récurrents, promeut les corrections manuelles répétées et relit un échantillon de pages (`lpa38 page <doc-id> <n> --pdf`).

La règle de partage entre correction manuelle et règle du parseur est dans [AGENTS.md](AGENTS.md).

## Licences

- **Code** : [MIT](LICENSE).
- **Documents et données dérivés** : [Licence Ouverte / Open Licence 2.0](LICENCE-DOCUMENTS.md), avec mention de l'éditeur d'origine de chaque document.

## Le nom

Un clin d'œil au laissez-passer A38 des *Douze Travaux d'Astérix* : le document introuvable de la « maison qui rend fou ». Ici, on essaie de rendre chaque document public facile à trouver. Le projet n'a aucun lien avec les ayants droit d'Astérix.
