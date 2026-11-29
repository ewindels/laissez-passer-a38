---
name: nouveau-document
description: Faire entrer un nouveau document public (PDF) dans le corpus Laissez-passer A38 : retrouver sa source officielle, l'inscrire au catalogue, le construire, mettre le parseur au point, puis confier à un sous-agent la fin du travail (coquilles, relecture, attentes). À utiliser dès qu'on demande d'ajouter, d'intégrer ou de traiter un document dans laissez-passer-a38.
---

# Faire entrer un document dans le corpus

**Un document par session.** Tu touches à son entrée dans `catalogue.json`, à `corrections/<doc-id>.jsonl`, `attentes/<doc-id>.json`, `revues/<doc-id>.jsonl` et à sa sortie dans `corpus/`. Tu ne modifies le parseur (`lpa38/`) que pour une règle qui passe le test de l'étape 4, et tu vérifies alors tous les autres documents. **Pas de commit** : l'humain relit et commite.

Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python` (à créer au besoin : `python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt`).

Ne lis pas `docs/format.md` en entier au départ. Les sections utiles sont citées au fil des étapes.

**Deux temps.** Tu fais les étapes 1 à 4 : la source, le catalogue, la construction, les règles du parseur. C'est là qu'il faut du jugement. Puis tu confies la suite à l'agent `finisseur` (étape 5), qui travaille dans un contexte neuf. Ton contexte a grossi pendant le travail sur le parseur, et chaque tour le relit en entier.

**Temps d'exécution.** Avec le cache des tableaux (`dist/cache/tables/`), une construction complète prend quelques secondes. La toute première d'un nouveau PDF prend environ 40 s. Pour une commande qui peut dépasser 2 minutes, donne à Bash un `timeout` de 600000, pour qu'elle ne parte pas en arrière-plan.

## 1. Retrouver le document et sa source officielle

- **Le PDF.** Cherche-le d'abord dans `archive/` (`find archive -iname '*mot-clé*'`). Sinon, télécharge-le depuis sa page officielle, dans `archive/sources/_communes/<famille>/` ou `archive/sources/<sujet>/`.
- **Si un site bloque le téléchargement** (anti-robots, certificat), ne le contourne pas : ni archive web, ni miroir, ni navigateur pour forcer. Arrête-toi et demande à l'humain de déposer le fichier, en donnant le titre exact et l'URL de la page de publication officielle.
- **La provenance**, pour `catalogue.json` :
  - `page_publication` : la page HTML officielle où le document est publié ;
  - `url_pdf` : le lien direct vers le PDF ;
  - `recupere_le` et `date_publication`.

  **Ne reconstruis jamais une URL de mémoire.** Vérifie-la : `curl -sIL <url>` doit répondre 200. Si tu télécharges le PDF, son SHA-256 doit être celui du fichier local. Ce que tu ne peux pas vérifier va dans `a_completer`, et tu le signales dans ton rapport.
- **Réutilisation** : un document d'administration est une `information-publique` (Licence Ouverte). Pour une étude universitaire ou de think tank sans licence libre, `cite-seulement` : signale-le, car il ne doit pas être publié en entier.

## 2. Inscrire le document au catalogue

**Une autre édition de la même série est déjà au catalogue ?** Pars d'elle :

```bash
.venv/bin/python -m lpa38 catalogue-ajouter <nouvel-id> --depuis <doc-id>
```

La commande recopie l'entrée, décale le millésime et les liens, vide la provenance (dans `a_completer`) et garde le style du fichier. Elle vérifie que le PDF existe et donne son SHA-256. Complète ensuite la provenance à la main, en vérifiant chaque URL.

Sinon, ajoute l'entrée à la main sur le modèle de `plf-2026-vm-t2`. Pour l'identifiant et la collection, lis `docs/format.md`, section 3 :
- l'identifiant est de la forme `<emetteur>-<millésime>-<sujet>`, par exemple `plf-2025-vm-t2` ou `ccomptes-2025-dpe` ;
- pour un PLF, le millésime est celui du texte, pas l'année de publication.

Pour le **parseur** :

| Document | `parseur` |
| --- | --- |
| *Voies et moyens* tome 2, PLF 2021 à 2027 | `voies-et-moyens-t2@2021` |
| Tout le reste | rien (parseur générique) |

Un document d'une série dont les fiches répètent la même forme, mais sans parseur dédié (*Voies et moyens* d'avant 2021, par exemple) : construis-le d'abord en générique. Ensuite, propose à l'humain d'écrire le parseur de fiches dans une session à part.

Renseigne `liens` (`edition-precedente`, `edition-suivante`) quand le document fait partie d'une série annuelle.

## 3. Construire et lire les contrôles

```bash
.venv/bin/python -m lpa38 build <doc-id>
.venv/bin/python -m lpa38 resume <doc-id> --anomalies
```

`build` n'affiche que les contrôles qui ne sont pas `ok` (`--details` pour tout). `resume --anomalies` n'affiche que ce qui demande un examen. Sans l'option, `resume` donne aussi le plan et tous les tableaux. Tout `avertissement` s'explique avant d'aller plus loin :

- `couverture-texte` ou `couverture-finale` : du texte du PDF manque ou a été inventé. C'est le plus grave. `controles.json` donne, page par page, les caractères manquants (`manquants_car`) et en trop (`en_trop_car`).
- `pagination` : une page sans bloc.
- `totaux-tableaux` : un total imprimé ne retombe pas sur la somme de ses lignes. C'est souvent une valeur mal rangée.
- `coherence-chiffrages` : le chiffrage d'une fiche diffère de celui d'un tableau récapitulatif. C'est soit l'extraction (colonne décalée, chiffres collés), soit une incohérence de la source. Le `finisseur` tranche, et reconnaît une incohérence de la source dans `ecarts_reconnus`.
- `continuite-serie` : un code de tableau qui ne devient un numéro de la série qu'avec un zéro de tête (une coquille), ou un numéro de fiche de longueur inhabituelle.
- Dans `resume`, regarde aussi les tableaux **SANS EN-TÊTE**, les tableaux sur plusieurs pages, les entrées de sommaire sans titre retrouvé, les notes et les exposants non reliés. Regarde enfin le plan : un titre qui est une phrase, ou une partie qui manque.

**Pour examiner une page**, n'écris pas de script : utilise

```bash
.venv/bin/python -m lpa38 page <doc-id> <n> [--pdf] [--complet]
```

Elle donne la couverture de la page, ses blocs, ses tableaux (colonnes et premières lignes), et avec `--pdf` le texte brut du PDF. Pour un bloc précis : `lpa38 voir <doc-id> <bloc> [champ]`. Pour l'image : `lpa38 revue-pages <doc-id> <n>`, puis lis le PNG.

## 4. Règles du parseur

Avant de modifier `lpa38/`, lis `docs/parseur.md` : il dit quelle fonction gère quoi. Lis `docs/format.md`, section 12, pour le tri. La question à se poser : **ce cas reviendra-t-il dans un autre document ?**

- **Règle du parseur** : une convention typographique ou une mise en page de série. On doit pouvoir la décrire sans nommer le document.
  1. Écris-la de façon générale dans `lpa38/pdf.py` (ou dans le parseur de la série).
  2. Note l'attente qui la protégera : le `finisseur` l'écrira.
  3. **Reconstruis tous les documents** (`.venv/bin/python -m lpa38 build`) : toutes leurs attentes doivent rester vertes.
  4. Lis ce qui a changé dans les autres documents :
     ```bash
     .venv/bin/python -m lpa38 diff-corpus
     ```
     La commande compare la sortie au dernier commit, bloc par bloc et cellule par cellule. Elle est plus lisible que `git diff`.

  Une règle qui change un autre document doit l'améliorer ; sinon, resserre-la.
- **Correction à la main** ou **coquille de la source** : laisse-les au `finisseur`. Signale-lui seulement ce que tu as déjà vu.

## 5. Confier la suite au `finisseur`

Quand le parseur est au point (tout de suite, s'il n'y avait rien à changer), lance **un seul** agent : outil Agent, `subagent_type: "finisseur"`. Il travaille sur Sonnet, dans un contexte neuf. Il corrige les coquilles, fait relire, tranche les constats, écrit les attentes et rend compte. Son message, à rédiger en quelques lignes :

> Document : `<doc-id>`. Édition voisine : `<doc-id>` (ou aucune). Règles du parseur ajoutées, avec l'attente à écrire pour chacune : … Défauts déjà vus et non réglés : … Pages à inclure dans l'échantillon de relecture : …

**Pendant qu'il travaille, ne fais rien.** Quand il a rendu son rapport :
- s'il signale un défaut qui demande une règle du parseur, reviens à l'étape 4, puis relance-le pour finir ;
- sinon, reconstruis tout (`lpa38 build`) et vérifie que tous les contrôles sont `ok`.

## 6. Rendre compte

Dans ton rapport final, donne :

- le statut et les contrôles du document ;
- les nombres : pages, blocs, tableaux, enregistrements ;
- ce qui reste dans `a_completer` ;
- les règles du parseur ajoutées, et leur effet sur les autres documents (`lpa38 diff-corpus`) ;
- les corrections, par nature ;
- la relecture : pages relues, constats, confirmés, faux positifs ;
- ce que la méthode ou le format ne permettent pas d'exprimer, s'il y a lieu.

Ne commite pas.
