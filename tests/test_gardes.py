"""Gardes gardées sur décision humaine sans compteur (`docs/parseur.md`, « Où mettre une nouvelle règle ») :
une règle du parseur se vérifie sur les documents repères, pas ici ; seule une garde qui n'agit dans
aucun document repère, et qu'on garde pourtant, a son test."""

import types
import unittest
from unittest import mock

import pymupdf

from lpa38.collection import vm_t2_liste
from lpa38.parseur import source


class TestVmListeMontantsCommeAnnees(unittest.TestCase):
    def test_mesure_aux_montants_en_annees_pas_en_tete(self):
        # PLF 2007, 110214 : des montants « 1860 1970 2000 » lus comme des années fondaient la
        # fiche avec la suivante ; une rangée qui commence par un numéro de mesure n'est jamais un en-tête.
        ligne = lambda t, x: {"text": t, "bbox": [x, 100, x + 30, 110]}
        annees = [ligne("2005", 400), ligne("2006", 450), ligne("2007", 500)]
        mesure = [ligne("11 02 14 Réduction d'impôt", 50), ligne("1860", 400), ligne("1970", 450), ligne("2000", 500)]
        self.assertTrue(vm_t2_liste._is_header_row(annees, 600))
        self.assertFalse(vm_t2_liste._is_header_row(mesure, 600))


class TestTableauxSansStructure(unittest.TestCase):
    def test_drapeau_retire_pour_les_seuls_pdf_de_la_liste(self):
        # RALFSS 2012 : MuPDF plante avec TEXT_COLLECT_STRUCTURE ; les autres PDF gardent le réglage par défaut,
        # celui des tableaux en cache.
        vus = []
        lire = source._page_de_texte(lambda page, flags: vus.append(flags))
        page = lambda nom: types.SimpleNamespace(parent=types.SimpleNamespace(name=nom))
        drapeaux = pymupdf.TEXT_COLLECT_STRUCTURE | pymupdf.TEXT_TABLE_HUNT
        with mock.patch.dict(source._SANS_STRUCTURE, {"ralfss.pdf": True, "autre.pdf": False}):
            lire(page("ralfss.pdf"), drapeaux)
            lire(page("autre.pdf"), drapeaux)
        self.assertEqual(vus, [pymupdf.TEXT_TABLE_HUNT, drapeaux])
        self.assertIn("304be4726df8d38a36c925ab18d04051610035f65fb04dae06912bd4ac4925c2", source.SANS_STRUCTURE)


if __name__ == "__main__":
    unittest.main()
