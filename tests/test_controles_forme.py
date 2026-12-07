"""Contrôles de forme non bloquants : `frontieres`, `forme-titres`, `gabarit` (`lpa38/controles.py`)."""

import unittest

from lpa38 import admission, controles


def bloc(i, type_, texte, page=1, bbox=None):
    return {"id": i, "type": type_, "texte": texte, "page": page, "bbox": bbox}


class TestControlesForme(unittest.TestCase):
    def test_frontieres_coupure_entre_blocs_et_rangees(self):
        # une phrase coupée par un en-tête de page, et une cellule dont la suite tombe sur la rangée suivante
        blocks = [bloc("p001-b1", "paragraphe", "Le programme finance les actions de"),
                  bloc("p002-b0", "entete-page", "Projet de loi"),
                  bloc("p002-b1", "paragraphe", "soutien aux communes."),
                  bloc("p002-b2", "liste", "- premier item sans point"),
                  bloc("p002-b3", "liste", "- deuxième item"),
                  {"id": "p002-t1", "type": "tableau", "page": 2,
                   "tableau": {"lignes": [["Dotation de", "12"], ["fonctionnement", ""]]}}]
        ch, (n, base), cas = controles.frontieres(blocks)
        self.assertEqual([(c["id"], c["sens"]) for c in cas], [("p002-b1", "coupure"), ("p002-t1", "coupure")])
        self.assertEqual((n, base), (2, 6))
        self.assertEqual(ch["resultat"], "avertissement")
        # une sous-ligne budgétaire « dont … » et une énumération « b. … » ne sont pas des phrases coupées
        suites = [bloc("p003-b1", "paragraphe", "Personnel civil"), bloc("p003-b2", "paragraphe", "dont transformation"),
                  bloc("p003-b3", "titre", "a. Rappel"), bloc("p003-b4", "titre", "b. Commentaire"),
                  {"id": "p003-t1", "type": "tableau", "page": 3,
                   "tableau": {"lignes": [["Titre 2", "12"], ["dont pensions", ""]]}}]
        self.assertEqual(controles.frontieres(suites)[2], [])

    def test_frontieres_cachee_dans_un_paragraphe(self):
        # la première ligne s'arrête loin du bord droit, sans ponctuation, et la suivante commence par une majuscule
        p = bloc("p001-b1", "paragraphe", "Titre resté collé Le texte suit ici.", bbox=[50, 100, 450, 130])
        lignes = {1: [(50, 100, 200, 110, "Titre resté collé"), (50, 115, 448, 125, "Le texte suit ici.")]}
        self.assertEqual([c["sens"] for c in controles.frontieres([p], lignes)[2]], ["cachee"])
        lignes[1][0] = (50, 100, 200, 110, "Fin de paragraphe.")
        self.assertEqual(controles.frontieres([p], lignes)[2], [])

    def test_forme_titres(self):
        blocks = [bloc("a", "titre", "Les crédits du programme augmentent de manière notable cette année par rapport à 2025."),
                  bloc("b", "titre", "et des collectivités territoriales"),
                  bloc("c", "titre", "Présentation stratégique du projet annuel de performances"),
                  bloc("d", "titre", "a. Besoins opérationnels"), bloc("e", "titre", "e) les dépenses de formation")]
        self.assertEqual([c["id"] for c in controles.forme_titres(blocks)[2]], ["a", "b"])

    def test_gabarit_ecarte_intertitre_numerote(self):
        # un pied de page resté en paragraphe sur chaque page, et « Article n : » au même endroit, un titre chaque fois différent
        blocks = []
        for p in range(1, 7):
            blocks.append(bloc(f"p{p}-b1", "titre", f"Article {p} :", page=p, bbox=[50, 80, 200, 90]))
            blocks.append(bloc(f"p{p}-b2", "paragraphe", f"Page {p} / 6", page=p, bbox=[250, 800, 300, 810]))
        ch, (n, base), cas = controles.gabarit(blocks)
        self.assertEqual({c["id"] for c in cas}, {f"p{p}-b2" for p in range(1, 7)})
        self.assertEqual((n, base), (6, 12))

    def test_non_bloquants_sans_effet_sur_le_statut(self):
        checks = [{"nom": "gabarit", "resultat": "avertissement", "detail": ""}]
        self.assertEqual(admission.statut(checks, {"gabarit": (6, 12)}), ("conforme", None))
        self.assertEqual(checks[0]["mesure"], {"defauts": 6, "base": 12, "seuil": None})
        self.assertFalse(admission.au_dessus("gabarit", (6, 12)))


if __name__ == "__main__":
    unittest.main()
