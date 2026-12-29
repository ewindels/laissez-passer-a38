"""Tests du lecteur et du vérificateur de points (`outils/points.py`, `docs/points.md`)."""

import pathlib
import tempfile
import unittest

from outils import points

DOC = "plf/pap-test/plf-2026-pap-test"
MD = """---
id: plf-2026-pap-test
titre: Test
emetteur: gouvernement
millesime: 2026
serie: plf-pap-test
type: annexe-budgetaire
date_publication: null
langue: fr
source:
  url: https://example.org/test.pdf
  format: pdf
  sha256: "0000000000000000000000000000000000000000000000000000000000000000"
  pages: 1
errata:
- page: 1
  tableau: p001-t001
  cellule: ["Action 01", "PLF 2026"]
  imprime: "999"
  correct: "1 200"
  motif: coquille de la source
---

<!-- p. 1 -->

<!-- tableau id=p001-t001 -->
| Libellé | LFI 2025 | PLF 2026 |
| --- | ---: | ---: |
| Action 01 | 1 000 | 999 |
<!-- /tableau -->
"""

TSV_OK = (
    "lieu\tposition\tvaleur\tfacteur\ttags\n"
    "p001-t001\t0:1\t1000\t\tbudget:budget-general etape:lfi exercice:2025 grandeur:ae programme:p101 unite:euro\n"
    "p001-t001\t0:2\t1200\t\tbudget:budget-general etape:plf exercice:2026 grandeur:ae programme:p101 unite:euro\n"
)


class TestPoints(unittest.TestCase):
    def verifier_tmp(self, tsv, md=MD, chemin=DOC):
        with tempfile.TemporaryDirectory() as d:
            r = pathlib.Path(d)
            (r / "documents" / DOC).parent.mkdir(parents=True)
            (r / "documents" / f"{DOC}.md").write_text(md, encoding="utf-8")
            (r / "referentiels").symlink_to(points.RACINE / "referentiels")
            f = r / "points" / f"{chemin}.tsv"
            f.parent.mkdir(parents=True)
            f.write_text(tsv, encoding="utf-8")
            avant, points.RACINE = points.RACINE, r
            try:
                return " | ".join(e for es in points.verifier().values() for e in es)
            finally:
                points.RACINE = avant

    def test_valide_et_errata_et_deduits(self):
        self.assertEqual(self.verifier_tmp(TSV_OK), "")
        vocs = points.charger_vocabulaires()
        pts, es = points.compiler("plf-2026-pap-test", TSV_OK, MD, vocs)
        self.assertEqual(es, [])
        self.assertEqual(len(pts), 2)
        # tags déduits : budget-general -> administration:etat, lfi -> statut:prevision
        self.assertEqual(pts[0]["sens"]["administration"], "etat")
        self.assertEqual(pts[0]["sens"]["statut"], "prevision")
        self.assertEqual(pts[0]["valeur"], 1000.0)
        # erratum appliqué : 999 -> 1 200
        self.assertEqual(pts[1]["valeur"], 1200.0)
        self.assertEqual(pts[1]["brut"], "1 200")

    def test_erratum_sans_correct(self):
        """La valeur imprimée reste dans les points ; l'écart désigne sa cellule."""
        md = MD.replace('  correct: "1 200"\n', "")
        self.assertEqual(self.verifier_tmp(TSV_OK.replace("1200", "999"), md), "")
        meta, blocs = points.fmt.lire(md)
        self.assertEqual(points.ecarts_sans_correction(meta, blocs), {("p001-t001", "0:2")})
        self.assertEqual(points.ecarts_sans_correction(*points.fmt.lire(MD)), set())

    def test_depense_fiscale_renumerotee(self):
        """Le `.tsv` garde le numéro imprimé ; le point compilé porte le dernier, et le même id que lui."""
        def compiler(numero):
            tsv = points.ENTETE + f"\np001-t001\t0:1\t1000\t\tdepense-fiscale:{numero} exercice:2025 grandeur:cout unite:euro\n"
            pts, es = points.compiler("plf-2026-pap-test", tsv, MD, points.charger_vocabulaires())
            self.assertEqual(es, [])
            return pts[0]

        ancien, nouveau = compiler("230302"), compiler("200401")
        self.assertEqual(ancien["sens"]["depense-fiscale"], "200401")
        self.assertEqual(ancien["id"], nouveau["id"])

    def test_unite_en_euros_ou_en_duree(self):
        for texte, attendu in (
            ("402 €", 402.0),
            ("461 euros", 461.0),
            ("2,26 Mds euros", 2.26),
            ("3,5 millions d’euros", 3.5),
            ("85 h", 85.0),
            ("61 heures", 61.0),
            ("11,5 mois**", 11.5),
            ("12 euros par mois", None),
            ("2019 et 2020 euros", None),
        ):
            self.assertEqual(points.extraire_valeur(texte), (attendu, None), texte)

    def test_refus_forme(self):
        self.assertIn("en-tête", self.verifier_tmp("mauvais\n"))
        self.assertIn("5 colonnes", self.verifier_tmp(points.ENTETE + "\np001-t001\t0:1\n"))
        self.assertIn("facteur", self.verifier_tmp(
            points.ENTETE + "\np001-t001\t0:1\t1000\t1\tetape:lfi\n"
        ))
        self.assertIn("triés", self.verifier_tmp(
            points.ENTETE + "\np001-t001\t0:1\t1000\t\tunite:euro etape:lfi\n"
        ))
        self.assertIn("ordre strict", self.verifier_tmp(
            points.ENTETE
            + "\np001-t001\t0:2\t1200\t\tetape:plf\n"
            + "p001-t001\t0:1\t1000\t\tetape:lfi\n"
        ))
        self.assertIn("répond à un document", self.verifier_tmp(TSV_OK, chemin="plf/pap-test/plf-2099-pap-test"))

    def test_refus_derive_markdown(self):
        md_modifie = MD.replace("| 1 000 |", "| 2 000 |")
        self.assertIn("désaccord", self.verifier_tmp(TSV_OK, md=md_modifie))

    def test_factorisation_portees_et_refus(self):
        bruts, es = points.lire(TSV_OK)
        self.assertEqual(es, [])
        factorise = points.ecrire(bruts)
        self.assertIn("p001-t001\t*\t\t\tbudget:budget-general grandeur:ae programme:p101 unite:euro\n", factorise)
        self.assertEqual(self.verifier_tmp(factorise), "")
        # aller-retour identique sur les points compilés
        vocs = points.charger_vocabulaires()
        self.assertEqual(
            points.compiler("plf-2026-pap-test", TSV_OK, MD, vocs),
            points.compiler("plf-2026-pap-test", factorise, MD, vocs),
        )
        # clé en double entre portée tableau et cellule
        conflit = (
            points.ENTETE
            + "\np001-t001\t*\t\t\tbudget:budget-general\n"
            + "p001-t001\t0:1\t1000\t\tbudget:budget-general etape:lfi\n"
        )
        self.assertIn("plusieurs portées", self.verifier_tmp(conflit))
        # portée orpheline
        orpheline = (
            points.ENTETE
            + "\np001-t001\t*:9\t\t\tetape:lfi\n"
            + "p001-t001\t0:1\t1000\t\tetape:lfi\n"
        )
        self.assertIn("inutilisée", self.verifier_tmp(orpheline))
        # portée placée après une cellule
        mal_placee = (
            points.ENTETE
            + "\np001-t001\t0:1\t1000\t\tetape:lfi\n"
            + "p001-t001\t*\t\t\tbudget:budget-general\n"
        )
        self.assertIn("ordre strict", self.verifier_tmp(mal_placee))

    def test_indicateurs_comparateur_publication_et_formats(self):
        md_ind = MD.replace(
            "| Libellé | LFI 2025 | PLF 2026 |\n| --- | ---: | ---: |\n| Action 01 | 1 000 | 999 |",
            "| Libellé | 2024 | 2025 | 2026 Cible | 2027 Cible |\n"
            "| --- | ---: | ---: | ---: | ---: |\n"
            "| R&D | 1 (provisoire) | 19.7 | >1 | \\+4% |",
        )
        tsv_ind = (
            points.ENTETE
            + "\np001-t001\t0:1\t1\t\tedition:2025 exercice:2024 indicateur:depenses-de-rd-privee-supplementaires-par-euro-de-cir point-de-vue:contribuable programme:p172 publication:plr statut:realisation unite:ratio\n"
            + "p001-t001\t0:2\t19.7\t\tedition:2025 exercice:2025 indicateur:depenses-de-rd-privee-supplementaires-par-euro-de-cir point-de-vue:contribuable programme:p172 publication:plr statut:realisation unite:pourcentage\n"
            + "p001-t001\t0:3\t1\t\tcomparateur:superieur edition:2025 exercice:2026 indicateur:depenses-de-rd-privee-supplementaires-par-euro-de-cir point-de-vue:contribuable programme:p172 publication:plr statut:objectif unite:ratio\n"
            + "p001-t001\t0:4\t4\t\tedition:2025 exercice:2027 indicateur:depenses-de-rd-privee-supplementaires-par-euro-de-cir point-de-vue:contribuable programme:p172 publication:plr statut:objectif unite:pourcentage\n"
        )
        self.assertEqual(self.verifier_tmp(tsv_ind, md=md_ind), "")
        vocs = points.charger_vocabulaires()
        pts, es = points.compiler("plf-2026-pap-test", tsv_ind, md_ind, vocs)
        self.assertEqual(es, [])
        # programme et point-de-vue passent en rattachement quand indicateur est présent
        self.assertIn("programme", pts[0]["rattachement"])
        self.assertIn("point-de-vue", pts[0]["rattachement"])
        self.assertNotIn("programme", pts[0]["sens"])
        self.assertNotIn("point-de-vue", pts[0]["sens"])
        # comparateur manquant ou en trop refusé
        sans_comp = tsv_ind.replace("comparateur:superieur ", "")
        self.assertIn("comparateur", self.verifier_tmp(sans_comp, md=md_ind))
        # edition sans publication refusée
        sans_pub = tsv_ind.replace(" publication:plr", "")
        self.assertIn("edition et publication", self.verifier_tmp(sans_pub, md=md_ind))
        # etape avec publication refusée
        avec_etape = (
            points.ENTETE
            + "\np001-t001\t0:1\t1\t\tetape:lfi exercice:2024 grandeur:cout publication:plf unite:ratio\n"
        )
        self.assertIn("etape et publication sont exclusifs", self.verifier_tmp(avec_etape, md=md_ind))

    def test_invariants_structurels(self):
        base = "p001-t001\t0:1\t1000\t\t"
        self.assertIn("unite", self.verifier_tmp(points.ENTETE + "\n" + base + "exercice:2025 grandeur:cout\n"))
        self.assertIn("soit grandeur, soit indicateur", self.verifier_tmp(
            points.ENTETE + "\n" + base + "exercice:2025 unite:euro\n"
        ))
        self.assertIn("exercice et periode", self.verifier_tmp(
            points.ENTETE + "\n" + base + "exercice:2025 grandeur:cout periode:2024-2025 unite:euro\n"
        ))
        self.assertIn("categorie-exoneration et dispositif", self.verifier_tmp(
            points.ENTETE + "\n" + base + "categorie-exoneration:allegements-generaux dispositif:apprentissage exercice:2025 grandeur:cout unite:euro\n"
        ))
        self.assertIn("repartition", self.verifier_tmp(
            points.ENTETE + "\n" + base + "exercice:2025 grandeur:dossiers repartition:mois unite:pourcentage\n"
        ))
        self.assertIn("impose unite:pourcentage", self.verifier_tmp(
            points.ENTETE + "\n" + base + "calcul:part exercice:2025 grandeur:dossiers unite:nombre\n"
        ))
        self.assertIn("impose unite:point", self.verifier_tmp(
            points.ENTETE + "\n" + base + "calcul:contribution-evolution-annuelle exercice:2025 grandeur:recette unite:pourcentage\n"
        ))
        self.assertIn("ne se combine pas", self.verifier_tmp(
            points.ENTETE + "\n" + base + "calcul:part exercice:2025 grandeur:taux-de-recours unite:pourcentage\n"
        ))

    def test_hierarchie_budgetaire(self):
        vocs = points.charger_vocabulaires()
        res = points.resoudre_tags({"sous-action": "p105-01-02"}, vocs)
        self.assertEqual(res["action"], "p105-01")
        self.assertEqual(res["programme"], "p105")
        base = "p001-t001\t0:1\t1000\t\t"
        self.assertIn("incohérente", self.verifier_tmp(
            points.ENTETE + "\n" + base + "action:p105-01 exercice:2025 grandeur:ae programme:p106 unite:euro\n"
        ))
        self.assertIn("incohérente", self.verifier_tmp(
            points.ENTETE + "\n" + base + "action:p105-02 exercice:2025 grandeur:ae sous-action:p105-01-01 unite:euro\n"
        ))

    def test_portee_document(self):
        pts = [
            {"lieu": "p001-t001", "position": "0:1", "valeur": 100.0, "facteur": 1.0,
             "tags": {"budget": "budget-general", "exercice": 2025, "grandeur": "ae", "unite": "euro"}},
            {"lieu": "p002-t002", "position": "0:1", "valeur": 200.0, "facteur": 1.0,
             "tags": {"budget": "budget-general", "exercice": 2026, "grandeur": "cp", "unite": "euro"}},
        ]
        tsv = points.ecrire(pts)
        self.assertIn("*\t*\t\t\tbudget:budget-general unite:euro\n", tsv)
        relus, errs = points.lire(tsv)
        self.assertEqual(errs, [])
        self.assertEqual([p["tags"] for p in relus], [p["tags"] for p in pts])
        # conflit entre portée document et cellule
        conflit = (
            points.ENTETE
            + "\n*\t*\t\t\tunite:euro\n"
            + "p001-t001\t0:1\t1000\t\tetape:lfi exercice:2025 grandeur:ae unite:euro\n"
        )
        self.assertIn("plusieurs portées", self.verifier_tmp(conflit))
        # portée document placée après un tableau
        mal_placee = (
            points.ENTETE
            + "\np001-t001\t0:1\t1000\t\tetape:lfi exercice:2025 grandeur:ae unite:euro\n"
            + "*\t*\t\t\tbudget:budget-general\n"
        )
        self.assertIn("ordre strict", self.verifier_tmp(mal_placee))

    def test_elaguer_tags_deduits(self):
        vocs = points.charger_vocabulaires()
        pts = [
            {"lieu": "p001-t001", "position": "0:1", "valeur": 100.0, "facteur": 1.0,
             "tags": {"action": "p105-01", "etape": "lfi", "exercice": 2025, "grandeur": "ae",
                      "programme": "p105", "sous-action": "p105-01-02", "statut": "prevision", "unite": "euro"}},
            {"lieu": "p001-t001", "position": "1:1", "valeur": 50.0, "facteur": 1.0,
             "tags": {"calcul": "part", "exercice": 2025, "grandeur": "ae", "unite": "pourcentage"}},
        ]
        tsv = points.ecrire(pts, vocs=vocs)
        self.assertNotIn("programme:p105", tsv)
        self.assertNotIn("action:p105-01 ", tsv)
        self.assertNotIn("statut:prevision", tsv)
        self.assertNotIn("unite:pourcentage", tsv)
        relus, errs = points.lire(tsv)
        self.assertEqual(errs, [])
        for orig, relu in zip(pts, relus):
            self.assertEqual(points.resoudre_tags(relu["tags"], vocs), points.resoudre_tags(orig["tags"], vocs))

    def test_points_texte_et_champs(self):
        md = (
            MD
            + "\nLa HADOPI a bénéficié en 2021 d’une subvention de 7 821\u00a0469\u00a0€.\n\n"
            + "<!-- champs id=p001-c01 pages=1 -->\n"
            + "- **Bénéficiaires** : 17 079 entreprises\n"
            + "<!-- /champs -->\n\n"
            + "<!-- figure id=p001-f01 pages=1 -->\n"
            + "- **Titre** : Évolution\n"
            + "- **Lecture** : En 2021, la prime moyenne est de 36 euros.\n"
            + "<!-- /figure -->\n\n"
            + "<!-- encadre id=p001-e01 pages=1 -->\n"
            + "- **Titre** : Zoom\n\n"
            + "Le coût dépasse >11,4 M€ en 2021 (et 11,4 M€ hors taxes).\n"
            + "<!-- /encadre -->\n"
        )
        tsv = (
            points.ENTETE
            + "\np001\tsubvention de [7 821 469 €]\t7821469\t\tbudget:budget-general etape:execution exercice:2021 grandeur:cp unite:euro\n"
            + "p001-c01\t0\t17079\t\texercice:2021 grandeur:beneficiaires statut:realisation unite:entreprise\n"
            + "p001-e01\tdépasse [>11,4 M€]\t11400000\t1000000\tcomparateur:superieur exercice:2021 grandeur:cout statut:realisation unite:euro\n"
            + "p001-f01\tprime moyenne est de [36 euros]\t36\t\texercice:2021 grandeur:cout statut:realisation unite:euro\n"
        )
        self.assertEqual(self.verifier_tmp(tsv, md=md), "")
        vocs = points.charger_vocabulaires()
        pts, es = points.compiler("plf-2026-pap-test", tsv, md, vocs)
        self.assertEqual(es, [])
        self.assertEqual([p["brut"] for p in pts], ["7 821 469 €", "17 079 entreprises", ">11,4 M€", "36 euros"])
        self.assertEqual(pts[2]["tolerance"], 50000.0)
        # aller-retour ecrire / lire
        factorise = points.ecrire(points.lire(tsv)[0])
        self.assertEqual(self.verifier_tmp(factorise, md=md), "")
        # extrait introuvable
        ko_abs = points.ENTETE + "\np001\tsubvention de [9 999 €]\t9999\t\texercice:2021 grandeur:cp statut:realisation unite:euro\n"
        self.assertIn("extrait introuvable", self.verifier_tmp(ko_abs, md=md))
        # extrait ambigu (11,4 M€ apparaît 2 fois dans l'encadré)
        ko_amb = points.ENTETE + "\np001-e01\t[11,4 M€]\t11400000\t1000000\texercice:2021 grandeur:cout statut:realisation unite:euro\n"
        self.assertIn("extrait ambigu", self.verifier_tmp(ko_amb, md=md))


if __name__ == "__main__":
    unittest.main()
