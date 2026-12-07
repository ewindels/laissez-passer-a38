"""Suite d'une puce ou d'un paragraphe énuméré à retrait suspendu, recollée dans la page
(`merge_within_page`, `lpa38/parseur/blocs.py`)."""

import unittest

from lpa38.parseur.blocs import merge_within_page


def bloc(t, texte, x0, y0, y1, x_premiere=None):
    b = {"type": t, "texte": texte, "bbox": [x0, y0, 540, y1]}
    if x_premiere is not None:
        b["_x0"] = x_premiere
    return b


class TestSuiteRetraitSuspendu(unittest.TestCase):
    def test_suite_mesuree_sur_sa_premiere_ligne(self):
        # la suite de la puce est en retrait sur sa première ligne, puis le bloc revient à la marge
        body = [bloc("liste", "spécifique, puisqu'il faut des mesures en faveur des", 46.8, 509, 519),
                bloc("paragraphe", "femmes. Il s'agit notamment de leur permettre…", 39.7, 521, 600, x_premiere=53.9)]
        out = merge_within_page(body)
        self.assertEqual(len(out), 1)
        self.assertNotIn("_x0", out[0])

    def test_suite_d_un_paragraphe_enumere(self):
        for debut, x, xs in (("a) à l'adolescence, afin d'aider les jeunes dans leurs", 46.8, 61.0),
                             ("(123) « Art. L. 262-24. - Les frais de gestion de la caisse", 11.0, 39.1)):
            out = merge_within_page([bloc("paragraphe", debut, x, 417, 427),
                                     bloc("paragraphe", "premières relations, à construire…", xs, 429, 451, xs)])
            self.assertEqual(len(out), 1, debut)

    def test_paragraphe_ordinaire_en_retrait_reste_seul(self):
        out = merge_within_page([bloc("paragraphe", "Le programme finance les", 39.7, 417, 427),
                                 bloc("paragraphe", "citation en retrait…", 61.0, 429, 451, 61.0)])
        self.assertEqual(len(out), 2)


if __name__ == "__main__":
    unittest.main()
