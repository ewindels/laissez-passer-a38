"""Ce que le contrôle de forme de l'état refuse (etat/README.md)."""

import pathlib
import tempfile
import unittest

from outils import etat


class TestEtat(unittest.TestCase):
    def erreurs(self, anomalies):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "etat").mkdir()
            (pathlib.Path(d) / "etat" / "anomalies.jsonl").write_text(anomalies, encoding="utf-8")
            avant, etat.RACINE = etat.RACINE, pathlib.Path(d)
            try:
                return " | ".join(etat.verifier().get("etat/anomalies.jsonl", []))
            finally:
                etat.RACINE = avant

    def test_le_depot_est_juste(self):
        self.assertEqual(etat.verifier(), {})

    def test_refus(self):
        a = '{"controle": "contradiction", "id": "b"}\n'
        b = '{"controle": "contradiction", "id": "a"}\n'
        self.assertEqual(self.erreurs(b + a), "")
        self.assertIn("triées", self.erreurs(a + b))
        self.assertIn("deux fois", self.erreurs(b + b))
        self.assertIn("il faut", self.erreurs('{"id": "a"}\n'))
        self.assertIn("illisible", self.erreurs("{\n"))


if __name__ == "__main__":
    unittest.main()
