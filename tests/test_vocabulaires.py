"""Ce que le contrôle des vocabulaires refuse (referentiels/vocabulaires/README.md)."""

import unittest

import yaml

from outils import vocabulaires

NATURE = {
    "cle": "nature",
    "sens": "prévision ou réalisation",
    "valeurs": {
        "prevision": {"nom": "Prévision"},
        "realisation": {"nom": "Réalisation"},
    },
}
REFERENCE = {
    "cle": "reference",
    "sens": "le moment du cycle budgétaire",
    "valeurs": {
        "lfi": {"nom": "Loi de finances initiale", "implique": {"nature": "prevision"}}
    },
}


def lire(*vocs):
    return vocabulaires.lire(
        {f"{v['cle']}.yaml": yaml.safe_dump(v, allow_unicode=True) for v in vocs}
    )


class TestVocabulaires(unittest.TestCase):
    def test_le_depot_est_juste(self):
        self.assertEqual(vocabulaires.verifier(), {})

    def test_juste(self):
        vocs, erreurs = lire(NATURE, REFERENCE)
        self.assertEqual(erreurs, {})
        self.assertEqual(sorted(vocs), ["nature", "reference"])

    def test_refus(self):
        _, erreurs = lire(
            {
                **REFERENCE,
                "valeurs": {
                    "LFI": {
                        "nom": "Loi de finances initiale",
                        "implique": {"nature": "estimation"},
                    }
                },
            }
        )
        texte = " | ".join(erreurs["reference.yaml"])
        self.assertIn("minuscules", texte)
        _, erreurs = lire(REFERENCE)
        self.assertIn("aucune clé nature", " | ".join(erreurs["reference.yaml"]))
        _, erreurs = lire(
            NATURE,
            {
                **REFERENCE,
                "valeurs": {
                    "lfi": {"nom": "LFI", "implique": {"nature": "estimation"}}
                },
            },
        )
        self.assertIn("n'a pas cette valeur", " | ".join(erreurs["reference.yaml"]))

    def test_rien_de_publie_ne_bouge(self):
        anciens, _ = lire(NATURE, REFERENCE)
        renomme = {**NATURE, "valeurs": {"prevision": {"nom": "Prévisions"}}}
        nouveaux, _ = lire(renomme)
        erreurs = vocabulaires.stabilite(anciens, nouveaux)
        self.assertIn("nom canonique", " | ".join(erreurs["nature.yaml"]))
        self.assertIn("realisation est publiée", " | ".join(erreurs["nature.yaml"]))
        self.assertIn("reference.yaml", erreurs)
        ajoute, _ = lire(
            {
                **NATURE,
                "valeurs": {**NATURE["valeurs"], "estimation": {"nom": "Estimation"}},
            },
            REFERENCE,
        )
        self.assertEqual(vocabulaires.stabilite(anciens, ajoute), {})


if __name__ == "__main__":
    unittest.main()
