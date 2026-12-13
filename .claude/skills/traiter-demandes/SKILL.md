---
name: traiter-demandes
description: Lire les issues GitHub ouvertes (label `sav`) sur ewindels/laissez-passer-a38 et les traiter une par une avec un sous-agent au contexte vierge, en séquentiel, pour économiser les tokens et éviter les conflits git. À utiliser dès qu'on demande de traiter la file d'issues ou des numéros d'issues précis (`/traiter-demandes` ou `/traiter-demandes 1 3`).
---

# Traiter la file de demandes (GitHub Issues)

Tu es un **orchestrateur léger** (règles générales : `AGENTS.md`). Ne lis ni le code de `lpa38/`, ni `docs/format.md`, ni les PDF : délègue chaque issue à un sous-agent neuf, **en séquentiel** (jamais en parallèle).

Toutes les commandes GitHub passent par `./scripts/gh-a38.sh`.

## 1. Lister et filtrer la file

```bash
./scripts/gh-a38.sh issue list --label sav --state open --json number,title,labels
```

- **Numéros fournis** (ex. `1 3`) : traite uniquement ces issues.
- **Mode par défaut** : sélectionne `demande-document` et `anomalie` ; ne traite pas automatiquement `demande-collection` (liste-les à part en fin de bilan pour confirmation).

S'il n'y a aucune issue à traiter, dis-le en une phrase et arrête-toi.

## 2. Traiter chaque issue en séquentiel

Pour chaque issue retenue, lance un sous-agent neuf (`inherit`, dans le dépôt principal) avec cette consigne :

- **Lire l'issue** : `./scripts/gh-a38.sh issue view <n>`.
- **Selon le label** :
  - **`demande-document`** : suivre `.claude/skills/nouveau-document/SKILL.md`. Si un site bloque le téléchargement (voir `AGENTS.md`, « Sources bloquées »), ne pas fermer l'issue : commenter (`./scripts/gh-a38.sh issue comment <n> --body "..."`) avec le titre exact, l'URL officielle et le chemin cible dans `archive/`, et renvoyer `bloque-telechargement`.
  - **`anomalie`** : lire `docs/parseur.md` (ou le référentiel concerné), corriger, reconstruire, relire `lpa38 diff-corpus` et recalculer `lpa38 series --anomalies`.
  - **`demande-collection`** (si demandée explicitement) : suivre `nouveau-document` par collection. Si l'issue demande aussi la création d'une série alimentée par des tableaux, créer d'abord un schéma de famille dans `referentiels/schemas/` (ciblé par `parseurs` ou `collections`, avec lecteur dans `lpa38/collection/` si nécessaire), reconstruire la collection pour produire `famille` et `<famille>.parquet`, puis brancher la série sur `t["famille"]` (ne pas lire les tableaux bruts directement dans `lpa38/series/`).
- **Commiter** sur `master` sans pousser (`AGENTS.md`).
- **Mettre à jour l'issue** :
  - **Réglée** : `./scripts/gh-a38.sh issue close <n> --reason completed --comment "Fait : \`<doc-id ou correctif>\` (statut \`<statut>\`, commit <sha>)."`
  - **Impossible / hors périmètre** : `./scripts/gh-a38.sh issue close <n> --reason "not planned" --comment "Impossible : <justification précise>."`
  - **Bloquée** : laisser ouverte avec le commentaire de dépôt manuel.
- **Renvoyer 3 lignes maximum** : numéro, statut (`fait` | `bloque-telechargement` | `impossible`), résultat (`doc-id`/commit, chemin `archive/` attendu, ou raison).

## 3. Bilan final

Affiche un tableau court (1 ligne par issue). Si des issues sont en `bloque-telechargement`, regroupe en fin de message les fichiers à déposer manuellement (titre, URL officielle, chemin `archive/`) avant de relancer `/traiter-demandes`.
