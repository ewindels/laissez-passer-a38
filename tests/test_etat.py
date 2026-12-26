"""Ce que le contrôle de forme de l'état refuse (etat/README.md)."""

import pathlib
import tempfile
import unittest

from outils import etat

DOC = "plf/pap-culture/plf-2026-pap-culture"


class TestEtat(unittest.TestCase):
    def erreurs(self, anomalies="", decisions=None, chemin=DOC):
        with tempfile.TemporaryDirectory() as d:
            r = pathlib.Path(d)
            (r / "documents" / DOC).parent.mkdir(parents=True)
            (r / "documents" / f"{DOC}.md").write_text("", encoding="utf-8")
            f = r / "etat" / "documents" / f"{chemin}.jsonl"
            f.parent.mkdir(parents=True)
            f.write_text(anomalies, encoding="utf-8")
            if decisions is not None:
                (r / "etat" / "decisions.jsonl").write_text(decisions, encoding="utf-8")
            avant, etat.RACINE = etat.RACINE, r
            try:
                return " | ".join(e for es in etat.verifier().values() for e in es)
            finally:
                etat.RACINE = avant

    def test_le_depot_est_juste(self):
        self.assertEqual(etat.verifier(), {})

    def test_refus(self):
        a = '{"cause": "atelier", "controle": "contradiction", "id": "a"}\n'
        b = '{"cause": "atelier", "controle": "contradiction", "id": "b"}\n'
        self.assertEqual(self.erreurs(a + b), "")
        self.assertIn("triées", self.erreurs(b + a))
        self.assertIn("triées", self.erreurs(a + a))
        self.assertIn("il faut", self.erreurs('{"id": "a"}\n'))
        self.assertIn("illisible", self.erreurs("{\n"))
        self.assertIn("cause inconnue", self.erreurs(a.replace("atelier", "lecteur")))
        self.assertIn(
            "répond à un document",
            self.erreurs(a, chemin="plf/pap-culture/plf-2099-pap-culture"),
        )
        self.assertEqual(
            self.erreurs(a, '{"cause": "source", "id": "a", "raison": "total faux"}\n'),
            "",
        )
        self.assertIn(
            "document, source ou atelier",
            self.erreurs(a, '{"cause": "a-qualifier", "id": "a", "raison": "r"}\n'),
        )
        self.assertIn("une raison", self.erreurs(a, '{"cause": "source", "id": "a"}\n'))


if __name__ == "__main__":
    unittest.main()
