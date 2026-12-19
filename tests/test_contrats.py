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
from lpa38.series import chroniques, credits_budgetaires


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

    def test_inserer_tableau(self):
        blocks = [
            {"id": "p044-y227", "page": 44, "type": "titre", "texte": "Tableau 13", "bbox": [50, 227, 500, 245]},
            {"id": "p044-y677", "page": 44, "type": "paragraphe", "texte": "Source : CCSS", "bbox": [50, 677, 500, 690]},
        ]
        corr = [{
            "id": 1, "action": "inserer-tableau", "apres_bloc": "p044-y227", "page": 44,
            "tableau": {"colonnes": ["Dispositif", "2025"], "lignes": [["Total", "100"]], "unite": "M€"},
            "nature": "extraction", "motif": "tableau-en-image",
        }]
        res = corrections.apply(corr, blocks, [])
        self.assertEqual(res[0]["etat"], "appliquee")
        self.assertEqual(blocks[1]["type"], "tableau")
        self.assertEqual(blocks[1]["id"], "p044-t245")
        self.assertEqual(blocks[1]["tableau"]["lignes"], [["Total", "100"]])
        self.assertIsNone(blocks[1]["corrections"][0]["avant"])

        # Garde-fou : si le parseur extrait déjà un tableau après apres_bloc, la correction est obsolète
        blocks_auto = [
            {"id": "p044-y227", "page": 44, "type": "titre", "texte": "Tableau 13", "bbox": [50, 227, 500, 245]},
            {"id": "p044-t250", "page": 44, "type": "tableau", "bbox": [50, 250, 500, 600], "tableau": {"lignes": []}},
        ]
        res_obs = corrections.apply(corr, blocks_auto, [])
        self.assertEqual(res_obs[0]["etat"], "obsolete")

        # Garde-fou : apres_bloc absent -> introuvable
        res_abs = corrections.apply(corr, [], [])
        self.assertEqual(res_abs[0]["etat"], "introuvable")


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
            "emplois",
            *chroniques.flux(),
        })
        for nom, mod in constrs.items():
            with self.subTest(serie=nom):
                self.assertEqual(mod.SERIE, nom)
                self.assertTrue(hasattr(mod, "REFERENTIEL"))
                self.assertTrue(hasattr(mod, "LISTES"))
                for fn in ("charger", "construire", "reconnaitre", "ecrire"):
                    self.assertTrue(callable(getattr(mod, fn, None)), f"{nom}.{fn} manquant")

    def test_schemas_et_flux_n_emploient_que_le_catalogue(self):
        import glob
        import json
        import os

        comp = series.composants()
        alias = {a: n for n, c in comp.items() for a in c.get("alias", ())}
        schemas = {}
        for f in glob.glob(os.path.join(os.path.dirname(__file__), "..", "referentiels", "schemas", "*.json")):
            with open(f) as fh:
                s = json.load(fh)
            schemas[s["famille"]] = s
            for champ in s["champs"]:
                self.assertIsInstance(champ, str, f"{s['famille']} : champs doit utiliser les noms du catalogue")
                with self.subTest(schema=s["famille"], champ=champ):
                    self.assertIn(alias.get(champ, champ), comp)
            if "lecteurs" in s:
                with self.subTest(schema=s["famille"]):
                    self.assertNotIn("collections", s)
                    formes = [f["nom"] for lc in s["lecteurs"] for f in lc["formes"]]
                    self.assertEqual(len(formes), len(set(formes)))
                    self.assertLessEqual({lc["domaine"] for lc in s["lecteurs"]}, set(comp["domaine"]["codes"]))
        codes = {n: c.get("codes") or {} for n, c in comp.items()}
        for nom, m in series.META_DEFAUT.items():
            with self.subTest(serie=nom):
                self.assertIn(m["domaine"], codes["domaine"])
                self.assertLessEqual(set(m.get("unites", ())), set(codes["grandeur"]))
                self.assertLessEqual(set(m.get("unites", {}).values()), set(codes["unite"]))
        for nom, f in chroniques.flux().items():
            spec = f.spec
            with self.subTest(flux=nom):
                self.assertLessEqual(set(spec.get("resume", ())), set(comp))
                if "groupes" in spec:
                    self.assertIn(spec["groupes"]["champ"], comp)
                self.assertLessEqual(set(spec["unites"]), set(codes["grandeur"]))
                self.assertLessEqual(set(spec["unites"].values()), set(codes["unite"]))
                for c in spec.get("cles", ()):
                    self.assertIn(c["grandeur"], codes["grandeur"])
                    self.assertTrue(c["perimetre"] is None or c["perimetre"] in codes["perimetre"])
                for c in spec.get("sommes", ()):
                    if c["dimension"] != "cle":
                        self.assertLessEqual({c["total"], *c["parties"]}, set(codes[c["dimension"]]))
        courts = {}
        for cs in codes.values():
            for code, c in cs.items():
                if "court" in c:
                    with self.subTest(code=code):
                        self.assertEqual(courts.setdefault(code, c["court"]), c["court"])

    def test_anomalie_forme_commune(self):
        a = series.anomalie("recettes-fiscales", "rupture-intitule", "constat", cle="recette:ir", similarite=0.3)
        self.assertEqual(a["serie"], "recettes-fiscales")
        self.assertEqual(a["type"], "rupture-intitule")
        self.assertEqual(a["constat"], "constat")
        self.assertEqual(a["similarite"], 0.3)

    def test_empreinte_schemas_ignore_serie_et_metadonnees(self):
        from lpa38 import cache
        base = {
            "famille": "montants", "titre": "Montants", "description": "v1", "date": "2026-01-01",
            "champs": [["doc", "string", "id"]],
            "lecteurs": [{"nom": "a", "domaine": "d", "collections": ["c/a"], "unite": "M€",
                          "formes": [{"nom": "f"}], "serie": {"cle": "a:{slug}", "resume": ["nature"]}}],
        }
        modifie = {
            **base, "description": "v2", "date": "2026-12-14",
            "lecteurs": [{**base["lecteurs"][0], "description": "changé",
                          "serie": {"cle": "a:{slug}", "resume": ["nature", "reference"]}}],
        }
        self.assertEqual(cache._pour_empreinte(base), cache._pour_empreinte(modifie))

    def test_schemas_briques_declaratives(self):
        from lpa38 import schemas
        sch = {
            "famille": "montants",
            "formes": [{
                "nom": "demo",
                "reconnaitre": {"nom": ["carbone", "recettes"], "sauf": "exclu", "colonnes": "^2024$"},
                "min_colonnes": 2,
                "colonne_libelle": "premiere_non_vide",
                "ignorer_rangees": "^source",
                "libelle": "libelle",
                "note_provisoire": True,
                "colonnes": [{"motif": "^20\\d{2}$", "grandeur": "recette", "nature": "realisation",
                              "reference": "constate", "exercice": "requis"}],
            }],
        }
        blocks = [
            {"id": "p001-t010", "page": 1, "type": "tableau", "tableau": {
                "nom": "Recettes fiscales de la composante carbone",
                "colonnes": ["", "2024", "2025"],
                "lignes": [["", "Recettes nettes", "8,5", "9,1"], ["Source : CGDD", "", "", ""]],
            }},
            {"id": "p001-y090", "page": 1, "type": "note", "texte": "Note : données 2025 provisoires."},
            {"id": "p001-t120", "page": 1, "type": "tableau", "tableau": {
                "nom": "Recettes carbone exclu",
                "colonnes": ["", "2024", "2025"],
                "lignes": [["Recettes nettes", "1", "2"]],
            }},
        ]
        lus = schemas.appliquer(sch, blocks, "doc-2026")
        self.assertEqual([b["id"] for b in lus], ["p001-t010"])
        fam = lus[0]["tableau"]["famille"]
        self.assertEqual(fam["rangees"], [[0, {"libelle": "Recettes nettes"}]])
        self.assertEqual({d["exercice"]: d["reference"] for _, d in fam["colonnes"]},
                         {2024: "constate", 2025: "provisoire"})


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

    def test_total_en_tete_exclut_ligne_comprise_dans_une_autre(self):
        # « IDEFI (compris dans l'enveloppe IDEX) » est déjà dans IDEX : le total en tête ne l'ajoute pas.
        t = {"colonnes": ["Programme", "Opérateur", "2011", "2012"], "lignes": [
            ["Programme 327", "total (M€)", "8 700", "9 189"], ["IDEX", "ANR", "7 700", "7 246"],
            ["IDEFI (compris dans l'enveloppe IDEX)", "ANR", "", "295"], ["LABEX", "ANR", "1 000", "1 943"]]}
        tables = [{"id": "t", "page": 1, "tableau": t}]
        c = totaux.calculs(tables, 0)
        self.assertEqual(c[0]["rangee"], 0)
        self.assertNotIn(2, [x if isinstance(x, int) else x[1] for x in c[0]["termes"]])
        self.assertTrue(all(totaux.retombe(tables, 0, x, j) for x in c for j in x["colonnes"]))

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
        meta["verification"]["statut"] = "admis"
        updated = markdown.update_frontmatter(md, meta)
        self.assertIn('statut: "admis"', updated)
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


class TestTotaux(unittest.TestCase):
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

    def test_totaux_plage_annees_et_paires_qualifiees(self):
        """Plage d'années dans le libellé du total (« Total 2019-2021 ») et rang 2 de paires qualifié
        par le libellé (« Total (dépenses cumulées) ») ; sans qualification, la portée reste retenue."""
        from lpa38.totaux import calculs

        t_annees = {"page": 1, "tableau": {
            "colonnes": ["", "Ventes"],
            "lignes": [
                ["2018", "800"],
                ["2019", "100"],
                ["2020", "200"],
                ["2021", "300"],
                ["Total 2019-2021", "600"],
            ],
        }}
        c_an = calculs([t_annees], 0)
        self.assertEqual(c_an[0]["lecture"], "plage-annees")
        self.assertEqual([t[1] for t in c_an[0]["termes"]], [1, 2, 3])

        t_paires = {"page": 1, "tableau": {
            "colonnes": ["", "", "Total"],
            "lignes": [
                ["", "Économie annuelle", "-162"],
                ["Optique", "Économie cumulée", "-308"],
                ["Audioprothèses", "Dépense annuelle", "274"],
                ["", "Dépense cumulée", "394"],
                ["", "Dépense annuelle", "162"],
                ["Dentaire", "Dépense cumulée", "41"],
                ["Total (dépenses cumulées)", "", "127"],
            ],
        }}
        c_p = calculs([t_paires], 0)
        self.assertEqual(c_p[0]["lecture"], "paires")
        self.assertEqual([t[1] for t in c_p[0]["termes"]], [1, 3, 5])

        # Sans mot discriminant dans le libellé du total, les rangs impairs ne sont pas retenus
        t_sans = {"page": 1, "tableau": {
            "colonnes": ["", "", "Total"],
            "lignes": t_paires["tableau"]["lignes"][:-1] + [["Total", "", "127"]],
        }}
        self.assertEqual(calculs([t_sans], 0)[0]["lecture"], "portee")

    def test_credits_budgetaires_rupture_scinde_entite_et_titres(self):
        """Une entrée `ruptures` dans `correspondances-credits-budgetaires.json` scinde l'entité
        et ses points par titre en deux clés distinctes (`<cle>` avant, `<cle>-<millesime>` dès `millesime`)."""
        def pt(annee, val, titre=None):
            d = {"grandeur": "cp", "annee": annee, "nature": "realisation", "reference": "execution",
                 "brut": str(val), "valeur": val, "etat": "chiffre", "cellule": {"tableau": "t1", "rangee": 1, "colonne": 1}}
            return {**d, "titre": titre} if titre else d

        eds = [
            {
                "id": "plr-2009-rap-ecologie", "collection": "plr/rap-ecologie",
                "millesime": 2009, "document_type": "rap", "unite": "€",
                "lignes": [
                    {"niveau": "programme", "mission": "Écologie", "programme": "P174", "action": None,
                     "intitule": "Énergie", "valeurs": [pt(2008, 100)], "source": "plr-2009#t1"},
                    {"niveau": "action", "mission": "Écologie", "programme": "P174", "action": "03",
                     "intitule": "Travaux miniers", "valeurs": [pt(2008, 100)], "source": "plr-2009#t1"},
                ],
                "titres": [
                    {"niveau": "action", "mission": "Écologie", "programme": "P174", "action": "03",
                     "intitule": "Travaux miniers", "valeurs": [pt(2008, 100, "T6")], "source": "plr-2009#t2"},
                ],
            },
            {
                "id": "plr-2020-rap-ecologie", "collection": "plr/rap-ecologie",
                "millesime": 2020, "document_type": "rap", "unite": "€",
                "lignes": [
                    {"niveau": "programme", "mission": "Écologie", "programme": "P174", "action": None,
                     "intitule": "Énergie", "valeurs": [pt(2020, 500)], "source": "plr-2020#t1"},
                    {"niveau": "action", "mission": "Écologie", "programme": "P174", "action": "03",
                     "intitule": "Véhicules propres", "valeurs": [pt(2020, 500)], "source": "plr-2020#t1"},
                ],
                "titres": [
                    {"niveau": "action", "mission": "Écologie", "programme": "P174", "action": "03",
                     "intitule": "Véhicules propres", "valeurs": [pt(2020, 500, "T6")], "source": "plr-2020#t2"},
                ],
            },
        ]
        ref = {
            "changements_perimetre": [],
            "ruptures": [{"cle": "action:P174-03", "millesime": 2020}],
            "ecarts_reconnus": [],
        }
        entites, points, etats, anomalies, _ = credits_budgetaires.construire(
            eds, ref, {"programmes": []}, lambda m, _: "mission:ecologie",
        )
        par_cle = {e["cle"]: e for e in entites}
        self.assertIn("action:P174-03", par_cle)
        self.assertIn("action:P174-03-2020", par_cle)
        self.assertEqual(par_cle["action:P174-03"]["intitule_courant"], "Travaux miniers")
        self.assertEqual(par_cle["action:P174-03-2020"]["intitule_courant"], "Véhicules propres")
        self.assertEqual(
            {(p["cle"], p["annee"], p.get("titre")) for p in points if p["niveau"] == "action"},
            {("action:P174-03", 2008, None), ("action:P174-03", 2008, "T6"),
             ("action:P174-03-2020", 2020, None), ("action:P174-03-2020", 2020, "T6")},
        )
        self.assertEqual(anomalies, [])


if __name__ == "__main__":
    unittest.main()
