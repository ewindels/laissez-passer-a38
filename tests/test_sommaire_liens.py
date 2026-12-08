"""Sommaire : un tableau de petits effectifs n'en est pas un (`is_toc_page`), et une entrée à titre
répété suit le décalage du titre précédent (`resolve_links`)."""

import unittest

from lpa38.parseur.liens import resolve_links
from lpa38.parseur.sommaire import is_toc_page


def ligne(texte, x0, y):
    return {"text": texte, "size": 9.0, "bold": False, "italic": False, "bbox": [x0, y, x0 + 40, y + 9]}


class TestSommaire(unittest.TestCase):
    def test_echeancier_n_est_pas_un_sommaire(self):
        """« Commandes 1 / Livraisons 2 » : six rangées numérotées croissantes, deux numéros distincts."""
        rangees = [("Commandes", 1), ("Livraisons", 1), ("Commandes", 2),
                   ("Livraisons", 2), ("Commandes", 2), ("Livraisons", 2)]
        lines = []
        for i, (lib, n) in enumerate(rangees):
            lines += [ligne(lib, 40, 100 + 20 * i), ligne(str(n), 540, 100 + 20 * i)]
        self.assertFalse(is_toc_page(lines, 595, 600))
        # Tableau d'effectifs : dernière colonne « mois moyen » croissante par hasard, cinq valeurs.
        lines = []
        for i, n in enumerate([1, 2, 3, 7, 7, 22]):
            lines += [ligne(f"Catégorie {i}", 40, 100 + 20 * i), ligne(str(n), 540, 100 + 20 * i)]
        self.assertFalse(is_toc_page(lines, 595, 600))
        # Le même gabarit, avec des numéros de page : un sommaire.
        lines = []
        for i, n in enumerate([5, 9, 12, 14, 20, 31]):
            lines += [ligne(f"Partie {i}", 40, 100 + 20 * i), ligne(str(n), 540, 100 + 20 * i)]
        self.assertTrue(is_toc_page(lines, 595, 600))

    def test_decalage_appris(self):
        """Le PDF intercale deux pages non numérotées : « Programme 231 », unique, est trouvé page 135
        (imprimée 133) ; « Présentation stratégique », répétée, suit ce décalage (136, pas 134 vide)."""
        titre = lambda i, p, t: {"id": i, "page": p, "type": "titre", "texte": t}
        som = {"id": "s", "page": 5, "type": "sommaire", "entrees": [
            {"texte": "Programme 231", "page": 133},
            {"texte": "Présentation stratégique", "page": 134},
            {"texte": "Programme 190", "page": 320},
            {"texte": "Ecole navale", "page": 400}]}
        blocks = [som, titre("a", 10, "Présentation stratégique"), titre("b", 135, "Programme 231"),
                  titre("c", 136, "Présentation stratégique"), titre("d", 2, "Programme 190"),
                  titre("e", 321, "Programme 190"), titre("f", 402, "OPÉRATEUR Ecole navale")]
        resolve_links(blocks, 0)
        # « Programme 190 », répété lui aussi, est à une page du décalage appris (321, pas 322).
        # « Ecole navale » : le titre imprime un mot d'en-tête devant le libellé du sommaire.
        self.assertEqual([e["cible"] for e in som["entrees"]], ["b", "c", "e", "f"])


if __name__ == "__main__":
    unittest.main()
