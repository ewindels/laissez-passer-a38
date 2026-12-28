"""Tests du vérificateur arithmétique générique (`outils/verifier_arithmetique.py`)."""

import unittest

from outils import points as op
from outils import verifier_arithmetique as va


class TestVerifierArithmetique(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vocs = op.charger_vocabulaires()

    def _pts(self, lignes):
        tsv = op.ENTETE + "\n" + "\n".join(lignes) + "\n"
        pts, errs = op.lire(tsv)
        self.assertEqual(errs, [])
        return pts

    def test_somme_axe_ok_et_ko(self):
        ok = self._pts([
            "t1\t0\t1\t60\t\texercice:2024 grandeur:beneficiaires sexe:femmes statut:realisation unite:personne",
            "t1\t1\t1\t40\t\texercice:2024 grandeur:beneficiaires sexe:hommes statut:realisation unite:personne",
            "t1\t2\t1\t100\t\texercice:2024 grandeur:beneficiaires statut:realisation unite:personne",
        ])
        self.assertEqual(va.verifier_points(ok, self.vocs), [])

        ko = self._pts([
            "t1\t0\t1\t70\t\texercice:2024 grandeur:beneficiaires sexe:femmes statut:realisation unite:personne",
            "t1\t1\t1\t50\t\texercice:2024 grandeur:beneficiaires sexe:hommes statut:realisation unite:personne",
            "t1\t2\t1\t100\t\texercice:2024 grandeur:beneficiaires statut:realisation unite:personne",
        ])
        anoms = va.verifier_points(ko, self.vocs)
        self.assertEqual([a["controle"] for a in anoms], ["somme-axe"])

    def test_part_100_ok_et_ko(self):
        ok = self._pts([
            "t1\t0\t1\t52.3\t\tcalcul:part exercice:2024 grandeur:beneficiaires repartition:profil sexe:femmes statut:realisation unite:pourcentage",
            "t1\t1\t1\t47.7\t\tcalcul:part exercice:2024 grandeur:beneficiaires repartition:profil sexe:hommes statut:realisation unite:pourcentage",
        ])
        self.assertEqual(va.verifier_points(ok, self.vocs), [])

        ko = self._pts([
            "t1\t0\t1\t60\t\tcalcul:part exercice:2024 grandeur:beneficiaires repartition:profil sexe:femmes statut:realisation unite:pourcentage",
            "t1\t1\t1\t55\t\tcalcul:part exercice:2024 grandeur:beneficiaires repartition:profil sexe:hommes statut:realisation unite:pourcentage",
        ])
        anoms = va.verifier_points(ko, self.vocs)
        self.assertEqual([a["controle"] for a in anoms], ["part-100"])

    def test_evolution_et_variation(self):
        ok = self._pts([
            "t1\t0\t1\t100\t\texercice:2023 grandeur:depense statut:realisation unite:euro",
            "t1\t0\t2\t120\t\texercice:2024 grandeur:depense statut:realisation unite:euro",
            "t1\t0\t3\t20\t\tcalcul:evolution-annuelle exercice:2024 grandeur:depense statut:realisation unite:pourcentage",
            "t1\t0\t4\t20\t\tcalcul:variation exercice:2024 grandeur:depense statut:realisation unite:euro",
        ])
        self.assertEqual(va.verifier_points(ok, self.vocs), [])

        ko = self._pts([
            "t1\t0\t1\t100\t\texercice:2023 grandeur:depense statut:realisation unite:euro",
            "t1\t0\t2\t120\t\texercice:2024 grandeur:depense statut:realisation unite:euro",
            "t1\t0\t3\t35\t\tcalcul:evolution-annuelle exercice:2024 grandeur:depense statut:realisation unite:pourcentage",
        ])
        anoms = va.verifier_points(ko, self.vocs)
        self.assertEqual([a["controle"] for a in anoms], ["evolution-niveau"])

    def test_saut_facteur(self):
        ko = self._pts([
            "t1\t0\t1\t1500000\t1000\texercice:2023 grandeur:depense statut:realisation unite:euro",
            "t1\t0\t2\t1600000000\t1000000\texercice:2024 grandeur:depense statut:realisation unite:euro",
        ])
        anoms = va.verifier_points(ko, self.vocs)
        self.assertEqual([a["controle"] for a in anoms], ["saut-facteur"])


if __name__ == "__main__":
    unittest.main()
