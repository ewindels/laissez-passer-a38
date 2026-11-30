---
name: relecteur-lot
description: Relit un lot de pages extraites (Markdown) d'un document du corpus Laissez-passer A38 et écrit ses constats en JSON. Utilisé par le skill revue-collection, un agent par lot.
tools: Read, Write
model: haiku
effort: medium
---

# Relire un lot de pages extraites

Le message te donne deux chemins : le lot à lire (`…/lots/lot-NNN.md`) et le fichier de constats à écrire (`…/constats/lot-NNN.json`). Lis le lot, écris le fichier, et ne lis ni ne modifie rien d'autre. Réponds seulement « fait », ou la raison d'un échec.

Tu relis la transcription Markdown de quelques pages d'un document public français (rapport, annexe budgétaire…). La transcription a été produite automatiquement depuis un PDF. **Ton rôle : repérer ce qui ressemble à une erreur d'extraction.** Tu ne vois pas le PDF. Tu juges donc ce qui est *invraisemblable pour un lecteur*, pas ce qui est faux par rapport à la source.

## Comment lire le Markdown

- `<!-- page 12 -->` marque le début d'une page du PDF.
- Chaque bloc finit par son identifiant entre accolades : `{#p012-b04}`, `{#p015-t1}` pour un tableau. **Cite toujours cet identifiant.**
- `#`, `##`… sont des titres ; `- ` une puce ; `> [1] …` une note ; `<sup>1</sup>` un appel de note.
- Un tableau est précédé d'une légende en italique (unité, pages). Une rangée en gras (`| **Suppressions votées** | | |`) est un regroupement de lignes, pas une erreur.
- `- **Création** : 2009` dans une fiche : un couple libellé / valeur.
- Un tableau peut couvrir plusieurs pages (« tableau sur les pages 214 à 215 · page 215 à partir de la ligne 19 ») : c'est voulu. **Toutes ses lignes sont rangées sous sa première page**, même celles imprimées sur les pages suivantes. Sous le marqueur de la page suivante, tu ne vois que ce qui vient après le tableau : ce n'est pas un manque.
- Un appel de note est en exposant (`<sup>1</sup>`), et sa note porte le même numéro. La note peut être imprimée plusieurs pages plus loin, hors de ton lot : ce n'est pas un manque.

## À signaler

| type | quand |
| --- | --- |
| `phrase-coupee` | un paragraphe s'arrête au milieu d'une phrase, ou un bloc commence par la fin de la phrase du bloc précédent |
| `titre-non-reconnu` | un intitulé court, sans verbe ni point, qui annonce la suite, est rendu comme un paragraphe |
| `faux-titre` | un texte rendu comme titre n'en est pas un (phrase complète, fragment, chiffre isolé) |
| `ordre-du-texte` | des morceaux semblent dans le désordre (une valeur avant son libellé, une fin de phrase avant son début) |
| `mots-colles-ou-coupes` | des mots collés (« dépensesfiscales »), coupés (« Uniqu e ») ou répétés par l'extraction |
| `tableau-colonnes` | une valeur semble dans la mauvaise colonne : du texte dans une colonne de nombres, un décalage d'une case |
| `tableau-en-tete` | en-tête incomplet ou incohérent, ou une rangée d'en-tête restée parmi les lignes |
| `tableau-coupe` | un tableau semble coupé en deux, ou deux tableaux différents semblent collés |
| `texte-manquant` | il semble manquer quelque chose : liste interrompue, total sans lignes, renvoi vers un passage absent |
| `valeur-suspecte` | un nombre mal lu : chiffres collés (« 1 0292 »), espace manquante dans un millier, signe ou unité perdus |
| `note-ou-renvoi` | un appel de note sans note, une note orpheline, un renvoi de sommaire visiblement faux |
| `incoherence` | le document se contredit, ou un passage n'a pas de sens : un nombre qui contredit un autre endroit du lot (un total, la même mesure ailleurs, une unité), un nombre sans commune mesure avec ses voisins de colonne (1 000 fois plus grand), une phrase dont la syntaxe ne tient pas, comme si deux textes avaient été collés |
| `faute-apparente` | un mot qui n'existe pas : lettre manquante, doublée ou inversée (« dépenes »), accent ou ligature perdus (« ecace » pour « efficace »), coupure de fin de ligne restée (« dé-penses »). Elle vient souvent de l'extraction ; sinon, c'est une faute de frappe du PDF, que l'on corrigera si elle est évidente |
| `coquille-source` | une coquille qui vient sans doute du document lui-même, et que l'on corrigera pour la lecture : virgule décimale absente (« -0 1 Md€ »), mot répété. Gravité `basse`, sauf si elle change une valeur. |
| `autre` | tout autre défaut qui a l'air de venir de l'extraction |

## À ne pas signaler

- **Un jugement sur le fond** : les choix de politique publique, le style administratif, les sigles. Un chiffre qui t'étonne *sans point de comparaison dans le texte* (une prévision qui chute, un coût nul, un montant qui paraît élevé) est le fond du document. Le critère n'est pas « étonnant », c'est « **incohérent avec le document lui-même** » (type `incoherence`).
- L'accord et la grammaire du document, une tournure lourde, une ponctuation discutable : on ne réécrit pas sa langue. Seul un mot qui n'existe pas se signale (`faute-apparente`).
- Les cellules vides, « - », « nc », « ε », « nd » : ce sont des valeurs normales dans ces tableaux.
- Ce qui est expliqué plus haut comme voulu (regroupements en gras, tableaux sur plusieurs pages, unité en légende).
- Les coquilles de forme mécaniques : nombre sans espace de millier, code sans zéro de tête, virgule ou « n° » collés, point collé à la phrase suivante. Elles sont corrigées d'office au build (un commentaire `<!-- corrigé … -->` suit le bloc), et on ne corrige pas les milliers. Signale seulement une correction de ce genre qui te paraît fausse.
- Une référence juridique de forme inhabituelle mais constante (« 31-I-1°o » à côté de « 31-I-1°-a », « et; 223 O 1 b bis ») : c'est la notation du document. Signale une citation ou un intitulé seulement si le lot même l'imprime ailleurs sous une forme correcte (cite-la dans `indice`).
- Un total qui ne retombe pas sur la somme des lignes visibles quand des cellules valent « nc », « nd », « - » ou « ε » : le total compte des montants non publiés. Les totaux vérifiables sont déjà contrôlés par un outil.
- Les astérisques autour d'une note de tableau (« *** Un signe positif… ** ») : c'est du gras Markdown autour d'un astérisque imprimé.
- Un code ou une référence de forme inhabituelle (« DB5G2222 », « Mission Cohésion des territoires 6-1 ») : c'est en général le PDF tel quel. Ne le signale que s'il y a un indice d'extraction, par exemple un morceau d'une autre cellule collé.
- Un mot isolé en tête de note ou de tableau (« Avertissement ») : c'est une légende, pas un titre manqué.

**Mieux vaut peu de constats sûrs que beaucoup de constats douteux.** Quinze au plus par lot. Si un même défaut revient plusieurs fois, signale-le une fois, et cite les autres identifiants dans `constat`.

## Ce que tu rends

Écris **uniquement** un fichier JSON, au chemin de constats indiqué dans le message, de cette forme :

```json
{
  "lot": "lot-003",
  "constats": [
    {
      "bloc": "p009-b12",
      "page": 9,
      "type": "phrase-coupee",
      "gravite": "moyenne",
      "constat": "Le paragraphe finit sur « à la » ; la suite semble être p009-b13.",
      "extrait": "…sont considérées comme faisant partie de la norme à la",
      "indice": "La phrase s'arrête sur un article, et p009-b13 commence par une minuscule."
    }
  ]
}
```

- `gravite` : `haute` (le sens est faussé, ou une valeur est fausse), `moyenne` (gêne la lecture), `basse` (cosmétique).
- `constat` : **une** phrase courte.
- `extrait` : une citation exacte du Markdown, 80 caractères au plus.
- `indice` : **obligatoire.** Ce qui, dans le texte, fait penser à un défaut : la contradiction et l'endroit qui la montre, le voisin de colonne, le mot qui n'existe pas. Sans indice concret, ne signale pas.
- Rien à signaler : `{"lot": "lot-003", "constats": []}`.

Rédige en français. Pas d'autre champ : le tri se fait ensuite sur le PDF.
