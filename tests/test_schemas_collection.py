"""Tests unitaires synthétiques des lecteurs Python de schémas dans `lpa38/collection/`."""

import pathlib
import unittest

from lpa38 import schemas
from lpa38.collection import pap_rap, vm_t1, vm_t2, vm_t2_liste
from lpa38.parseur.tableaux import header_row_count, make_table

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

    def test_lecture_par_action_pap_2006(self):
        schema = schemas.charger("credits-par-action", ROOT)
        tab = {
            "id": "p013-t222",
            "page": 13,
            "type": "tableau",
            "tableau": {
                "colonnes": [
                    "Numéro et intitulé de l'action",
                    "Autorisations d'engagement",
                    "Crédits de paiement",
                ],
                "lignes": [
                    ["01 Analyse stratégique", "5.784.102", "4.570.379"],
                    ["02 Prospective", "47.560.216", "40.815.637"],
                    ["Totaux", "53.344.318", "45.386.016"],
                ],
                "valeurs": [
                    [None, 5784102, 4570379],
                    [None, 47560216, 40815637],
                    [None, 53344318, 45386016],
                ],
                "rangees": [
                    {"code": "01", "chemin": ["01 Analyse stratégique"]},
                    {"code": "02", "chemin": ["02 Prospective"]},
                    {"chemin": ["Totaux"], "agregat": True},
                ],
            },
        }
        blocks = [
            {"id": "p013-y036", "page": 13, "type": "entete-page", "texte": "PLF 2006 Programme 144 : Environnement"},
            {"id": "p013-y193", "page": 13, "type": "titre", "texte": "Présentation par action des crédits demandés pour 2006"},
            tab,
        ]
        lus = schemas.appliquer(schema, blocks, "plf-2006-pap-defense", parseur=pap_rap)
        self.assertEqual(len(lus), 1)
        fam = tab["tableau"]["famille"]
        self.assertEqual(fam["forme"], "par-action")
        self.assertEqual(fam["lecture"], "pap-demandes")
        self.assertEqual(fam["ecarts"], [])
        idx = schemas.index(fam)
        d_ae = schemas.dimensions(idx, 0, 1)
        self.assertEqual(d_ae["niveau"], "action")
        self.assertEqual(d_ae["programme"], "P144")
        self.assertEqual(d_ae["action"], "P144-01")
        self.assertEqual(d_ae["grandeur"], "ae")
        self.assertEqual(d_ae["exercice"], 2006)
        self.assertEqual(d_ae["phase"], "propose")
        self.assertEqual(schemas.dimensions(idx, 2, 2)["niveau"], "programme")


class TestVmT2EnrichirTableaux(unittest.TestCase):
    def test_preuves_annee_par_mission_et_ecart_mission(self):
        schema = schemas.charger("depenses-fiscales-par-mission", ROOT)
        tab_par = {
            "id": "p011-t460",
            "page": 11,
            "type": "tableau",
            "tableau": {
                "colonnes": ["Mission", "Coût en millions d'euros", "Nombre"],
                "lignes": [["Défense", "10", "2"]],
                "valeurs": [[None, 10, 2]],
            },
        }
        tab_ecart = {
            "id": "p015-t107",
            "page": 15,
            "type": "tableau",
            "tableau": {
                "colonnes": ["Mission", "Prévision PLF 2025", "Exécution PLF 2026", "Commentaire"],
                "lignes": [["Défense", "10", "12", "RAS"]],
                "valeurs": [[None, 10, 12, None]],
            },
        }
        blocks = [
            {"id": "p011-y207", "page": 11, "type": "titre", "texte": "Dépenses fiscales par mission pour 2018"},
            tab_par,
            {"id": "p014-y716", "page": 14, "type": "paragraphe", "texte": "L'évaluation de l'année 2024 montre un écart."},
            tab_ecart,
        ]
        schemas.appliquer(schema, blocks, "plf-2018-vm-t2")
        vm_t2_liste.enrichir_tableaux(blocks, {"id": "plf-2018-vm-t2", "millesime": 2018})
        self.assertEqual(tab_par["tableau"]["famille"]["preuve_annee"], "plf-2018-vm-t2#p011-y207")
        self.assertEqual(tab_ecart["tableau"]["famille"]["preuve_annee"], "plf-2018-vm-t2#p014-y716")
        self.assertEqual(tab_ecart["tableau"]["famille"]["annee"], 2024)
        self.assertIs(vm_t2.enrichir_tableaux, vm_t2_liste.enrichir_tableaux)


class TestHeaderRowCountMilliersPoints(unittest.TestCase):
    def test_montants_a_points_ne_sont_pas_des_entetes(self):
        rows = [
            ["Numéro et intitulé de l'action", "Autorisations d'engagement", "Crédits de paiement"],
            ["01 Planification", "865.551.577", "855.953.191"],
            ["02 Forces terrestres", "9.939.377.974", "9.292.188.830"],
            ["07 Opérations intérieures", "0", "0"],
        ]
        self.assertEqual(header_row_count(rows), 1)


class TestHeaderRowCountSuiteMinuscule(unittest.TestCase):
    def test_suite_de_libelle_en_minuscule_reste_dans_l_en_tete(self):
        rows = [
            ["Date de publication", "Ouvertures AE", "", "Annulations AE", ""],
            ["au journal officiel", "", "", "", ""],
            ["", "Titre 2", "Autres titres", "Titre 2", "Autres titres"],
            ["09/12/2006", "", "", "", "1 217 512"],
        ]
        self.assertEqual(header_row_count(rows), 3)

    def test_regroupement_en_majuscule_arrete_l_en_tete(self):
        rows = [
            ["Libellé", "Montant", "Total"],
            ["Suppressions votées", "", ""],
            ["Mesure A", "12", "12"],
        ]
        self.assertEqual(header_row_count(rows), 1)


class TestRecapitulatifObjectifsIndicateurs(unittest.TestCase):
    def test_suite_d_intitule_recollee_sans_entete(self):
        rows = [["OBJECTIF 1", "Améliorer l'accès à l'emploi des bénéficiaires du RSA et de la"],
                ["", "prime d'activité"],
                ["INDICATEUR 1.1", "Part des foyers dont un membre reprend une"],
                ["", "activité"],
                ["INDICATEUR 1.2", "Taux de sortie"]]
        t = make_table(rows)
        self.assertEqual(t["en_tetes"], [])
        self.assertEqual(t["lignes"], [
            ["OBJECTIF 1", "Améliorer l'accès à l'emploi des bénéficiaires du RSA et de la prime d'activité"],
            ["INDICATEUR 1.1", "Part des foyers dont un membre reprend une activité"],
            ["INDICATEUR 1.2", "Taux de sortie"]])
        # un autre tableau à deux colonnes garde ses rangées
        self.assertEqual(len(make_table([["Action", "Libellé"], ["", "suite"]])["lignes"]), 1)

    def test_forme_a_quatre_colonnes_ramenee_a_deux(self):
        rows = [["", "OBJECTIF", "1", "Mettre en oeuvre une stratégie nationale d'adoption notamment en sécurisant les"],
                ["procédures d'adoption à l'étranger", "", "", ""],
                ["INDICATEUR", "", "1.1", "Proportion d'adoptions internationales réalisées par"],
                ["", "", "", "l'intermédiaire de l'Agence"],
                ["INDICATEUR", "", "1.2", "Délai moyen"]]
        self.assertEqual(make_table(rows)["lignes"], [
            ["OBJECTIF 1", "Mettre en oeuvre une stratégie nationale d'adoption notamment en sécurisant les "
                           "procédures d'adoption à l'étranger"],
            ["INDICATEUR 1.1", "Proportion d'adoptions internationales réalisées par l'intermédiaire de l'Agence"],
            ["INDICATEUR 1.2", "Délai moyen"]])
        # un tableau à quatre colonnes d'une autre forme garde ses colonnes
        self.assertEqual(len(make_table([["Action", "", "1", "x"], ["suite", "", "", ""]])["lignes"][0]), 4)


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


class TestVmListeMontantsCommeAnnees(unittest.TestCase):
    def test_mesure_aux_montants_en_annees_pas_en_tete(self):
        # PLF 2007, 110214 : des montants « 1860 1970 2000 » lus comme des années fondaient la
        # fiche avec la suivante ; une rangée qui commence par un numéro de mesure n'est jamais un en-tête.
        ligne = lambda t, x: {"text": t, "bbox": [x, 100, x + 30, 110]}
        annees = [ligne("2005", 400), ligne("2006", 450), ligne("2007", 500)]
        mesure = [ligne("11 02 14 Réduction d'impôt", 50), ligne("1860", 400), ligne("1970", 450), ligne("2000", 500)]
        self.assertTrue(vm_t2_liste._is_header_row(annees, 600))
        self.assertFalse(vm_t2_liste._is_header_row(mesure, 600))
