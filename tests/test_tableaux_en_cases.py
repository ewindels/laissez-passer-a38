"""Formulaire en cases séparées par des blancs (échéancier des crédits de paiement des PAP et RAP) :
PyMuPDF n'y voit pas de tableau, chaque case est un cadre à part. `cases_tables`
(`lpa38/parseur/passes/tableaux_cases.py`) en refait un tableau : libellé et montants par colonne de cases."""

import unittest

import pymupdf

from lpa38.parseur.passes.tableaux_cases import cases_tables
from lpa38.parseur.source import page_lines


def formulaire(cases):
    """Une page où chaque case (x0, y0, x1, y1, lignes de texte) est un cadre de quatre traits."""
    doc = pymupdf.open()
    page = doc.new_page()
    for x0, y0, x1, y1, textes in cases:
        for a, b in (
            ((x0, y0), (x1, y0)),
            ((x0, y1), (x1, y1)),
            ((x0, y0), (x0, y1)),
            ((x1, y0), (x1, y1)),
        ):
            page.draw_line(a, b, width=0.1)
        for k, t in enumerate(textes):
            page.insert_text((x0 + 4, y0 + 10 + 10 * k), t, fontsize=7)
    return page, page_lines(page)


class TestTableauxEnCases(unittest.TestCase):
    def test_cases_alignees_en_colonnes(self):
        page, lines = formulaire(
            [
                (130, 200, 225, 240, ["AE ouvertes (E1)", "2 582 995 309"]),
                (245, 200, 340, 240, ["CP ouverts (P1)", "2 551 857 104"]),
                (130, 250, 225, 290, ["AE engagées (E2)", "2 576 975 738"]),
                (245, 250, 340, 290, ["CP consommés (P2)", "2 546 891 508"]),
            ]
        )
        out = cases_tables(page, lines, [])
        self.assertEqual(len(out), 1)
        self.assertEqual(
            out[0][0]["tableau"]["lignes"][0],
            ["AE ouvertes (E1)", "2 582 995 309", "CP ouverts (P1)", "2 551 857 104"],
        )

    def test_encadres_de_texte_restent_du_texte(self):
        # des cadres côte à côte sans montant : de la prose encadrée, pas un formulaire
        page, lines = formulaire(
            [
                (
                    130,
                    200,
                    225,
                    240,
                    ["Le programme finance", "la recherche spatiale."],
                ),
                (245, 200, 340, 240, ["Les crédits couvrent", "les engagements."]),
                (130, 250, 225, 290, ["La dépense augmente", "en fin de gestion."]),
            ]
        )
        self.assertEqual(cases_tables(page, lines, []), [])


if __name__ == "__main__":
    unittest.main()
