"""Intitulé de tableau imprimé sur plusieurs lignes, dont la suite est lue comme une rangée de plus
(`recolle_intitules`, `lpa38/parseur/tableaux.py`)."""

import unittest

from lpa38.parseur.tableaux import recolle_intitules


class TestRecolleIntitules(unittest.TestCase):
    def test_suite_rejoint_la_cellule_du_dessus(self):
        rows = [["", "Environnement et prospective de la", "Ministre", "1 699"],
                ["", "politique de défense", "", ""],
                ["05", "Recherches scientifiques et", "1 077"],     # un code d'action n'est pas un montant
                ["", "technologiques en sciences de la vie", ""],
                ["120114", "Exonération des indemnités", "15"],   # code de dépense fiscale à 6 chiffres
                ["", "journalières de sécurité sociale", ""],
                ["", "Préparation des forces", "Ministre", "20 871"],
                ["Personnel civil", "", "", "12"],
                ["dont pensions", "", "", ""],     # sous-ligne « dont »
                ["Total", "", "", "13"],
                ["b)", "", "", ""],                # énumération
                ["Effet de levier des", "", "", ""],
                ["crédits sur les ratio 0,60 0,71", "", "", ""],  # une rangée entière lue en une cellule
                ["Crédits de", "", "", "14"],
                ["", "", "", "fonctionnement"]]   # pas la colonne d'intitulé : un montant la précède
        out = recolle_intitules(rows)
        self.assertEqual(out[0][1], "Environnement et prospective de la politique de défense")
        self.assertEqual(out[1][1], "Recherches scientifiques et technologiques en sciences de la vie")
        self.assertEqual(out[2][1], "Exonération des indemnités journalières de sécurité sociale")
        self.assertEqual(len(out), 12)

    def test_montants_sur_la_derniere_ligne(self):
        # trois lignes d'intitulé, les montants alignés sur la dernière : tout l'intitulé descend sur eux
        rows = [["Personnel travaillant pour le", "", ""], ["programme Préparation et emploi", "", ""],
                ["des forces", "12", "14"]]
        self.assertEqual(recolle_intitules(rows), [["Personnel travaillant pour le programme Préparation et emploi des forces", "12", "14"]])


if __name__ == "__main__":
    unittest.main()
