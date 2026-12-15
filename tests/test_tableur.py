"""Lecture des nombres d'un tableur : le texte qu'affiche le tableur selon le format de la cellule
(`tableur.afficher`) et la valeur exacte dans l'unité de cet affichage (`tableur.affichee`). Une lecture fausse
changerait les montants publiés sans qu'aucun contrôle le voie."""

import unittest

from lpa38 import tableur

MILLIONS = "#,##0,,;\\-#,##0,,;\\-"


class TestAfficher(unittest.TestCase):
    def test_formats_courants(self):
        self.assertEqual(tableur.afficher(1234567.891, "#,##0.0"), "1 234 567,9")
        self.assertEqual(tableur.afficher(5, "0.0"), "5,0")
        self.assertEqual(tableur.afficher(0.123, "0.0%"), "12,3 %")
        self.assertEqual(tableur.afficher(40101, "000000"), "040101")
        self.assertEqual(tableur.afficher(0, "#,##0"), "0")

    def test_virgules_finales_divisent_par_mille(self):
        self.assertEqual(tableur.afficher(295737741834.56, MILLIONS), "295 738")
        self.assertEqual(tableur.afficher(-2027685284, MILLIONS), "-2 028")
        self.assertEqual(tableur.afficher(1234567, "#,##0.0,"), "1 234,6")

    def test_section_zero(self):
        self.assertEqual(tableur.afficher(0, MILLIONS), "-")
        self.assertEqual(tableur.afficher(0, '0.0;-0.0;"néant"'), "néant")

    def test_valeur_dans_l_unite_affichee(self):
        self.assertAlmostEqual(tableur.affichee(295737741834.56, MILLIONS), 295737.74183456)
        self.assertEqual(tableur.affichee(18.6, "0.0"), 18.6)
        self.assertEqual(tableur.affichee("texte", MILLIONS), "texte")


if __name__ == "__main__":
    unittest.main()
