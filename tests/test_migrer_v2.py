"""Tests de la migration mécanique v1 -> v2 (outils/migrer_v2.py)."""

import unittest

from outils import format as fmt
from outils import migrer_v2 as mig

ENTETE = "---\nid: x-2025\ntitre: T\nmillesime: 2025\nsource:\n  sha256: ab\n---\n\n"


class TestMigrerV2(unittest.TestCase):
    def test_migration_complete_sans_perte(self):
        v1 = (
            ENTETE
            + "<!-- p. 12 -->\n"
            + "<!-- pied-page: Rapport 2025 - p. 12 -->\n\n"
            + "#### Tableau 1 : Effectifs\n\n"
            + '<!-- tableau id=p012-t01 pages=12 unite="(en milliers)" -->\n'
            + "Tableau 1 : Effectifs\n\n"
            + "| Année | Total |\n| --- | --- |\n| 2024 | 100 |\n\n"
            + "(*) Estimation.\n"
            + "<!-- /tableau -->\n\n"
            + "Champ : France entière.\n\n"
            + "Source : INSEE.\n\n"
            + "Paragraphe suivant.\n\n"
            + "<!-- champs id=p012-c01 -->\n"
            + "- **Objectif :** Aider\n"
            + "- **Fiabilité** Bonne\n"
            + "<!-- /champs -->\n"
        )
        v2, stats = mig.migrer_texte(v1)
        self.assertNotIn("pied-page", v2)
        self.assertNotIn("#### Tableau 1 : Effectifs", v2)
        self.assertNotIn('unite="', v2)
        self.assertIn("- **Titre** : Tableau 1 : Effectifs", v2)
        self.assertIn("- **Unité** : (en milliers)", v2)
        self.assertIn("- **Note** : (*) Estimation.", v2)
        self.assertIn("- **Champ** : France entière.", v2)
        self.assertIn("- **Source** : INSEE.", v2)
        self.assertIn("- **Objectif** : Aider", v2)
        self.assertIn("- **Fiabilité** : Bonne", v2)
        self.assertIn("Paragraphe suivant.", v2)
        # Doit passer le lecteur strict v2 !
        _, blocs = fmt.lire(v2, strict=True)
        self.assertEqual([b["type"] for b in blocs], ["tableau", "paragraphe", "champs"])
        self.assertEqual(stats["titres_dedupliques"], 1)
        self.assertEqual(stats["pieds_rapatries"], 2)

    def test_ne_devine_pas_les_cas_ambigus(self):
        v1 = (
            ENTETE
            + "<!-- p. 1 -->\n\n"
            + "<!-- tableau id=p001-t01 pages=1 -->\n"
            + "Premier paragraphe\n\n"
            + "Deuxième paragraphe\n\n"
            + "| A | B |\n| --- | --- |\n| 1 | 2 |\n\n"
            + "643 €\n"
            + "<!-- /tableau -->\n"
        )
        v2, _ = mig.migrer_texte(v1)
        # Les cas ambigus ne sont pas dégradés en faux champs
        self.assertEqual(v2, v1)

    def test_decoupe_drees_chevrons(self):
        v1 = (
            ENTETE
            + "<!-- p. 3 -->\n\n"
            + "<!-- tableau id=p003-t01 pages=3 -->\n"
            + "| A | B |\n| --- | --- |\n| 1 | 2 |\n"
            + "<!-- /tableau -->\n\n"
            + "Notes > Note méthodo. Lecture > En 2021, 1. Champ > France entière. Source > DREES.\n"
        )
        v2, _ = mig.migrer_texte(v1)
        _, blocs = fmt.lire(v2, strict=True)
        t = blocs[0]["tableau"]
        self.assertEqual(t["notes"], ["Note méthodo."])
        self.assertEqual(t["lecture"], "En 2021, 1.")
        self.assertEqual(t["champ"], "France entière.")
        self.assertEqual(t["source"], "DREES.")


if __name__ == "__main__":
    unittest.main()
