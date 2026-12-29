"""Ce que le contrôle de forme de l'état refuse (etat/README.md)."""

import pathlib
import tempfile
import unittest

from outils import etat

DOC = "plf/pap-culture/plf-2026-pap-culture"


class TestEtat(unittest.TestCase):
    def erreurs(self, anomalies="", chemin=DOC):
        with tempfile.TemporaryDirectory() as d:
            r = pathlib.Path(d)
            (r / "documents" / DOC).parent.mkdir(parents=True)
            (r / "documents" / f"{DOC}.md").write_text("", encoding="utf-8")
            f = r / "etat" / "documents" / f"{chemin}.jsonl"
            f.parent.mkdir(parents=True)
            f.write_text(anomalies, encoding="utf-8")
            avant, etat.RACINE = etat.RACINE, r
            try:
                return " | ".join(e for es in etat.verifier().values() for e in es)
            finally:
                etat.RACINE = avant

    def test_le_depot_est_juste(self):
        self.assertEqual(etat.verifier(), {})

    def test_refus(self):
        a = '{"controle": "montant-en-double", "tableau": "p001-t001"}\n'
        b = '{"controle": "nombres-isoles", "page": 3}\n'
        self.assertEqual(self.erreurs(a + b), "")
        self.assertIn("triées", self.erreurs(b + a))
        self.assertIn("triées", self.erreurs(a + a))
        self.assertIn("un seul lieu", self.erreurs('{"controle": "x"}\n'))
        self.assertIn("un seul lieu", self.erreurs('{"controle": "x", "page": 1, "exemple": "y"}\n'))
        self.assertIn("illisible", self.erreurs("{\n"))
        self.assertIn("répond à un document", self.erreurs(a, chemin="plf/pap-culture/plf-2099-pap-culture"))

    def test_detecteurs_points_sur_tsv(self):
        from outils import points as op

        vocs = op.charger_vocabulaires()
        tsv_a = (
            op.ENTETE
            + "\nt1\t0\t1\t1000\t\texercice:2024 grandeur:depense statut:realisation unite:euro\n"
            + "t1\t1\t1\t1000\t\texercice:2024 grandeur:depense statut:realisation unite:euro\n"
        )
        tsv_b = (
            op.ENTETE
            + "\nt2\t0\t1\t1200\t\texercice:2024 grandeur:depense statut:realisation unite:euro\n"
        )
        pts_a, errs_a = etat.compiler_tsv("doc-a", tsv_a, vocs)
        pts_b, errs_b = etat.compiler_tsv("doc-b", tsv_b, vocs)
        self.assertEqual(errs_a, [])
        self.assertEqual(errs_b, [])
        anoms = etat.controler(pts_a + pts_b, vocs)
        controles = {a["controle"] for a in anoms}
        self.assertIn("cellules-indiscernables", controles)
        self.assertIn("contradiction", controles)

    def test_ecart_de_la_source(self):
        """Une anomalie vient de la source si tous ses écarts sont reconnus, cellule par cellule."""
        def point(doc, tableau, rangee, valeur, ecart=False, **sens):
            return {"id": str(sorted(sens.items())), "sens": sens, "valeur": valeur, "tolerance": 0.5, "doc": doc,
                    "tableau": tableau, "rangee": rangee, "colonne": 1, **({"ecart": True} if ecart else {})}

        def somme(ecart, second=None):
            pts = [point("d", "t", 0, 10, programme="p1", action="1"), point("d", "t", 1, 20, programme="p1", action="2"),
                   point("d", "t", 2, 40, ecart, programme="p1")]
            if second is not None:
                pts += [point("d", "t", 3, 1, programme="p2", action="1"), point("d", "t", 4, 2, programme="p2", action="2"),
                        point("d", "t", 5, 9, second, programme="p2")]
            return [a.get("source") for a in etat.somme_des_actions(pts)]

        self.assertEqual(somme(False), [None])
        self.assertEqual(somme(True), [True])
        self.assertEqual(somme(True, False), [None])
        self.assertEqual(somme(True, True), [True])

        def contradiction(*pts):
            return [a.get("source") for a in etat.contradictions([point(d, "t", 0, v, e, x="y") for d, v, e in pts])]

        self.assertEqual(contradiction(("a", 10, False), ("b", 20, False)), [None])
        self.assertEqual(contradiction(("a", 10, False), ("b", 20, True)), [True])
        self.assertEqual(contradiction(("a", 10, False), ("b", 20, True), ("c", 30, False)), [None])

        a = '{"controle": "contradiction", "tableaux": ["a#t", "b#t"]}'
        self.assertEqual(etat.cle("a", a), etat.cle("a", a.replace('"tableaux"', '"source": true, "tableaux"')))
        self.assertIn("source vaut true", self.erreurs('{"controle": "chevron-seul", "source": true, "tableau": "t"}\n'))

    def test_detecteurs_structure(self):
        md = (
            "<!-- p. 1 -->\n\n"
            "# Chapitre\n\n"
            "### Saut de niveau\n\n"
            "<!-- tableau id=p001-t01 pages=1 -->\n"
            "Légende libre\n\n"
            "| A | B |\n| --- | --- |\n| x | 1 |\n"
            "<!-- /tableau -->\n\n"
            "Source : INSEE.\n\n"
            "[^1]: première note\n\n"
            "[^1]: doublon sur la page 1\n"
        )
        anoms = etat.detecteurs_document({"doc-test": md})
        controles = {a["controle"] for a in anoms}
        self.assertEqual(
            controles,
            {
                "saut-niveau-titre",
                "tableau-texte-non-type",
                "pied-de-tableau-hors-bloc",
                "note-en-double-page",
            },
        )

        # Un document conforme ne déclenche aucun de ces détecteurs
        md_ok = (
            "<!-- p. 1 -->\n\n"
            "# Chapitre\n\n"
            "## Section\n\n"
            "<!-- tableau id=p001-t01 pages=1 -->\n"
            "- **Titre** : Tableau 1\n"
            "- **Unité** : (en M€)\n\n"
            "| A | B |\n| --- | --- |\n| x | 1 |\n\n"
            "- **Source** : INSEE.\n"
            "<!-- /tableau -->\n\n"
            "<!-- champs id=p001-c01 pages=1 -->\n"
            "- **Objectif** : Aider\n"
            "<!-- /champs -->\n\n"
            "[^1]: note page 1\n\n"
            "<!-- p. 2 -->\n\n"
            "[^1]: note page 2\n"
        )
        self.assertEqual(etat.detecteurs_document({"doc-ok": md_ok}), [])


    def test_detecteurs_gabarit_budgetaire(self):
        def trouves(md):
            return {(a["controle"], a.get("page") or a.get("tableau")) for a in etat.detecteurs_document({"plf-x": md})}

        tete = '---\nid: plf-x\ntitre: "Projet annuel de performances : mission Pensions"\n---\n\n'
        grille = "<!-- tableau id=p002-t01 pages=2 -->\n{}\n| --- | --- |\n| x | 1 |\n<!-- /tableau -->\n\n"
        faux = (
            tete + "<!-- p. 1 -->\n\n# 2019\n\n## PROJET ANNUEL DE PERFORMANCES\n\n## PENSIONS\n\n"
            "<!-- p. 2 -->\n<!-- entete-page: 2 Pensions PLF 2019 -->\n\n"
            + grille.format("| Programme | Crédits › Autorisations d’engagement Crédits de paiement |")
            + "(+ : excédent ;   - : charge)\n\n"
            "<!-- p. 3 -->\n<!-- entete-page: PLF 2019 Pensions 3 -->\n\nTotaux 483 000 000 206 000 000 0\n\n"
            "<!-- p. 4 -->\n<!-- entete-page: 4 Pensions PLF 2019 -->\n\nACTION N° 11 58,6 %\n"
        )
        self.assertEqual(
            trouves(faux),
            {
                ("couverture-en-titres", 1),
                ("folio-en-entete", 2),
                ("legende-dans-en-tete", "p002-t01"),
                ("pied-de-tableau-hors-bloc", "p002-t01"),
                ("total-hors-tableau", 3),
                ("action-en-texte", 4),
            },
        )
        # Un numéro de programme ne suit pas les pages ; une phrase n'est ni un total ni une action.
        juste = (
            tete + "<!-- p. 1 -->\n\nPENSIONS\n\n"
            "<!-- p. 2 -->\n<!-- entete-page: Programme 178 -->\n\n"
            + grille.format("| Autorisations d’engagement | Crédits de paiement |")
            + "<!-- p. 3 -->\n<!-- entete-page: Programme 178 -->\n\nTotal des crédits : 483 000 000 euros.\n\n"
            "<!-- p. 4 -->\n<!-- entete-page: Programme 178 -->\n\n# ACTION N° 11 58,6 %\n\n"
            "L'action n° 11 porte 58,6 % des crédits.\n"
        )
        self.assertEqual(trouves(juste), set())


if __name__ == "__main__":
    unittest.main()
