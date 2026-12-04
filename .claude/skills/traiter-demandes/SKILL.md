---
name: traiter-demandes
description: Lire les issues GitHub ouvertes (label `sav`) sur ewindels/laissez-passer-a38 et les traiter une par une avec un sous-agent au contexte vierge, en séquentiel, pour économiser les tokens et éviter les conflits git. À utiliser dès qu'on demande de traiter la file d'issues ou des numéros d'issues précis (`/traiter-demandes` ou `/traiter-demandes 1 3`).
---

# Traiter la file de demandes (GitHub Issues)

Tu es un **orchestrateur léger**. Tu ne lis ni le code de `lpa38/`, ni `docs/format.md`, ni les PDF : tu délègues chaque issue à un sous-agent neuf, **un par un en séquentiel** (jamais en parallèle : plusieurs issues modifient `catalogue.json`, `lpa38/` ou `series/` sur `master`).

Toutes les commandes GitHub passent par `./scripts/gh-a38.sh` (qui garantit le compte `ewindels` et le dépôt `ewindels/laissez-passer-a38`).

## 1. Lister et filtrer la file

Lance une seule commande :

```bash
./scripts/gh-a38.sh issue list --label sav --state open --json number,title,labels
```

- **Si l'utilisateur a donné des numéros précis** (ex. `1 3`) : traite uniquement ces issues.
- **Sinon (mode par défaut)** :
  - sélectionne les issues portant `demande-document` ou `anomalie` ;
  - **garde-fou quota** : ne traite pas automatiquement les issues `demande-collection` (gros chantiers pluriannuels). Liste-les simplement à part dans ton bilan final pour confirmation explicite.

S'il n'y a aucune issue à traiter, dis-le en une phrase et arrête-toi.

## 2. Traiter chaque issue en séquentiel (sous-agent au contexte vierge)

Pour chaque issue retenue, **l'une après l'autre**, lance un sous-agent neuf (dans le dépôt principal, pas en parallèle, en **héritant du modèle de la session courante** — `inherit`, sans forcer de modèle léger) avec cette consigne courte :

- **Lire l'issue** : `./scripts/gh-a38.sh issue view <n>`.
- **Selon le label** :
  - **`demande-document`** : suivre `.claude/skills/nouveau-document/SKILL.md`.
    - Vérifier d'abord si le PDF est déjà dans `archive/` ; sinon tenter le téléchargement depuis l'URL officielle.
    - **Si un site bloque le téléchargement** (anti-robots, 403, CAPTCHA, certificat) : **ne pas contourner et ne pas fermer l'issue**. Poster un commentaire sur l'issue (`./scripts/gh-a38.sh issue comment <n> --body "..."`) indiquant le titre exact, l'URL de la page officielle HTML et le chemin cible dans `archive/<famille>/<millesime>/<fichier>.pdf`, puis renvoyer le statut `bloque-telechargement` avec ces 3 infos.
    - Si le document est protégé sans licence libre (`cite-seulement`), l'enregistrer selon `docs/format.md` sans publier le texte intégral.
  - **`anomalie`** : lire `docs/parseur.md` (ou le référentiel concerné), corriger proprement, reconstruire (`.venv/bin/python -m lpa38 build`), relire `lpa38 diff-corpus` et recalculer `lpa38 series --anomalies`.
  - **`demande-collection`** (seulement si demandée explicitement) : suivre `.claude/skills/nouveau-document/SKILL.md` par collection.
- **Commiter** le travail proprement sur `master` (sans pousser), conformément à `AGENTS.md`.
- **Mettre à jour l'issue** :
  - **Réglée** : `./scripts/gh-a38.sh issue close <n> --reason completed --comment "Fait : \`<doc-id ou correctif>\` (statut \`<statut>\`, commit <sha>)."`
  - **Impossible / hors périmètre** : `./scripts/gh-a38.sh issue close <n> --reason "not planned" --comment "Impossible : <justification précise>."`
  - **Bloquée au téléchargement** : laisser ouverte avec le commentaire de dépôt manuel.
- **Renvoyer à l'orchestrateur 3 lignes maximum** : numéro, statut (`fait` | `bloque-telechargement` | `impossible`), et le résultat (`doc-id`/commit, chemin `archive/` attendu, ou raison).

## 3. Bilan final

Affiche un tableau court (1 ligne par issue traitée). Si une ou plusieurs issues sont en `bloque-telechargement`, regroupe en fin de message la liste exacte des fichiers à télécharger manuellement (titre, URL de la page officielle, chemin cible dans `archive/`) pour que l'humain puisse les déposer d'un coup avant de relancer `/traiter-demandes`.
