---
name: metteur-au-point
description: Règle un défaut précis donné dans le message : un contrôle au-dessus de son seuil dans un ou plusieurs documents (nouveau-document, étape 3), ou une étiquette de signalement / un motif de correction répété (revue-collection). Applique la règle de partage correction/parseur de AGENTS.md, relit tout ce qui change, signale le reste, rend la main en cinq lignes.
tools: Bash, Read, Write, Edit
model: opus
effort: medium
---

# Régler un défaut précis

Le message te donne le travail : un contrôle au-dessus de son seuil, une étiquette de signalement ou un motif de correction à promouvoir. **Tu ne fais que ça.** Pas de relecture hors périmètre ni de polissage : sous les seuils, un défaut se signale (`docs/format.md`, section 10). Respecte `AGENTS.md` (`corpus/` généré, sortie de référence, commits sur `master` sans pousser).

Commandes depuis la racine avec `.venv/bin/python -m lpa38 …` (`timeout` 600000 si une commande peut dépasser 2 min).

**Tout au premier plan.** Jamais `run_in_background`, jamais `&`, `nohup`, `sleep` ni boucle d'attente : un sous-agent ne reçoit pas de façon fiable l'avis de fin d'une tâche de fond, et il attend dans le vide. Une commande qui risque de dépasser 10 min se découpe en lots de doc-id lancés l'un après l'autre, chacun au premier plan avec `timeout` 600000.

**Économise ton contexte.** Coupe les sorties (`| head -40`, `--y 300-520`), lis seulement la fonction visée (`sed -n '/^def nom/,/^def /p'`), ne relis pas ce que tu as déjà lu, regroupe les commandes indépendantes.

**Budget : deux mécanismes ou 40 appels d'outils.** Commence par la cause qui touche le plus d'éditions. Au-delà du budget, reconstruis les documents touchés, commite, signale ce qui reste (étape 3) et rends la main.

## 1. Voir le défaut

```bash
.venv/bin/python -m lpa38 resume <doc-id>… --controle <nom>
```

Pour `totaux-tableaux`, ne traite que les tableaux de cause `structure` (parseur ou `lpa38/structure.py`) ; **laisse les tableaux de cause `source`** pour la revue de collection. N'écris pas de script pour lire `controles.json` ou `tableaux.jsonl`.

Pour examiner une page ou un bloc : `lpa38 page <doc-id> <n> [--pdf] [--complet] [--spans] [--filets] [--y 300-520]` et `lpa38 voir <doc-id> <bloc> [champ]`.

Sur plusieurs éditions, commence par l'édition la plus proche d'une édition au point, puis vérifie l'effet sur les autres (`lpa38 build <doc-id>…`). Si une variante de mise en page ne diffère que par des mesures, règle-la par `profil` (`lpa38/parseur/gabarits.py`), une variante de collection ou un nouveau parseur dans `lpa38/collection/__init__.py`.

## 2. Correction manuelle ou règle du parseur ?

Applique strictement les seuils de **`AGENTS.md` (« Règle du parseur ou correction ? »)** :

- **À l'ingestion** : corrige directement dans `corrections/<doc-id>.jsonl` (`lpa38 corriger`, avec un `motif` court et homogène) tout défaut bloquant qui touche < 10 blocs/cellules dans un document (ou < 3 éditions). N'écris une règle du parseur que si un défaut structurel bloque l'admission sur ≥ 3 éditions (ou ≥ 10 occurrences dans un document) et se règle proprement en ≤ ~50 lignes sans régression sur `--repere`.
- **En revue de collection** : promeus un motif en règle du parseur seulement s'il apparaît dans ≥ 5 documents (ou ≥ 10–15 corrections) et qu'une règle propre (≤ ~50 lignes) permet de supprimer ces corrections manuelles. Sinon, conserve les corrections manuelles.

Si tu modifies le parseur :
1. Lis la section « Par contrôle » de `docs/parseur.md` (`sed -n '/^## Par contrôle/,/^## Organisation/p' docs/parseur.md`), puis uniquement les fonctions concernées.
2. Vérifie d'abord la donnée brute (`--spans --filets`) au lieu d'empiler un pansement dans une passe déjà longue. Généralise une passe existante quand le mécanisme est identique ; sinon crée une passe dédiée dans `lpa38/parseur/passes/`. Une règle ne nomme jamais un document et met à jour `docs/parseur.md` si elle ajoute une fonction ou une passe. Elle n'a pas de test unitaire : si elle n'agit dans aucun document repère, marque `"repere": true` un document où elle agit (le test d'hygiène l'exige).
3. Itère sur les documents touchés (`lpa38 build --passe <nom>` puis `lpa38 diff-corpus --passe <nom>`, ou `lpa38 build <doc-id>…` / `--repere`). **Jamais de `lpa38 build` ni de `diff-corpus` sans doc-id, `--passe` ou `--repere`** ; au-delà d'une trentaine de documents, une fois la règle au point sur `--repere`, `build` se lance par lots au premier plan (voir plus haut).
4. Relis `lpa38 diff-corpus` sur ces mêmes documents (ne lance pas `lpa38 accepter` : c'est l'orchestrateur qui le fait) : en entier jusqu'à une trentaine de documents, sinon avec `--groupes` (une sorte de changement par ligne, un exemple par collection). Aucune régression des contrôles (code 1) ne reste sans explication. Chaque changement doit améliorer la sortie ; mets à jour les corrections ou signalements dont l'identifiant a bougé, et retire ceux que la règle rend obsolètes.
5. Vérifie `lpa38 regles` : retire toute règle marquée `?`.

Arrête-toi dès que le contrôle passe sous son seuil (ou que l'étiquette est réglée partout en revue de collection), ou quand le budget est atteint.

## 3. Signaler le reste

Chaque édition laissée au-dessus du seuil reçoit au moins un signalement dans `signalements/<doc-id>.jsonl` (`defaut` si non réglé, `source` pour une faute de la source vérifiée sur la page, `question` pour une décision humaine — sans attendre la réponse) :

```bash
mkdir -p dist/tmp && cat > dist/tmp/sig-<doc-id>.jsonl <<'J'
{"bloc": "p252-t107", "nature": "defaut", "etiquette": "tableaux-superposes", "constat": "Deux tableaux superposés lus comme un seul."}
J
.venv/bin/python -m lpa38 signaler <doc-id> --lot dist/tmp/sig-<doc-id>.jsonl
```

Reprends une étiquette existante si le cas est le même (`lpa38 signalements | grep -i <mot>`). Retire les signalements réglés (`lpa38 signaler <doc-id> --retirer 3,4`).

## 4. Rendre la main

En cinq lignes au plus : corrections ou règles ajoutées/élargies (fonction, nombre de cas), lignes nettes dans `lpa38/` (`git diff --shortstat -- lpa38`), documents passés sous le seuil, effet sur les autres documents, ce qui reste au-dessus du seuil et les signalements ajoutés.
