"""Tests unitaires et garde-fous de contrats pour `lpa38` (stdlib `unittest`)."""

import inspect
import unittest

from lpa38 import collection, corrections, series
from lpa38.collection import vm_t1, vm_t2
from lpa38.parseur.tableaux import deux_montants_lus
from lpa38.parseur.texte import (
    ADVERBE_LATIN_RE,
    norm,
    norm_cgi,
    norm_cibs,
    norm_libelle,
    norm_text,
    parse_nombre,
    slug,
)
from lpa38.series import credits_budgetaires


class TestTexteEtNombres(unittest.TestCase):
    def test_slug_preserve_ligature_oe(self):
        self.assertEqual(slug("Œuvre d'art"), "oeuvre-d-art")
        self.assertEqual(slug("Mise en œuvre*"), "mise-en-oeuvre")
        self.assertEqual(slug("Impôt sur le revenu"), "impot-sur-le-revenu")
        self.assertEqual(slug(""), "")

    def test_norm_text_efface_typographie_pas_accents_minuscules(self):
        self.assertEqual(norm_text("Œuvres d’art (100 euros)"), "oeuvres d art 100 €")
        self.assertEqual(norm_text("Économie"), "economie")
        self.assertNotEqual(norm_text("économie"), norm_text("economie"))

    def test_norm_et_norm_libelle(self):
        self.assertEqual(norm("Titre 2 : Dépenses (M€)"), "titre 2 depenses m")
        self.assertEqual(norm_libelle("Œuvre d’art : 10 %"), "oeuvre d'art : 10 %")

    def test_parse_nombre_francais(self):
        self.assertEqual(parse_nombre("1 289"), 1289.0)
        self.assertEqual(parse_nombre("-0,5"), -0.5)
        self.assertEqual(parse_nombre("−1\u202f234,5"), -1234.5)
        self.assertEqual(parse_nombre("9.228.962.631"), 9228962631.0)
        self.assertIsNone(parse_nombre("340.289", points=False))
        self.assertEqual(parse_nombre("340.289", points=True), 340289.0)
        self.assertEqual(parse_nombre("12.5", point_decimal=True), 12.5)
        self.assertIsNone(parse_nombre("nc"))

    def test_adaptateurs_montants(self):
        self.assertEqual(vm_t1.montant("340.289", facteur=0.001), (340.289, "chiffre"))
        self.assertEqual(vm_t1.montant("12,5*"), (12.5, "chiffre"))
        self.assertEqual(vm_t1.montant("nc"), (None, "non-chiffre"))
        self.assertEqual(vm_t2.parse_amount("1 250")["valeur"], 1250)
        self.assertEqual(vm_t2.parse_amount("ε")["etat"], "epsilon")
        self.assertEqual(credits_budgetaires.montant("1.234.567"), (1234567, "chiffre", "1.234.567"))
        self.assertEqual(credits_budgetaires.montant("–"), (None, "sans-objet", "–"))

    def test_references_juridiques(self):
        self.assertTrue(ADVERBE_LATIN_RE.fullmatch("quaterdecies"))
        self.assertTrue(ADVERBE_LATIN_RE.fullmatch("TRICIES"))
        self.assertIsNone(ADVERBE_LATIN_RE.fullmatch("article"))
        self.assertEqual(norm_cgi("244 QUATER B"), "244-quater-B")
        self.assertEqual(norm_cgi("150 - 0 A"), "150-0-A")
        self.assertEqual(norm_cibs("L. 312-48"), "L.-312-48")

    def test_deux_montants_lus(self):
        self.assertTrue(deux_montants_lus("622 723 215 676 589 340"))
        self.assertFalse(deux_montants_lus("166 296"))
        self.assertFalse(deux_montants_lus("0 3 088 167 542", colles=False))
        self.assertTrue(deux_montants_lus("0 3 088 167 542", colles=True))
        self.assertFalse(deux_montants_lus("3 088 167 542", colles=True))


class TestCorrectionsPath(unittest.TestCase):
    def test_get_et_set_path_valeurs_par_cle(self):
        tableau = {
            "colonnes": ["Libellé", "2024", "2025"],
            "lignes": [["Action 1", "10", "20"], ["Total", "10", "20"]],
            "valeurs": [[None, 10.0, 20.0], [None, 10.0, 20.0]],
        }
        toks = corrections.parse_path("valeurs[0=Total][1]")
        self.assertEqual(corrections.get_path(tableau, toks), 10.0)
        corrections.set_path(tableau, toks, 15.0)
        self.assertEqual(corrections.get_path(tableau, toks), 15.0)
        self.assertEqual(tableau["valeurs"][1][1], 15.0)

    def test_get_et_set_path_lignes_par_cle(self):
        tableau = {
            "lignes": [["040101", "IR", "100"], ["040102", "IS", "200"]],
        }
        toks = corrections.parse_path("lignes[0=040102][2]")
        self.assertEqual(corrections.get_path(tableau, toks), "200")
        corrections.set_path(tableau, toks, "250")
        self.assertEqual(corrections.get_path(tableau, toks), "250")


class TestProtocolesCollectionEtSeries(unittest.TestCase):
    def test_parseurs_collection_inscrits(self):
        self.assertTrue(collection.PARSEURS)
        for nom, mod in collection.PARSEURS.items():
            with self.subTest(parseur=nom):
                self.assertIs(collection.get(nom), mod)
                self.assertTrue(callable(getattr(mod, "is_card_page", None)))
                if hasattr(mod, "controles"):
                    sig = inspect.signature(mod.controles)
                    self.assertEqual(len(sig.parameters), 4)
                if hasattr(mod, "enrichir_tableaux"):
                    sig = inspect.signature(mod.enrichir_tableaux)
                    self.assertEqual(len(sig.parameters), 2)

    def test_constructeurs_series(self):
        constrs = series.constructeurs()
        self.assertEqual(set(constrs), {
            "depenses-fiscales",
            "indicateurs-performance",
            "credits-budgetaires",
            "recettes-fiscales",
        })
        for nom, mod in constrs.items():
            with self.subTest(serie=nom):
                self.assertEqual(mod.SERIE, nom)
                self.assertTrue(hasattr(mod, "REFERENTIEL"))
                self.assertTrue(hasattr(mod, "LISTES"))
                for fn in ("charger", "construire", "reconnaitre", "ecrire"):
                    self.assertTrue(callable(getattr(mod, fn, None)), f"{nom}.{fn} manquant")

    def test_anomalie_forme_commune(self):
        a = series.anomalie("recettes-fiscales", "rupture-intitule", "constat", cle="recette:ir", similarite=0.3)
        self.assertEqual(a["serie"], "recettes-fiscales")
        self.assertEqual(a["type"], "rupture-intitule")
        self.assertEqual(a["constat"], "constat")
        self.assertEqual(a["similarite"], 0.3)


if __name__ == "__main__":
    unittest.main()
