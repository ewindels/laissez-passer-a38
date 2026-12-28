"""Ce que le contrôle de forme de l'état refuse (etat/README.md)."""

import pathlib
import tempfile
import unittest

from outils import etat

DOC = "plf/pap-culture/plf-2026-pap-culture"


class TestEtat(unittest.TestCase):
    def erreurs(self, anomalies="", chemin=DOC):
        with tempfile.TemporaryDirectory() as d:
            r = pathlib.Path(d)
            (r / "documents" / DOC).parent.mkdir(parents=True)
            (r / "documents" / f"{DOC}.md").write_text("", encoding="utf-8")
            f = r / "etat" / "documents" / f"{chemin}.jsonl"
            f.parent.mkdir(parents=True)
            f.write_text(anomalies, encoding="utf-8")
            avant, etat.RACINE = etat.RACINE, r
            try:
                return " | ".join(e for es in etat.verifier().values() for e in es)
            finally:
                etat.RACINE = avant

    def test_le_depot_est_juste(self):
        self.assertEqual(etat.verifier(), {})

    def test_refus(self):
        a = '{"controle": "montant-en-double", "tableau": "p001-t001"}\n'
        b = '{"controle": "nombres-isoles", "page": 3}\n'
        self.assertEqual(self.erreurs(a + b), "")
        self.assertIn("triées", self.erreurs(b + a))
        self.assertIn("triées", self.erreurs(a + a))
        self.assertIn("un seul lieu", self.erreurs('{"controle": "x"}\n'))
        self.assertIn("un seul lieu", self.erreurs('{"controle": "x", "page": 1, "exemple": "y"}\n'))
        self.assertIn("illisible", self.erreurs("{\n"))
        self.assertIn("répond à un document", self.erreurs(a, chemin="plf/pap-culture/plf-2099-pap-culture"))

    def test_detecteurs_points_sur_tsv(self):
        from outils import points as op

        vocs = op.charger_vocabulaires()
        tsv_a = (
            op.ENTETE
            + "\nt1\t0\t1\t1000\t\texercice:2024 grandeur:depense statut:realisation unite:euro\n"
            + "t1\t1\t1\t1000\t\texercice:2024 grandeur:depense statut:realisation unite:euro\n"
        )
        tsv_b = (
            op.ENTETE
            + "\nt2\t0\t1\t1200\t\texercice:2024 grandeur:depense statut:realisation unite:euro\n"
        )
        pts_a, errs_a = etat.compiler_tsv("doc-a", tsv_a, vocs)
        pts_b, errs_b = etat.compiler_tsv("doc-b", tsv_b, vocs)
        self.assertEqual(errs_a, [])
        self.assertEqual(errs_b, [])
        anoms = etat.controler(pts_a + pts_b, vocs)
        controles = {a["controle"] for a in anoms}
        self.assertIn("cellules-indiscernables", controles)
        self.assertIn("contradiction", controles)

    def test_detecteurs_v2(self):
        md = (
            "<!-- p. 1 -->\n"
            "<!-- pied-page: Page 1 -->\n\n"
            "# Chapitre\n\n"
            "### Saut de niveau\n\n"
            '<!-- tableau id=p001-t01 pages=1 unite="(en M€)" -->\n'
            "Légende libre\n\n"
            "| A | B |\n| --- | --- |\n| x | 1 |\n"
            "<!-- /tableau -->\n\n"
            "Source : INSEE.\n\n"
            "<!-- champs id=p001-c01 -->\n"
            "- **Objectif :** Aider\n"
            "<!-- /champs -->\n\n"
            "[^1]: première note\n\n"
            "[^1]: doublon sur la page 1\n"
        )
        anoms = etat.detecteurs_document({"doc-test": md})
        controles = {a["controle"] for a in anoms}
        self.assertEqual(
            controles,
            {
                "pied-page-obsolete",
                "saut-niveau-titre",
                "tableau-attribut-obsolete",
                "tableau-texte-non-type",
                "pied-de-tableau-hors-bloc",
                "champs-sans-deux-points",
                "note-en-double-page",
            },
        )

        # Un document v2 conforme ne déclenche aucun détecteur v2
        md_v2 = (
            "<!-- p. 1 -->\n\n"
            "# Chapitre\n\n"
            "## Section\n\n"
            "<!-- tableau id=p001-t01 pages=1 -->\n"
            "- **Titre** : Tableau 1\n"
            "- **Unité** : (en M€)\n\n"
            "| A | B |\n| --- | --- |\n| x | 1 |\n\n"
            "- **Source** : INSEE.\n"
            "<!-- /tableau -->\n\n"
            "<!-- champs id=p001-c01 pages=1 -->\n"
            "- **Objectif** : Aider\n"
            "<!-- /champs -->\n\n"
            "[^1]: note page 1\n\n"
            "<!-- p. 2 -->\n\n"
            "[^1]: note page 2\n"
        )
        self.assertEqual(etat.detecteurs_document({"doc-v2": md_v2}), [])


if __name__ == "__main__":
    unittest.main()
