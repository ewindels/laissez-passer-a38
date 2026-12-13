"""Parseurs de collection : ce qu'une famille de documents ajoute au parseur générique (`lpa38/parseur/`).

Une collection est un module, inscrit dans `PARSEURS` sous le nom que le catalogue donne dans `parseur`.
Il fournit :
- `is_card_page(lines)` : vrai si la page est une page de fiches, que le parseur lit lui-même ;
- `parse_page(page, lines, styles, heading_stack, warnings, etat=None)` : les blocs et les enregistrements
  d'une page de fiches (inutile si `is_card_page` est toujours faux). `heading_stack` est la pile des titres en cours (`parseur.titres.push_heading`), `etat` un dictionnaire propre au document.
Et, si le parseur en a besoin :
- `controles(entry, records, blocks, root)` : ses contrôles, en liste de dictionnaires
  `{"controle": check, "cle": cle, "details": details, "mesure": (ouverts, total)}` ;
  les détails vont dans `controles.json` sous la clé et la mesure alimente l'admission ;
- `site(dossier, meta, records)` : ses pages du site (données, CSV), dans le dossier du document.
- `CHAMPS_STABLES` : {nom: fonction (fiche, millésime) → valeur comparable ou None}, les champs
  qui changent rarement d'une édition à l'autre (contrôle `rapprochement-editions`,
  `lpa38/rapprochements.py`) ;
- `suite_fiche(prec, suite, sources, warnings)` : si `parse_page` renvoie un enregistrement marqué
  `_suite` (la fin d'une fiche commencée à la page précédente), `build` le lui passe avec
  l'enregistrement précédent, pour qu'elle l'y verse.
- `references_tables(records, blocks, doc_id)` : complète, après la lecture de toutes les pages,
  les enregistrements à partir des tableaux du document (références lues dans une table de
  correspondance, quand la fiche n'en imprime pas) ;
- `LECTEURS_SCHEMAS` : `{famille: fn(schema, blocks, doc_id)}`, lecteurs Python dédiés pour les
  schémas de famille à lecture complexe (niveaux hiérarchiques, rangées assemblées, contexte de blocs),
  appelés par `schemas.appliquer` ;
- `enrichir_tableaux(blocks, entry)` : complète `famille` sur les tableaux nommés par les schémas
  de famille (ex. la mission lue en tête d'un PAP/RAP), appelé après `schemas.appliquer` ;
- `enregistrements(blocks, doc_id, warnings)` : les enregistrements tirés des blocs du parseur
  générique, après les corrections (un document sans page de fiches : évaluations préalables) ;
- `rederiver(fiche)` : recalcule ce qu'un enregistrement tire d'un champ de fiche, après qu'une
  correction (à la main, ou une coquille corrigée d'office) a changé ce champ et son texte dans la
  fiche (`corrections._report_champs`) : l'`entite` d'une référence, par exemple ;
- `coquilles(blocks, records)` : propositions de coquilles propres à la collection, passées à
  `coquilles.appliquer` ;
- `declassed_codes(blocks)` : codes exclus d'office du contrôle `rapprochement-editions` ;
- `exclure_colonne_total(lbl_tot, titre_col, titre_prec)` : exclut une colonne de l'inférence des
  totaux (`totaux.calculs`).
- `raccorder_tableaux(blocks)` : rend à un tableau, avant les totaux, son haut lu ailleurs (paragraphes
  ou tableau de la page d'avant) ;
- `calculs_tableau(tables, k)` : les calculs d'un tableau que la famille sait lire (format de
  `totaux.calculs`), ou None pour l'inférence générique.

Chaque enregistrement a un `numero` unique dans le document : corrections et
signalements le visent par lui.

Le parseur générique ne connaît aucune collection. Ce qui ne vaut que pour une famille de documents
(libellés, mise en page d'une fiche, contrôle entre fiches et tableaux) vit ici.
"""

from . import budget_vert_schemas, cpf_schemas, evaluations_prealables, pap_rap, social_schemas, vm_t1, vm_t2, vm_t2_liste

PARSEURS = {"voies-et-moyens-t1@2006": vm_t1,
            "voies-et-moyens-t2@2021": vm_t2, "voies-et-moyens-t2@2009": vm_t2_liste,
            "evaluations-prealables@2010": evaluations_prealables, "pap-rap@2006": pap_rap}

LECTEURS_SCHEMAS = {
    "composante-carbone": budget_vert_schemas.lire_composante_carbone,
    "cpf": cpf_schemas.lire_cpf,
    "exonerations-sociales": social_schemas.lire_exonerations,
    "recettes-sociales": social_schemas.lire_recettes,
}


def get(name):
    """Le parseur de collection inscrit sous `name`, ou None pour un document sans parseur de collection."""
    if not name:
        return None
    if name not in PARSEURS:
        raise KeyError(f"parseur de collection inconnu : {name} (connus : {', '.join(PARSEURS)})")
    return PARSEURS[name]
