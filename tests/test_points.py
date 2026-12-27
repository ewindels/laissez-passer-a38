"""Tests du lecteur et du vérificateur de points (`outils/points.py`, `docs/points.md`)."""

import pathlib
import tempfile
import unittest

from outils import points

DOC = "plf/pap-test/plf-2026-pap-test"
MD = """---
id: plf-2026-pap-test
titre: Test
emetteur: gouvernement
millesime: 2026
serie: plf-pap-test
type: annexe-budgetaire
date_publication: null
langue: fr
source:
  url: https://example.org/test.pdf
  format: pdf
  sha256: "0000000000000000000000000000000000000000000000000000000000000000"
  pages: 1
errata:
- page: 1
  tableau: p001-t001
  cellule: ["Action 01", "PLF 2026"]
  imprime: "999"
  correct: "1 200"
  motif: coquille de la source
---

<!-- p. 1 -->

<!-- tableau id=p001-t001 -->
| Libellé | LFI 2025 | PLF 2026 |
| --- | ---: | ---: |
| Action 01 | 1 000 | 999 |
<!-- /tableau -->
"""

TSV_OK = (
    "tableau\trangee\tcolonne\tvaleur\tfacteur\ttags\n"
    "p001-t001\t0\t1\t1000\t\tbudget:budget-general etape:lfi exercice:2025 grandeur:ae programme:p101 unite:euro\n"
    "p001-t001\t0\t2\t1200\t\tbudget:budget-general etape:plf exercice:2026 grandeur:ae programme:p101 unite:euro\n"
)


class TestPoints(unittest.TestCase):
    def verifier_tmp(self, tsv, md=MD, chemin=DOC):
        with tempfile.TemporaryDirectory() as d:
            r = pathlib.Path(d)
            (r / "documents" / DOC).parent.mkdir(parents=True)
            (r / "documents" / f"{DOC}.md").write_text(md, encoding="utf-8")
            (r / "referentiels").symlink_to(points.RACINE / "referentiels")
            f = r / "points" / f"{chemin}.tsv"
            f.parent.mkdir(parents=True)
            f.write_text(tsv, encoding="utf-8")
            avant, points.RACINE = points.RACINE, r
            try:
                return " | ".join(e for es in points.verifier().values() for e in es)
            finally:
                points.RACINE = avant

    def test_valide_et_errata_et_deduits(self):
        self.assertEqual(self.verifier_tmp(TSV_OK), "")
        vocs = points.charger_vocabulaires()
        pts, es = points.compiler("plf-2026-pap-test", TSV_OK, MD, vocs)
        self.assertEqual(es, [])
        self.assertEqual(len(pts), 2)
        # tags déduits : budget-general -> administration:etat, lfi -> statut:prevision
        self.assertEqual(pts[0]["sens"]["administration"], "etat")
        self.assertEqual(pts[0]["sens"]["statut"], "prevision")
        self.assertEqual(pts[0]["valeur"], 1000.0)
        # erratum appliqué : 999 -> 1 200
        self.assertEqual(pts[1]["valeur"], 1200.0)
        self.assertEqual(pts[1]["brut"], "1 200")

    def test_refus_forme(self):
        self.assertIn("en-tête", self.verifier_tmp("mauvais\n"))
        self.assertIn("6 colonnes", self.verifier_tmp(points.ENTETE + "\np001-t001\t0\t1\n"))
        self.assertIn("facteur", self.verifier_tmp(
            points.ENTETE + "\np001-t001\t0\t1\t1000\t1\tetape:lfi\n"
        ))
        self.assertIn("triés", self.verifier_tmp(
            points.ENTETE + "\np001-t001\t0\t1\t1000\t\tunite:euro etape:lfi\n"
        ))
        self.assertIn("ordre strict", self.verifier_tmp(
            points.ENTETE
            + "\np001-t001\t0\t2\t1200\t\tetape:plf\n"
            + "p001-t001\t0\t1\t1000\t\tetape:lfi\n"
        ))
        self.assertIn("répond à un document", self.verifier_tmp(TSV_OK, chemin="plf/pap-test/plf-2099-pap-test"))

    def test_refus_derive_markdown(self):
        md_modifie = MD.replace("| 1 000 |", "| 2 000 |")
        self.assertIn("désaccord", self.verifier_tmp(TSV_OK, md=md_modifie))

    def test_factorisation_portees_et_refus(self):
        bruts, es = points.lire(TSV_OK)
        self.assertEqual(es, [])
        factorise = points.ecrire(bruts)
        self.assertIn("p001-t001\t*\t*\t\t\tbudget:budget-general grandeur:ae programme:p101 unite:euro\n", factorise)
        self.assertEqual(self.verifier_tmp(factorise), "")
        # aller-retour identique sur les points compilés
        vocs = points.charger_vocabulaires()
        self.assertEqual(
            points.compiler("plf-2026-pap-test", TSV_OK, MD, vocs),
            points.compiler("plf-2026-pap-test", factorise, MD, vocs),
        )
        # clé en double entre portée tableau et cellule
        conflit = (
            points.ENTETE
            + "\np001-t001\t*\t*\t\t\tbudget:budget-general\n"
            + "p001-t001\t0\t1\t1000\t\tbudget:budget-general etape:lfi\n"
        )
        self.assertIn("plusieurs portées", self.verifier_tmp(conflit))
        # portée orpheline
        orpheline = (
            points.ENTETE
            + "\np001-t001\t*\t9\t\t\tetape:lfi\n"
            + "p001-t001\t0\t1\t1000\t\tetape:lfi\n"
        )
        self.assertIn("inutilisée", self.verifier_tmp(orpheline))
        # portée placée après une cellule
        mal_placee = (
            points.ENTETE
            + "\np001-t001\t0\t1\t1000\t\tetape:lfi\n"
            + "p001-t001\t*\t*\t\t\tbudget:budget-general\n"
        )
        self.assertIn("ordre strict", self.verifier_tmp(mal_placee))


if __name__ == "__main__":
    unittest.main()
