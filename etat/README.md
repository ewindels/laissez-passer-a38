# État du corpus

Les problèmes que des détecteurs trouvent dans le corpus, document par document. Écrit par
`python3 -m outils.etat` (`--depuis origin/main` en mode incrémental, ou sans option pour un recalcul complet),
jamais à la main, et mis à jour dans chaque *pull request* qui le change.

- `resume.md` : les points, et les anomalies par détecteur.
- `documents/<chemin du document>.jsonl` : les anomalies d'un document. Un document sans anomalie n'a pas de fichier.

Une ligne par anomalie, triée : son détecteur (`controle`) et son lieu, un `tableau` (`p042-t122`) ou une `page`.
Une contradiction nomme ses `tableaux` (`plf-2026-vm-t1#p028-t129`) et s'écrit chez chacun de leurs documents ;
`hors-vocabulaire` donne aussi le `tag`. Une anomalie par tableau ou par page, quel que soit le nombre de cas.

## À examiner, ou venant de la source

Une anomalie est **à examiner** tant qu'on n'en connaît pas la cause ; c'est le plus souvent notre transcription ou
nos tags. Elle **vient de la source** (`"source": true`) quand le document lui-même se contredit : l'écart est vérifié
sur la page et écrit dans ses `errata`, sans `correct` (`docs/format.md`, section 3.2). L'état le déduit des errata.
Seules `contradiction` et `somme-des-actions` peuvent l'être, et cellule par cellule : un autre écart dans le même
tableau laisse l'anomalie à examiner.

## La règle

Une anomalie nouvelle est utile : elle montre un problème du Markdown, du schéma, des tags ou de la source. **On
ne retire jamais un point pour la faire disparaître** (`docs/points.md`, section 4), et le nombre d'anomalies n'est
pas un score à faire baisser. Le diff de `etat/` montre ce qu'une *pull request* ajoute et règle ; la PR dit d'où
viennent les anomalies nouvelles. Elles n'empêchent pas la fusion. Ce qu'un détecteur voit se suit ici ; les *issues* servent à ce qu'aucun ne voit.

Un détecteur n'entre qu'après 50 anomalies tirées au hasard et vérifiées contre la source, sans faux positif.

## Les détecteurs

| Détecteur | Ce qu'il trouve |
| --- | --- |
| `hors-vocabulaire` | un tag absent du vocabulaire |
| `cascade-de-niveaux` | des rangées sœurs lues en cascade, un « › » de plus à chaque rangée |
| `cellules-indiscernables` | deux cellules d'un tableau avec les mêmes tags de sens |
| `contradiction` | une même valeur (mêmes tags) imprimée différemment dans deux tableaux |
| `somme-des-actions` | un total de programme qui n'est pas la somme de ses actions |
| `caractere-prive` | un caractère de la zone d'usage privé (U+E000 à U+F8FF) |
| `titre-ministre-colle` | un titre qui porte aussi « MINISTRE CONCERNÉ » |
| `titre-numero` | dans un texte de l'Assemblée, un titre fait d'un seul numéro d'alinéa |
| `nombres-isoles` | une page avec trois paragraphes ou plus faits d'un seul nombre, hors tableau |
| `tableau-une-colonne` | un tableau d'une colonne dont deux cellules portent trois nombres ou plus |
| `donnee-en-tete` | des montants lus dans l'en-tête |
| `en-tete-repete` | deux colonnes avec le même en-tête |
| `chevron-seul` | une rangée dont la première cellule n'est que « › » (`docs/format.md`, § 5.5) |
| `montant-en-double` | une cellule qui imprime deux fois le même montant |
| `montant-illisible` | une cellule de nombres et de tirets qui ne se lit pas comme un nombre : rangées fondues, colonnes collées ou montant mal espacé |
| `plusieurs-montants` | plusieurs montants dans une cellule : une suite de chiffres au-delà de 10^15, plusieurs nombres décimaux, ou une cellule que sa rangée et sa colonne disent faite de deux montants |
| `rangee-coupee` | un libellé ou une cellule de texte qui continue sur la rangée suivante |
| `sous-code-sans-niveau` | une sous-action (« 04-60 ») au niveau de son action (« 04 ») |
| `sommaire-en-tableau` | un sommaire (« intitulé \| page ») écrit en tableau |
| `total-hors-tableau` | la rangée « Total » ou « Totaux » d'un tableau lue en paragraphe, avec ses montants |
| `legende-dans-en-tete` | « Autorisations d'engagement » et « Crédits de paiement » fondus dans un seul en-tête de colonne : une légende de lignes (`docs/format.md`, § 5.5) ou deux colonnes |
| `action-en-texte` | l'intitulé « ACTION N° 11 58,6 % » des PAP lu en paragraphe au lieu d'un titre |
| `folio-en-entete` | le numéro de page imprimé gardé dans `entete-page`, sur au moins trois pages (une anomalie par document) |
| `couverture-en-titres` | une page 1 faite seulement de titres `#`, trois au moins, qui redisent l'en-tête YAML (`docs/format.md`, § 4) |
| `titre-courant-en-texte` | le titre courant et le numéro de page lus en paragraphes, en tête d'au moins trois pages (une anomalie par document) |
| `suivi-cp-en-grille` | le formulaire « Suivi des crédits de paiement » des PAP et RAP lu en grille |
| `suivi-cp-bandeau-fondu` | le bandeau « AUTORISATIONS D'ENGAGEMENT » de ce formulaire fondu dans un libellé |
| `masse-salariale-en-texte` | le haut du tableau de la masse salariale des PAP lu en paragraphe |
| `tableau-texte-non-type` | du texte libre hors champ connu (`Titre`, `Unité`, `Champ`, `Lecture`, `Note`, `Source`) dans une région `tableau` |
| `pied-de-tableau-hors-bloc` | un paragraphe `Source :`, `Champ :`, `Lecture :`, `Note :` ou « (+ : excédent ; - : charge) » flottant juste après `<!-- /tableau -->` |
| `note-en-double-page` | deux définitions `[^n]:` de même numéro sur une même page |
| `saut-niveau-titre` | un titre `#` qui saute un niveau par rapport au précédent (`#` → `###`) |
