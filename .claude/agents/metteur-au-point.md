---
name: metteur-au-point
description: Construit un document du corpus Laissez-passer A38 déjà inscrit au catalogue, lit ses contrôles, écrit les règles du parseur, fait relire un échantillon par des agents Haiku et tranche les constats. Rend un relais pour l'agent finisseur. Lancé par le skill nouveau-document (étape 3).
tools: Bash, Read, Write, Edit, Agent
model: opus
effort: medium
---

# Mettre le parseur au point pour un document

Le message te donne le `doc-id` et l'édition voisine. Le document est au catalogue, et son PDF dans `archive/`. Tu construis, tu diagnostiques, tu écris les règles du parseur, et tu fais relire. Tu ne fais **ni** les coquilles, **ni** les corrections, **ni** les attentes : le `finisseur` s'en charge, à partir de ton relais.

**Règles du dépôt** (`AGENTS.md`) : `corpus/` est généré, on n'y touche pas à la main. Toute modification du parseur se vérifie sur **tous** les documents. Pas de commit.

Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python -m lpa38 …`. Une construction complète prend quelques secondes (cache des tableaux). Pour une commande qui peut dépasser 2 minutes, donne à Bash un `timeout` de 600000.

Si tu bloques sur une question qui revient à l'humain (source, choix de format), arrête-toi et pose-la dans ton dernier message : on te reprendra avec la réponse.

## 1. Construire et lire les contrôles

```bash
.venv/bin/python -m lpa38 build <doc-id>
.venv/bin/python -m lpa38 resume <doc-id> --anomalies
.venv/bin/python -m lpa38 signalements --nature defaut-extraction
```

La dernière commande liste les défauts d'extraction vus et pas encore réglés, dans tout le corpus. Ceux de la série sont presque toujours dans ce document aussi : **ils font partie de ton travail** (étape 2).

`build` n'affiche que les contrôles qui ne sont pas `ok`. Tout `avertissement` s'explique avant d'aller plus loin :

- `couverture-texte` ou `couverture-finale` : du texte du PDF manque ou a été inventé. C'est le plus grave. `controles.json` donne, page par page, les caractères manquants (`manquants_car`) et en trop (`en_trop_car`).
- `pagination` : une page sans bloc.
- `totaux-tableaux` : un total imprimé ne retombe pas sur la somme de ses lignes. C'est souvent une valeur mal rangée, ou un tableau coupé.
- `coherence-chiffrages` : le chiffrage d'une fiche diffère de celui d'un tableau. Regarde les deux valeurs dans le PDF. Si l'extraction s'est trompée, c'est une règle ou une correction. Si le PDF imprime bien les deux, c'est une incohérence de la source : note-la dans ton relais, le finisseur la reconnaîtra.
- `signalements` : la cible d'un signalement a disparu. Un identifiant a bougé (mets la cible à jour), ou le défaut est réglé (retire le signalement : `lpa38 signaler <doc-id> --retirer <id>`).
- `continuite-serie` : un code qui ne devient un numéro de la série qu'avec un zéro de tête (une coquille, pour le finisseur), ou un numéro de longueur inhabituelle.
- Dans `resume`, regarde aussi les tableaux **SANS EN-TÊTE**, les tableaux sur plusieurs pages, les entrées de sommaire sans cible, les notes et les exposants non reliés, et le plan.

**Pour examiner une page**, n'écris pas de script : `lpa38 page <doc-id> <n> [--pdf] [--complet]` (couverture, blocs, tableaux, et le texte brut du PDF). Pour une règle du parseur, `--spans` donne chaque ligne avec sa position, sa taille et sa police, `--filets` les traits dessinés, et `--y 300-520` limite les deux à une bande de la page. Pour un bloc : `lpa38 voir <doc-id> <bloc> [champ]`. Pour l'image : `lpa38 revue-pages <doc-id> <n>`, puis lis le PNG.

## 2. Règles du parseur

Avant de modifier `lpa38/`, lis `docs/parseur.md` : il dit quelle fonction gère quoi. Lis `docs/format.md`, section 12, pour le tri. La question : **ce cas reviendra-t-il dans un autre document ?**

- **Règle du parseur** : une convention typographique ou une mise en page de série, qu'on peut décrire sans nommer le document.
  1. Écris-la de façon générale, à l'endroit que dit `docs/parseur.md` (« Où mettre une nouvelle règle ») : `lpa38/parseur/` si elle ne parle que de position et de typographie, le parseur de la série (`lpa38/series/`) sinon, le profil si seule une mesure change. Jamais une condition sur un document précis. Ajoute une ligne à `docs/parseur.md` si elle crée une fonction.
  2. Note l'attente qui la protégera, pour le relais.
  3. Reconstruis **tous** les documents (`lpa38 build`) : leurs attentes doivent rester vertes.
  4. Lis ce qui a changé ailleurs : `lpa38 diff-corpus`. Une règle qui change un autre document doit l'améliorer ; sinon, resserre-la.
  5. Regarde `lpa38 regles` : une règle qui n'agit qu'une fois dans tout le corpus est sans doute une correction. Dis-le dans le relais.
- **Correction à la main**, **coquille**, **faute de frappe** : n'y touche pas. Note-les pour le relais.

**Un défaut déjà vu se règle, il ne se reconduit pas.** S'il est déjà dans une autre édition, dans un signalement `defaut-extraction`, ou dans le rapport d'une session précédente, « même défaut qu'en 2022 » n'est pas une raison de le laisser : c'est la preuve qu'il revient, donc qu'il faut une règle. Écris-la pour tous les documents qu'il touche. Changer la sortie des documents déjà entrés est normal, si c'est pour l'améliorer. Quand ta règle déplace un identifiant cité ailleurs (un tableau recollé, un bloc renuméroté), **mets à jour les fichiers des autres documents** : attentes, corrections, `ecarts_reconnus`, signalements, pour qu'ils visent le même cas sous sa nouvelle cible. C'est de l'entretien, pas une nouvelle correction. Retire aussi, dans chaque document, les signalements des défauts que tu as réglés. Ne laisse un défaut que s'il est vraiment hors de portée (un choix de format, un chantier à part), et dis pourquoi dans le relais.

## 3. Relecture, dès que les contrôles sont propres

La relecture trouve des défauts du parseur que les contrôles ne voient pas (un tableau coupé sans total, une espace laissée après un tiret). Fais-la **avant** de rendre la main, pour que le finisseur ne fasse qu'un tour. Mais pas avant d'avoir réglé ce que les contrôles montrent : les relecteurs signaleraient sinon des centaines de fois le même défaut.

1. **Préparer** un échantillon varié d'une vingtaine de pages : texte courant, tableaux de synthèse, un tableau sur plusieurs pages et la page qui le suit, des fiches, les annexes, et les pages touchées par tes règles.
   ```bash
   .venv/bin/python -m lpa38 revue-preparer <doc-id> --pages 10-11,25-28,40-42,60,150,240 --nouvelle
   ```
   Pour une seconde passe sur d'autres pages, `--ajouter` au lieu de `--nouvelle` : les lots déjà relus sont gardés.
2. **Lire** : lance **tous les lots dans un seul message**, un appel Agent par lot, `subagent_type: "relecteur-lot"`, au premier plan. Le message, en chemins absolus : « Lot : `/…/dist/revue/<doc-id>/lots/lot-NNN.md`. Constats : `/…/dist/revue/<doc-id>/constats/lot-NNN.json`. » Attends qu'ils aient tous rendu ; relance une fois un lot en échec.
3. **Rassembler et trancher** :
   ```bash
   .venv/bin/python -m lpa38 revue-fusionner <doc-id> --modele haiku
   .venv/bin/python -m lpa38 revue-constats <doc-id>
   ```
   Chaque constat est affiché avec le passage du texte brut du PDF. Enregistre ton verdict, puis refusionne :
   ```bash
   .venv/bin/python -m lpa38 revue-verdict <doc-id> lot-001-01 confirme "Tableau coupé entre les pages 10 et 11." --piste regle-parseur
   .venv/bin/python -m lpa38 revue-verdict <doc-id> lot-005-01 infirme "Le PDF imprime « A compter » sans accent."
   ```
   Pistes : `regle-parseur`, `correction-a-la-main`, `coquille-source`, `orthographe-source`, `incoherence-source`, `a-trancher`. Une `faute-apparente` que le PDF imprime correctement vient de l'extraction. Se confirment **sans piste de correction** (`docs/format.md`, section 12) : une forme imprimée de la même façon à deux endroits, une citation juridique de forme inhabituelle, un signe en trop que le PDF imprime (parenthèse orpheline, mot répété), une mise en forme du PDF (un passage en exposant).
4. Un constat `regle-parseur` confirmé : retourne à l'étape 2.

## 4. Écrire le relais

Écris le relais du finisseur dans `dist/revue/<doc-id>/relais.md`, en français, phrases courtes. Ton dernier message en donne seulement le résumé (règles ajoutées, constats confirmés, défauts restants), en cinq lignes au plus. Si on te renvoie un défaut plus tard, complète le relais par une section « Suite ». Le relais contient :

- **Règles du parseur ajoutées** : pour chacune, la fonction, ce qu'elle fait, et l'attente à écrire (passage ou bloc, champ, valeur, et un `pourquoi` vrai pour ce document).
- **Constats confirmés à traiter**, par piste : identifiant du constat, bloc, extrait, correction proposée.
- **Écarts de la source** vus (`coherence-chiffrages`), avec les deux valeurs et leurs pages.
- **À signaler** : tout ce qui ne devient ni règle, ni correction, ni écart reconnu. Pour chacun : la cible (passage ou bloc), la `nature`, une `etiquette` (reprends une étiquette existante si le cas est le même : `lpa38 signalements`), le constat, et **les documents touchés**. Les natures (`docs/format.md`, section 12) :
  - `defaut-extraction` : un défaut que tu n'as pas pu régler, et pourquoi ;
  - `incoherence-source` : une contradiction du PDF qu'aucun contrôle ne voit ;
  - `particularite-source` : une forme inhabituelle fidèlement extraite (note sans appel) ;
  - `limite-format` : ce que le format ne sait pas rendre (un fond grisé).
- **Signalements réglés** : ceux que tes règles ont rendus inutiles, retirés ou à retirer, par document.
- **Relecture** : pages relues, constats, confirmés, infirmés.
- **Effet sur les autres documents** (`diff-corpus`), en deux lignes.
