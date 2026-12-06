"""Tests unitaires et garde-fous de contrats pour `lpa38` (stdlib `unittest`)."""

import inspect
import unittest

from lpa38 import collection, coquilles, corrections, markdown, rapprochements, series, totaux
from lpa38.collection import pap_rap, vm_t1, vm_t2
from lpa38.parseur.texte import (
    ADVERBE_LATIN_RE,
    deux_montants_lus,
    etat_cellule,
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

    def test_etat_cellule(self):
        self.assertEqual(etat_cellule("ε"), "epsilon")
        self.assertEqual(etat_cellule("đ"), "epsilon")
        self.assertEqual(etat_cellule("n.c."), "non-chiffre")
        self.assertEqual(etat_cellule("nd"), "non-disponible")
        self.assertEqual(etat_cellule("–"), "sans-objet")
        self.assertEqual(etat_cellule("_"), "sans-objet")
        self.assertEqual(etat_cellule("texte"), "autre")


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


class TestReglesCollectionsEtFrontmatter(unittest.TestCase):
    def test_coquilles_zero_de_tete_dans_vm_t2_seulement(self):
        blocks = [{"id": "p001-t010", "type": "tableau", "tableau": {
            "colonnes": ["Numéro", "Intitulé", "2025"],
            "lignes": [["40101", "Mesure test", "12"]],
        }}]
        records = [{"numero": "040101"}]
        self.assertEqual(coquilles.find(blocks, records), [])
        props = coquilles.find(blocks, records, extra=vm_t2.coquilles)
        self.assertEqual(len(props), 1)
        self.assertEqual(props[0]["type"], "zero-de-tete")
        self.assertEqual(props[0]["apres"], "040101")

    def test_declassements_dans_vm_t2_et_exclusions_rapprochements(self):
        blocks = [
            {"id": "p001-y010", "type": "titre", "niveau": 2, "texte": "Déclassements"},
            {"id": "p001-y020", "type": "paragraphe", "texte": "Mesure 110201 sortie."},
            {"id": "p001-y030", "type": "titre", "niveau": 2, "texte": "Classements"},
            {"id": "p001-y040", "type": "paragraphe", "texte": "Mesure 110202 classée."},
        ]
        self.assertEqual(vm_t2.declassed_codes(blocks), {"110201"})
        voisins = {
            "edition-precedente": {"id": "p-1", "millesime": 2024, "fiches": {"110201": {"numero": "110201"}}},
            "edition-suivante": {"id": "p+1", "millesime": 2026, "fiches": {"110201": {"numero": "110201"}}},
        }
        champs = {"intitule": lambda r, _: r.get("intitule")}
        chk_sans, det_sans = rapprochements.rapprochement_editions(
            {"id": "p0", "millesime": 2025}, [{"numero": "999999"}], blocks, voisins, champs
        )
        self.assertEqual(chk_sans["resultat"], "avertissement")
        self.assertEqual([e["numero"] for e in det_sans["fiches_absentes"]], ["110201"])
        chk_avec, det_avec = rapprochements.rapprochement_editions(
            {"id": "p0", "millesime": 2025}, [{"numero": "999999"}], blocks, voisins, champs,
            exclusions=vm_t2.declassed_codes,
        )
        self.assertEqual(chk_avec["resultat"], "ok")
        self.assertEqual(det_avec["declassees"], ["110201"])

    def test_exclure_colonne_total_pap_rap(self):
        self.assertTrue(pap_rap.exclure_colonne_total("Totaux des AE prévues en LFI", "LFI y.c. FDC", ""))
        self.assertFalse(pap_rap.exclure_colonne_total("Totaux des AE prévues en LFI y.c. FDC", "LFI y.c. FDC", ""))
        tables = [{"id": "p001-t010", "page": 1, "tableau": {
            "colonnes": ["Action", "LFI", "LFI y.c. FDC"],
            "lignes": [["Action 1", "10", "15"], ["Action 2", "20", "25"],
                       ["Total des AE prévues en LFI", "30", "30"]],
        }}]
        cols_tous = [c for calc in totaux.calculs(tables, 0) for c in calc["colonnes"]]
        cols_excl = [c for calc in totaux.calculs(tables, 0, exclure_colonne=pap_rap.exclure_colonne_total)
                     for c in calc["colonnes"]]
        self.assertEqual(cols_tous, [1, 2])
        self.assertEqual(cols_excl, [1])

    def test_update_frontmatter_sans_regex(self):
        meta = {
            "id": "doc-1", "titre": "Titre", "sous_titre": None, "emetteur": "État",
            "millesime": 2025, "provenance": {"url_pdf": "https://ex", "sha256": "abc"},
            "verification": {"statut": "brut"},
        }
        md, _ = markdown.render_markdown(meta, [{"id": "p001-y010", "page": 1, "type": "paragraphe", "texte": "statut: intact"}])
        meta["verification"]["statut"] = "conforme"
        updated = markdown.update_frontmatter(md, meta)
        self.assertIn('statut: "conforme"', updated)
        self.assertIn("statut: intact", updated)
        self.assertEqual(updated, markdown.render_markdown(meta, [{"id": "p001-y010", "page": 1, "type": "paragraphe", "texte": "statut: intact"}])[0])


class TestSortieTableaux(unittest.TestCase):
    def test_write_tables_sans_observations_et_paquet_a_la_volee(self):
        import json
        import os
        import tempfile
        import pyarrow.parquet as pq
        from lpa38 import sortie, structure

        tableau = {
            "id": "p001-t010",
            "pages": [1],
            "colonnes": ["Libellé", "2026"],
            "lignes": [["Alpha", "10"], ["Total", "10"]],
            "valeurs": [[None, 10], [None, 10]],
            "rangees": [{"chemin": ["Alpha"]}, {"chemin": ["Total"], "agregat": True}],
            "colonnes_chemins": [["Libellé"], ["2026"]],
            "calculs": [{"rangee": 1, "termes": [0], "colonnes": [1], "verifiees": [1]}],
            "unite": "M€",
        }
        with tempfile.TemporaryDirectory() as tmp:
            doc_out = os.path.join(tmp, "corpus", "demo", "demo-2026")
            os.makedirs(doc_out)
            offsets = sortie.write_tables(doc_out, "demo-2026", [tableau])
            self.assertIn("p001-t010", offsets)
            lus = sortie.load_tables(doc_out)
            self.assertNotIn("observations", lus["p001-t010"])
            obs = structure.observations(lus["p001-t010"])
            self.assertEqual([o["valeur"] for o in obs], [10, 10])
            self.assertEqual([o["controle"] for o in obs], ["verifie", "verifie"])

            with open(os.path.join(doc_out, "controles.json"), "w") as f:
                json.dump({"totaux": [{"tableau": "p001-t010", "ligne": 1, "colonne": 1, "cause": "source"}]}, f)
            sortie.write_package(tmp, "demo", [{"id": "demo-2026", "titre": "Démo", "millesime": 2026, "url_pdf": None}])
            pq_path = os.path.join(tmp, "corpus", "demo", "observations.parquet")
            self.assertTrue(os.path.exists(pq_path))
            tbl = pq.read_table(pq_path)
            self.assertEqual(tbl.num_rows, 2)
            self.assertEqual(tbl["controle"].to_pylist(), ["ecart-source", "ecart-source"])


class TestSiteSeriesGenerique(unittest.TestCase):
    def test_decouverte_et_rendu_serie_synthetique(self):
        import json
        import os
        import tempfile
        from lpa38 import site_series

        with tempfile.TemporaryDirectory() as tmp:
            sdir = os.path.join(tmp, "series", "demo-serie")
            os.makedirs(sdir)
            with open(os.path.join(sdir, "serie.json"), "w") as f:
                json.dump({
                    "serie": "demo-serie",
                    "description": "Série de démonstration générique.",
                    "editions": [{"id": "demo-2025", "millesime": 2025}, {"id": "demo-2026", "millesime": 2026}],
                }, f)
            entite = {
                "cle": "demo:alpha/sous-item",
                "intitule_courant": "Indicateur alpha",
                "editions": {"presentes": [2025, 2026], "premiere": 2025, "derniere": 2026},
                "intitules": [{"intitule": "Indicateur alpha", "editions": [2025, 2026]}],
                "etats": [{"millesime": 2026, "edition": "demo-2026", "source": "demo-2026#p001-y010"}],
                "points": [
                    {"annee": 2025, "millesime": 2025, "nature": "prevision", "etat": "chiffre",
                     "valeur": 12.5, "brut": "12,5", "unite": "M€", "edition": "demo-2025",
                     "source": "demo-2025#p001-t020"},
                    {"annee": 2026, "millesime": 2026, "nature": "prevision", "etat": "chiffre",
                     "valeur": 15.0, "brut": "15", "unite": "M€", "edition": "demo-2026",
                     "source": "demo-2026#p001-t020"},
                ],
            }
            with open(os.path.join(sdir, "entites.jsonl"), "w") as f:
                f.write(json.dumps(entite) + "\n")
            with open(os.path.join(sdir, "points.parquet"), "wb") as f:
                f.write(b"PAR1")
            with open(os.path.join(tmp, "catalogue.json"), "w") as f:
                json.dump({"documents": []}, f)

            d = site_series.charger(tmp)
            self.assertIn("demo-serie", d["series"])
            self.assertIn("demo:alpha/sous-item", d["series"]["demo-serie"]["entites"])

            liens = site_series.liens_fiches(d, "demo-2026")
            self.assertIn("p001-y010", liens)
            self.assertIn("s/demo-serie/demo-alpha-sous-item/index.html", liens["p001-y010"])

            dist = os.path.join(tmp, "dist")
            bloc_accueil = site_series.build(dist, tmp, d)
            self.assertIn("s/demo-serie/index.html", bloc_accueil)
            self.assertTrue(os.path.isfile(os.path.join(dist, "s", "index.html")))
            self.assertTrue(os.path.isfile(os.path.join(dist, "s", "demo-serie", "index.html")))
            ent_html = open(os.path.join(dist, "s", "demo-serie", "demo-alpha-sous-item", "index.html")).read()
            self.assertIn("Indicateur alpha", ent_html)
            self.assertIn("<svg", ent_html)


if __name__ == "__main__":
    unittest.main()
