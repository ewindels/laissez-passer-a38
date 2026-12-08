"""Éléments salariaux des PAP : un bandeau d'en-tête, puis huit rangées sans filet avant le premier
filet horizontal (≈ 100 pt). `ruled_tables` (`lpa38/parseur/passes/tableaux_filets.py`) doit garder
ce bandeau et ces rangées (`BAR_ROW_MAX`) : sinon elles tombent en paragraphes et le tableau
ne se recolle pas avec sa suite sur la page suivante."""

import unittest

import pymupdf

from lpa38.parseur.passes.tableaux_filets import ruled_tables
from lpa38.parseur.source import page_lines


def page_elements_salariaux():
    doc = pymupdf.open()
    page = doc.new_page()
    x0, x1 = 40, 308
    page.draw_rect(pymupdf.Rect(x0, 400, x1, 425), color=None, fill=(0.8, 0.8, 0.8))
    page.insert_text((60, 415), "Principaux facteurs d'évolution de la masse salariale", fontsize=7)
    y = 434
    rangees = [("Socle", "62,06"), ("Prévision", "62,16"), ("Transferts", "0,00"), ("Débasage", "-0,10"),
               ("GIPA", "0,00"), ("CET", "-0,10"), ("Restructurations", "0,00"), ("Autres", "0,00")]
    for libelle, montant in rangees:
        page.insert_text((42, y), libelle, fontsize=7)
        page.insert_text((290, y), montant, fontsize=7)
        y += 12
    for yr in (523, 561, 575):
        page.draw_line((x0, yr), (x1, yr), width=0.5)
    page.insert_text((42, 534), "Impact du schéma d'emplois", fontsize=7)
    page.insert_text((292, 534), "0,30", fontsize=7)
    page.insert_text((42, 571), "Mesures catégorielles", fontsize=7)
    page.insert_text((292, 571), "3,20", fontsize=7)
    return page, page_lines(page)


class TestTableauBandeauHaut(unittest.TestCase):
    def test_rangees_entre_bandeau_et_premier_filet(self):
        page, lines = page_elements_salariaux()
        out = ruled_tables(page, lines, [])
        self.assertEqual(len(out), 1)
        self.assertLess(out[0]["bbox"][1], 426)
        lignes = out[0]["tableau"]["lignes"]
        self.assertEqual(lignes[0], ["Socle", "62,06"])
        self.assertIn(["Autres", "0,00"], lignes)


if __name__ == "__main__":
    unittest.main()
