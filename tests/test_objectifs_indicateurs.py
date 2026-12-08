"""Récapitulatif des objectifs et indicateurs des PAP et RAP : un titre par ligne « OBJECTIF n : » ou
« INDICATEUR n.m : », avec ses suites de ligne (`block_items`, `continues_heading`, `lpa38/parseur/blocs.py`)."""

import unittest

from lpa38.parseur.blocs import block_items, merge_within_page


class Styles:
    body, sizes = 8.0, [9.0]

    def is_heading_line(self, l):
        return l["size"] >= 9

    def level(self, l):
        return 5

    def body_prose(self, lines):
        return False

    def minor_level(self, lines):
        return None

    def minor_prefix(self, lines):
        return None


def ligne(texte, x0, y0, gras=False):
    return {"text": texte, "bbox": [x0, y0, 530, y0 + 11], "size": 9.0, "bold": gras,
            "spans": [{"t": texte, "b": gras, "i": False, "sup": False}]}


class TestObjectifsIndicateurs(unittest.TestCase):
    def test_un_titre_par_objectif_et_par_indicateur(self):
        styles = Styles()
        bloc1 = [ligne("OBJECTIF 1 : Accroître l'effectivité des décisions", 39.7, 221, True),
                 ligne("INDICATEUR 1.1 : Qualité des décisions de la commission des maisons", 59.8, 234)]
        bloc2 = [ligne("départementales des personnes handicapées", 120.7, 247),
                 ligne("INDICATEUR 1.2 : Taux de réponse", 59.8, 260)]
        body = block_items(bloc1, styles, 842) + block_items(bloc2, styles, 842)
        textes = [b["texte"] for b in merge_within_page(body)]
        self.assertEqual(textes, ["OBJECTIF 1 : Accroître l'effectivité des décisions",
                                  "INDICATEUR 1.1 : Qualité des décisions de la commission des maisons "
                                  "départementales des personnes handicapées",
                                  "INDICATEUR 1.2 : Taux de réponse"])


if __name__ == "__main__":
    unittest.main()
