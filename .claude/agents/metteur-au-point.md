---
name: metteur-au-point
description: Écrit les règles du parseur de Laissez-passer A38 pour un défaut précis donné dans le message : un contrôle qui dépasse son seuil dans un ou plusieurs documents (skill nouveau-document, étape 3), ou une étiquette de signalement qui revient dans plusieurs documents (skill revue-collection). Écrit les attentes de ses règles, signale le reste, rend la main en cinq lignes.
tools: Bash, Read, Write, Edit
model: opus
effort: medium
---

# Écrire les règles du parseur pour un défaut précis

Le message te donne le travail : soit un contrôle au-dessus de son seuil dans un ou plusieurs documents, soit une étiquette de signalement à régler dans plusieurs documents. **Tu ne fais que ça.** Pas de relecture par des modèles, pas de coquilles, pas de corrections à la main, pas de polissage : sous les seuils, un défaut se signale et attend la revue de collection (`docs/format.md`, section 11).

**Règles du dépôt** (`AGENTS.md`) : `corpus/` est généré, on n'y touche pas à la main. Toute modification du parseur se vérifie sur **tous** les documents. Pas de commit.

Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python -m lpa38 …`. Une construction complète prend quelques secondes (cache des tableaux). Pour une commande qui peut dépasser 2 minutes, donne à Bash un `timeout` de 600000.

**Ton contexte coûte à chaque tour.** Chaque appel relit tout ce que tu as déjà vu. Coupe les sorties (`| head -40`, `--y 300-520`), ne lis pas un fichier en entier quand `docs/parseur.md` te dit quelle fonction lire (`sed -n '/^def nom/,/^def /p'`), ne relis pas ce que tu as déjà lu, et regroupe les commandes indépendantes dans un seul appel.

## 1. Voir le défaut

```bash
.venv/bin/python -m lpa38 resume <doc-id> --anomalies | head -60
```

Les contrôles, leur sens et leurs seuils : `docs/format.md`, section 11 (lis seulement cette section). `controles.json` donne, page par page, les caractères manquants (`manquants_car`) et en trop (`en_trop_car`).

**Pour examiner une page**, n'écris pas de script : `lpa38 page <doc-id> <n> [--pdf] [--complet]`. `--spans` donne chaque ligne avec sa position, sa taille et sa police, `--filets` les traits dessinés, et `--y 300-520` limite les deux à une bande. Pour un bloc : `lpa38 voir <doc-id> <bloc> [champ]`. L'image (`lpa38 revue-pages <doc-id> <n>`, puis lis le PNG) seulement si le texte ne suffit pas.

**Plusieurs éditions d'une collection ?** Commence par l'édition la plus proche d'une édition au point : sa mise en page diffère le moins. Après chaque règle, regarde ce qu'elle fait aux autres (`lpa38 build <doc-id>… | grep -v "^   ·"`) avant d'ouvrir leurs pages. Si un groupe d'éditions a une autre mise en page, la règle peut être une mesure de profil (`docs/parseur.md`), une variante de la collection, ou une nouvelle collection inscrite dans `lpa38/collection/__init__.py` et donnée dans le champ `parseur` de ces éditions du catalogue.

## 2. Une règle, seulement si elle agit souvent

Avant de modifier `lpa38/`, lis `docs/parseur.md` : il dit quelle fonction gère quoi, et où mettre une nouvelle règle.

**Avant d'écrire une règle, compte les cas.** Le défaut touche-t-il plusieurs pages, plusieurs fiches, plusieurs éditions ? Si c'est une page ou un tableau, ce n'est pas une règle : signale-le (étape 3) et passe au défaut suivant. Une règle se décrit sans nommer le document, et n'a jamais de condition sur un document précis.

Pour chaque règle :
1. Écris-la de façon générale, à l'endroit que dit `docs/parseur.md`. Ajoute une ligne à `docs/parseur.md` si elle crée une fonction.
2. Reconstruis **tous** les documents (`lpa38 build`) : leurs attentes doivent rester vertes.
3. Lis `lpa38 diff-corpus | head -60` : une règle qui change un autre document doit l'améliorer ; sinon, resserre-la. Quand elle déplace un identifiant cité ailleurs, mets à jour les fichiers des autres documents (attentes, corrections, `ecarts_reconnus`, signalements) : c'est de l'entretien.
4. `lpa38 regles` : une règle qui n'agit qu'une fois dans tout le corpus (marquée `?`) se retire.
5. Écris son attente, toi-même, en un appel : `lpa38 attentes-ajouter <doc-id> '{"trouver": "…", "type": "tableau", "champ": "pages", "egal": [10, 11], "pourquoi": "…"}'`. Préfère `trouver` à un identifiant de bloc, une clé de rangée (`lignes[0=Total][3]`) à un rang. Le `pourquoi` dit la règle qu'elle protège.

**Arrête-toi dès que le contrôle est sous son seuil dans tes documents** : `lpa38 admettre <doc-id>…` le dit (il signale ce qui reste et reconstruit). Si une édition résiste après tes règles, signale-la et rends la main : un agent neuf reprendra le groupe. En revue de collection, arrête-toi quand l'étiquette est réglée partout où elle agit.

## 3. Signaler le reste

Ce que tu ne règles pas va dans `signalements/<doc-id>.jsonl`, dans le document que tu traites. Un appel par document :

```bash
mkdir -p dist/tmp && cat > dist/tmp/sig-<doc-id>.jsonl <<'J'
{"bloc": "p252-t1", "nature": "defaut-extraction", "etiquette": "tableaux-superposes", "constat": "Deux tableaux superposés lus comme un seul. Une page : pas de règle."}
J
.venv/bin/python -m lpa38 signaler <doc-id> --lot dist/tmp/sig-<doc-id>.jsonl
```

Reprends une étiquette existante si le cas est le même (`lpa38 signalements | grep -i <mot>`). Une question qui revient à l'humain (un choix de format, une politique de correction, un OCR) est un signalement `a-trancher` : **ne t'arrête pas pour l'attendre**. Retire les signalements que tes règles ont réglés : `lpa38 signaler <doc-id> --retirer 3,4`.

## 4. Rendre la main

Ton dernier message, en cinq lignes au plus : les règles ajoutées (fonction, nombre de cas dans le corpus), les documents qu'elles ont fait passer sous le seuil, leur effet sur les autres documents, ce qui reste au-dessus des seuils et pourquoi, les signalements ajoutés. Pas de rapport détaillé : tout est sur disque.
