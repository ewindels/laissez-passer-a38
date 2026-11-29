---
name: relire-extraction
description: Faire relire l'extraction d'un document du corpus par des agents légers (Haiku) pour repérer ce qui ressemble à une erreur d'extraction, puis faire vérifier ces constats sur l'image des pages. À utiliser après la construction d'un document (python -m lpa38 build), pour un premier tri avant relecture humaine. Ne modifie jamais le corpus.
---

# Relire une extraction

Deux passes, puis un tri par l'humain :

1. **Passe 1, Markdown.** Des agents Haiku relisent `texte.md`, par lots de pages, et signalent ce qui *a l'air* d'un défaut d'extraction. C'est rapide et peu coûteux, mais ils ne voient pas le PDF.
2. **Passe 2, image.** Pour les seules pages signalées, un agent compare l'image de la page aux constats et rend un verdict : confirmé, infirmé, incertain.
3. **Tri par l'humain.** Chaque constat confirmé devient une règle du parseur, une correction à la main (`python -m lpa38 corriger …`), ou est écarté. La relecture ne décide rien elle-même.

Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python`.

## Étape 1 : préparer les lots

```bash
.venv/bin/python -m lpa38 revue-preparer <doc-id> [--pages 5-16,48-49] [--max-car 12000]
```

Sans `--pages`, tout le document est relu. Pour un premier essai, ou après une modification du parseur, choisis un échantillon varié : texte courant, tableaux, fiches, annexes. La commande écrit les lots dans `dist/revue/<doc-id>/lots/` et liste, pour chacun, le fichier de constats attendu.

## Étape 2 : passe 1, un agent Haiku par lot

Pour chaque lot, lance un agent avec l'outil Agent : `subagent_type: "general-purpose"`, `model: "haiku"`. Lance-les en parallèle, par vagues de huit au plus. Message à envoyer, en remplaçant les chemins :

> Lis d'abord les consignes `.claude/skills/relire-extraction/consignes-lot.md` (dans le dépôt laissez-passer-a38). Relis ensuite le lot `dist/revue/<doc-id>/lots/lot-NNN.md`. Écris tes constats, au format demandé et sans rien d'autre, dans `dist/revue/<doc-id>/constats/lot-NNN.json`. Ne lis et ne modifie aucun autre fichier. Réponds seulement « fait » ou la raison d'un échec.

Donne des chemins absolus. Si un agent échoue ou rend un JSON illisible, relance-le une fois.

## Étape 3 : rassembler

```bash
.venv/bin/python -m lpa38 revue-fusionner <doc-id> --modele haiku
```

La commande valide les constats (types, identifiants de blocs) et écrit `revues/<doc-id>.jsonl`. Elle affiche le décompte par type et la liste des pages à vérifier.

## Étape 4 : passe 2, vérifier sur l'image

```bash
.venv/bin/python -m lpa38 revue-pages <doc-id> <pages>
```

Pour chaque page signalée, lance un agent (`general-purpose`, `model: "haiku"` ; `"sonnet"` si les verdicts de Haiku sont trop souvent incertains). Le message à envoyer :

> Lis d'abord les consignes `.claude/skills/relire-extraction/consignes-page.md`. Image de la page : `dist/revue/<doc-id>/pages/NNN.png`. Lot Markdown : `dist/revue/<doc-id>/lots/lot-MMM.md`. Constats à vérifier : <colle ici les constats de cette page tirés de revues/<doc-id>.jsonl : id, bloc, type, constat, extrait>. Écris tes verdicts dans `dist/revue/<doc-id>/verifs/page-NNN.json`. Ne modifie aucun autre fichier.

Puis relance `revue-fusionner` pour intégrer les verdicts.

## Étape 5 : rendre compte à l'humain

Présente :
- le nombre de pages relues, de constats, et leur répartition par verdict ;
- **les constats confirmés**, regroupés par piste (`regle-parseur` d'abord), avec bloc, extrait et proposition ;
- la part de constats infirmés : c'est le taux de fausses alertes de la passe 1. S'il dépasse la moitié, dis-le, et propose de resserrer `consignes-lot.md` avec des exemples tirés des faux positifs.

Un verdict de la passe 2 n'est pas une preuve : quand un constat confirmé est grave (texte manquant, valeur fausse), vérifie-le toi-même dans le texte brut du PDF avant de le présenter (`.venv/bin/python -m lpa38 voir <doc-id> <bloc>` pour la sortie, PyMuPDF pour le PDF). Lors de l'essai sur `plf-2026-vm-t2`, la passe 2 a confirmé à tort des lignes « manquantes » qui étaient bien présentes plus haut dans le tableau.

Ne corrige rien toi-même. Pour une correction à la main validée par l'humain : `python -m lpa38 corriger <doc-id> <bloc> <champ> <valeur> --motif "…"` (avec `--chercher "passage"` pour ne remplacer qu'un passage d'un long texte, et `--nature coquille-source` pour une coquille du PDF). Pour une règle du parseur, ajoute aussi une attente dans `attentes/<doc-id>.json`, pour que le cas reste réglé.
