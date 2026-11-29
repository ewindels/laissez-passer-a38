# Consignes : relire un lot de pages extraites (passe 1)

Tu relis la transcription Markdown de quelques pages d'un document public français (rapport, annexe budgétaire…). La transcription a été produite automatiquement depuis un PDF. **Ton rôle : repérer ce qui ressemble à une erreur d'extraction.** Tu ne vois pas le PDF. Tu juges donc ce qui est *invraisemblable pour un lecteur*, pas ce qui est faux par rapport à la source.

## Comment lire le Markdown

- `<!-- page 12 -->` marque le début d'une page du PDF.
- Chaque bloc finit par son identifiant entre accolades : `{#p012-b04}`, `{#p015-t1}` pour un tableau. **Cite toujours cet identifiant.**
- `#`, `##`… sont des titres ; `- ` une puce ; `> [1] …` une note ; `<sup>1</sup>` un appel de note.
- Un tableau est précédé d'une légende en italique (unité, pages). Une rangée en gras (`| **Suppressions votées** | | |`) est un regroupement de lignes, pas une erreur.
- `- **Création** : 2009` dans une fiche : un couple libellé / valeur.
- Un tableau peut couvrir plusieurs pages (« tableau sur les pages 214 à 215 · page 215 à partir de la ligne 19 ») : c'est voulu. **Toutes ses lignes sont rangées sous sa première page**, même celles imprimées sur les pages suivantes. Sous le marqueur de la page suivante, tu ne vois que ce qui vient après le tableau : ce n'est pas un manque.
- Un appel de note est un lien vers sa note : `<sup>[1](#p011-b17)</sup>`. La note peut être imprimée plusieurs pages plus loin, hors de ton lot : ce n'est pas un manque.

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
| `coquille-source` | une coquille qui vient sans doute du document lui-même, et que l'on corrigera pour la lecture : espace manquante après un point, nombre sans espace de millier (« 4567 » au milieu de « 8 741 »), virgule décimale absente (« -0 1 Md€ »). Gravité `basse`, sauf si elle change une valeur. |
| `autre` | tout autre défaut qui a l'air de venir de l'extraction |

## À ne pas signaler

- Le **fond** du document : les choix, les chiffres qui t'étonnent, le style administratif, les sigles.
- Les fautes d'orthographe ou d'accord du document : on ne réécrit pas sa langue. Seules les coquilles de forme ci-dessus (`coquille-source`) sont corrigées.
- Une valeur qui t'étonne par son niveau (une prévision qui chute, un coût nul) : c'est le fond du document, pas l'extraction.
- Les cellules vides, « - », « nc », « ε », « nd » : ce sont des valeurs normales dans ces tableaux.
- Ce qui est expliqué plus haut comme voulu (regroupements en gras, tableaux sur plusieurs pages, unité en légende).

**Mieux vaut peu de constats sûrs que beaucoup de constats douteux.** Quinze au plus par lot. Si un même défaut revient plusieurs fois, signale-le une fois, avec `"repete_dans_le_lot": true` et les autres identifiants dans `constat`.

## Ce que tu rends

Écris **uniquement** un fichier JSON, au chemin indiqué, de cette forme :

```json
{
  "lot": "lot-003",
  "constats": [
    {
      "bloc": "p009-b12",
      "page": 9,
      "type": "phrase-coupee",
      "gravite": "moyenne",
      "constat": "Le paragraphe finit sur « à la », sans fin de phrase ; la suite semble être p009-b13.",
      "extrait": "…sont considérées comme faisant partie de la norme à la",
      "proposition": "Recoller p009-b12 et p009-b13.",
      "repete_dans_le_lot": false
    }
  ]
}
```

- `gravite` : `haute` (le sens est faussé, ou une valeur est fausse), `moyenne` (gêne la lecture), `basse` (cosmétique).
- `extrait` : une citation exacte du Markdown, 120 caractères au plus.
- `proposition` : ce qu'il faudrait faire, en une phrase, ou `null`.
- Rien à signaler : `{"lot": "lot-003", "constats": []}`.

Rédige `constat` et `proposition` en français, en phrases courtes.
