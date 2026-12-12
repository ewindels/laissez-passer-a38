"""Tests unitaires des vues Markdown des séries (`lpa38/series/vues.py`)."""

import unittest

from lpa38.series import vues


class TestTableauCreditsBudgetaires(unittest.TestCase):
    def test_tableau_pivote_une_ligne_par_annee_et_lien_json(self):
        entite = {
            "cle": "action:P174-03",
            "niveau": "action",
            "mission": "mission:ecologie-developpement-et-mobilite-durables",
            "programme": "programme:P174",
            "intitule_courant": "Aides à l'acquisition de véhicules propres",
            "editions": {"premiere": 2020, "derniere": 2027},
            "intitules": [
                {"intitule": "Aides à l'acquisition de véhicules propres", "millesimes": [2020, 2025, 2026, 2027]},
            ],
        }
        points = [
            # 2024 : 2 éditions pour CP réalisé (la plus récente gagne), plus PLF/LFI-yc-FdC/AE prévu ignorés
            {"annee": 2024, "grandeur": "cp", "nature": "prevision", "reference": "plf",
             "valeur": 1499999999, "etat": "chiffre", "unite": "€", "millesime": 2024,
             "document_type": "pap", "edition": "plf-2024", "source": "plf-2024-pap#t1"},
            {"annee": 2024, "grandeur": "cp", "nature": "prevision", "reference": "lfi",
             "valeur": 1500999999, "etat": "chiffre", "unite": "€", "millesime": 2025,
             "document_type": "pap", "edition": "plf-2025", "source": "plf-2025-pap#t2"},
            {"annee": 2024, "grandeur": "cp", "nature": "prevision", "reference": "lfi-yc-fdc",
             "valeur": 1500999999, "etat": "chiffre", "unite": "€", "millesime": 2025,
             "document_type": "rap", "edition": "plr-2025", "source": "plr-2025-rap#t3"},
            {"annee": 2024, "grandeur": "cp", "nature": "realisation", "reference": "execution",
             "valeur": 1900000000, "etat": "chiffre", "unite": "€", "millesime": 2024,
             "document_type": "rap", "edition": "plr-2024", "source": "plr-2024-rap#t1"},
            {"annee": 2024, "grandeur": "cp", "nature": "realisation", "reference": "execution",
             "valeur": 1909103748, "etat": "chiffre", "unite": "€", "millesime": 2025,
             "document_type": "rap", "edition": "plr-2025", "source": "plr-2025-rap#t3"},
            {"annee": 2024, "grandeur": "ae", "nature": "realisation", "reference": "execution",
             "valeur": 1884762984, "etat": "chiffre", "unite": "€", "millesime": 2025,
             "document_type": "rap", "edition": "plr-2025", "source": "plr-2025-rap#t3"},
            {"annee": 2024, "grandeur": "ae", "nature": "prevision", "reference": "lfi",
             "valeur": 1500000000, "etat": "chiffre", "unite": "€", "millesime": 2025,
             "document_type": "pap", "edition": "plf-2025", "source": "plf-2025-pap#t2"},
            # Point ventilé par titre : doit rester ignoré dans le résumé
            {"annee": 2024, "grandeur": "cp", "nature": "realisation", "reference": "execution",
             "titre": "titre-6", "valeur": 999, "etat": "chiffre", "unite": "€", "millesime": 2025,
             "document_type": "rap", "edition": "plr-2025", "source": "plr-2025-rap#t9"},
            # 2025 : pas de CP LFI, seulement réalisé
            {"annee": 2025, "grandeur": "cp", "nature": "realisation", "reference": "execution",
             "valeur": 424760201, "etat": "chiffre", "unite": "€", "millesime": 2025,
             "document_type": "rap", "edition": "plr-2025", "source": "plr-2025-rap#t3"},
            {"annee": 2025, "grandeur": "ae", "nature": "realisation", "reference": "execution",
             "valeur": 426486318, "etat": "chiffre", "unite": "€", "millesime": 2025,
             "document_type": "rap", "edition": "plr-2025", "source": "plr-2025-rap#t3"},
            # 2026 : seulement CP LFI (source principale = PAP)
            {"annee": 2026, "grandeur": "cp", "nature": "prevision", "reference": "lfi",
             "valeur": 19809845, "etat": "chiffre", "unite": "€", "millesime": 2027,
             "document_type": "pap", "edition": "plf-2027", "source": "plf-2027-pap#t4"},
            # 2027 : seulement PLF -> pas de ligne vide dans le tableau pivoté
            {"annee": 2027, "grandeur": "cp", "nature": "prevision", "reference": "plf",
             "valeur": 10000000, "etat": "chiffre", "unite": "€", "millesime": 2027,
             "document_type": "pap", "edition": "plf-2027", "source": "plf-2027-pap#t4"},
        ]

        md = vues.resume("credits-budgetaires", entite, points)
        lignes = md.splitlines()

        self.assertIn("- Unité : €", md)
        self.assertIn("`/series/credits-budgetaires/entites/action%3AP174-03.json`", md)
        self.assertIn("| Année | CP prévu LFI | CP réalisé | AE réalisé | Source principale |", lignes)
        self.assertNotIn("| Année | Colonne | Valeur |", md)

        # Une seule ligne par année avec données LFI/réalisé (2024, 2025, 2026 ; 2027 PLF seul omis)
        lignes_donnees = [l for l in lignes if l.startswith("| 20")]
        self.assertEqual(len(lignes_donnees), 3)
        self.assertEqual(
            lignes_donnees[0],
            "| 2024 | 1 500 999 999 | 1 909 103 748 | 1 884 762 984 | plr-2025-rap#t3 |",
        )
        self.assertEqual(
            lignes_donnees[1],
            "| 2025 | — | 424 760 201 | 426 486 318 | plr-2025-rap#t3 |",
        )
        self.assertEqual(
            lignes_donnees[2],
            "| 2026 | 19 809 845 | — | — | plf-2027-pap#t4 |",
        )

    def test_credits_uniquement_plf_renvoie_vers_json(self):
        entite = {
            "cle": "action:P196-01",
            "niveau": "action",
            "intitule_courant": "Nouvelle action 2027",
            "editions": {"premiere": 2027, "derniere": 2027},
            "intitules": [{"intitule": "Nouvelle action 2027", "millesimes": [2027]}],
        }
        points = [
            {"annee": 2027, "grandeur": "cp", "nature": "prevision", "reference": "plf",
             "valeur": 5000000, "etat": "chiffre", "unite": "€", "millesime": 2027,
             "document_type": "pap", "edition": "plf-2027", "source": "plf-2027-pap#t1"},
        ]
        md = vues.resume("credits-budgetaires", entite, points)
        self.assertIn("Aucune valeur LFI ou réalisée.", md)
        self.assertIn("PLF", md)
        self.assertIn("`/series/credits-budgetaires/entites/action%3AP196-01.json`", md)


class TestDetectionRupturesIntitule(unittest.TestCase):
    def test_rupture_type_p174_03_affichee_en_tete(self):
        entite = {
            "cle": "action:P174-03",
            "intitule_courant": "Aides à l'acquisition de véhicules propres",
            "editions": {"premiere": 2006, "derniere": 2027},
            "intitules": [
                {
                    "intitule": "Travaux de sécurité dans les mines et expropriations sur les sites miniers",
                    "millesimes": [2006, 2007],
                },
                {
                    "intitule": "Travaux de sécurité dans les mines, indemnisation et expropriations sur les sites miniers (ancien)",
                    "millesimes": [2008, 2009],
                },
                {
                    "intitule": "Aides à l'acquisition de véhicules propres (nouvelle)",
                    "millesimes": [2020],
                },
                {
                    "intitule": "Aides à l'acquisition de véhicules propres",
                    "millesimes": [2020, 2021, 2022, 2027],
                },
            ],
        }
        ruptures = vues.detecter_ruptures_intitule(entite)
        self.assertEqual(len(ruptures), 1)
        r = ruptures[0]
        self.assertEqual((r["de"], r["a"]), (2009, 2020))
        self.assertEqual(r["periode_avant"], "2006–2009")
        self.assertEqual(r["periode_apres"], "2020–2027")

        md = vues.resume("credits-budgetaires", entite, [])
        lignes = md.splitlines()
        self.assertEqual(lignes[0], "# Aides à l'acquisition de véhicules propres")
        self.assertTrue(lignes[2].startswith("> ⚠ Rupture d'intitulé détectée entre 2009 et 2020"))
        self.assertIn("2006–2009", lignes[2])
        self.assertIn("2020–2027", lignes[2])

    def test_ruptures_multiples_bornes_de_periodes(self):
        entite = {
            "cle": "action:P185-03",
            "intitule_courant": "Objectifs de développement durable",
            "intitules": [
                {"intitule": "Audiovisuel extérieur (ancien)", "millesimes": [2006]},
                {"intitule": "Enjeux globaux", "millesimes": [2011, 2016]},
                {"intitule": "Objectifs de développement durable", "millesimes": [2017, 2025]},
            ],
        }
        ruptures = vues.detecter_ruptures_intitule(entite)
        self.assertEqual(len(ruptures), 2)
        self.assertEqual((ruptures[0]["de"], ruptures[0]["a"]), (2006, 2011))
        self.assertEqual(ruptures[0]["periode_avant"], "2006")
        self.assertEqual(ruptures[0]["periode_apres"], "2011–2016")
        self.assertEqual((ruptures[1]["de"], ruptures[1]["a"]), (2016, 2017))
        self.assertEqual(ruptures[1]["periode_avant"], "2011–2016")
        self.assertEqual(ruptures[1]["periode_apres"], "2017–2025")

    def test_retouches_mineures_sans_rupture(self):
        cas_negatifs = [
            # Casse et accents
            [{"intitule": "CATÉGORIE A", "millesimes": [2006]},
             {"intitule": "Catégorie A", "millesimes": [2007]}],
            # Apostrophe typographique
            [{"intitule": "Développement de l’accès au droit", "millesimes": [2015]},
             {"intitule": "Développement de l'accès au droit", "millesimes": [2016]}],
            # Mention entre parenthèses
            [{"intitule": "Création", "millesimes": [2010]},
             {"intitule": "Création (LFI 2010 retraitée)", "millesimes": [2011]},
             {"intitule": "Création", "millesimes": [2012]}],
            # Pluriel et suppression mineure
            [{"intitule": "Contribution à la sécurité internationale", "millesimes": [2006]},
             {"intitule": "Contributions internationales (libellé modifié)", "millesimes": [2007]}],
            # Flexion féminin/masculin proche
            [{"intitule": "Audiovisuel extérieur", "millesimes": [2008]},
             {"intitule": "Action audiovisuelle extérieure", "millesimes": [2009]}],
            # Extension de libellé conservant le noyau
            [{"intitule": "Apprentissage", "millesimes": [2017]},
             {"intitule": "Appui ressources humaines et apprentissage (libellé modifié)", "millesimes": [2018]}],
        ]
        for intitules in cas_negatifs:
            entite = {"cle": "action:test", "intitule_courant": intitules[-1]["intitule"], "intitules": intitules}
            self.assertEqual(vues.detecter_ruptures_intitule(entite), [], f"Faux positif sur {intitules}")
            md = vues.resume("credits-budgetaires", entite, [])
            self.assertNotIn("⚠ Rupture d'intitulé", md)

    def test_detection_sur_libelles_et_editions(self):
        entite = {
            "cle": "recette:ligne-1416",
            "libelle_courant": "Taxe d'aide au commerce et à l'artisanat",
            "libelles": [
                {"libelle": "Prélèvement sur les entreprises de production pétrolière", "editions": [2007]},
                {"libelle": "Taxe d'aide au commerce et à l'artisanat", "editions": [2009, 2010]},
            ],
        }
        ruptures = vues.detecter_ruptures_intitule(entite)
        self.assertEqual(len(ruptures), 1)
        self.assertEqual((ruptures[0]["de"], ruptures[0]["a"]), (2007, 2009))


class TestAutresSeriesInchangees(unittest.TestCase):
    def test_format_standard_conserve_avec_alerte_rupture(self):
        entite = {
            "cle": "recette:ligne-1416",
            "intitule_courant": "Taxe d'aide au commerce et à l'artisanat",
            "editions": {"premiere": 2007, "derniere": 2010},
            "intitules": [
                {"intitule": "Prélèvement sur les entreprises de production pétrolière", "editions": [2007]},
                {"intitule": "Taxe d'aide au commerce et à l'artisanat", "editions": [2009, 2010]},
            ],
        }
        points = [
            {"annee": 2009, "nature": "realisation", "reference": "execution",
             "valeur": 550, "etat": "chiffre", "unite": "M€", "millesime": 2010,
             "edition": "plf-2010", "source": "plf-2010-vm#p010-t1"},
        ]
        md = vues.resume("recettes-fiscales", entite, points)
        self.assertIn("> ⚠ Rupture d'intitulé détectée entre 2007 et 2009", md)
        self.assertIn("| Année | Colonne | Valeur | Source | Éditions |", md)
        self.assertIn("| 2009 | réalisé | 550 | plf-2010-vm#p010-t1 | 1 |", md)
        self.assertIn("`/series/recettes-fiscales/entites/recette%3Aligne-1416.json`", md)

    def test_depenses_fiscales_format_standard_sans_rupture(self):
        entite = {
            "cle": "df:110101",
            "intitule_courant": "Exonération de la prestation d'accueil du jeune enfant",
            "editions": {"premiere": 2024, "derniere": 2026},
            "intitules": [
                {"intitule": "Exonération de la prestation d'accueil du jeune enfant", "editions": [2024, 2025, 2026]},
            ],
        }
        points = [
            {"annee": 2024, "grandeur": "cout", "nature": "realisation", "categorie": "menages",
             "valeur": 120, "etat": "chiffre", "unite": "M€", "millesime": 2026,
             "edition": "plf-2026", "source": "plf-2026-vm2#p050-t1"},
        ]
        md = vues.resume("depenses-fiscales", entite, points)
        self.assertNotIn("⚠ Rupture d'intitulé", md)
        self.assertIn("| Année | Colonne | Valeur | Source | Éditions |", md)
        self.assertIn("| 2024 | coût réalisé ménages | 120 | plf-2026-vm2#p050-t1 | 1 |", md)


if __name__ == "__main__":
    unittest.main()
