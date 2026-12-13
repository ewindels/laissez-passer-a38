"""Lecteur du schéma de famille `montants` : un montant annuel par entité nommée, quel qu'en soit le thème.

Le schéma (`referentiels/schemas/montants.json`) liste ses `lecteurs` ; `schemas.du_parseur` ne garde que ceux qui
visent la collection du document. Un lecteur Python (`LECTEURS`) reconnaît ses formes et nomme rangées et colonnes ;
un lecteur sans Python est déclaratif : ses formes (`reconnaitre`, `colonnes`, `libelle`) sont lues par
`schemas.appliquer`, comme celles d'un schéma simple. Ce module pose ensuite sur le tableau le `domaine` du lecteur, et l'unité du lecteur sur les colonnes qui n'en disent pas.
"""

from .. import schemas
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
        lecteur = LECTEURS.get(lc["nom"])
        lus_lc = (lecteur(schema, blocks, doc_id) if lecteur
                  else schemas.appliquer({**schema, "formes": lc["formes"]}, blocks, doc_id, lecteurs={}))
        for b in lus_lc:
            fam = b["tableau"]["famille"]
            fam["domaine"] = lc["domaine"]
            for _, dims in fam["colonnes"]:
                dims.setdefault("unite", lc["unite"])
            lus.append(b)
    return lus
