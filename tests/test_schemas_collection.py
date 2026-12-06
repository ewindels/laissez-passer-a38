"""Tests unitaires synthétiques des lecteurs Python de schémas dans `lpa38/collection/`."""

import pathlib
import unittest

from lpa38 import schemas
from lpa38.collection import pap_rap, vm_t1

ROOT = str(pathlib.Path(__file__).resolve().parent.parent)


class TestPapRapIndicateursContexte(unittest.TestCase):
    def test_suivi_contexte_mission_programme_objectif_indicateur(self):
        schema = schemas.charger("indicateurs-performance", ROOT)
        tab_mission = {
            "id": "p005-t100",
            "page": 5,
            "type": "tableau",
            "tableau": {
                "colonnes": ["Sous-indicateur", "Unité", "Réalisation 2024", "Prévision 2025", "Cible 2026"],
                "lignes": [["Taux global", "%", "82", "85", "90"]],
                "valeurs": [[None, None, 82, 85, 90]],
            },
        }
        tab_prog = {
            "id": "p012-t200",
            "page": 12,
            "type": "tableau",
            "tableau": {
                "colonnes": ["Unité", "Réalisation 2024", "Prévision 2025"],
                "lignes": [["%", "74,5", "80"]],
                "valeurs": [[None, 74.5, 80]],
            },
        }
        tab_suite = {
            "id": "p013-t050",
            "page": 13,
            "type": "tableau",
            "tableau": {
                "colonnes": ["Unité", "Réalisation 2024", "Prévision 2025"],
                "lignes": [["%", "75", "81"]],
                "valeurs": [[None, 75, 81]],
            },
        }
        blocks = [
            {"id": "p005-y010", "page": 5, "type": "titre", "texte": "Indicateurs de la mission"},
            {"id": "p005-y020", "page": 5, "type": "titre", "texte": "Objectif 1 : Garantir la disponibilité"},
            {"id": "p005-y030", "page": 5, "type": "titre", "texte": "Indicateur 1.1 : Taux de disponibilité (du point de vue du citoyen)"},
            tab_mission,
            {"id": "p005-y300", "page": 5, "type": "paragraphe", "texte": "Précisions méthodologiques : source état-major."},
            {"id": "p005-y350", "page": 5, "type": "paragraphe", "texte": "Analyse des résultats : en hausse."},
            {"id": "p010-y010", "page": 10, "type": "titre", "texte": "Programme 178 : Préparation et emploi des forces"},
            {"id": "p011-y010", "page": 11, "type": "titre", "texte": "Objectifs et indicateurs de performance"},
            {"id": "p012-y010", "page": 12, "type": "titre", "texte": "OBJECTIF"},
            {"id": "p012-y020", "page": 12, "type": "paragraphe", "texte": "2 – Assurer l'entraînement"},
            {"id": "p012-y030", "page": 12, "type": "titre", "texte": "INDICATEUR"},
            {"id": "p012-y040", "page": 12, "type": "paragraphe", "texte": "2.1 – Heures de vol réalisées"},
            {"id": "p012-y050", "page": 12, "type": "paragraphe", "texte": "(du point de vue du contribuable)"},
            tab_prog,
            tab_suite,
        ]
        lus = schemas.appliquer(schema, blocks, "plf-2026-pap-defense", parseur=pap_rap)
        self.assertEqual(len(lus), 3)

        ctx1 = tab_mission["tableau"]["famille"]["contexte"]
        self.assertEqual(ctx1["niveau"], "mission")
        self.assertEqual(ctx1["objectif_numero"], "1")
        self.assertEqual(ctx1["objectif"], "Garantir la disponibilité")
        self.assertEqual(ctx1["indicateur_numero"], "1.1")
        self.assertEqual(ctx1["indicateur"], "Taux de disponibilité")
        self.assertEqual(ctx1["point_de_vue"], "citoyen")
        self.assertEqual(ctx1["methodologie"], "p005-y300")
        self.assertEqual(ctx1["analyse"], "p005-y350")

        ctx2 = tab_prog["tableau"]["famille"]["contexte"]
        self.assertEqual(ctx2["niveau"], "programme")
        self.assertEqual(ctx2["programme"], "P178")
        self.assertEqual(ctx2["objectif_numero"], "2")
        self.assertEqual(ctx2["objectif"], "Assurer l'entraînement")
        self.assertEqual(ctx2["indicateur_numero"], "2.1")
        self.assertEqual(ctx2["indicateur"], "Heures de vol réalisées")
        self.assertEqual(ctx2["point_de_vue"], "contribuable")

        ctx3 = tab_suite["tableau"]["famille"]["contexte"]
        self.assertEqual(ctx3, {"suite": True})


class TestPapRapCreditsParAction(unittest.TestCase):
    def test_lecture_deux_lignes_pap_2024(self):
        schema = schemas.charger("credits-par-action", ROOT)
        tab = {
            "id": "p013-t250",
            "page": 13,
            "type": "tableau",
            "tableau": {
                "colonnes": [
                    "Programme / Action LFI 2023 PLF 2024",
                    "Autorisations d'engagement",
                    "Crédits de paiement",
                ],
                "lignes": [
                    ["178 Préparation des forces", "1 000", "900"],
                    ["", "1 200", "1 100"],
                    ["01 Planification", "400", "350"],
                    ["", "500", "450"],
                    ["02 Nouvelle action", "100", "100"],
                    ["03 Ancienne action (ancien)", "50", "50"],
                ],
                "valeurs": [
                    [None, 1000, 900],
                    [None, 1200, 1100],
                    [None, 400, 350],
                    [None, 500, 450],
                    [None, 100, 100],
                    [None, 50, 50],
                ],
                "rangees": [
                    {"code": "P178", "chemin": ["178 Préparation des forces"], "ligne": 1},
                    {"chemin": ["178 Préparation des forces"], "ligne": 2},
                    {"code": "01", "chemin": ["01 Planification"], "ligne": 1},
                    {"chemin": ["01 Planification"], "ligne": 2},
                    {"code": "02", "chemin": ["02 Nouvelle action"], "ligne": 1},
                    {"code": "03", "chemin": ["03 Ancienne action (ancien)"], "ligne": 1},
                ],
            },
        }
        blocks = [
            {"id": "p013-y050", "page": 13, "type": "titre", "texte": "Récapitulation des crédits par programme et action"},
            tab,
        ]
        lus = schemas.appliquer(schema, blocks, "plf-2024-pap-defense", parseur=pap_rap)
        self.assertEqual(len(lus), 1)
        fam = tab["tableau"]["famille"]
        self.assertEqual(fam["forme"], "programme-et-action")
        self.assertEqual(fam["lecture"], "pap-deux-lignes")
        self.assertEqual(fam["ecarts"], [])

        idx = schemas.index(fam)
        # Ligne 0 = P178 LFI 2023, ligne 1 = P178 PLF 2024
        self.assertEqual(schemas.dimensions(idx, 0, 1)["phase"], "vote")
        self.assertEqual(schemas.dimensions(idx, 0, 1)["exercice"], 2023)
        self.assertEqual(schemas.dimensions(idx, 1, 2)["phase"], "propose")
        self.assertEqual(schemas.dimensions(idx, 1, 2)["exercice"], 2024)
        self.assertEqual(schemas.dimensions(idx, 1, 2)["grandeur"], "cp")
        # Action sur 1 ligne : par défaut PLF 2024 (ligne 2), sauf « (ancien) » -> LFI 2023 (ligne 1)
        self.assertEqual(schemas.dimensions(idx, 4, 1)["phase"], "propose")
        self.assertEqual(schemas.dimensions(idx, 4, 1)["action"], "P178-02")
        self.assertEqual(schemas.dimensions(idx, 5, 1)["phase"], "vote")
        self.assertEqual(schemas.dimensions(idx, 5, 1)["action"], "P178-03")


class TestVmT1RecettesFiscales(unittest.TestCase):
    def test_assemblage_multilignes_et_colonne_empilee(self):
        schema = schemas.charger("recettes-fiscales", ROOT)
        tab = {
            "id": "p014-t198",
            "page": 14,
            "type": "tableau",
            "tableau": {
                "unite": "en millions d'euros",
                "colonnes": [
                    "Désignation des recettes",
                    "Exécution 2019",
                    "LFI 2020 LFI+LFR 2020",
                    "Révisé 2020",
                    "PLF 2021",
                ],
                "lignes": [
                    ["A. Recettes fiscales", "300 000", "310 000", "280 000", "295 000"],
                    ["1 Impôt sur le", "", "76 000", "", ""],
                    ["", "75 000", "", "70 000", "74 000"],
                    ["revenu", "", "72 000", "", ""],
                    ["B. Remboursements et dégrèvements", "120 000", "125 000", "130 000", "132 000"],
                    ["C. Recettes fiscales nettes (A – B)", "180 000", "185 000", "150 000", "163 000"],
                ],
            },
        }
        lus = schemas.appliquer(schema, [tab], "plf-2021-vm-t1", parseur=vm_t1)
        self.assertEqual(len(lus), 1)
        fam = tab["tableau"]["famille"]
        self.assertEqual(fam["forme"], "synthese")
        rangees = dict(fam["rangees"])
        # Lignes 1+2+3 assemblées : libellé complet, ligne 3 = LFI+LFR empilée
        self.assertEqual(rangees[1]["intitule"], "Impôt sur le revenu")
        self.assertEqual(rangees[1]["categorie"], "brut")
        self.assertEqual(rangees[1]["ligne"], 1)
        self.assertEqual(rangees[2]["ligne"], 2)
        self.assertEqual(rangees[3]["reference"], "lfi-lfr")
        self.assertEqual(rangees[3]["ligne"], 3)
        # Sections B et C
        self.assertEqual(rangees[4]["categorie"], "remboursements-degrevements")
        self.assertEqual(rangees[5]["categorie"], "net")
        self.assertEqual(rangees[5]["intitule"], "Recettes fiscales nettes")


if __name__ == "__main__":
    unittest.main()
