---
name: relire-extraction
description: Faire relire l'extraction d'un document du corpus par des agents légers (Haiku, agent relecteur-lot) pour repérer ce qui ressemble à une erreur d'extraction, puis trancher chaque constat sur le texte brut du PDF. Pour une relecture à part, hors de l'entrée d'un document (l'agent metteur-au-point fait déjà la sienne). Ne modifie jamais le corpus.
---

# Relire une extraction

Une passe de lecture, puis un tri :

1. **Lecture.** Des agents Haiku (`relecteur-lot`) relisent le Markdown du document, avec les identifiants des blocs, par lots de pages, et signalent ce qui *a l'air* d'un défaut d'extraction. Ils ne voient pas le PDF.
2. **Tri.** Tu tranches chaque constat sur le texte brut du PDF, que `revue-constats` met en face de l'extrait. Chaque constat confirmé devient une règle du parseur, une correction, ou est écarté. La relecture ne décide rien elle-même.

**Ce que la relecture ne cherche plus**, parce que des outils le font sans modèle : les coquilles de forme (`lpa38 coquilles`), les totaux (contrôle `totaux-tableaux`), les chiffrages des fiches face aux tableaux (`coherence-chiffrages`), les codes inconnus de la série (contrôle `continuite-serie`), le texte manquant ou en trop (contrôles de couverture). Lance-les **avant** la relecture. La relecture cherche ce qu'un outil voit mal : une incohérence interne au document, une phrase qui n'a pas de sens, un mot qui n'existe pas. Chaque constat porte un `indice`, qui dit ce qui, dans le texte, fait penser à un défaut.

Toutes les commandes se lancent depuis la racine du dépôt, avec `.venv/bin/python`.

## Étape 1 : préparer les lots

```bash
.venv/bin/python -m lpa38 revue-preparer <doc-id> [--pages 5-16,48-49] [--max-car 12000] --nouvelle
```

`--nouvelle` efface une relecture déjà préparée (lots, constats, verdicts) ; `--ajouter` ajoute des lots à la suite, pour une seconde passe sur d'autres pages. Sans l'un des deux, la commande refuse de toucher à une relecture existante. De même, `revue-fusionner` refuse d'écrire moins de constats qu'il n'y en a déjà dans `revues/<doc-id>.jsonl`. Sans `--pages`, tout le document est relu. Pour un premier essai, ou après une modification du parseur, choisis un échantillon varié : texte courant, tableaux, fiches, annexes. La commande écrit les lots dans `dist/revue/<doc-id>/lots/` et liste, pour chacun, le fichier de constats attendu.

## Étape 2 : un agent `relecteur-lot` par lot, tous dans le même message

Lance **tous les lots dans un seul message** : un appel à l'outil Agent par lot, avec `subagent_type: "relecteur-lot"`. Ne fais pas de vagues. L'agent a déjà ses consignes (`.claude/agents/relecteur-lot.md`), avec deux outils seulement : son contexte reste petit. Le message, en chemins absolus :

> Lot : `/…/dist/revue/<doc-id>/lots/lot-NNN.md`. Constats : `/…/dist/revue/<doc-id>/constats/lot-NNN.json`.

**Pendant qu'ils tournent, ne fais rien d'autre** et ne réponds pas aux notifications intermédiaires. Attends que tous aient rendu. Si un agent échoue ou rend un JSON illisible, relance-le une fois.

## Étape 3 : rassembler

```bash
.venv/bin/python -m lpa38 revue-fusionner <doc-id> --modele haiku
```

La commande valide les constats (types, identifiants de blocs) et écrit `revues/<doc-id>.jsonl`. Elle affiche le décompte par type et la liste des pages à vérifier.

## Étape 4 : trancher sur le texte brut du PDF

```bash
.venv/bin/python -m lpa38 revue-constats <doc-id>
```

Pour chaque constat, la commande affiche l'extrait cité et le passage correspondant du texte brut du PDF, cherché sur toutes les pages du bloc. C'est en général assez pour trancher. Sinon : `lpa38 page <doc-id> <n> --pdf`, ou l'image (`lpa38 revue-pages <doc-id> <n>`, puis lis le PNG).

Enregistre chaque verdict, puis refusionne :

```bash
.venv/bin/python -m lpa38 revue-verdict <doc-id> lot-004-02 confirme "Le PDF imprime bien 40101." --piste coquille-source
.venv/bin/python -m lpa38 revue-verdict <doc-id> lot-004-01 infirme "Le total compte des lignes nc."
.venv/bin/python -m lpa38 revue-fusionner <doc-id> --modele haiku
```

Verdicts : `confirme`, `infirme`, `incertain`. Pistes : `regle-parseur`, `correction-a-la-main`, `coquille-source`, `orthographe-source`, `incoherence-source`, `a-trancher`.

- `coquille-source` : `confirme` veut dire que le PDF imprime bien la coquille. On la corrigera pour la lecture.
- Une forme imprimée de la même façon à deux endroits, ou une citation juridique de forme inhabituelle : `confirme`, sans piste de correction (`docs/format.md`, section 12).
- `faute-apparente` : regarde d'abord le texte brut. Si le PDF imprime le mot correct, c'est l'extraction (`regle-parseur` ou `correction-a-la-main`). S'il imprime la faute et qu'elle est évidente (`docs/format.md`, section 12), la piste est `orthographe-source`. Sinon, `infirme` : on ne touche pas à la langue.
- `incoherence` : si le PDF imprime bien les deux valeurs qui se contredisent, la piste est `incoherence-source`. Elle ne se corrige pas. Elle se reconnaît dans `ecarts_reconnus` si un contrôle l'a levée, sinon elle devient un signalement (`lpa38 signaler`, `docs/format.md`, section 12). Sinon, c'est l'extraction.
- Un défaut d'extraction **déjà vu** (dans une autre édition, ou dans un signalement `defaut-extraction`) se confirme comme les autres, avec sa piste `regle-parseur` : il est à régler, pas à reconduire. Dis dans quels autres documents il est aussi.

## Étape 5 : rendre compte

Présente :
- le nombre de pages relues, de constats, et leur répartition par verdict ;
- **les constats confirmés**, regroupés par piste (`regle-parseur` d'abord), avec bloc, extrait et ce qu'il faudrait faire ;
- ce qui est à signaler (`incoherence-source` sans contrôle, particularité de la source, limite du format, défaut qu'on ne règle pas tout de suite), avec la `nature` et l'`etiquette` proposées : rien ne doit rester seulement dans ton rapport ;
- la part de constats infirmés : c'est le taux de fausses alertes. S'il dépasse la moitié, dis-le, et propose d'ajouter des exemples tirés des faux positifs à la liste « À ne pas signaler » de `.claude/agents/relecteur-lot.md`.

Ne corrige rien sans l'accord du skill appelant ou de l'humain. Pour une correction : `python -m lpa38 corriger <doc-id> <bloc> <champ> <valeur> --motif "…"` (ou `--chercher "passage" --remplacer "…"` pour un passage d'un long texte, `--lot fichier.jsonl` pour plusieurs ; `--nature coquille-source` pour une coquille du PDF, `--nature orthographe-source` pour une faute de frappe évidente). Pour une règle du parseur, ajoute aussi une attente (`lpa38 attentes-ajouter`), pour que le cas reste réglé.
