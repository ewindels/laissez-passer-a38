"""Lecteur du schéma de famille `montants` : un montant annuel par entité nommée, quel qu'en soit le thème.

Le schéma (`referentiels/schemas/montants.json`) liste ses `lecteurs` ; `schemas.du_parseur` ne garde que ceux qui
visent la collection du document. Chacun reconnaît ses formes et nomme rangées et colonnes (`LECTEURS`) ; ce module
pose ensuite sur le tableau le `domaine` du lecteur, et l'unité du lecteur sur les colonnes qui n'en disent pas.
"""

from . import budget_vert_schemas, cpf_schemas, social_schemas

LECTEURS = {
    "exonerations-sociales": social_schemas.lire_exonerations,
    "recettes-sociales": social_schemas.lire_recettes,
    "composante-carbone": budget_vert_schemas.lire_composante_carbone,
    "cpf": cpf_schemas.lire_cpf,
}


def lire(schema, blocks, doc_id):
    """Applique au document les lecteurs du schéma `montants` qui visent sa collection."""
    lus = []
    for lc in schema["lecteurs"]:
        for b in LECTEURS[lc["nom"]](schema, blocks, doc_id):
            fam = b["tableau"]["famille"]
            fam["domaine"] = lc["domaine"]
            for _, dims in fam["colonnes"]:
                dims.setdefault("unite", lc["unite"])
            lus.append(b)
    return lus
