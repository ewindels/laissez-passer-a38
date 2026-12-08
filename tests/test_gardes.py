"""Gardes gardées sur décision humaine sans compteur (`docs/parseur.md`, « Où mettre une nouvelle règle ») :
une règle du parseur se vérifie sur les documents repères, pas ici ; seule une garde qui n'agit dans
aucun document repère, et qu'on garde pourtant, a son test."""

import unittest

from lpa38.collection import vm_t2_liste


class TestVmListeMontantsCommeAnnees(unittest.TestCase):
    def test_mesure_aux_montants_en_annees_pas_en_tete(self):
        # PLF 2007, 110214 : des montants « 1860 1970 2000 » lus comme des années fondaient la
        # fiche avec la suivante ; une rangée qui commence par un numéro de mesure n'est jamais un en-tête.
        ligne = lambda t, x: {"text": t, "bbox": [x, 100, x + 30, 110]}
        annees = [ligne("2005", 400), ligne("2006", 450), ligne("2007", 500)]
        mesure = [ligne("11 02 14 Réduction d'impôt", 50), ligne("1860", 400), ligne("1970", 450), ligne("2000", 500)]
        self.assertTrue(vm_t2_liste._is_header_row(annees, 600))
        self.assertFalse(vm_t2_liste._is_header_row(mesure, 600))


if __name__ == "__main__":
    unittest.main()
