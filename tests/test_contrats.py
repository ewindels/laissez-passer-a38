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

    def test_totaux_par_categorie_subventions_operateurs(self):
        # « SUBVENTIONS AUX OPÉRATEURS » : chaque total par catégorie ne somme que les rangées de sa catégorie.
        lignes = [["AFA", "2 774", "2 631"], ["Subventions pour charges de service public", "2 774", "2 631"],
                  ["ASP", "3 550", "3 963"], ["Transferts", "3 550", "3 963"],
                  ["Total des subventions pour charges de service public", "2 774", "2 631"],
                  ["Total des dotations en fonds propres", "0", "0"],
                  ["Total des transferts", "3 550", "3 963"], ["Total général", "6 324", "6 594"]]
        tables = [{"id": "p001-t010", "page": 1, "tableau": {"colonnes": ["Opérateur", "AE", "CP"], "lignes": lignes}}]
        calcs = {c["rangee"]: c for c in totaux.calculs(tables, 0)}
        self.assertEqual(calcs[4]["termes"], [(0, 1)])
        self.assertEqual(calcs[5]["termes"], [])
        self.assertTrue(all(totaux.retombe(tables, 0, c, j) for c in calcs.values() for j in c["colonnes"]))

    def test_total_reconnait_totaux(self):
        from lpa38 import structure

        tables = [{"id": "p001-t010", "page": 1, "tableau": {
            "colonnes": ["Action", "AE", "CP"],
            "lignes": [["Action 1", "10", "15"], ["Action 2", "20", "25"],
                       ["Totaux pour ce programme", "30", "40"]],
        }}]
        calcs = totaux.calculs(tables, 0)
        self.assertEqual(len(calcs), 1)
        self.assertEqual(calcs[0]["rangee"], 2)
        self.assertEqual(calcs[0]["termes"], [(0, 0), (0, 1)])
        self.assertEqual(calcs[0]["colonnes"], [1, 2])
        rangees = structure.rangees(tables[0]["tableau"], calc=calcs)
        self.assertTrue(rangees[2].get("agregat"))

        # Tableau deux-lignes (LFI / PLF) : la seconde ligne de « Totaux » reste rattachée à sa tête.
        t_multi = {
            "colonnes": ["Action LFI 2026 PLF 2027", "AE"],
            "en_tetes": [],
            "lignes": [
                ["01 – Action A", "10"], ["", "12"],
                ["02 – Action B", "20"], ["", "22"],
                ["Totaux", "30"], ["", "34"],
            ],
        }
        r_multi = structure.rangees(t_multi, calc=[])
        self.assertEqual(r_multi[4]["chemin"], ["Totaux"])
        self.assertEqual(r_multi[5]["chemin"], ["Totaux"])
        self.assertEqual((r_multi[4].get("ligne"), r_multi[5].get("ligne")), (1, 2))

    def test_sous_lignes_un_seul_titre(self):
        # Un seul titre sur quatre lignes (LFI / PLF / deux prévisions) : « Totaux » le reprend ligne à ligne.
        t = {"colonnes": ["Titre", "AE", "CP"], "en_tetes": [], "lignes": [
            ["LFI 2026", "", ""], ["PLF 2027", "", ""],
            ["6 - Dépenses d’intervention", "15", "282"], ["", "3", "192"], ["", "70", "163"], ["", "17", "53"],
            ["Totaux", "15", "282"], ["", "3", "192"], ["", "70", "163"], ["", "17", "53"]]}
        c = totaux.calculs([{"id": "t", "page": 1, "tableau": t}], 0)
        self.assertEqual(c[0]["lecture"], "lignes-de-rang-1")
        self.assertEqual(c[0]["termes"], [(0, 2)])

    def test_sous_lignes_quatre_rangs_titres_decalage_et_collapse(self):
        from lpa38 import structure
        from lpa38.parseur.modele import Cellule

        # 1. Quatre sous-lignes (LFI / PLF / Prévisions N+1 / N+2) + colonne éparse (min=1)
        t4 = {
            "colonnes": ["Titre", "AE", "FdC"],
            "en_tetes": [],
            "lignes": [
                ["3 - Dépenses de fonctionnement", "100", "40"],
                ["", "110", "45"], ["", "120", "50"], ["", "130", "55"],
                ["5 - Dépenses d’investissement", "200", ""],
                ["", "210", ""], ["", "220", ""], ["", "230", ""],
                ["Totaux", "300", "40"],
                ["", "320", "45"], ["", "340", "50"], ["", "360", "55"],
            ],
        }
        r4 = structure.rangees(t4, calc=[])
        self.assertEqual([r4[k].get("ligne") for k in range(4)], [1, 2, 3, 4])
        self.assertEqual([r4[k].get("ligne") for k in range(8, 12)], [1, 2, 3, 4])
        c4 = totaux.calculs([{"id": "t4", "page": 1, "tableau": t4}], 0)
        self.assertEqual(len(c4), 1)
        self.assertEqual(c4[0]["colonnes"], [1, 2])
        self.assertEqual(c4[0]["termes"], [(0, 0), (0, 4)])

        # 2. Titre / Catégorie sur deux lignes : les titres (1 chiffre) priment sur les catégories (2 chiffres)
        t_tc = {
            "colonnes": ["Titre / Catégorie", "AE"],
            "lignes": [
                ["3 – Dépenses de fonctionnement", "100"], ["", "110"],
                ["31 – Fonctionnement", "60"], ["", "65"],
                ["32 – Subventions", "40"], ["", "45"],
                ["5 – Dépenses d’investissement", "200"], ["", "270"],
                ["51 – Immobilisations", "200"], ["", "220"],
                ["53 – Subventions", "50"],
                ["Totaux", "300"], ["", "380"],
            ],
        }
        c_tc = totaux.calculs([{"id": "tc", "page": 1, "tableau": t_tc}], 0)
        self.assertEqual(c_tc[0]["termes"], [(0, 0), (0, 6)])

        # 3. Décalage vertical d'un montant sous son libellé (rang 1 vide en PDF)
        lbl_t5 = Cellule("5 - Dépenses d’investissement", [{"bbox": (50, 100, 180, 108), "size": 7.0}])
        val_t5 = Cellule("50", [{"bbox": (280, 108.5, 300, 116.5), "size": 7.0}])
        t_dec = {
            "colonnes": ["Titre", "AE"],
            "lignes": [
                ["3 - Dépenses de fonctionnement", "100"], ["", "110"],
                [lbl_t5, val_t5],
                ["6 - Dépenses d’intervention", "200"], ["", "220"],
                ["Totaux", "300"], ["", "380"],
            ],
        }
        c_dec = totaux.calculs([{"id": "td", "page": 1, "tableau": t_dec}], 0)
        self.assertEqual(c_dec[0]["termes"], [(0, 0), (0, 3)])

        # 4. Sous-total implicite en bas de section (Actions -> Programme -> Totaux)
        t_bu = {
            "colonnes": ["Programme / action", "AE", "CP"],
            "lignes": [
                ["Action n° 01", "100", "100"],
                ["Subventions", "100", "100"],
                ["Action n° 02", "200", "200"],
                ["Subventions", "200", "200"],
                ["Programme n° 194", "300", "300"],
                ["Programme n° 172", "50", "50"],
                ["Totaux", "350", "350"],
            ],
        }
        c_bu = totaux.calculs([{"id": "tb", "page": 1, "tableau": t_bu}], 0)
        self.assertEqual(c_bu[0]["termes"], [(0, 4), (0, 5)])
        self.assertTrue(structure.TOTAL.match("Sous total P187"))
        self.assertTrue(structure.DONT.match("(dont sciences humaines)"))

    def test_forme_ecart_milliers_points(self):
        from lpa38 import controles

        t = {"colonnes": ["Libellé", "Montant"], "unite": "euros",
             "lignes": [["A", "1.000.000"], ["B", "200.000"], ["Totaux", "340.289"]]}
        e = {"total": "340.289", "somme": 1200000.0, "colonne": 1, "ligne": 2, "termes": 2}
        self.assertEqual(controles.forme_ecart(e, t), "autre")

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
            # Les entités n'ont pas de page écrite : un seul modèle, que le Worker sert à leur adresse.
            self.assertFalse(os.path.exists(os.path.join(dist, "s", "demo-serie", "demo-alpha-sous-item")))
            modele = open(os.path.join(dist, site_series.MODELE)).read()
            self.assertIn('window.PREFIXES = {"demo": ["demo-serie"]}', modele)
            self.assertIn("assets/entite.js", modele)
            self.assertEqual(site_series.pages_entites(d["series"]), {"s/demo-serie/demo-alpha-sous-item/index.html"})

    def test_servir_et_worker_servent_le_modele_aux_adresses_d_entite(self):
        """Ce que le Worker (`ENTITE`) et `lpa38 servir` (`MODELE_ENTITE`) remplacent par `s/entite.html`."""
        import re
        from lpa38.depot import MODELE_ENTITE
        for chemin in ("s/depenses-fiscales/df-110102/", "s/depenses-fiscales/df-110102/index.html",
                       "s/depenses-fiscales/df-110102"):
            self.assertTrue(re.fullmatch(MODELE_ENTITE, chemin), chemin)
        for chemin in ("s/depenses-fiscales/", "s/index.html", "d/plf-2026-vm-t2/index.html",
                       "s/depenses-fiscales/df-110102/donnees.csv"):
            self.assertFalse(re.fullmatch(MODELE_ENTITE, chemin), chemin)


class TestTableauxRangees(unittest.TestCase):
    @staticmethod
    def _ligne(x0, y0, x1, y1, text, size=7.0):
        return {"bbox": [x0, y0, x1, y1], "text": text, "size": size}

    def test_band_rows_separe_montants_sans_filet_vertical(self):
        """PAP 2025-2027 : sans filets verticaux entre libellé et titres, les montants des titres
        ne restent pas collés dans la colonne 0 (seuls Total et FdC ont un filet)."""
        from lpa38.parseur.passes.tableaux_rangees import band_rows

        cols = [40.0, 230.0, 290.0, 350.0, 415.0, 475.0, 540.0]
        edges = [265.0, 300.0, 325.0, 350.0]
        lines = [
            # En-tête
            self._ligne(100, 270, 170, 278, "Action / Sous-action"),
            self._ligne(250, 270, 275, 278, "Titre 3"),
            self._ligne(310, 270, 335, 278, "Titre 5"),
            self._ligne(370, 270, 395, 278, "Titre 6"),
            self._ligne(435, 270, 460, 278, "Total"),
            self._ligne(490, 270, 530, 278, "FdC"),
            # Bande 1 : libellé sur 2 lignes, 2 rangées de montants
            self._ligne(42, 305, 195, 312, "03 – Recherche et exploitation"),
            self._ligne(50, 313, 160, 320, "de la sécurité"),
            self._ligne(250, 305, 289, 312, "179 830 897"),
            self._ligne(250, 313, 289, 320, "253 062 132"),
            self._ligne(310, 305, 349, 312, "360 486 758"),
            self._ligne(310, 313, 349, 320, "181 063 656"),
            self._ligne(385, 305, 414, 312, "356 400"),
            self._ligne(385, 313, 414, 320, "270 400"),
            self._ligne(435, 305, 474, 312, "540 674 055"),
            self._ligne(435, 313, 474, 320, "434 396 188"),
            self._ligne(510, 305, 538, 312, "320 000"),
            self._ligne(510, 313, 538, 320, "320 000"),
            # Bande 2 : libellé sur 1 ligne, 2 rangées de montants
            self._ligne(42, 330, 145, 337, "03.31 – Renseignement"),
            self._ligne(250, 330, 289, 337, "159 770 897"),
            self._ligne(250, 338, 289, 345, "230 879 316"),
            self._ligne(310, 330, 349, 337, "348 936 758"),
            self._ligne(310, 338, 349, 345, "174 796 816"),
            self._ligne(385, 330, 414, 337, "296 400"),
            self._ligne(385, 338, 414, 345, "202 000"),
            self._ligne(435, 330, 474, 337, "509 004 055"),
            self._ligne(435, 338, 474, 345, "405 878 132"),
            self._ligne(510, 330, 538, 337, "300 000"),
            self._ligne(510, 338, 538, 345, "300 000"),
        ]
        rows = band_rows(None, lines, edges, cols, lambda a, b: [415.0, 475.0])
        self.assertEqual(len(rows), 5)
        self.assertEqual([str(c) for c in rows[1]], [
            "03 – Recherche et exploitation", "179 830 897", "360 486 758", "356 400", "540 674 055", "320 000",
        ])
        self.assertEqual([str(c) for c in rows[3]], [
            "03.31 – Renseignement", "159 770 897", "348 936 758", "296 400", "509 004 055", "300 000",
        ])
        self.assertEqual([str(c) for c in rows[4]], [
            "", "230 879 316", "174 796 816", "202 000", "405 878 132", "300 000",
        ])

    def test_band_rows_ignore_separation_fantome(self):
        """Une séparation fantôme (issue d'un fond coloré dans une colonne Total) traversée par
        l'en-tête et sans jamais séparer deux textes ne décale pas les montants hors de leur colonne."""
        from lpa38.parseur.passes.tableaux_rangees import band_rows

        cols = [40.0, 175.0, 235.0, 475.0, 498.0, 540.0]
        edges = [245.0, 280.0, 315.0]
        lines = [
            self._ligne(60, 255, 140, 263, "Action"),
            self._ligne(190, 255, 220, 263, "Titre 3"),
            self._ligne(435, 255, 460, 263, "Total"),
            self._ligne(484, 255, 535, 263, "y.c. FdC et AdP"),  # traverse la séparation fantôme 498.0
            self._ligne(42, 290, 140, 297, "01 – Pilotage"),
            self._ligne(190, 290, 230, 297, "148 448 581"),
            self._ligne(190, 299, 230, 306, "87 556 517"),
            self._ligne(435, 290, 473, 297, "347 999 571"),
            self._ligne(435, 299, 473, 306, "245 639 480"),
            self._ligne(499, 290, 538, 297, "347 999 571"),
            self._ligne(492, 299, 538, 306, "1 469 580 000"),
        ]
        rows = band_rows(None, lines, edges, cols, lambda a, b: [475.0])
        self.assertEqual(len(rows), 3)
        # Les montants de Total y.c. FdC restent dans la colonne 3 (celle de son en-tête), pas dans 4.
        self.assertEqual(str(rows[0][3]), "y.c. FdC et AdP")
        self.assertEqual(str(rows[1][3]), "347 999 571")
        self.assertEqual(str(rows[2][3]), "1 469 580 000")
        self.assertEqual(str(rows[1][4]), "")

    def test_unmerge_numbers_ignore_colonne_fantome(self):
        """_unmerge_numbers ne déplace pas un montant isolé dans une colonne fantôme."""
        from lpa38.parseur.passes.tableaux_rangees import _unmerge_numbers

        cols = [56.0, 494.0, 515.4, 555.0]
        row = ["Total", "4 153 026 671", ""]
        lines = [self._ligne(518, 760, 552, 768, "4 153 026 671")]
        out = _unmerge_numbers(row, lines, cols, start_col=1, ghosts={515.4})
        self.assertEqual(out, ["Total", "4 153 026 671", ""])

    def test_merge_h_segments_recolle_filets_par_cellule(self):
        """Deux segments horizontaux colinéaires (<= 0.5 pt) qui reconstituent un bandeau sont recollés."""
        import pymupdf
        from lpa38.parseur.source import _merge_h_segments

        bars = [pymupdf.Rect(39.7, 498.3, 308.2, 523.4)]
        segs = [pymupdf.Rect(39.7, 621.5, 261.0, 621.7), pymupdf.Rect(261.3, 621.5, 308.4, 621.7)]
        merged = _merge_h_segments(segs, bars)
        self.assertEqual(len(merged), 1)
        self.assertAlmostEqual(merged[0].x0, 39.7, places=1)
        self.assertAlmostEqual(merged[0].x1, 308.4, places=1)

    def test_band_rows_colonne_titre2_vide_sans_filet(self):
        """RAP « premier euro » : sans filet vertical entre Titre 2 (vide) et Autres titres, les
        montants d'Autres titres ne basculent pas dans Titre 2 et les totaux sont séparés."""
        from lpa38.parseur.passes.tableaux_rangees import band_rows

        cols = [40.0, 177.0, 235.0, 296.0, 357.0, 416.0, 477.0, 539.0]
        edges = [268.0, 310.0, 332.0, 348.0]
        lines = [
            # En-tête
            self._ligne(64, 272, 154, 280, "Action"),
            self._ligne(194, 272, 221, 280, "Titre 2 *"),
            self._ligne(245, 272, 289, 280, "Autres titres *"),
            self._ligne(320, 272, 337, 280, "Total"),
            self._ligne(375, 272, 401, 280, "Titre 2 *"),
            self._ligne(425, 272, 469, 280, "Autres titres *"),
            self._ligne(500, 272, 518, 280, "Total"),
            # Action à 2 rangées de montants, colonne Titre 2 vide
            self._ligne(42, 314, 103, 321, "01 – Aides directes"),
            self._ligne(249, 314, 296, 321, "2 541 580 728"),
            self._ligne(311, 314, 357, 321, "2 541 980 728"),
            self._ligne(430, 314, 476, 321, "2 541 580 728"),
            self._ligne(492, 314, 538, 321, "2 541 980 728"),
            self._ligne(249, 322, 296, 329, "2 427 760 605"),
            self._ligne(311, 322, 357, 329, "2 427 760 605"),
            self._ligne(430, 322, 476, 329, "2 426 698 599"),
            self._ligne(492, 322, 538, 329, "2 426 698 599"),
            # Total avec 0 en Titre 2 et montant en Autres titres
            self._ligne(42, 336, 155, 343, "Total des crédits prévus en LFI *"),
            self._ligne(229, 336, 235, 343, "0"),
            self._ligne(249, 336, 296, 343, "3 136 414 445"),
            self._ligne(311, 336, 357, 343, "3 136 414 445"),
            self._ligne(410, 336, 415, 343, "0"),
            self._ligne(430, 336, 476, 343, "3 130 191 945"),
            self._ligne(492, 336, 538, 343, "3 130 191 945"),
        ]
        # Filets verticaux uniquement sur 177, 296, 357, 477 (pas entre Titre 2 et Autres titres)
        rows = band_rows(None, lines, edges, cols, lambda a, b: [177.0, 296.0, 357.0, 477.0])
        self.assertEqual(len(rows), 4)
        self.assertEqual([str(c) for c in rows[1]], [
            "01 – Aides directes", "", "2 541 580 728", "2 541 980 728", "", "2 541 580 728", "2 541 980 728",
        ])
        self.assertEqual([str(c) for c in rows[2]], [
            "", "", "2 427 760 605", "2 427 760 605", "", "2 426 698 599", "2 426 698 599",
        ])
        self.assertEqual([str(c) for c in rows[3]], [
            "Total des crédits prévus en LFI *", "0", "3 136 414 445", "3 136 414 445", "0", "3 130 191 945", "3 130 191 945",
        ])

    def test_defauts_grille_deux_montants_horizontaux(self):
        """Deux montants côte à côte dans deux morceaux sur une même ligne sont marqués
        `deux-montants` (`cote_a_cote`), pas un vrai montant de quatre groupes ni une cellule dont
        le texte ne porte qu'un seul des morceaux."""
        from lpa38.parseur.modele import Cellule
        from lpa38.parseur.tableaux import defauts_grille

        m_a = self._ligne(447.5, 394.4, 462.7, 399.3, "498 600")
        m_b = self._ligne(482.0, 394.4, 497.2, 399.3, "448 700")
        m_seul = self._ligne(447.5, 406.0, 490.0, 411.0, "101 272 586 113")
        m_voisin = self._ligne(437.9, 418.0, 451.4, 424.0, "0   ")
        m_val = self._ligne(501.1, 418.0, 511.5, 424.0, "344")
        c_deux = Cellule("498 600 448 700", [m_a, m_b])
        c_un = Cellule("101 272 586 113", [m_seul])
        c_partiel = Cellule("344", [m_voisin, m_val])
        defauts_grille([[c_deux], [c_un], [c_partiel]], (400, 390, 520, 430), [m_a, m_b, m_seul, m_voisin, m_val])
        self.assertEqual(getattr(c_deux, "defaut", None), "deux-montants")
        self.assertTrue(getattr(c_deux, "cote_a_cote", False))
        self.assertIsNone(getattr(c_un, "defaut", None))
        self.assertIsNone(getattr(c_partiel, "defaut", None))

    def test_may_split_line_deux_montants_espaces(self):
        """Une ligne traversant une limite de colonne avec deux montants séparés par plusieurs
        espaces peut être coupée même si elle ressemble à un nombre de quatre groupes."""
        from lpa38.parseur.passes.tableaux_rangees import _may_split_line

        self.assertTrue(_may_split_line({"text": "   178 712          178 712   "}))
        self.assertFalse(_may_split_line({"text": "  1 234 567  "}))


class TestIntertitresPlan(unittest.TestCase):
    @staticmethod
    def _ln(y, text, size=9.0, bold=False, italic=False, underlined=False):
        return {
            "text": text,
            "bbox": [40.0, y, 400.0, y + 10.0],
            "size": size,
            "bold": bold,
            "italic": italic,
            "colored": False,
            "underlined": underlined,
            "spans": [{"t": text, "b": bold, "i": italic, "sup": False, "size": size, "color": 0}],
        }

    def test_intertitres_soulignes_et_colles(self):
        from lpa38.parseur.blocs import block_items, merge_within_page
        from lpa38.parseur.titres import HeadingStyles

        styles = HeadingStyles(body=9.0, sizes=[12.0, 10.0, 9.0])
        # Ponctuation finale non soulignée sur un intertitre souligné
        lns = [
            self._ln(100, "6.3 Modalités de suivi", underlined=True),
            self._ln(100, "  : ", underlined=False),
        ]
        self.assertIsNotNone(styles.minor_level(lns))

        # Intertitre souligné collé à sa sous-section numérotée
        lns = [
            self._ln(120, "4.1. Évaluation des conséquences", underlined=True),
            self._ln(132, "4.1.1. Incidences micro-économiques"),
        ]
        blocs = block_items(lns, styles, 842.0)
        self.assertEqual([b["type"] for b in blocs], ["titre", "titre"])

        # Titre en gras collé à son sous-titre souligné
        lns = [
            self._ln(150, "1. Diagnostic des difficultés", bold=True),
            self._ln(162, "1.1 Situation actuelle", underlined=True),
        ]
        blocs = block_items(lns, styles, 842.0)
        self.assertEqual([b["type"] for b in blocs], ["titre", "titre"])

        # Phrase en gras finie par un point collée à un intertitre italique : reste paragraphe
        lns = [
            self._ln(180, "Ils peuvent être imposés sur ces revenus.", bold=True),
            self._ln(192, "4.1.3 Incidences sociales", italic=True),
        ]
        blocs = block_items(lns, styles, 842.0)
        self.assertEqual([b["type"] for b in blocs], ["paragraphe", "titre"])

        # Intertitre parent « 1. … » en romain juste avant « 1.1 … »
        body = [
            {"type": "paragraphe", "texte": "1. Diagnostic des difficultés", "bbox": [40, 210, 350, 220]},
            {"type": "titre", "niveau": 5, "texte": "1.1 Situation actuelle", "bbox": [40, 225, 130, 235]},
        ]
        merged = merge_within_page(body)
        self.assertEqual([b["type"] for b in merged], ["titre", "titre"])
        self.assertEqual(merged[0]["niveau"], 4)

    def test_phrase_dans_la_couleur_du_texte_courant(self):
        from lpa38.parseur.blocs import block_items
        from lpa38.parseur.titres import HeadingStyles

        bleu = 0x2F4077

        def ln(y, text, bold=False):
            d = self._ln(y, text, bold=bold)
            d["colored"] = True
            d["spans"][0]["color"] = bleu
            return d

        # le bleu porte une part du texte courant : une phrase de deux lignes en bleu reste paragraphe
        styles = HeadingStyles(body=9.0, sizes=[12.0, 9.0], body_colors=(0, bleu))
        lns = [ln(100, "Par ailleurs, la coordination des acteurs relève"), ln(112, "d’un comité interministériel.")]
        self.assertEqual([b["type"] for b in block_items(lns, styles, 842.0)], ["paragraphe"])
        lns = [ln(100, "– la dissuasion nucléaire qui vise à protéger la France"), ln(112, "contre toute agression")]
        self.assertEqual([b["type"] for b in block_items(lns, styles, 842.0)], ["liste"])
        # intertitres dans la même couleur : court sans ponctuation, en capitales, ou en gras
        for lns in ([ln(100, "La discipline des magistrats")], [ln(100, "DESCRIPTION DU PROJET.")],
                    [ln(100, "Les domaines prioritaires :", bold=True)], [ln(100, "e) La Grande école du numérique")],
                    [ln(100, "niveau de formation")]):
            self.assertEqual([b["type"] for b in block_items(lns, styles, 842.0)], ["titre"])
        # couleur d'accent, absente du texte courant : la phrase reste un titre comme avant
        styles = HeadingStyles(body=9.0, sizes=[12.0, 9.0], body_colors=(0,))
        lns = [ln(100, "Par ailleurs, la coordination des acteurs relève"), ln(112, "d’un comité interministériel.")]
        self.assertEqual([b["type"] for b in block_items(lns, styles, 842.0)], ["titre"])

    def test_gras_au_corps_du_texte(self):
        """Une phrase en gras au corps du texte, finie par un point, reste un paragraphe ; un intertitre
        numéroté en gras collé sans blanc à son paragraphe en est détaché ; les vrais intertitres restent."""
        from lpa38.parseur.blocs import block_items
        from lpa38.parseur.titres import HeadingStyles

        styles = HeadingStyles(body=9.0, sizes=[12.0, 9.0], body_colors=(0,))
        types = lambda lns: [(b["type"], b["texte"][:12]) for b in block_items(lns, styles, 842.0)]
        lns = [self._ln(100, "Les crédits inscrits sur l’action 15 s’élèvent à 6,83 M€", bold=True),
               self._ln(112, "en AE et en CP.", bold=True)]
        self.assertEqual([t for t, _ in types(lns)], ["paragraphe"])
        for lns in ([self._ln(100, "2. Contribution nationale au FSE+ (22,3 M€)", bold=True)],
                    [self._ln(100, "Les domaines prioritaires :", bold=True)],
                    [self._ln(100, "1. Le financement des actions du programme.", bold=True)],
                    [self._ln(100, "Le dialogue entre la science et la société.", bold=True)],
                    [self._ln(100, "Objectif n° 1 : Répondre aux besoins de qualification.", bold=True)]):
            self.assertEqual([t for t, _ in types(lns)], ["titre"])
        lns = [dict(self._ln(100, "4. Aide alimentaire déconcentrée (19,3 M€)", bold=True), bbox=[40.0, 100, 250.0, 110]),
               self._ln(113, "Ces crédits, stables par rapport à la LFI, sont alloués aux"),
               self._ln(126, "directions régionales.")]
        self.assertEqual(types(lns), [("titre", "4. Aide alim"), ("paragraphe", "Ces crédits,")])
        # non gras mais distinct : en retrait, ou en capitales après une fin de phrase ; une ligne courte du corps reste
        court = lambda y, t, x0=40.0, **k: dict(self._ln(y, t, **k), bbox=[x0, y, 200.0, y + 10])
        lns = [court(100, "b. Commentaire", x0=90.0), self._ln(113, "Les études sont menées par la DAS.")]
        self.assertEqual(types(lns), [("titre", "b. Commentai"), ("paragraphe", "Les études s")])
        lns = [self._ln(100, "Le programme finance les actions de"), self._ln(113, "soutien aux communes."),
               court(126, "INCLUSION SOCIALE"), self._ln(139, "Le programme porte les crédits.")]
        self.assertEqual([t for t, _ in types(lns)], ["paragraphe", "titre", "paragraphe"])
        lns = [self._ln(100, "Le programme finance les actions."), court(113, "Les crédits restent stables"),
               self._ln(126, "Le reste suit.")]
        self.assertEqual([t for t, _ in types(lns)], ["paragraphe"])
        # suivi d'une minuscule ou ligne en gras jusqu'à la marge (phrase qui continue) : un seul paragraphe
        full = dict(self._ln(100, "2) L’Agence centrale bénéficiera d’une dotation de 163,9 M€ (en", bold=True), bbox=[40.0, 100, 540.0, 110])
        self.assertEqual([t for t, _ in types([full, self._ln(113, "AE et en CP), au titre de la compensation.")])], ["paragraphe"])
        for first, second in (("Aide alimentaire déconcentrée", "Ces crédits sont alloués."),
                              ("4. Les crédits de l’aide alimentaire déconcentrée", "sont alloués aux DREETS.")):
            lns = [self._ln(100, first, bold=True), self._ln(113, second)]
            self.assertEqual([t for t, _ in types(lns)], ["paragraphe"])


class TestDeuxColonnes(unittest.TestCase):
    def test_colonne_gauche_puis_droite(self):
        """Page en deux colonnes : toute la gauche puis toute la droite entre deux blocs pleine largeur ;
        le haut de la droite continue le bas de la gauche ; la suite d'une puce à retrait suspendu
        reste dans la puce. Une page à une colonne garde son ordre."""
        from lpa38.parseur.blocs import merge_within_page
        from lpa38.parseur.page import column_order

        b = lambda kind, x0, y, x1, t: {"type": kind, "texte": t, "bbox": [x0, y, x1, y + 9]}
        lines = [{"bbox": [x0, y, x1, y + 9]} for y in range(100, 160, 10) for x0, x1 in ((28, 275), (308, 555))]
        body = [b("titre", 28, 78, 134, "Structuration"), b("paragraphe", 308, 78, 555, "de la colonne."),
                b("paragraphe", 28, 94, 211, "Quatre actions :"), b("liste", 308, 94, 555, "« conduite » ;"),
                b("paragraphe", 28, 110, 275, "Fin de colonne coupée"), b("titre", 200, 176, 400, "Pleine largeur"),
                b("liste", 315, 184, 555, "de favoriser au sein"), b("paragraphe", 330, 194, 555, "des services.")]
        order = column_order(body, lines, 595)
        self.assertEqual([x["texte"] for x in order][:5],
                         ["Structuration", "Quatre actions :", "Fin de colonne coupée", "de la colonne.", "« conduite » ;"])
        merged = merge_within_page(order)
        self.assertEqual([x["texte"] for x in merged],
                         ["Structuration", "Quatre actions :", "Fin de colonne coupée de la colonne.", "« conduite » ;",
                          "Pleine largeur", "de favoriser au sein des services."])
        one = [{"bbox": [28, y, 555, y + 9]} for y in range(100, 160, 10)] + [{"bbox": [350, 170, 555, 179]}] * 3
        self.assertIs(column_order(body, one, 595), body)


class TestRecollementEtTotaux(unittest.TestCase):
    def test_sur_titre_suivi_d_un_entete_complet_ouvre_un_tableau(self):
        """Un sur-titre centré (« Dépenses de l'opérateur ») suivi d'une rangée de libellés qui
        remplit toutes les colonnes est l'en-tête d'un nouveau tableau, pas la suite d'une cellule."""
        from lpa38.parseur.recollement import merge_tables_across_pages

        prev = [{"type": "tableau", "page": 1, "bbox": [50, 600, 530, 750], "tableau": {
            "colonnes": ["Subventions", "Autres", "Fiscales", "Propres", "Total"],
            "en_tetes": [["Subventions", "Autres", "Fiscales", "Propres", "Total"]],
            "lignes": [["545 896", "185 856", "0", "6 586", "738 338"]],
        }}]
        cur = [{"type": "tableau", "page": 2, "bbox": [50, 88, 530, 200], "tableau": {
            "colonnes": ["Destination", "Dépenses Personnel", "Fonctionnement", "Investissement", "Total"],
            "en_tetes": [["", "Dépenses", "", "", ""],
                         ["Destination", "Personnel", "Fonctionnement", "Investissement", "Total"]],
            "lignes": [["Total", "6 982", "731 156", "200", "738 338"]],
        }}]
        self.assertEqual(len(merge_tables_across_pages(prev, cur)), 1)
        self.assertEqual(prev[0]["tableau"]["lignes"][0][1], "185 856")

    def test_recollement_legende_et_super_entete(self):
        """Recollement multipage : légende de colonne lue en ligne 0 sur la page précédente,
        super-en-tête (AE/CP) non répété sur la suite, ou super-en-tête décalé d'une colonne."""
        from lpa38.parseur.recollement import merge_tables_across_pages

        # 1. Légende « Consommation » en ligne 0 sur la page 1, dans l'en-tête sur la page 2
        prev = [{"type": "tableau", "page": 1, "bbox": [40, 200, 540, 750], "tableau": {
            "colonnes": ["Action Prévision LFI", "Titre 2", "Total"],
            "en_tetes": [["Action", "Titre 2", "Total"], ["Prévision LFI", "", ""]],
            "lignes": [["Consommation", "", ""], ["01 Action A", "100", "100"], ["", "90", "90"]],
        }}]
        cur = [{"type": "tableau", "page": 2, "bbox": [40, 113, 540, 300], "tableau": {
            "colonnes": ["Action Prévision LFI Consommation", "Titre 2", "Total"],
            "en_tetes": [["Action Prévision LFI Consommation", "Titre 2", "Total"]],
            "lignes": [["02 Action B", "50", "50"], ["", "45", "45"]],
        }}]
        rem = merge_tables_across_pages(prev, cur)
        self.assertEqual(rem, [])
        self.assertEqual(len(prev[0]["tableau"]["lignes"]), 4)
        self.assertEqual(prev[0]["tableau"]["lignes"][0][0], "01 Action A")

        # 2. Super-en-tête AE / CP absent de la suite
        prev2 = [{"type": "tableau", "page": 1, "bbox": [40, 200, 540, 750], "tableau": {
            "colonnes": ["Libellé", "AE LFI", "Consommation", "CP LFI", "Consommation"],
            "en_tetes": [["", "AE", "", "CP", ""], ["Libellé", "LFI", "Consommation", "LFI", "Consommation"]],
            "lignes": [["A", "10", "10", "10", "10"]],
        }}]
        cur2 = [{"type": "tableau", "page": 2, "bbox": [40, 113, 540, 300], "tableau": {
            "colonnes": ["Libellé", "LFI", "Consommation", "LFI", "Consommation"],
            "en_tetes": [["Libellé", "LFI", "Consommation", "LFI", "Consommation"]],
            "lignes": [["B", "20", "20", "20", "20"]],
        }}]
        self.assertEqual(merge_tables_across_pages(prev2, cur2), [])
        self.assertEqual(len(prev2[0]["tableau"]["lignes"]), 2)

        # 3. Super-en-tête CP décalé d'une colonne
        prev3 = [{"type": "tableau", "page": 1, "bbox": [40, 200, 540, 750], "tableau": {
            "colonnes": ["Libellé", "CP LFI", "Consommation"],
            "en_tetes": [["Libellé", "CP LFI", "Consommation"]],
            "lignes": [["A", "10", "10"]],
        }}]
        cur3 = [{"type": "tableau", "page": 2, "bbox": [40, 113, 540, 300], "tableau": {
            "colonnes": ["Libellé", "LFI", "CP Consommation"],
            "en_tetes": [["Libellé", "LFI", "CP Consommation"]],
            "lignes": [["B", "20", "20"]],
        }}]
        self.assertEqual(merge_tables_across_pages(prev3, cur3), [])
        self.assertEqual(len(prev3[0]["tableau"]["lignes"]), 2)

    def test_totaux_sous_lignes_categorie_ratio_dont(self):
        """Totaux : action sans prévision LFI (une seule ligne), catégorie préfixée après un total
        précédent, colonne Ratio non additive, et « - dont » en deuxième colonne de texte."""
        from lpa38.totaux import calculs

        # 1. Action 12 imprimée sur une seule ligne (consommation seule, sans prévision LFI)
        t_pair = {"page": 1, "tableau": {
            "colonnes": ["Action", "Titre 3", "Total"],
            "lignes": [
                ["06 – Dissuasion", "100", "100"],
                ["", "110", "110"],
                ["06-01 – Sous-action", "100", "100"],
                ["", "110", "110"],
                ["07 – Commandement", "200", "200"],
                ["", "210", "210"],
                ["12 – Parts étrangères", "50", "50"],
                ["Total des AE prévues en LFI", "300", "300"],
                ["Total des AE consommées", "370", "370"],
            ],
        }}
        cs = calculs([t_pair], 0)
        by_row = {c["rangee"]: c for c in cs}
        self.assertEqual(by_row[7]["lecture"], "lignes-de-rang-1-completes")
        self.assertEqual([t[1] for t in by_row[7]["termes"]], [0, 4])
        self.assertEqual(by_row[8]["lecture"], "lignes-de-dernier-rang")
        self.assertEqual([t[1] for t in by_row[8]["termes"]], [1, 5, 6])

        # 2. Catégorie préfixée (« Total Masse salariale hors socle … et hors OPEX-MISSINT »)
        t_ms = {"page": 1, "tableau": {
            "colonnes": ["OS", "OP", "LFI", "RAP"],
            "lignes": [
                ["Masse salariale", "Socle", "1 000", "1 000"],
                ["Total Masse salariale socle", "", "1 000", "1 000"],
                ["MISSINT", "", "50", "60"],
                ["Masse salariale hors socle - hors CAS pensions", "Non activité", "100", "110"],
                ["", "Réservistes", "200", "220"],
                ["Total Masse salariale hors socle - hors CAS pensions et hors OPEX-MISSINT", "", "300", "330"],
            ],
        }}
        c_ms = [c for c in calculs([t_ms], 0) if c["rangee"] == 5][0]
        self.assertEqual(c_ms["lecture"], "categorie")
        self.assertEqual([t[1] for t in c_ms["termes"]], [3, 4])

        # 3. Colonne Ratio non additive et « - dont » en 2e colonne sous un libellé en col. 0
        t_dont = {"page": 1, "tableau": {
            "colonnes": ["Catégorie", "Sous-catégorie", "Consommation", "Ratio"],
            "lignes": [
                ["", "Loyers", "100", "10"],
                ["Infrastructures", "- dont autres loyers", "40", "4"],
                ["", "Entretien", "50", "5"],
                ["Total", "", "150", "7,5"],
            ],
        }}
        cs_d = calculs([t_dont], 0)
        self.assertEqual(len(cs_d), 1)
        self.assertEqual(cs_d[0]["colonnes"], [2])  # Ratio (col. 3) exclu
        self.assertEqual([t[1] for t in cs_d[0]["termes"]], [0, 2])  # « - dont » (rangée 1) exclu

    def test_wrapped_number_non_centre(self):
        """Un montant de 10 chiffres coupé sur 2 lignes (« 1 163 913 » + « 885 ») est reconnu même
        si les autres colonnes à 1 ligne sont alignées en haut ou en bas ; deux montants empilés de
        9 chiffres ne sont pas confondus avec un montant coupé."""
        from lpa38.parseur.passes.tableaux_rangees import _wrapped_number

        ln = lambda x0, y0, x1, y1, t: {"text": t, "bbox": [x0, y0, x1, y1], "size": 7.0}
        cols = [40.0, 120.0, 165.0, 210.0]
        # Montant coupé (queue de 3 chiffres), autre colonne alignée en bas
        wrapped = [
            ln(42, 100, 70, 107, "Total"),
            ln(124, 100, 158, 107, "1 163 913"),
            ln(146, 108, 158, 115, "885"),
            ln(198, 108, 204, 115, "0"),
        ]
        self.assertTrue(_wrapped_number(wrapped, cols))
        # Deux montants empilés de 9 chiffres (Prévision / Consommation), autre colonne à 1 ligne
        stacked = [
            ln(42, 100, 90, 107, "01 Action"),
            ln(122, 100, 162, 107, "218 079 000"),
            ln(122, 108, 162, 115, "123 456 789"),
            ln(170, 100, 208, 107, "218 079 000"),
        ]
        self.assertFalse(_wrapped_number(stacked, cols))


class TestMessagesValidationCLI(unittest.TestCase):
    def test_parse_path_invalide_donne_exemples(self):
        for mauvais in ("5,6", "lignes[5,6]", ""):
            with self.subTest(chemin=mauvais):
                with self.assertRaises(ValueError) as ctx:
                    corrections.parse_path(mauvais)
                msg = str(ctx.exception)
                self.assertIn("lignes[5][6]", msg)
                self.assertIn("en_tetes[0][2]", msg)
                self.assertIn("texte", msg)

    def test_corriger_lot_messages_auto_correctifs(self):
        import argparse
        import json
        import tempfile
        from pathlib import Path
        from lpa38 import __main__ as cli

        with tempfile.TemporaryDirectory() as tmp:
            lot_bad = Path(tmp) / "bad.jsonl"
            lot_bad.write_text("{pas du json\n", encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                corrections.load_lot(str(lot_bad))
            for cle in ("cible", "champ", "apres", "chercher", "remplacer", "motif"):
                self.assertIn(cle, str(ctx.exception))

            lot_missing = Path(tmp) / "missing.jsonl"
            lot_missing.write_text(
                json.dumps({"bloc": "p001-t1", "champ": "lignes[0][1]", "apres": "10", "motif": "test"}) + "\n",
                encoding="utf-8",
            )
            args = argparse.Namespace(doc_id="demo", retirer=None, lot=str(lot_missing))
            with self.assertRaises(SystemExit) as ctx:
                cli.cmd_corriger(args, {"demo": {"id": "demo", "collection": "demo"}})
            msg = str(ctx.exception)
            self.assertIn("« cible » manque", msg)
            for cle in ("cible", "champ", "apres", "chercher", "remplacer", "motif"):
                self.assertIn(cle, msg)

    def test_signaler_messages_auto_correctifs_et_exemples_valides(self):
        import json
        from lpa38 import signalements

        blocks = [{"id": "p015-n1", "type": "note", "texte": "Note 1"}]
        for nature, ex in signalements.EXEMPLES.items():
            with self.subTest(exemple=nature):
                self.assertIsNone(signalements.validate(json.loads(ex), blocks, []))

        with self.assertRaises(SystemExit) as ctx:
            signalements.parse_specs(["{invalide"])
        for nature in ("source", "defaut", "question"):
            self.assertIn(signalements.EXEMPLES[nature], str(ctx.exception))

        for nature, spec in (
            ("source", {"nature": "source", "controle": "totaux-tableaux", "constat": "écart"}),
            ("defaut", {"nature": "defaut", "constat": "texte coupé"}),
            ("question", {"nature": "question", "etiquette": "Mauvaise", "constat": "choix"}),
        ):
            with self.subTest(nature=nature):
                with self.assertRaises(SystemExit) as ctx:
                    signalements.add("/tmp", {"id": "demo"}, [spec], blocks, [])
                self.assertIn(signalements.EXEMPLES[nature], str(ctx.exception))

        with self.assertRaises(SystemExit) as ctx:
            signalements.add("/tmp", {"id": "demo"}, [{"etiquette": "x", "constat": "y"}], blocks, [])
        for nature in ("source", "defaut", "question"):
            self.assertIn(signalements.EXEMPLES[nature], str(ctx.exception))


class TestSommeMission(unittest.TestCase):
    def test_somme_mission_et_ecarts_reconnus(self):
        import json
        import tempfile
        from pathlib import Path
        from lpa38.series import indicateurs as ind

        tab_par = {
            "id": "p014-t100",
            "colonnes": ["Mission", "Coût 2025", "Nombre"],
            "lignes": [
                ["Économie", "150", "2"],
                ["Culture", "80", "1"],
                ["Total", "230", "3"],
            ],
            "valeurs": [[None, 150, 2], [None, 80, 1], [None, 230, 3]],
            "famille": {
                "nom": "depenses-fiscales-par-mission",
                "forme": "par-mission",
                "rangees": [[0, {"mission": "Économie"}], [1, {"mission": "Culture"}], [2, {"mission": "Total"}]],
                "colonnes": [
                    [1, {"grandeur": "cout", "exercice": 2025}],
                    [2, {"grandeur": "nombre", "exercice": 2025, "unite": "mesures"}],
                ],
            },
        }
        tab_ecart = {
            "id": "p015-t100",
            "colonnes": ["Mission", "Prévision PLF 2024", "Exécution PLF 2025"],
            "lignes": [
                ["Économie", "999", "120"],
                ["Culture", "50", "50"],
            ],
            "valeurs": [[None, 999, 120], [None, 50, 50]],
            "famille": {
                "nom": "depenses-fiscales-par-mission",
                "forme": "ecart-mission",
                "annee": 2023,
                "rangees": [[0, {"mission": "Économie"}], [1, {"mission": "Culture"}]],
                "colonnes": [
                    [1, {"grandeur": "cout", "nature": "prevision"}],
                    [2, {"grandeur": "cout", "nature": "realisation"}],
                ],
            },
        }
        records = [
            {"numero": "110101", "rubriques": ["Impôt sur le revenu"],
             "mission_programme": {"mission": "Économie"},
             "chiffrages": [{"annee": 2023, "valeur": 100, "brut": "100", "etat": "chiffre"},
                            {"annee": 2025, "valeur": 130, "brut": "130", "etat": "chiffre"}]},
            {"numero": "110102", "rubriques": ["Impôt sur le revenu"],
             "mission_programme": {"mission": "Économie"},
             "chiffrages": [{"annee": 2023, "valeur": 20, "brut": "20", "etat": "chiffre"},
                            {"annee": 2025, "valeur": None, "brut": "nc", "etat": "non-chiffre"}]},
            # modalité de calcul : exclue du contrôle somme-mission
            {"numero": "110199", "rubriques": ["Chiffrages des mesures considérées comme des modalités de calcul"],
             "mission_programme": {"mission": "Économie"},
             "chiffrages": [{"annee": 2025, "valeur": 500, "brut": "500", "etat": "chiffre"}]},
            # Culture : 50 en 2023 (OK), 40 en 2025 vs 80 imprimé -> écart somme-mission
            {"numero": "210101", "rubriques": ["TVA"],
             "mission_programme": {"mission": "Culture"},
             "chiffrages": [{"annee": 2023, "valeur": 50, "brut": "50", "etat": "chiffre"},
                            {"annee": 2025, "valeur": 40, "brut": "40", "etat": "chiffre"}]},
            # Mission absente du tableau -> mission-sans-ligne
            {"numero": "310101", "rubriques": ["TVA"],
             "mission_programme": {"mission": "Défense"},
             "chiffrages": [{"annee": 2025, "valeur": 10, "brut": "10", "etat": "chiffre"}]},
        ]
        ref = {
            "impots": {"renommages": [], "distinctes": [], "rubriques": []},
            "missions": {"renommages": [], "distinctes": [], "fusions": []},
            "plus_couteuses": {"numeros": []},
            "ecarts_reconnus": [{
                "serie": "depenses-fiscales-par-mission",
                "type": "somme-mission",
                "cle": "mission:culture",
                "edition": "plf-2025-vm-t2",
                "annee": 2025,
                "pourquoi": "Écart de périmètre vérifié sur le PDF.",
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "tableaux.jsonl").write_text(
                "\n".join(json.dumps(t, ensure_ascii=False) for t in (tab_par, tab_ecart)) + "\n",
                encoding="utf-8",
            )
            eds = [{"id": "plf-2025-vm-t2", "millesime": 2025, "records": records, "path": tmp}]
            out = ind.construire(eds, [], ref)

        _, _, mis_an, mis_meta = out["depenses-fiscales-par-mission"]
        somme_an = [a for a in mis_an if a["type"] == "somme-mission"]
        sans_an = [a for a in mis_an if a["type"] == "mission-sans-ligne"]

        # Économie 2023 (100+20=120, rappel 999 ignoré) et 2025 (130+20 dernier connu=150) et Culture 2023 (50) OK ;
        # seul Culture 2025 (imprimé 80 vs somme 40) remonte et est reconnu par le référentiel.
        self.assertEqual(len(somme_an), 1)
        self.assertEqual(somme_an[0]["cle"], "mission:culture")
        self.assertEqual(somme_an[0]["annee"], 2025)
        self.assertEqual(somme_an[0]["imprime"], 80)
        self.assertEqual(somme_an[0]["somme"], 40)
        self.assertEqual(somme_an[0]["ecart"], 40)
        self.assertEqual(somme_an[0].get("reconnu"), "Écart de périmètre vérifié sur le PDF.")
        self.assertEqual(len(sans_an), 1)
        self.assertEqual(sans_an[0]["numero"], "310101")
        self.assertEqual(
            mis_meta["editions"][0]["somme_des_fiches"],
            {"fiches-chiffrees": 2, "dernier-chiffrage-connu": 1, "ecart": 1},
        )

    def test_totaux_sous_total_partiel_et_multipage_retrait(self):
        """Sous-total partiel suivi d'un total général (« Sous –total fonctionnaires » + « Totaux »)
        et hiérarchie imprimée sur tableau multipage avec décalage de marge recto/verso."""
        from lpa38.parseur.modele import Cellule
        from lpa38.totaux import calculs

        # 1. Sous-total partiel (lignes 1..4) suivi d'un total (ligne 0 + ligne 5)
        t_etpt = {"page": 53, "tableau": {
            "colonnes": ["Catégorie d'emplois", "ETPT"],
            "lignes": [
                ["Magistrats de l'ordre judiciaire", "3 699"],
                ["Personnels d'encadrement", "411"],
                ["B métiers du greffe", "3 442"],
                ["B administratifs", "17"],
                ["C administratifs", "4 404"],
                ["Sous –total fonctionnaires", "8 274"],
                ["Totaux", "11 973"],
            ],
        }}
        by_row = {c["rangee"]: c for c in calculs([t_etpt], 0)}
        self.assertEqual(by_row[5]["lecture"], "sous-total-partiel")
        self.assertEqual([t[1] for t in by_row[5]["termes"]], [1, 2, 3, 4])
        self.assertEqual(by_row[6]["lecture"], "total-precedent-et-reste")
        self.assertEqual([t[1] for t in by_row[6]["termes"]], [0, 5])

        # 2. Tableau multipage : marge gauche décalée entre page impaire (58) et paire (41)
        c = lambda txt, x0, c0, bold=False: Cellule(txt, ({"bbox": [x0, 0, x0 + 50, 10], "bold": bold},), cadre=(c0, 0, c0 + 200, 12))
        t_multi = {"page": 63, "tableau": {
            "pages": [63, 64],
            "colonnes": ["Facteurs", "CAS Pensions"],
            "lignes": [
                [c("Socle", 58, 56, bold=True), "100,00"],
                [c("Détail A", 58, 56, bold=False), "100,00"],
                [c("Autres variations", 41, 39, bold=True), "20,00"],
                [c("Détail B", 41, 39, bold=False), "20,00"],
                [c("Total", 41, 39, bold=True), "120,00"],
            ],
        }}
        cs = calculs([t_multi], 0)
        self.assertEqual(cs[0]["lecture"], "niveau-imprime")
        self.assertEqual([t[1] for t in cs[0]["termes"]], [0, 2])

    def test_minor_level_intertitres_trois_rangs_corps_reduit(self):
        """Intertitres numérotés sur 3 rangs composés 1 à 2 pt sous le corps (7–8 pt dans un doc 9 pt),
        y compris avec deux-points courts, sans capter une entrée de sommaire à points de suite."""
        from lpa38.parseur.titres import HeadingStyles

        hs = HeadingStyles(9.0, [14.0, 11.0, 10.0])
        ln = lambda t, s=8.0: {"text": t, "size": s, "bold": False, "italic": False, "bbox": [56, 100, 200, 108]}
        self.assertIsNotNone(hs.minor_level([ln("1.1.2.", 8.0), ln("Cours d'appel", 8.0)]))
        self.assertIsNotNone(hs.minor_level([ln("3.2.1. Échanges dématérialisés", 7.0)]))
        self.assertIsNotNone(hs.minor_level([ln("1.3.4. Autres juridictions : délits (dont mineurs)", 8.0)]))
        self.assertIsNone(hs.minor_level([ln("3.4.2. Effets positifs ............ 41", 8.0)]))

    def test_recollement_colonnes_vides_et_mouvements_credits(self):
        """Recollement multipage avec colonnes vides + légende en ligne 0, et total de mouvements
        entre solde initial et total final implicite."""
        from lpa38.parseur.recollement import merge_tables_across_pages
        from lpa38.totaux import calculs

        # 1. Colonnes vides différentes + suite d'en-tête « hors CAS Pensions » en ligne 0 sur la page 2
        prev = [{"type": "tableau", "page": 189, "bbox": [40, 650, 540, 780], "tableau": {
            "colonnes": ["", "Principaux facteurs hors CAS Pensions", "", "(en M€)"],
            "en_tetes": [["", "Principaux facteurs", "", "(en M€)"], ["", "hors CAS Pensions", "", ""]],
            "lignes": [["", "Socle", "", "300,0"]],
        }}]
        cur = [{"type": "tableau", "page": 190, "bbox": [40, 113, 540, 260], "tableau": {
            "colonnes": ["Principaux facteurs", "", "(en M€)"],
            "en_tetes": [["Principaux facteurs", "", "(en M€)"]],
            "lignes": [["hors CAS Pensions", "", ""], ["Autres", "", "15,2"], ["Total", "", "315,2"]],
        }}]
        self.assertEqual(merge_tables_across_pages(prev, cur), [])
        self.assertEqual(prev[0]["tableau"]["colonnes"], ["Principaux facteurs hors CAS Pensions", "(en M€)"])
        self.assertEqual(len(prev[0]["tableau"]["lignes"]), 3)

        # 2. Pas de mutation si le préfixe coïncide mais que la ligne 0 ne complète pas l'en-tête
        cur_bad = [{"type": "tableau", "page": 190, "bbox": [40, 113, 540, 260], "tableau": {
            "colonnes": ["Principaux facteurs", "", "(en M€)"],
            "en_tetes": [["Principaux facteurs", "", "(en M€)"]],
            "lignes": [["Autre texte", "", "10,0"]],
        }}]
        prev_bad = [{"type": "tableau", "page": 189, "bbox": [40, 650, 540, 780], "tableau": {
            "colonnes": ["", "Principaux facteurs hors CAS Pensions", "", "(en M€)"],
            "en_tetes": [["", "Principaux facteurs hors CAS Pensions", "", "(en M€)"]],
            "lignes": [["", "Socle", "", "300,0"]],
        }}]
        self.assertEqual(len(merge_tables_across_pages(prev_bad, cur_bad)), 1)
        self.assertEqual(len(prev_bad[0]["tableau"]["colonnes"]), 4)

        # 3. Total mouvements entre montant initial (ligne 0) et crédits ouverts (ligne 3)
        t_mvt = {"page": 93, "tableau": {
            "colonnes": ["Objet", "Titre 2 AE/CP", "Hors titre 2 AE"],
            "lignes": [
                ["Montant initial LFI 2007", "1 000", "2 000"],
                ["Décrets de virement", "150", "300"],
                ["Décrets de transfert", "-50", "-100"],
                ["Crédits ouverts 2007", "1 100", "2 200"],
                ["Total mouvements sur crédits ouverts", "100", "200"],
            ],
        }}
        cs = calculs([t_mvt], 0)
        self.assertEqual(len(cs), 1)
        self.assertEqual(cs[0]["lecture"], "mouvements-entre-initial-et-total")
        self.assertEqual([t[1] for t in cs[0]["termes"]], [1, 2])
        self.assertEqual(cs[0]["colonnes"], [1, 2])

        # 4. Rangée de référence en tête (« LFI ») : le total ne somme que les composantes qui suivent
        t_ref = {"page": 85, "tableau": {
            "colonnes": ["en M€", "2013", "2014"],
            "lignes": [
                ["LFI", "8 155", "8 400"],
                ["AAH-1 montant versé", "4 693", "4 792"],
                ["AAH-2 montant versé", "3 154", "3 380"],
                ["compléments AAH montant", "327", "339"],
                ["Total AAH versée", "8 174", "8 511"],
            ],
        }}
        cs = calculs([t_ref], 0)
        self.assertEqual(cs[0]["lecture"], "reference-en-tete")
        self.assertEqual([t[1] for t in cs[0]["termes"]], [1, 2, 3])
        # … mais une rangée de données en tête n'est jamais sautée, même si les autres retombent
        t_ref["tableau"]["lignes"] = [["État", "22", "22"], ["Collectivités", "0", "0"],
                                     ["Sécurité sociale", "0", "0"], ["Total", "0", "0"]]
        cs = calculs([t_ref], 0)
        self.assertNotEqual(cs[0]["lecture"], "reference-en-tete")


if __name__ == "__main__":
    unittest.main()
