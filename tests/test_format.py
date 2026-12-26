"""Le contrat du document (docs/format.md) : ce que le lecteur strict relit, ce qu'il refuse."""

import unittest

from outils import format as fmt

META = {"id": "x-2025", "titre": "Titre : « deux points »", "millesime": 2025, "serie": "c-serie",
        "identifiants": {"nor": "ECOX2500001L"}, "relations": [{"partie-de": "y"}], "source": {"sha256": "ab"},
        "errata": [{"page": 12, "imprime": "dépences", "correct": "dépenses", "motif": "coquille"}]}
ENTETE = "---\nid: x-2025\ntitre: T\nmillesime: 2025\nsource:\n  sha256: ab\n"

TABLEAU = {
    "id": "p012-t243",
    "pages": [12, 13],
    "unite": "(en euros)",
    "chemins": [["Action"], ["AE", "2017"], ["AE", "2018 | révisé"]],
    "lignes": [
        ["144 – Environnement", "1 531", "1 443"],
        ["", "1 429", "1 435"],
        ["03 – Renseignement", "(324)", "–"],
        ["+ signe", "n.d.", "12\n%"],
    ],
    "notes": ["(*) Hors fonds de concours."],
}


def document(md_tableau):
    return fmt.ecrire_document(
        META,
        [
            {
                "type": "page",
                "page": 12,
                "hors_flux": [("entete-page", "Programme 144")],
            },
            {"type": "titre", "niveau": 2, "texte": "Crédits"},
            {"type": "tableau", "md": md_tableau},
        ],
    )


class TestFormatMarkdown(unittest.TestCase):
    def test_aller_retour(self):
        md = fmt.ecrire_tableau(
            TABLEAU,
            legende="Récapitulation",
            niveaux=[(1, False), (1, True), (2, False), (2, False)],
        )
        meta, blocs = fmt.lire(document(md))
        self.assertEqual(meta, META)
        self.assertEqual(
            [b["type"] for b in blocs],
            ["entete-page", "titre", "paragraphe", "tableau", "paragraphe"],
        )
        t = blocs[3]["tableau"]
        self.assertEqual(t["pages"], [12, 13])
        self.assertEqual(t["unite"], "(en euros)")
        self.assertEqual(t["chemins"], TABLEAU["chemins"])
        self.assertEqual(t["lignes"], TABLEAU["lignes"])
        self.assertEqual(
            [r["chemin"] for r in t["rangees"]],
            [
                ["144 – Environnement"],
                ["144 – Environnement"],
                ["144 – Environnement", "03 – Renseignement"],
                ["144 – Environnement", "+ signe"],
            ],
        )
        self.assertEqual([r.get("ligne") for r in t["rangees"]], [1, 2, None, None])
        self.assertEqual(blocs[2]["legende_de"], "p012-t243")
        self.assertEqual(blocs[4]["note_de"], "p012-t243")

    def test_termes_des_lignes(self):
        t = {"id": "t1", "termes": ["LFI 2025", "PLF 2026"], "chemins": [["Programme"], [], ["AE"]],
             "lignes": [["851 – Prêts", "LFI 2025", "1 000"], ["", "PLF 2026", "600"],
                        ["", "", ""], ["852 – Dettes", "PLF 2026", "211"]]}
        md = fmt.ecrire_tableau(t, niveaux=[(1, False), (1, True), (1, True), (1, False)])
        self.assertIn('lignes="LFI 2025|PLF 2026"', md)
        lu = fmt.lire(document(md))[1][2]["tableau"]
        self.assertEqual((lu["termes"], lu["colonne_termes"]), (t["termes"], 1))
        self.assertEqual([r["terme"] for r in lu["rangees"]], ["LFI 2025", "PLF 2026", None, "PLF 2026"])

    def test_en_tete_suite(self):
        t = {"id": "t1", "chemins": [["Action"], ["Action"], ["AE"]], "suites": [1],
             "lignes": [["01", "Prime pour l’emploi", "3 284"], ["Total", "", "3 284"]]}
        md = fmt.ecrire_tableau(t)
        self.assertIn("| Action | + | AE |", md)
        lu = fmt.lire(document(md))[1][2]["tableau"]
        self.assertEqual((lu["chemins"], lu["suites"]), (t["chemins"], [1]))
        lu = fmt.lire(document(md.replace("| + |", "| \\+ |")))[1][2]["tableau"]
        self.assertEqual((lu["chemins"][1], lu["suites"]), (["+"], []))

    def test_bruit_d_extraction(self):
        md = fmt.ecrire_tableau({"id": "t1", "chemins": [["A"]], "lignes": [["a\r\nb\x03"], ["  + c"]]})
        _, blocs = fmt.lire(fmt.ecrire_document(META, [{"type": "paragraphe", "texte": "x\x02y\rz"}, {"type": "tableau", "md": md}]))
        self.assertEqual(blocs[0]["texte"], "xy\nz")
        self.assertEqual(blocs[1]["tableau"]["lignes"], [["a\nb"], ["+ c"]])

    def refus(self, md, morceau, entete=ENTETE + "---\n"):
        with self.assertRaises(fmt.ErreurFormat) as e:
            fmt.lire(entete + md)
        self.assertIn(morceau, str(e.exception))

    def test_refus(self):
        grille = "| A | B |\n| --- | --- |\n"
        self.refus(grille, "région")
        self.refus(
            "<!-- tableau id=t1 -->\n" + grille + "| 1 |\n<!-- /tableau -->",
            "1 cellules au lieu de 2",
        )
        self.refus(
            "<!-- tableau id=t1 -->\n"
            + grille
            + "| a | 1 |\n| ›› b | 2 |\n<!-- /tableau -->",
            "niveau 3",
        )
        self.refus(
            "<!-- tableau id=t1 -->\n" + grille + "| + | 1 |\n<!-- /tableau -->",
            "« + »",
        )
        self.refus(
            "<!-- tableau id=t1 -->\n" + grille + "| a | 1 |\n| + suite | 2 |\n<!-- /tableau -->",
            "le libellé s'écrit entier",
        )
        self.refus(
            "<!-- tableau id=t1 forme=x -->\n" + grille + "<!-- /tableau -->",
            "attribut inconnu",
        )
        termes = '<!-- tableau id=t1 lignes="A|B" -->\n| X |  | Y |\n| --- | --- | --- |\n'
        self.refus(termes.replace("A|B", "A") + "| a | A | 1 |\n<!-- /tableau -->", "deux termes")
        self.refus(termes + "| a | C | 1 |\n<!-- /tableau -->", "aucune colonne")
        self.refus(termes + "| a | A | 1 |\n| + |  | 2 |\n<!-- /tableau -->", "a son terme")
        fmt.lire(ENTETE + "---\n" + termes + "| a | A | 1 |\n| + | B | 2 |\n| Total | | 3 |\n<!-- /tableau -->")
        self.refus(termes + "| a | B | 1 |\n| + | A | 2 |\n<!-- /tableau -->", "hors d'ordre")
        self.refus("<!-- tableau pages=1 -->\n" + grille + "<!-- /tableau -->", "un id")
        self.refus("<!-- tableau id=t1 -->\n" + grille, "non fermée")
        self.refus(
            "<!-- tableau id=t1 -->\n| A |\n| -- |\n<!-- /tableau -->", "sépare l'en-tête"
        )
        self.refus("<!-- autre -->", "commentaire inconnu")
        for tete in ("| A | B | + |", "| + | B | C |", "|  | + | C |"):
            self.refus(
                f"<!-- tableau id=t1 -->\n{tete}\n| --- | --- | --- |\n<!-- /tableau -->",
                "juste après elle",
            )
        self.refus("Texte\x03 bruité", "caractère de contrôle")
        self.refus("Fin de ligne Windows\r", "caractère de contrôle")
        self.refus(
            "<!-- tableau id=t1 pages=1 feuille=A -->\n" + grille + "<!-- /tableau -->", "pas les deux"
        )
        self.refus("", "en-tête YAML", entete="")
        self.refus("", "clé d'en-tête inconnue : forme", entete=ENTETE + "forme: x\n---\n")
        self.refus("", "obligatoire absente : millesime", entete="---\nid: x-2025\ntitre: T\nsource: {sha256: ab}\n---\n")
        self.refus("", "sha256", entete="---\nid: x-2025\ntitre: T\nmillesime: 2025\nsource: {url: u}\n---\n")
        self.refus("", "id : minuscules", entete=ENTETE.replace("id: x-2025", "id: X_1") + "---\n")
        self.refus("", "relations", entete=ENTETE + "relations:\n  - {annexe-de: y}\n---\n")
        self.refus("", "relations", entete=ENTETE + "relations:\n  - {partie-de: x-2025}\n---\n")
        self.refus("", "son année (2024) est le millésime (2025)", entete=ENTETE.replace("id: x-2025", "id: x-2024-cpf") + "---\n")
        self.refus("", "identifiants", entete=ENTETE + "identifiants: {isbn: '1'}\n---\n")
        self.refus(
            "", "erratum 1 : motif manquant",
            entete=ENTETE + "errata:\n  - {page: 3, imprime: a, correct: b}\n---\n",
        )


if __name__ == "__main__":
    unittest.main()
