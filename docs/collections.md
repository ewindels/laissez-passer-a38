# Collections, schémas, enregistrements et séries

*Ce document décrit les règles métier propres aux collections actuelles du corpus. Le format générique est dans [docs/format.md](format.md).*

## 1. Les 31 collections

Nommées selon la règle de `docs/format.md`, section 2 (`<racine>/<nature>`).

| Collection | Parseur (`catalogue.json`) | Éditions | Enregistrements | Schémas de famille | Séries alimentées |
| --- | --- | --- | --- | --- | --- |
| `plf/voies-et-moyens-t2` | `voies-et-moyens-t2@2009` (2006–2019), `voies-et-moyens-t2@2021` (2020–2026) | 21 | `depense-fiscale` | `depenses-fiscales-par-impot`, `-par-mission`, `-par-fiabilite`, `-plus-couteuses` | `depenses-fiscales` + 4 indicateurs agrégés |
| `plf/voies-et-moyens-t2-tableur` | `voies-et-moyens-t2-tableur@2020` | 8 (2020–2027, tableur) | `depense-fiscale` (dont les modalités de calcul) | — | `depenses-fiscales` (modalités, contrôle du PDF) |
| `plf/voies-et-moyens-t1` | `voies-et-moyens-t1@2006` | 22 (2006–2027) | `recette-fiscale` (depuis 2023) | `recettes-fiscales` | `recettes-fiscales` |
| `plf/evaluations-prealables` | `evaluations-prealables@2010` | 18 (2010–2027) | `evaluation-prealable` | — | liens vers `depenses-fiscales` |
| `plf/pap-defense` | `pap-rap@2006` | 22 (2006–2027) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| `plf/pap-justice` | `pap-rap@2006` | 22 (2006–2027) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| `plf/pap-recherche` | `pap-rap@2006` | 22 (2006–2027) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| `plf/pap-solidarite` | `pap-rap@2006` | 22 (2006–2027) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| `plf/pap-economie` | `pap-rap@2006` | 22 (2006–2027) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| `plr/rap-defense` | `pap-rap@2006` | 20 (2006–2025) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| `plr/rap-justice` | `pap-rap@2006` | 20 (2006–2025) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| `plr/rap-recherche` | `pap-rap@2006` | 20 (2006–2025) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| `plr/rap-solidarite` | `pap-rap@2006` | 20 (2006–2025) | — | `credits-par-action`, `indicateurs-performance` | `credits-budgetaires`, `indicateurs-performance` |
| 16 collections de tableurs de budget.gouv.fr (`plr/donnees-chiffrees`, `plf/voies-et-moyens-t1-tableur`, `plf/voies-et-moyens-t1-taxes-affectees`, `plf/voies-et-moyens-t1-mesures-nouvelles`, `plf/voies-et-moyens-t2-top-8`, `-tva`, `-evolution`, `-indicateurs`, `plf/jaune-associations-tableur`, `plf/jaune-cabinets-effectifs`, `plf/jaune-cabinets-historique`, `plf/budget-vert-donnees`, `-consommation`, `-justification`, `plf/maquette-performance`, `plf/resf-tableur`) | générique (`lpa38/tableur.py`) | 59 (PLF 2019–2027, PLR 2023–2025) | — | `credits-par-titre` (`plr/donnees-chiffrees`) | `credits-budgetaires` (`plr/donnees-chiffrees`) |
| `france-strategie/cnepi` | générique | 1 (2021) | — | — | — |
| `cpo/divers` | générique | 2 (2024, rapport et rapport particulier n° 1) | — | — | — |
| `cour-des-comptes/neb-defense` | générique | 4 (2022–2025) | — | — | — |
| `cour-des-comptes/neb-recherche` | générique | 4 (2022–2025) | — | — | — |

## 2. Les 10 schémas de famille (`referentiels/schemas/`)

### `credits-par-action` (PAP et RAP)

Lu **par niveaux** (codes `P178`, `P178-06`, `P178-06-83` ; « Total » vaut `mission` en récapitulation, `programme` en présentation par action et titre). Cinq formes :

- **`programme-et-action`** : récapitulation de la mission par programme et action (une rangée par entité avec exercices en colonnes, ou deux lignes par entité : LFI N-1 / PLF N aux PAP depuis 2023, prévision / consommation aux RAP depuis 2007).
- **`programme-et-titre`** : récapitulation par programme et titre (seul le total de la mission est lu).
- **`action-et-titre`** : présentation d'un programme par action et titre (programme dans l'en-tête de page, AE/CP et exercice souvent dans le titre au-dessus).
- **`premier-euro`** : reprise dans la justification au premier euro (« Éléments transversaux au programme » / « Éléments de synthèse du programme » ; titre 2 et autres titres), reconnue en priorité via son titre au-dessus. Les tableaux de justification par action des RAP récents (colonnes décalées) ne sont pas lus.
- **`total-mission`** : aux RAP, rangées « Total exécution » et « Total prévision » de la récapitulation des crédits et emplois par programme (lue par motifs ; « AE Loi de règlement » et écarts non lus).

Les colonnes aux en-têtes fondus ou dupliqués (`en-tete-fondu`), les rangées avec montants dans le libellé (`plusieurs-montants`) et les rangées en double (`rangee-double`) sont écartées et consignées dans `famille.ecarts`. Les totaux « Crédits ouverts » n'ont pas de phase dans le schéma et ne sont pas lus.

Champs de `credits-par-action.parquet` : `doc`, `tableau`, `rangee`, `colonne`, `forme`, `exercice`, `phase` (`propose`, `vote`, `execute`), `reference` (`plf`, `lfi`, `lfi-yc-fdc`, `prevision-rap`, `execution`), `grandeur` (`ae`, `cp`), `niveau` (`mission`, `programme`, `action`, `sous_action`), `mission`, `programme`, `action`, `sous_action`, `titre` (`T2`, `T3`, `T4`, `T5`, `T6`, `T7`, `hors-T2`, `total`), `intitule`, `montant`, `etat`, `unite` (`€`).

### `credits-par-titre` (données chiffrées des PLR)

Les zips « données chiffrées » des lois relatives aux résultats (PLR 2023 et suivants) donnent, en CSV, les crédits du budget général par mission, programme et titre (titre 2, autres titres), à l'euro et au centime. Deux formes, reconnues au nom de l'onglet (`Annexe1-Etat_AE-<année>`, `Annexe1-Etat_CP-<année>`), lues par libellé (`"rangees": "toutes"`) : une rangée par programme et titre, la mission, le programme (le code « - 105 » en fin d'intitulé donne `P105` ; `codes`) et le titre (`T2`, `hors-T2`) en colonnes de texte. Seules la LFI (`vote`, `lfi`) et la consommation (`AE_Consommees`, `Depenses_constatees` : `execute`, `execution`) sont lues, pour l'année du document : les crédits ouverts et leurs mouvements n'ont pas de phase, comme dans `credits-par-action`. Les autres annexes (comptes spéciaux, recettes, titre et catégorie, dépenses fiscales, budgets annexes) ne sont pas lues.

### `emplois-par-categorie` (PAP et RAP)

Lu par la lecture générique (`schemas.lire_libelles`), une rangée par catégorie d'emplois (première colonne « Catégorie d'emploi(s) » : « Titre et catégorie » est un tableau de crédits, « Catégorie » seule un tableau d'effectifs par action), dans la justification au premier euro d'un programme. Trois formes, reconnues à leurs colonnes :

- **`schema-emplois`** (colonnes « Sorties » et « Entrées ») : évolution des emplois en ETP de l'année du document ; sorties, entrées et schéma d'emplois (solde). La nature n'est imprimée que pour « Schéma d'emplois Prévision PAP » aux RAP ; ailleurs, la série la déduit du document (PAP : prévision, RAP : réalisation).
- **`plafond-pap`** (colonnes « Plafond autorisé » et « Demandés ») : emplois rémunérés en ETPT ; plafond autorisé en LFI N-1, plafond demandé au PLF N, et, aux PAP anciens (2008), l'exécution N-2.
- **`realisation-rap`** (colonnes « Réalisation » et « LFI ») : emplois rémunérés en ETPT ; LFI (+ LFR) et réalisation de l'année, réalisation de l'année d'avant.

Les colonnes d'effets (périmètre, transferts, corrections techniques, impact des schémas d'emplois), d'écart, de mois moyens et de crédits ne sont pas lues. L'année se lit dans l'en-tête (`requis`) pour les ETPT, et vaut celle du document pour l'évolution des emplois.

### Tableaux récapitulatifs du *Voies et moyens* tome II (4 schémas)

Imprimés dans la présentation générale depuis le PLF 2009 et lus **par libellé** :

| Schéma | Formes et colonnes reconnues | Rangée | Colonnes lues |
| --- | --- | --- | --- |
| `depenses-fiscales-par-impot` | `par-impot` : Impôt · Coût N-2 · Coût N-1 · Coût N | `impot` (dont lignes « dont ») | `cout` |
| `depenses-fiscales-par-mission` | `par-mission` : Mission · Coût · Nombre (depuis 2023 : · CP · Ratio) | `mission` | `cout`, `nombre` (`mesures`), `credits-paiement` (`prevision`), `ratio` (`%`) |
| | `ecart-mission` (depuis 2023) : Mission · Prévision PLF N-1 · Exécution PLF N · Évolution spontanée · Changement de méthode · Commentaire | `mission`, `commentaire` | `cout` (`prevision`, `realisation`), `ecart-evolution-spontanee`, `ecart-changement-methode` |
| `depenses-fiscales-par-fiabilite` | `par-fiabilite` : Fiabilité · PLF N | `fiabilite` | `nombre` (`mesures`) |
| `depenses-fiscales-plus-couteuses` | `plus-couteuses` : Ordre · Numéro · Mesure · Chiffrage pour N | `rang`, `numero`, `intitule` | `cout` |

### `indicateurs-performance` (PAP et RAP)

Une forme (`indicateur`), reconnue à une colonne « Unité » parmi les trois premières suivie d'une colonne datée ou « Cible », lue **par libellé** (une rangée par ligne non vide) : `intitule` (brut, appels de note compris), `unite` et `atteinte_cible` aux RAP récents. Si « Unité » est la première colonne, la rangée représente l'indicateur entier. Les lignes d'en-tête répétées ou vides sont ignorées ; les lignes sans unité qui complètent des cellules vides continuent la rangée du dessus (`ligne`).

Chaque colonne datée porte `grandeur: "valeur"`, `nature` si imprimée (`realisation`, `realisation-provisoire`, `prevision`, `prevision-actualisee`, `cible`), `reference` (« PAP 2025 », « LFI 2008 »…) et `exercice` (année hors référence). Le contexte (`famille.contexte`) lit autour du tableau, uniquement en section performance : `niveau` (`mission` ou `programme`), `programme`, `objectif_numero`, `objectif`, `indicateur_numero`, `indicateur`, `point_de_vue`, `methodologie`, `analyse`, ou `suite`.

### `recettes-fiscales` (*Voies et moyens* tome I)

Cinq formes lues **par libellé** avec rangées assemblées (grandeur `recette`, `nature` `realisation` ou `prevision`, `reference` parmi `execution`, `lfi`, `lfi-lfr`, `lfr`, `revise`, `plf`, `exercice` imprimé ; écarts et variations ignorés) :

| Forme | Reconnue à | Rangée | Colonnes |
| --- | --- | --- | --- |
| `synthese` (PLF 2006–2022) | unité « millions », colonne « Désignation des recettes » | `libelle`, `intitule`, `categorie` par section (`brut`, `remboursements-degrevements`, `net`, `non-fiscal`, `prelevement`, `autre`) | Exécution N-2, initiale/LFR N-1, révisée N-1, proposée N (LFI et LFI+LFR empilés en 2021–2022) |
| `synthese-md` (depuis PLF 2020) | « Md€ » en tête, « Exécution » / « Révisé » / « PLF », rangée « Recettes fiscales nettes » | `libelle`, `categorie` (`net`, `non-fiscal`, `autre`) | Exécution N-2, LFI/LFR/Révisé N-1, PLF N ; `unite` en tête |
| `sous-tableau` (depuis PLF 2019) | « En Md€ » ou « en M€ » en tête, « Exécution » et « Prévision » | `libelle`, `categorie` par libellé (brut, net, remboursements) | Exécution N-2, Prévision N-1 (`revise`), Prévision N (`plf`) |
| `ligne` (PLF 2006–2022) | unité « milliers », rangée de code `1xxx` | `code`, `libelle`, `intitule`, `groupe`, `categorie: "brut"` | comme `synthese` |
| `ligne-tableur` (classeurs, depuis PLF 2023) | onglet « RFN », « RNF » ou « R&D » (pas les « _format_courant » du PLF 2027) ; lecture générique, avant les formes du PDF, qui ne s'appliquent pas aux onglets (`sauf`) | `code`, `intitule` (colonnes de texte) ; la catégorie vient du code (`1xxx` brut, `2xxx` non fiscal, `200-…` remboursements) | comme `ligne` ; la révisée N-1 prend la première année imprimée (« révisée pour 2024 PLF 2025 ») ; unité de la note au-dessus du tableau, montants exacts (`exactes`) |

### `montants` (un montant annuel par entité nommée)

Un seul schéma pour tous les tableaux de même structure (une rangée par entité, une colonne par exercice, nature et référence), quel qu'en soit le thème. Il liste ses **lecteurs** : chacun a ses `collections`, son `domaine` (le thème, posé sur le tableau : `famille.domaine`), son unité et ses formes. `schemas.du_parseur` ne garde, pour un document, que les lecteurs qui visent sa collection, et l'empreinte de construction ne porte que sur eux : ajouter un lecteur ne reconstruit que ses collections. Lu par `lpa38/collection/montants.py`, qui délègue à chaque lecteur puis pose le domaine, et l'unité sur les colonnes qui n'en disent pas. Ses `champs` sont des noms du catalogue (`referentiels/composants.json`). Les collections écrivent `montants.parquet` (colonne `domaine`).

| Lecteur | Domaine | Collections | Formes | Lu par |
| --- | --- | --- | --- | --- |
| `exonerations-sociales` | `protection-sociale` | `plfss/annexe-exonerations` | `robss`, `hors-robss` (tableaux pluriannuels ou avant/après mesures, par champ), `asso` (répartition par champ pour une année : Total ASSO, ROBSS, hors ROBSS) ; grandeur `cout`, `M€` en droits constatés | `social_schemas.lire_exonerations` |
| `recettes-sociales` | `protection-sociale` | `ccss/comptes-securite-sociale` | `itaf` : synthèse des contributions sociales (hors CSG), impôts et taxes bruts affectés (section 1.4, éditions 2020–2026) ; grandeur `recette`, `M€` | `social_schemas.lire_recettes` |
| `composante-carbone` | `environnement` | `plf/jaune-budget-vert`, `plf/divers` | `chronique-recettes` : recettes fiscales nettes de la composante carbone depuis 2014 (`reference` `constate` ou `provisoire` selon la note de bas de tableau) ; grandeur `recette`, `Md€` | déclaratif |
| `taxes-affectees-operateurs` | `operateurs-de-l-etat` | `plf/jaune-operateurs` | `ta-operateurs` (Opérateurs \| Prévision N-1 \| Prévision PLF N, en euros, PLF 2022–2027 ; « PLF 26 » sans année à quatre chiffres : exercice N), `ta-operateurs-mission` (avec mission et programme, M€, PLF 2021), `ta-affectataires` (perçu N-2, à percevoir N-1 et N, M€, PLF 2019) ; grandeur `recette` | déclaratif |
| `taxes-affectees` | `budget-de-l-etat` | `plf/voies-et-moyens-t1-taxes-affectees` | `ta-beneficiaires` (annexe en tableur du tome I, PLF 2020–2027 : une rangée par bénéficiaire et par taxe, en euros ; colonnes de texte des codes et libellés du bénéficiaire et de la taxe, lues par leur chemin d'en-tête ; rendement, plafond et reversement au budget général de N-2, N-1 et N) ; grandeurs `recette`, `plafond`, `reversement` | déclaratif |
| `soldes-securite-sociale` | `protection-sociale` | `ccss/comptes-securite-sociale` | `soldes-rg-fsv` (2013–2024 : branches du régime général et FSV), `soldes-robss-fsv` (2025–2026 : régime général par caisse, autres régimes de base et FSV) ; grandeur `solde`, `Md€` | déclaratif |
| `amendes-radars` | `budget-de-l-etat` | `plf/jaune-afitf-radars` | `recettes-amendes` (origine des amendes radars et circulation, `recette`), `affectation-amendes` (répartition par affectataire : collectivités, désendettement, radars, AFITF, FIPD, PVe, FMIS, ANTAI, `depense`), `M€` | déclaratif |
| `politiques-transversales` | `budget-de-l-etat` | 23 collections `plf/dpt-*` | `dpt-total-credits` : total des crédits (AE et CP, Exécution N-2, LFI(+LFR) N-1, PLF N, `€` convertis en `M€`) consacrés à chaque politique transversale (PLF 2019–2027) | déclaratif |
| `cpf` | `formation-professionnelle` | `plf/jaune-formation-professionnelle`, `caisse-des-depots/rapport-cpf`, `senat/divers`, `cour-des-comptes/divers`, `france-competences/divers` | `budget-france-competences` (emplois de France compétences consacrés au CPF, `M€`), `depenses-cdc` (dépenses constatées et prévues par la CDC, `Md€`), `entrees-cpf` (entrées en formation : ensemble, demandeurs d'emploi, actifs occupés) | `cpf_schemas.lire_cpf` |
| `depenses-fiscales-par-revenu` | `fiscalite` | `plf/voies-et-moyens-t2-top-8` | `repartition-rfr` : par dépense fiscale (onglet « Dépense fiscale n° … ») et par année d'incidence budgétaire (titre au-dessus du tableau), borne inférieure de RFR, foyers concernés (parfois en milliers) et coût (M€) de chaque décile, et leur total ; grandeurs `seuil`, `beneficiaires`, `cout` | `collection/vm_t2_revenus.py` |
| `prime-partage-valeur` | `protection-sociale` | `urssaf/primes-exceptionnelles-par-an`, `urssaf/ppv-par-an`, `urssaf/bulletins-ppv`, `dares/divers`, `insee/divers` | `primes-exceptionnelles-par-an` (une rangée par année : montant et salariés bénéficiaires de la PEPA et de la prime Covid), `ppv-par-an-champ` (une rangée par champ et par année : montant et salariés bénéficiaires de la PPV), `bulletin-ppv-cadrage` et `bulletin-ppv-source-cadrage` (bulletins PPV de l'Urssaf : l'année qui précède le bulletin, exercice `N-1` ; la rangée 2022 du bulletin 2024, qui comprend la Pepa, n'est pas lue), `dares-ppv-taille` (Dares Focus PPV 2023, ensemble des entreprises, exercice `N-3`, bénéficiaires en milliers), `insee-ppv-branches` (Insee, rangée Ensemble du second semestre 2022) ; `€` convertis en `M€`, `salariés` | déclaratif |
| `maprimerenov` | `logement` | `plf/jaune-renovation-energetique` | `credits-anah-renovation` (crédits de paiement versés à l'Anah par les programmes 174, 362 et 135 pour les aides à la rénovation énergétique, `cp`, `M€`, PLF 2026–2027 ; le tableau du PLF 2025, limité à la prime de transition énergétique, n'est pas lu), `logements-maprimerenov` (ligne « Total MaPrimeRénov' », `nombre`, `logements`, PLF 2024–2027) | déclaratif |
| `minima-sociaux` | `protection-sociale` | `drees/minima-sociaux-tableurs` | `depenses-minima` (dépenses par dispositif, `depense`, `M€ constants 2025`), `allocataires-minima-metropole` et `allocataires-minima-france` (allocataires au 31 décembre), `allocataires-prime-activite-metropole` et `allocataires-prime-activite-france` ; `exercice_repete` : une année imprimée deux fois donne à la colonne de gauche la référence `ancienne-methode` | déclaratif |

Un lecteur **déclaratif** n'a pas de Python : ses formes (`reconnaitre`, `colonnes`, `libelle`, `selon_exercice`…) sont lues par `schemas.appliquer`, comme celles d'un schéma simple (`montants.py` l'appelle sur les seules formes du lecteur). Un lecteur Python ne sert qu'aux mises en page que les motifs ne savent pas lire.

Un lecteur qui fait une série porte sa section **`serie`** : `cle` (modèle) ou `cles` (par grandeur et périmètre), `unites` (conversion `Md€`/`k€`/`€` → `M€`), `attributs` de l'entité, `sommes`, `resume` (colonnes de la vue `resume`), `groupes` (découpage optionnel de la vue `cles`), `meta`. `series/chroniques.py` les construit toutes ; `lpa38 series` les connaît par le schéma. Un nouveau thème de même structure est un lecteur de plus, en JSON, pas un schéma ni un module.

## 3. Les 3 types d'enregistrements (`enregistrements.jsonl`)

### `depense-fiscale` (*Voies et moyens* tome II)

Produit par `voies-et-moyens-t2@2021` (fiches, depuis 2020), `voies-et-moyens-t2@2009` (listes, 2006–2019) et `voies-et-moyens-t2-tableur@2020` (tableur « Liste des dépenses fiscales », depuis 2020 : un onglet par champ, une rangée par mesure). Le tableur donne aussi les modalités de calcul de l'impôt, que le PDF ne chiffre plus depuis 2020 : `perimetre: "modalite-calcul"` et `plf_declassement`. Ses `sources` visent le tableau de l'onglet (`plf-2024-vm-t2-tableur#p002-t003`) et `cellules` la rangée (`{"chiffrages": {"tableau": "p002-t003", "rangee": 79}}`). Sans année dans l'en-tête (PLF 2020, onglet des modalités), les colonnes valent N-2, N-1 et N.

```json
{
  "type": "depense-fiscale",
  "numero": "110256",
  "intitule": "Réduction d'impôt au titre des investissements…",
  "rubriques": ["Impôt sur le revenu", "Calcul de l'impôt", "Réductions d'impôt et crédits d'impôt"],
  "finalite": "Aider certains espaces géographiques (Outre-mer)",
  "chiffrages": [
    { "annee": 2024, "nature": "realisation", "brut": "15", "valeur": 15, "etat": "chiffre", "unite": "M€" },
    { "annee": 2025, "nature": "prevision",   "brut": "12", "valeur": 12, "etat": "chiffre", "unite": "M€" },
    { "annee": 2026, "nature": "prevision",   "brut": "12", "valeur": 12, "etat": "chiffre", "unite": "M€" }
  ],
  "creation": 2009,
  "derniere_modification": 2024,
  "fin_fait_generateur": 2029,
  "fin_incidence_budgetaire": 2030,
  "beneficiaires": { "brut": "891 Ménages", "nombre": 891, "unite": "Ménages" },
  "fiabilite": "tres-bonne",
  "norme_reference": "Absence de réduction d'impôt",
  "methode_chiffrage": "Simulation",
  "references": [{ "brut": "code général des impôts 199 undecies C", "texte": "code général des impôts", "article": "199 undecies C", "entite": "cgi:199-undecies-C" }],
  "mission_programme": { "brut": "Outre-mer/ P123 Conditions de vie outre-mer", "mission": "Outre-mer", "programme": "P123", "intitule_programme": "Conditions de vie outre-mer" },
  "sources": { "titre": "plf-2026-vm-t2#p061-y096", "finalite": "plf-2026-vm-t2#p061-y124", "chiffrages": "plf-2026-vm-t2#p061-t137", "champs": "plf-2026-vm-t2#p061-y225" },
  "page": 61
}
```

- **États d'un chiffrage** : `chiffre`, `epsilon` (`ε`, < 0,5 M€), `non-chiffre` (`nc`), `non-disponible` (`nd`), `sans-objet` (`-`, ou `_` aux PLF 2006–2008). Les valeurs non chiffrées ont `valeur: null`.
- **`sources`** : `titre`, `finalite`, `chiffrages`, `champs` (et `champs_suite` / `autres_suite` pour une fiche coupée par un saut de page).
- **Références juridiques** : les listes d'articles d'un même code sont découpées en une entrée par article ; les subdivisions d'un même article restent groupées. `brut` et `article` gardent le texte imprimé ; seul `entite` est normalisé (`cgi:31-I-1°-o`, `cibs:…`, `cdouanes:…`).

### `evaluation-prealable` (évaluations préalables du PLF)

Tiré des blocs après corrections par `evaluations-prealables@2010` (`lpa38/collection/evaluations_prealables.py`).

```json
{
  "type": "evaluation-prealable",
  "numero": "4",
  "article": "Article 4",
  "intitule": "Aménagement de l'assiette de taux réduit de TVA applicable aux services de presse en ligne",
  "dispositif": ["p026-y140", "p026-y185"],
  "sections": [
    { "numero": "1", "titre": "Diagnostic des difficultés à résoudre et objectifs de la réforme envisagée", "blocs": ["p026-y310"] },
    { "numero": "4.2.1", "titre": "Incidences budgétaires (coûts/économies nets de la mesure proposée)", "blocs": ["p029-y240", "p029-t290"] }
  ],
  "incidences_budgetaires": ["p029-t290"],
  "references": [{ "entite": "cgi:298-septies", "zones": ["dispositif", "3.2"], "source": "plf-2018-ep#p026-y140" }],
  "depenses_fiscales": [],
  "sources": { "titre": "plf-2018-ep#p026-y098", "dispositif": "plf-2018-ep#p026-y140", "incidences_budgetaires": "plf-2018-ep#p029-y240" },
  "page": 26
}
```

- **`numero`** : numéro d'article normalisé, propre à chaque édition (`sources.titre_suite` si l'intitulé continue dans les titres suivants).
- **`dispositif`** : blocs entre le titre d'article et « Évaluation préalable de l'article ».
- **`sections`** : sections du plan LOLF (`1` à `6.3`, ordre croissant ; `numero: null` pour un article sans plan).
- **`incidences_budgetaires`** : ids des tableaux de la section `4.2.1` (non interprétés).
- **`references`** : articles `cgi:`, `cibs:`, `cdouanes:` modifiés, créés ou abrogés dans le dispositif (hors citations entre guillemets et ancres positionnelles) et la section `3.2` (`3.1` au PLF 2010).
- **`depenses_fiscales`** : numéros à 6 chiffres explicitement cités en sections `3.2`, `4.2.1` ou `4.3`.
- Contrôle dédié : `coherence-sommaire`.

### `recette-fiscale` (*Voies et moyens* tome I, depuis PLF 2023)

Tiré des blocs après corrections par `voies-et-moyens-t1@2006` (`lpa38/collection/vm_t1.py`) lorsqu'aucun tableau `ligne` n'est présent : chaque sous-section « `<Intitulé>` (ligne `XXXX`) » donne un enregistrement `numero: "ligne:XXXX"` (deux pour une double ligne `1705-1706`) avec son `groupe` et les trois montants en M€ de ses parties (`execution` N-2, `revise` N-1, `plf` N). Le contrôle `ordre-lecture` vérifie qu'au moins un tableau récapitulatif est lu.

## 4. Les 19 séries et leurs référentiels (`series/`, `referentiels/entites/`)

### `depenses-fiscales`

Suit le coût et le nombre de bénéficiaires de chaque dépense fiscale (PLF 2006–2026) ainsi que son état par édition (`etats`) et ses liens avec les évaluations préalables (`evaluations`).

- **Clé** : `df:<numéro courant>` (avec `-<millésime>` si un numéro a été réutilisé pour une autre mesure). Une rupture coupe une suite lorsque l'intitulé diffère à plus de 50 %, qu'aucune `entite` juridique n'est commune, et qu'il y a un trou d'édition ou une année de création différente.
- **Coût** (`grandeur: "cout"`) : on conserve tous les points (jusqu'à trois éditions par année : prévision N, révisée N+1, réalisation N+2). Avant 2020, la nature est déduite et prouvée dans `serie.json` (`en-tete` 2006–2008, `interpretee` 2009–2017, `texte` 2018–2019, `imprimee` depuis 2020).
- **Bénéficiaires** (`grandeur: "beneficiaires"`) : un point par édition (année N-2, prouvée dans `serie.json`, `null` en 2006–2008) ; `categorie` normalisée (`menages`, `entreprises`, `entreprises-et-menages`, `locaux`, `parcelles`, `vehicules`) ; états `chiffre`, `non-determine`, `sans-nombre`, `vide`, `absent`.
- **États** (`etats`) : vue homogène par édition (`perimetre` `depense-fiscale` ou `modalite-calcul` hors totaux, `impot`, `rubriques`, `finalite`, `mission`, `missions_subsidiaires`, `fiabilite`, `methode_chiffrage`, `changement_methode`, `norme_reference`, `creation`, `derniere_modification`, `fin_fait_generateur`, `fin_incidence_budgetaire`, `references`, `categorie_beneficiaires`).
- **Tableur** (`series/depenses_fiscales_tableur.py`) : depuis le PLF 2020, les modalités de calcul viennent du tableur de la même édition ; pour les dépenses fiscales, la fiche du PDF fait foi et le tableur la contrôle (anomalies `ecart-tableur`, `absente-tableur`, `absente-pdf`).
- **Liens `evaluations`** (`series/depenses_fiscales_ep.py`) : relie chaque mesure aux articles `evaluation-prealable` par référence juridique commune (article entier cité par ≤ 5 mesures, ou subdivision unique) ou par numéro à 6 chiffres explicite.
- **Référentiel** `referentiels/entites/correspondances-depenses-fiscales.json` : `renumerotations`, `ruptures`, `continuites`, `fusions`, `scissions`, `ecarts_reconnus` (chacun avec `source` et `pourquoi`).
- **Anomalies** : `aberrant` (facteur ≥ 10 au-dessus de 5 M€, isolé dans sa fiche), `trou` (hors déclassements), `rupture-a-verifier`, `renumerotation-candidate`, `doublon`, `etat-autre`, `referentiel-introuvable`. Pour information : `revision-forte`, `rupture-regle`.

### Indicateurs agrégés des dépenses fiscales (4 séries)

Alimentées par les 4 schémas récapitulatifs du *Voies et moyens* tome II (PLF 2009–2026 ; 2006–2008 sans tableau agrégé et 2020 en images sont reconnus comme `trou-edition`) :

| Série | Clé | Grandeurs |
| --- | --- | --- |
| `depenses-fiscales-par-impot` | `impot:<libellé>` (ou `impot:<impôt>/<ligne>`) | `cout` (N-2, N-1, N, au périmètre de l'édition N) |
| `depenses-fiscales-par-mission` | `mission:<libellé>` | `cout` (N), `nombre`, `credits-paiement`, `ratio` ; pour N-2 : `cout` prévu/exécuté, `ecart-evolution-spontanee`, `ecart-changement-methode` |
| `depenses-fiscales-par-fiabilite` | `fiabilite:<libellé>` | `nombre` |
| `depenses-fiscales-plus-couteuses` | `df:<numéro courant>` | `cout` (N), `rang` |

- **Référentiel** `referentiels/entites/indicateurs-depenses-fiscales.json` : `renommages`, `fusions`, `distinctes`, correspondances de rubriques (`impots.rubriques`), numéros imprimés faux (`plus_couteuses.numeros`), `ecarts_reconnus`.
- **Contrôles** : `somme-impot` et `somme-mission` (somme des fiches rattachées, avec dernier chiffrage connu pour les fiches `nc`, tolérance ±0,5 par fiche), `rubrique-sans-ligne`, `mission-sans-ligne`, `total-impot-mission`, `ecart-fiche`, `numero-introuvable`, `renommage-candidat`, `trou-edition`, `annee-sans-preuve`.

### `indicateurs-performance` et nomenclature budgétaire

Série globale pour toutes les collections PAP/RAP (`pap-rap@2006`), alimentée par le schéma `indicateurs-performance` et son contexte (`famille.contexte`).

- **Clé** : `ind:<programme|mission>:<slug>` (une courbe par sous-indicateur ; les indicateurs de mission qui reprennent un programme portent `repris_de`).
- **Valeurs** : `etat` (`chiffre`, `vide`, `non-determine`, `non-connu`, `non-disponible`, `sans-objet`, `non-significatif`, `renvoi`, `seuil`, `intervalle`, `autre`), durées `HhMM` converties en heures décimales, `precision` (`provisoire`, `semi-definitif`, `estime`, `prevision`, `simulation`, `renvoi`, `autre`), `atteinte_cible` aux RAP récents. `nature_lue` vaut `imprimee` ou `interpretee`. Les `etats` gardent les liens `methodologie` et `analyse`.
- **Référentiels** :
  - `referentiels/entites/nomenclature-budgetaire.json` : programmes (`programme:PNNN`), anciens intitulés et rattachement aux missions (`mission:<slug>`), partagé entre `depenses-fiscales`, `indicateurs-performance` et `credits-budgetaires`.
  - `referentiels/entites/correspondances-indicateurs-performance.json` : renommages, `migrations` programme/mission, `ecarts_reconnus`.
- **Contrôles** : `rapprochement-pap-rap`, `migration-candidate`, `valeurs-non-lues` (motifs `etat: "autre"` contenant un chiffre, ≥ 5 occurrences).

### `recettes-fiscales`

Alimentée par le schéma `recettes-fiscales` et les enregistrements `recette-fiscale` (*Voies et moyens* tome I, PLF 2006–2027), et depuis le PLF 2023 par les classeurs du tome I (`plf/voies-et-moyens-t1-tableur`, forme `ligne-tableur` : 156 à 168 lignes par édition, recettes non fiscales et remboursements compris, là où le texte du PDF n’en donne que 14 à 48).

- **Source des points** : `synthese` (ou, depuis 2023, `synthese-md` complétée par `sous-tableau` pour les lignes absentes de la synthèse), puis `ligne` (ou sous-sections en texte depuis 2023). Toutes les valeurs sont converties en `M€`.
- **Clés** : `recette:<slug>` pour un agrégat de synthèse (`rd-` pour les remboursements, `-brut` en section A) ; `recette:ligne-<NNNN>` pour une ligne budgétaire à 4 chiffres.
- **Référentiel** `referentiels/entites/correspondances-recettes-fiscales.json` : `renommages`, `changements_perimetre`, `ecarts_reconnus`.
- **Contrôles** : `somme-recettes-fiscales`, `coherence-ligne-synthese` (PDF seuls), `rupture-intitule` (l'intitulé du PDF d'une année, celui du tableur à défaut), `aberrant` / `revision-forte`, `etat-autre`, `ecart-tableur` (le tableur contre le PDF de la même édition, ligne, année et référence, à l'arrondi des deux près : 318 montants comparés aux PLF 2023–2027 ; la ligne 1753, nette au texte du PDF et brute au tableur, est un écart reconnu ; trois montants mal choisis dans le texte du PLF 2026 sont signalés).

### `credits-budgetaires`

Série globale pour toutes les collections PAP/RAP (`pap-rap@2006`), alimentée par le schéma `credits-par-action`, et par les données chiffrées des PLR (schéma `credits-par-titre`, depuis 2023).

- **Source des points** : `programme-et-action` (missions, programmes, actions ; les sous-actions `NN-MM` des PAP depuis 2023 sont exclues pour rester homogène avec les RAP), complété par `programme-et-titre` (PAP) et `total-mission` (RAP) pour le total de mission, et par un lecteur de secours pour les actions regroupées du PAP 2006. Le détail par titre budgétaire (`titre` : `T2`, `T3`, `T4`, `T5`, `T6`, `T7`, `hors-T2`) vient d'`action-et-titre`, complété par `premier-euro` en l'absence de présentation par titre ; un point sans `titre` vaut tous titres (ne pas additionner les deux). Les PLR (`document_type` `plr`) donnent pour chaque programme du budget général la LFI et la consommation par titre (`T2`, `hors-T2`), arrondies à l'euro (`brut` garde les centimes) ; ils n'entrent pas dans les sommes et ne créent pas d'intitulé suivi (`rupture-intitule`).
- **Clés** : `mission:<slug>`, `programme:PNNN`, `action:PNNN-NN` (avec `-<millésime>` si un code est réutilisé après une rupture).
- **Grandeurs et unité** : `ae` et `cp`, en euros exacts (`€`), `nature` (`prevision` ou `realisation`), `reference` (`plf`, `lfi`, `lfi-yc-fdc`, `prevision-rap`, `execution`), `etat` (`chiffre`, `sans-objet`, `autre`).
- **Référentiel** `referentiels/entites/correspondances-credits-budgetaires.json` : renommages, `changements_perimetre`, `ruptures`, `ecarts_reconnus`.
- **Contrôles** : `somme-actions-programme`, `somme-programmes-mission`, `point-double`, `rupture-intitule`, `etat-autre`, `ecart-plr` (le PLR contre le PAP ou le RAP de la même année, programme par programme : un point par titre contre le même titre, un point tous titres contre la somme des deux titres, à un euro par terme près). Aux PLR 2023–2025, 1 995 montants comparés, 16 écarts : le RAP imprime bien ce qu'on lit, les deux sources diffèrent (écarts reconnus). Un PAP ou un RAP suivant redit l'année au périmètre de la sienne : il n'est pas comparé.

### `emplois`

Série globale pour toutes les collections PAP/RAP, alimentée par le schéma `emplois-par-categorie` (`lpa38/series/emplois.py`), calculée après `credits-budgetaires`.

- **Programme d'un tableau** : le tableau ne l'imprime pas. On le lit dans le chemin des titres au-dessus (`nom`), par son numéro (« PROGRAMME 166 : … », « P140 – … », « E 105 : … ») ; sinon (2006 à 2008), c'est le programme du dernier tableau de crédits d'un seul programme avant lui (la justification au premier euro) ; les deux s'accordent sur les 5 855 tableaux où les deux existent. En dernier recours, l'intitulé d'un titre, comparé aux intitulés de programmes de `credits-budgetaires`. La mission vient aussi de `credits-budgetaires`.
- **Clés** : `emplois:PNNN` (la rangée « Total » : tout le programme) et `emplois:PNNN:<catégorie>` (libellé sans code de catégorie, en slug). Une catégorie renommée change de clé.
- **Grandeurs** : `etpt` (plafond ou réalisation, ETPT), `sorties`, `entrees`, `schema-emplois` (ETP) ; `nature`, `reference` (`lfi`, `plf`, `execution`).
- **Référentiel** (s'il en faut un) : `referentiels/entites/emplois.json`, `ecarts_reconnus`.
- **Contrôles** : `programme-introuvable`, `somme-categories` (somme des catégories = total imprimé, à une unité près par catégorie, rangées « dont » exclues).

### Les chroniques : un constructeur pour quatre séries

`exonerations-sociales`, `recettes-sociales`, `composante-carbone` et `cpf` ont la même structure : un montant par entité nommée, × `exercice`, `grandeur`, `nature`, `reference`. Elles sont construites par `lpa38/series/chroniques.py`, où chacune n'est qu'un flux déclaré (`FLUX`) : sa clé (modèle rempli par les dimensions et le slug du libellé, ou table par grandeur et périmètre), l'unité de chaque grandeur (conversion `Md€` → `M€`) et ses contrôles de somme (une dimension, un total, des parties, une portée tableau ou édition, une tolérance). Les contrôles `aberrant` / `revision-forte` (grandeur par grandeur : un plafond ne se compare pas à un rendement) et `rupture-intitule` valent pour toutes. Une cellule « - » donne un point `sans-objet` ; une cellule vide, une évolution en % ou des montants collés n'en donnent pas. Une nouvelle série de même structure est un flux de plus, pas un module.

### `exonerations-sociales`

Alimentée par le lecteur `exonerations-sociales` du schéma `montants` (`referentiels/schemas/montants.json`, collection `plfss/annexe-exonerations`, annexe 5 jusqu'en 2022, annexe 4 depuis 2024 ; éditions 2008–2027, années 2006–2027), en M€ en droits constatés.

- **Clés** : `exoneration:<perimetre>:<slug>` où `<perimetre>` vaut `robss` (régimes obligatoires de base, 2006–2027), `hors-robss` (FNAL, Unédic, Agirc-Arrco, depuis 2018) ou `asso` (Total ASSO = ROBSS + hors ROBSS, depuis 2020).
- **Grandeurs et références** : `cout` (`M€`), `nature` (`realisation` ou `prevision`), `reference` (`constate`, `tendanciel`, `plfss`).
- **Référentiel** : `referentiels/entites/correspondances-exonerations-sociales.json` (`renommages`, `ecarts_reconnus`).
- **Contrôles** : `coherence-perimetres` (`ROBSS + hors-ROBSS ≈ ASSO`), `aberrant` / `revision-forte`, `rupture-intitule`.

### `recettes-sociales`

Alimentée par le lecteur `recettes-sociales` du schéma `montants` (`referentiels/schemas/montants.json`, collection `ccss/comptes-securite-sociale`, section 1.4, éditions 2020–2026, années 2018–2027), en M€.

- **Clés** : `recette-sociale:<slug>` (total `recette-sociale:contributions-sociales-et-recettes-fiscales-brutes`, TVA nette, taxe sur les salaires, taxes sur les tabacs, taxes alcools et boissons, TSA, forfait social, C3S, CSA, CTA, TSCA…).
- **Grandeurs et références** : `recette` (`M€`), `nature` (`realisation` ou `prevision`), `reference` (`constate` ou `prevision`).
- **Référentiel** : `referentiels/entites/correspondances-recettes-sociales.json` (`renommages`, `ecarts_reconnus`).
- **Contrôles** : `somme-recettes-sociales` (somme des lignes = total imprimé, à 1 M€ par ligne près, 2 au moins), `aberrant` / `revision-forte`, `rupture-intitule`. Les libellés du total, même tronqués, sont reliés à sa clé par des `renommages`.

### `composante-carbone`

Alimentée par le lecteur `composante-carbone` du schéma `montants` (`referentiels/schemas/montants.json`, collections `plf/jaune-budget-vert` et `plf/divers`, éditions 2026–2027, années 2014–2025), en Md€.

- **Clé** : `composante-carbone:recettes-nettes`.
- **Grandeur et références** : `recette` (`Md€`), `nature` (`realisation`), `reference` (`constate` ou `provisoire` selon la note de bas de tableau).
- **Contrôles** : `aberrant` / `revision-forte`.

### `taxes-affectees-operateurs`

Alimentée par le lecteur déclaratif `taxes-affectees-operateurs` du schéma `montants` (collection `plf/jaune-operateurs`, PLF 2019 et 2021–2027 ; le tableau du PLF 2020 n'a pas d'en-tête lisible), en M€ (les montants en euros des PLF 2022 et suivants sont convertis).

- **Clés** : `taxe-affectee-operateur:<slug>` (un opérateur : AFITF, agences de l'eau, ANAH, CNC, France compétences, SGP…) et `taxe-affectee-operateur:total`.
- **Grandeurs et références** : `recette`, `nature` `prevision` (`reference` `lfi` pour N-1, `plf` pour N) ou `realisation` (`constate`, montant perçu en N-2 au PLF 2019).
- **Référentiel** : `referentiels/entites/correspondances-taxes-affectees-operateurs.json` (`renommages` : sigle seul ou graphie d'un même opérateur, total sous trois libellés, Société du Grand Paris devenue Société des grands projets ; `ecarts_reconnus`).
- **Contrôles** : `somme-taxes-affectees` (somme des opérateurs = total imprimé), `aberrant` / `revision-forte`, `rupture-intitule`.

### `taxes-affectees`

Alimentée par le lecteur déclaratif `taxes-affectees` du schéma `montants` (collection `plf/voies-et-moyens-t1-taxes-affectees`, PLF 2020–2027 ; « ressources affectées » en 2027), en M€ (les euros imprimés sont convertis). Environ 260 à 300 couples bénéficiaire × taxe par édition, 412 en tout.

- **Clés** : `taxe-affectee:<code bénéficiaire>-<code taxe>`, les deux codes du classeur, stables d'une édition à l'autre ; intitulé « bénéficiaire — taxe » (modèle `intitule` du lecteur).
- **Grandeurs et références** : `recette` (`realisation` / `execution` pour N-2, `prevision` / `revise` pour N-1, `prevision` / `plf` pour N), `plafond` (`lfi` pour N-2 et N-1, `plf` pour N), `reversement` (comme `recette`).
- **Référentiel** : `referentiels/entites/correspondances-taxes-affectees.json` (`ecarts_reconnus` : taxes et bénéficiaires renommés sous le même code, surtout au PLF 2026 ; quatre prévisions éloignées de l'exécution, telles que publiées).
- **Contrôles** : `aberrant` / `revision-forte` (grandeur par grandeur), `rupture-intitule`.

### `depenses-fiscales-par-revenu`

Alimentée par le lecteur `depenses-fiscales-par-revenu` du schéma `montants` (collection `plf/voies-et-moyens-t2-top-8`, PLF 2022–2027 : classeur « Top 8 » du tome II des Voies et moyens). Six dépenses fiscales de l'impôt sur le revenu (110201, 110203, 110246, 110261, 120401, 130201), années d'incidence budgétaire 2018 à 2025 ; chaque édition redonne les années précédentes.

- **Clés** : `depense-fiscale-revenu:<code de la dépense fiscale>:<tranche>`, tranche `1` à `10` (déciles de revenu fiscal de référence) ou `total` (dimension `tranche` du catalogue).
- **Grandeurs** : `cout` (M€, valeur exacte du classeur), `beneficiaires` (`foyers`, convertis depuis les milliers), `seuil` (borne inférieure du décile, en €) ; `nature` `realisation`, `reference` `constate`, `exercice` l'année d'incidence budgétaire. Le total de cette répartition n'est pas le chiffrage de la dépense fiscale : il peut exclure une part (l'avance immédiate du crédit d'impôt pour l'emploi à domicile, selon la note de l'onglet).
- **Référentiel** : `referentiels/entites/correspondances-depenses-fiscales-par-revenu.json` (un écart d'arrondi des foyers en milliers).
- **Contrôles** : `somme-deciles` (les dix déciles font le total, par tableau), `aberrant` / `revision-forte`, `rupture-intitule`. L'onglet Pinel des PLF 2022 et 2023 dit « en k€ » des bornes en euros : lues en euros, signalé.

### `prime-partage-valeur`

Alimentée par le lecteur déclaratif `prime-partage-valeur` du schéma `montants` : les jeux de l'open data Urssaf (DSN) en tableur, collections `urssaf/primes-exceptionnelles-par-an` (PEPA et prime Covid, 2019–2022, jeu figé depuis 2023) et `urssaf/ppv-par-an` (PPV, champ large : secteur privé dans et hors champ des ETE, secteur public). S'y ajoutent les tableurs des bulletins PPV annuels de l'Urssaf Caisse nationale (`urssaf/bulletins-ppv` : PPV 2022, provisoire, et 2023), le Dares Focus sur la PPV en 2023 et l'éclairage Insee sur la PPV du second semestre 2022, chacun sous son propre périmètre.

- **Clés** : `prime:<pepa|prime-covid|ppv>:<périmètre>`, périmètre `secteur-prive-ete`, `secteur-prive-hors-ete` ou `secteur-public` (Urssaf), `secteur-prive-non-agricole` (Dares) ou `branches-marchandes-non-agricoles` (Insee) ; les périmètres ne s'additionnent pas.
- **Grandeurs** : `depense` (montant des primes déclaré par les établissements, `€` convertis en `M€`), `beneficiaires` (`salariés`) ; `nature` `realisation`, `reference` `constate`.
- Ce sont les primes versées, pas le coût des exonérations sociales qui s'y attachent. Le jeu PPV annuel de l'open data ne donne en décembre 2026 que l'année 2025 ; la PPV 2024 n'existe qu'en trimestres (`urssaf/ppv-par-trimestre`, non lu) ; la « PEPA » 2022 de l'open data comprend la PPV de juillet à décembre 2022 (signalés).
- **Contrôles** : `aberrant` / `revision-forte`, `rupture-intitule`.

### `maprimerenov`

Alimentée par le lecteur déclaratif `maprimerenov` du schéma `montants` (Jaune « Rénovation énergétique des bâtiments », PLF 2024–2027, années 2018–2027).

- **Clés** : `maprimerenov:credits-p174`, `maprimerenov:credits-p362`, `maprimerenov:credits-p135` (`cp`, `M€`), `maprimerenov:logements` (`nombre`, `logements`). Le total annuel des crédits n'est pas imprimé : c'est la somme des trois programmes.
- **Natures et références** : `realisation` / `constate` ; `prevision` / `prevision` pour l'année N-1 de l'édition, `prevision` / `plf` pour l'année N.
- **Périmètre** : toutes les aides de l'Anah à la rénovation énergétique, pas la seule prime MaPrimeRénov' ; les crédits sont une estimation conventionnelle, dont la méthode change en 2025 (85 % des crédits versés à l'Anah selon le PLF 2026 ; 75 % des recettes globalisées et 100 % des recettes fléchées selon le PLF 2027). Les ressources propres de l'Anah et les primes engagées n'y sont pas. Les logements de 2018 et 2019 précèdent la création de MaPrimeRénov'.
- **Contrôles** : `aberrant` / `revision-forte`, `rupture-intitule`.

### `minima-sociaux`

Alimentée par le lecteur déclaratif `minima-sociaux` du schéma `montants` : trois classeurs nationaux de l'open data de la Drees (`drees/minima-sociaux-tableurs`, jeu « Minima sociaux, RSA et prime d'activité »).

- **Clés** : `minima-sociaux:<dispositif>:<france|france-metropolitaine>`, dispositif `rsa`, `rmi`, `api`, `aah`, `minimum-vieillesse`, `ass`, `asi`, `ada`, `ata`, `aer`, `rso`, `av`, `ati`, `avfs`, `ensemble` ou `prime-activite`.
- **Grandeurs** : `depense` (France, 2009–2025, `M€ constants 2025`, prime de Noël comprise), `allocataires` (au 31 décembre ; métropole depuis 1990, France depuis 1999). Les euros sont constants : ils ne se comparent pas aux crédits budgétaires, en euros courants. Une édition suivante changera l'année de base : ajouter alors son unité au catalogue et à la forme.
- **Ruptures** : 2009 (ASI), 2016 et 2017 (RSA, AAH, prime d'activité) sont imprimées deux fois ; `reference` `constate` pour la nouvelle méthode, `ancienne-methode` pour l'autre.
- Avant 2011, la dépense du RSA comprend le RMI et l'API ; le RSA activité (2009–2015) n'est compté nulle part. `ensemble` compte des allocations, pas des personnes, et exclut la prime d'activité.
- **Contrôles** : `aberrant` / `revision-forte`, `rupture-intitule`. Total de 2002 (France) incohérent dans la source, signalé.

### `cpf`

Alimentée par le lecteur `cpf` du schéma `montants` (`referentiels/schemas/montants.json`, collections `plf/jaune-formation-professionnelle`, `caisse-des-depots/rapport-cpf`, `senat/divers`, `cour-des-comptes/divers` et `france-competences/divers`, années 2020–2026).

- **Clés** : `cpf:depenses-france-competences` (`M€`), `cpf:depenses-cdc` (`M€`, converties depuis `Md€`), `cpf:entrees` (`entrées`), `cpf:entrees-demandeurs-emploi`, `cpf:entrees-actifs-occupes`.
- **Grandeurs et références** : `depense` (`M€`) et `entrees` (`entrées`), `nature` (`realisation` ou `prevision`), `reference` (`comptes-clos`, `budget-initial`, `budget-rectificatif`, `provisoire`, `constate`, `hypothese-basse`, `hypothese-haute`, `prevision`).
- **Contrôles** : `somme-publics` (`demandeurs-emploi + actifs-occupes ≈ ensemble`), `aberrant` / `revision-forte`.

### `soldes-securite-sociale`

Alimentée par le lecteur déclaratif `soldes-securite-sociale` du schéma `montants` (collection `ccss/comptes-securite-sociale`, éditions 2013–2026, années 2010–2027), en Md€.

- **Clés** : `solde-secu:<slug>` (branches du régime général : `maladie`, `accidents-du-travail`, `retraite`, `famille`, `autonomie`, `regime-general`, `fsv`, `vieillesse-y-compris-fsv`, `regime-general-fsv`, et autres régimes de base depuis 2025).
- **Grandeur et références** : `solde` (`Md€`), `nature` (`realisation` ou `prevision`), `reference` (`constate`, `prevision`, `tendanciel`).
- **Référentiel** : `referentiels/entites/correspondances-soldes-securite-sociale.json` (`renommages` CNAM/CNAM-AT/CNAV/CNAF/CNSA ↔ branches).
- **Contrôles** : `somme-regime-general-fsv`, `somme-robss-fsv`, `aberrant` / `revision-forte`, `rupture-intitule`.

### `amendes-radars`

Alimentée par le lecteur déclaratif `amendes-radars` du schéma `montants` (collection `plf/jaune-afitf-radars`, PLF 2019–2027, années 2017–2025), en M€.

- **Clés** : `amendes-radars:<origine|affectation>:<slug>` (recettes par origine d'amende : forfaitaires radars, majorées radars, sous-total radars, autres amendes, total ; affectation : collectivités territoriales, désendettement, radars/permis, AFITF, FIPD, PVe, FMIS, ANTAI, total).
- **Grandeurs et références** : `recette` (`origine`) et `depense` (`affectation`), `M€`, `nature` `realisation`, `reference` `constate`.
- **Référentiel** : `referentiels/entites/correspondances-amendes-radars.json` (`renommages`, `ecarts_reconnus`).
- **Contrôles** : `somme-origine-amendes`, `somme-affectation-amendes`, `aberrant` / `revision-forte`, `rupture-intitule`.

### `politiques-transversales`

Alimentée par le lecteur déclaratif `politiques-transversales` du schéma `montants` (23 collections `plf/dpt-*`, 146 éditions PLF 2019–2027, années 2017–2027), en M€ (converties depuis les euros imprimés).

- **Clés** : `politique:<dpt-slug>` (les 23 politiques transversales : ville, outre-mer, défense et sécurité nationale, sécurité routière, évasion et fraude fiscales, drogues et conduites addictives, égalité femmes-hommes, immigration et intégration, aide au développement…).
- **Grandeurs et références** : `ae` et `cp` (`M€`), `nature` (`realisation` ou `prevision`), `reference` (`execution`, `lfi`, `lfi-lfr`, `plf`).
- **Contrôles** : `aberrant` / `revision-forte`, `rupture-intitule`.

