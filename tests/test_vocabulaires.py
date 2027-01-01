"""Ce que le contrôle des vocabulaires refuse (referentiels/vocabulaires/README.md)."""

import unittest

import yaml

from outils import vocabulaires

NATURE = {
    "cle": "nature",
    "sens": "prévision ou réalisation",
    "absent": "non précisé",
    "valeurs": {
        "prevision": {"nom": "Prévision"},
        "realisation": {"nom": "Réalisation"},
    },
}
REFERENCE = {
    "cle": "reference",
    "sens": "le moment du cycle budgétaire",
    "absent": "hors cycle budgétaire",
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


    def test_code_remplace(self):
        def cle(*regles):
            return {"cle": "fiche", "sens": "un numéro", "absent": "aucune fiche", "ouvert": True, "forme": r"\d{6}",
                    "regles": [{"pourquoi": "renumérotée", **r} for r in regles]}

        juste = {"motif": "230302", "remplace-par": "200401"}
        self.assertEqual(lire(cle(juste))[1], {})
        for regles, attendu in (
            ([{"motif": "230302", "remplace-par": "2004"}], "forme"),
            ([juste, {"motif": "200401", "remplace-par": "210204"}], "lui-même remplacé"),
            ([{"motif": "230302"}], "remplace-par"),
        ):
            self.assertIn(attendu, str(lire(cle(*regles))[1]))

    def test_exclusif_et_avec(self):
        _, erreurs = lire(NATURE, {**REFERENCE, "exclusif-avec": ["inconnue"]})
        self.assertIn("exclusif-avec : aucune clé inconnue", " | ".join(erreurs["reference.yaml"]))
        _, erreurs = lire(NATURE, {**REFERENCE, "avec": {"nature": "inconnue"}})
        self.assertIn("avec : nature n'a pas la valeur inconnue", " | ".join(erreurs["reference.yaml"]))
        _, erreurs = lire(NATURE, {**REFERENCE, "exclusif-avec": ["nature"], "avec": {"nature": "prevision"}})
        self.assertEqual(erreurs, {})

    def test_alias(self):
        _, erreurs = lire({**NATURE, "valeurs": {"prevision": {"nom": "Prévision", "alias": ["prévisionnel", "estimé"]}}})
        self.assertEqual(erreurs, {})
        _, erreurs = lire({**NATURE, "valeurs": {"prevision": {"nom": "Prévision", "alias": [""]}}})
        self.assertIn("alias", " | ".join(erreurs["nature.yaml"]))

    def test_frontieres(self):
        _, erreurs = lire({**NATURE, "frontieres": "Statut temporel ; la méthode va dans methode."})
        self.assertEqual(erreurs, {})
        _, erreurs = lire({**NATURE, "frontieres": "   "})
        self.assertIn("frontieres", " | ".join(erreurs["nature.yaml"]))

    def test_grandeur_motif_banni(self):
        _, erreurs = lire({
            "cle": "grandeur",
            "sens": "quantité",
            "absent": "indicateur",
            "valeurs": {"taux-moyen": {"nom": "Taux moyen"}},
        })
        self.assertIn("motif banni", " | ".join(erreurs["grandeur.yaml"]))

    def test_cli_consultation(self):
        vocs, erreurs = lire(
            {**NATURE, "frontieres": "Prévision ou réalisation uniquement."},
            {
                **REFERENCE,
                "valeurs": {
                    "lfi": {
                        "nom": "Loi de finances initiale",
                        "alias": ["LFI"],
                        "implique": {"nature": "prevision"},
                    }
                },
            },
        )
        self.assertEqual(erreurs, {})
        idx = vocabulaires.formater_index(vocs)
        self.assertIn("nature", idx)
        self.assertIn("reference", idx)
        fiche = vocabulaires.formater_fiche_cle(vocs, "nature")
        self.assertIn("frontieres : Prévision ou réalisation uniquement.", fiche)
        res = vocabulaires.chercher(vocs, "LFI")
        self.assertEqual(res[0][1:3], ("reference", "lfi"))
        res_accents = vocabulaires.chercher(vocs, "realisation")
        self.assertEqual(res_accents[0][1:3], ("nature", "realisation"))


if __name__ == "__main__":
    unittest.main()