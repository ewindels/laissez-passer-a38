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
    "titre": "Récapitulation",
    "unite": "(en euros)",
    "chemins": [["Action"], ["AE", "2017"], ["AE", "2018 | révisé"]],
    "lignes": [
        ["144 – Environnement", "1 531", "1 443"],
        ["", "1 429", "1 435"],
        ["03 – Renseignement", "(324)", "–"],
        ["+ signe", "n.d.", "12\n%"],
    ],
    "champ": "Budget général.",
    "lecture": "En 2017, 1 531 euros.",
    "notes": ["(*) Hors fonds de concours."],
    "source": "Direction du budget.",
}


def document(md_tableau):
    return fmt.ecrire_document(
        META,
        [
            {"type": "page", "page": 12},
            {"type": "titre", "niveau": 1, "texte": "Crédits"},
            {"type": "tableau", "md": md_tableau},
        ],
    )


class TestFormatMarkdown(unittest.TestCase):
    def test_aller_retour(self):
        md = fmt.ecrire_tableau(
            TABLEAU,
            niveaux=[(1, False), (1, True), (2, False), (2, False)],
        )
        self.assertNotIn('unite="', md)
        self.assertIn("- **Titre** : Récapitulation", md)
        self.assertIn("- **Unité** : (en euros)", md)
        self.assertIn("- **Source** : Direction du budget.", md)
        meta, blocs = fmt.lire(document(md))
        self.assertEqual(meta, META)
        self.assertEqual(
            [b["type"] for b in blocs],
            ["titre", "tableau"],
        )
        t = blocs[1]["tableau"]
        self.assertEqual(t["pages"], [12, 13])
        self.assertEqual(t["titre"], "Récapitulation")
        self.assertEqual(t["unite"], "(en euros)")
        self.assertEqual(t["champ"], "Budget général.")
        self.assertEqual(t["lecture"], "En 2017, 1 531 euros.")
        self.assertEqual(t["notes"], ["(*) Hors fonds de concours."])
        self.assertEqual(t["source"], "Direction du budget.")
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

    def test_texte_libre_tolere(self):
        md = (
            ENTETE
            + "---\n\n<!-- p. 12 -->\n\n"
            + "<!-- tableau id=p012-t1 pages=12 -->\n"
            + "Récapitulation\n\n| A | B |\n| --- | --- |\n| x | 1 |\n\n(*) Note libre.\n<!-- /tableau -->\n"
        )
        _, blocs = fmt.lire(md)
        self.assertEqual([b["type"] for b in blocs], ["paragraphe", "tableau", "paragraphe"])
        self.assertEqual(blocs[0]["legende_de"], "p012-t1")
        self.assertEqual(blocs[2]["note_de"], "p012-t1")

    def test_figure_et_encadre_et_champs(self):
        doc = fmt.ecrire_document(
            META,
            [
                {"type": "page", "page": 3},
                {
                    "type": "figure",
                    "figure": {
                        "id": "p003-f01",
                        "pages": [3],
                        "titre": "Graphique 1 – Évolution",
                        "unite": "En %",
                        "champ": "France entière.",
                        "source": "DREES.",
                    },
                },
                {
                    "type": "encadre",
                    "id": "p003-e01",
                    "pages": [3],
                    "titre": "Encadré 1 – Méthode",
                    "blocs": [
                        {"type": "paragraphe", "texte": "Texte de l'encadré."},
                        {
                            "type": "tableau",
                            "tableau": {
                                "id": "p003-t01",
                                "pages": [3],
                                "chemins": [["A"], ["B"]],
                                "lignes": [["x", "1"]],
                            },
                        },
                    ],
                },
                {
                    "type": "champs",
                    "id": "p003-c01",
                    "pages": [3],
                    "champs": [{"libelle": "Objectif", "valeur": "Aider"}],
                },
            ],
        )
        _, blocs = fmt.lire(doc)
        self.assertEqual([b["type"] for b in blocs], ["figure", "encadre", "champs"])
        self.assertEqual(blocs[0]["figure"]["titre"], "Graphique 1 – Évolution")
        self.assertEqual(blocs[0]["figure"]["lignes"], [])
        self.assertEqual(blocs[1]["titre"], "Encadré 1 – Méthode")
        self.assertEqual([b["type"] for b in blocs[1]["blocs"]], ["paragraphe", "tableau"])
        self.assertEqual([b["type"] for b in fmt.iterer_blocs(blocs)], ["figure", "encadre", "paragraphe", "tableau", "champs"])
        self.assertEqual(blocs[2]["champs"], [{"libelle": "Objectif", "valeur": "Aider"}])
        self.assertEqual(blocs[2]["pages"], [3])

    def test_termes_des_lignes(self):
        t = {"id": "t1", "termes": ["LFI 2025", "PLF 2026"], "chemins": [["Programme"], [], ["AE"]],
             "lignes": [["851 – Prêts", "LFI 2025", "1 000"], ["", "PLF 2026", "600"],
                        ["", "", ""], ["852 – Dettes", "PLF 2026", "211"]]}
        md = fmt.ecrire_tableau(t, niveaux=[(1, False), (1, True), (1, True), (1, False)])
        self.assertIn('lignes="LFI 2025|PLF 2026"', md)
        lu = fmt.lire(document(md))[1][1]["tableau"]
        self.assertEqual((lu["termes"], lu["colonne_termes"]), (t["termes"], 1))
        self.assertEqual([r["terme"] for r in lu["rangees"]], ["LFI 2025", "PLF 2026", None, "PLF 2026"])

    def test_listes_imbriquees(self):
        corps = "- a\n\n  - b\n\n<!-- p. 2 -->\n\n  - c\n\n- d\n"
        _, blocs = fmt.lire(ENTETE + "---\n\n<!-- p. 1 -->\n\n" + corps)
        listes = [b for b in blocs if b["type"] == "liste"]
        self.assertEqual([(b["niveau"], b["texte"]) for b in listes], [(1, "a"), (2, "b"), (2, "c"), (1, "d")])
        self.assertIn("- a\n\n  - b\n\n  - c\n\n- d\n", fmt.ecrire_document(META, listes))
        with self.assertRaises(fmt.ErreurFormat):  # le titre courant ne se garde pas
            fmt.lire(ENTETE + "---\n\n<!-- p. 1 -->\n<!-- entete-page: Mission -->\n\nTexte\n")
        for faux in ("  - b\n", "- a\n\n    - c\n", "- a\n\n - b\n"):
            with self.assertRaises(fmt.ErreurFormat):
                fmt.lire(ENTETE + "---\n\n" + faux)

    def test_en_tete_suite(self):
        t = {"id": "t1", "chemins": [["Action"], ["Action"], ["AE"]], "suites": [1],
             "lignes": [["01", "Prime pour l’emploi", "3 284"], ["Total", "", "3 284"]]}
        md = fmt.ecrire_tableau(t)
        self.assertIn("| Action | + | AE |", md)
        lu = fmt.lire(document(md))[1][1]["tableau"]
        self.assertEqual((lu["chemins"], lu["suites"]), (t["chemins"], [1]))
        lu = fmt.lire(document(md.replace("| + |", "| \\+ |")))[1][1]["tableau"]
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
        self.refus(
            "", "erratum 1 : correct vide",
            entete=ENTETE + "errata:\n  - {page: 3, imprime: a, correct: '', motif: m}\n---\n",
        )

    def test_refus_regions(self):
        grille = "| A | B |\n| --- | --- |\n| 1 | 2 |\n"
        self.refus("<!-- tableau id=t1 -->\n- **Inconnu** : x\n\n" + grille + "<!-- /tableau -->", "champ inconnu")
        self.refus("<!-- tableau id=t1 -->\n- **Source** : x\n\n" + grille + "<!-- /tableau -->", "mal placé")
        self.refus("<!-- tableau id=t1 -->\n" + grille + "\n- **Titre** : x\n<!-- /tableau -->", "mal placé")
        self.refus("<!-- tableau id=t1 -->\n" + grille + "\n- **Source** : a\n- **Source** : b\n<!-- /tableau -->", "répété")
        self.refus('<!-- tableau id=t1 unite="M€" -->\n' + grille + "<!-- /tableau -->", "attribut inconnu")
        self.refus('<!-- tableau id=t1 titre="T" -->\n' + grille + "<!-- /tableau -->", "attribut inconnu")
        self.refus("<!-- p. 1 -->\n<!-- pied-page: 1 -->\n", "commentaire inconnu")
        self.refus("<!-- champs id=c1 -->\n- **Clé** sans deux points\n<!-- /champs -->", "« - **Libellé** : valeur »")
        self.refus("<!-- figure id=f1 -->\nTexte libre\n<!-- /figure -->", "texte libre dans figure")
        self.refus("<!-- figure id=f1 -->\n- **Source** : A\n- **Titre** : B\n<!-- /figure -->", "mal placé")
        self.refus("<!-- encadre id=e1 -->\n<!-- encadre id=e2 -->\nx\n<!-- /encadre -->\n<!-- /encadre -->", "dans un encadré")
        self.refus("<!-- encadre id=e1 -->\n<!-- tableau id=e1 -->\n" + grille + "<!-- /tableau -->\n<!-- /encadre -->", "id déjà employé")


if __name__ == "__main__":
    unittest.main()
