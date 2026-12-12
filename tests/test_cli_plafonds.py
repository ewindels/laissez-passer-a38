"""Tests unitaires des plafonds de sortie par défaut de la CLI (`voir`, `resume`, `diff-corpus`, `page`)."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from lpa38 import __main__ as cli
from lpa38 import outils


def _capture(fn, *args, **kwargs):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*args, **kwargs)
    return rc, buf.getvalue()


def _make_doc(root, doc_id, *, blocks=None, tables=None, controles=None, verification=None, col="demo"):
    d = os.path.join(root, "corpus", col, doc_id)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "blocs.jsonl"), "w") as f:
        for b in (blocks or []):
            f.write(json.dumps(b, ensure_ascii=False) + "\n")
    with open(os.path.join(d, "tableaux.jsonl"), "w") as f:
        for t in (tables or []):
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    with open(os.path.join(d, "controles.json"), "w") as f:
        json.dump(controles or {"couverture_par_page": [], "totaux": []}, f)
    with open(os.path.join(d, "document.json"), "w") as f:
        json.dump({"id": doc_id, "provenance": {"pages": 1}, "verification": verification or {"statut": "admis", "controles": []}}, f)
    return {"id": doc_id, "collection": col, "fichier_local": "dummy.pdf"}


class TestVoirPlafond(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        rows = [[f"Ligne {i}", str(i * 10)] for i in range(45)]
        table = {
            "id": "p001-t100",
            "pages": [1, 2],
            "unite": "M€",
            "titre": "Tableau de test",
            "en_tetes": [["Intitulé", "Montant"]],
            "colonnes": ["Intitulé", "Montant"],
            "lignes": rows,
            "valeurs": [[None, float(i * 10)] for i in range(45)],
            "rangees": [{"role": "donnee"} for _ in range(45)],
        }
        table2 = {
            "id": "p002-t200",
            "pages": [2],
            "en_tetes": [["Libellé", "Valeur"]],
            "colonnes": ["Libellé", "Valeur"],
            "lignes": [["Total", "100"]],
            "valeurs": [[None, 100.0]],
            "rangees": [{"role": "total"}],
        }
        blocks = [
            {"id": "p001-t100", "type": "tableau", "page": 1},
            {"id": "p002-t200", "type": "tableau", "page": 2},
            {"id": "p001-y200", "type": "paragraphe", "page": 1, "texte": "Bonjour."},
        ]
        self.entry = _make_doc(self.root, "demo-2026", blocks=blocks, tables=[table, table2])
        with open(os.path.join(self.root, "catalogue.json"), "w") as f:
            json.dump({"documents": [self.entry]}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def test_voir_tableau_compact_par_defaut_et_complet_json(self):
        with mock.patch.object(cli, "ROOT", self.root):
            _, out_compact = _capture(cli.main, ["voir", "demo-2026", "p001-t100"])
            _, out_complet = _capture(cli.main, ["voir", "demo-2026", "p001-t100", "--complet"])
            _, out_champ = _capture(cli.main, ["voir", "demo-2026", "p001-t100", "lignes[0]"])
            _, out_para = _capture(cli.main, ["voir", "demo-2026", "p001-y200"])

        self.assertIn("p001-t100 · tableau (pages 1-2, 45 lignes, unité M€)", out_compact)
        self.assertIn("en_tetes[0] : ['Intitulé', 'Montant']", out_compact)
        self.assertIn("[0] ['Ligne 0', '0']", out_compact)
        self.assertIn("[14] ['Ligne 14', '140']", out_compact)
        self.assertNotIn("[15] ", out_compact)
        self.assertIn("… 15 lignes de plus (--complet)", out_compact)
        self.assertIn("[30] ['Ligne 30', '300']", out_compact)
        self.assertIn("[44] ['Ligne 44', '440']", out_compact)

        raw = json.loads(out_complet)
        self.assertEqual(raw["id"], "p001-t100")
        self.assertEqual(len(raw["tableau"]["lignes"]), 45)
        self.assertIn("valeurs", raw["tableau"])

        self.assertEqual(json.loads(out_champ), ["Ligne 0", "0"])
        self.assertEqual(json.loads(out_para)["texte"], "Bonjour.")

    def test_voir_multi_cibles_et_champ(self):
        with mock.patch.object(cli, "ROOT", self.root):
            _, out_multi = _capture(cli.main, ["voir", "demo-2026", "p001-t100", "p002-t200"])
            _, out_multi_champ = _capture(cli.main, ["voir", "demo-2026", "p001-t100", "p002-t200", "--champ", "colonnes"])
            with self.assertRaises(SystemExit) as ctx:
                _capture(cli.main, ["voir", "demo-2026", "p001-t100", "p999-t999"])

        self.assertIn("p001-t100 · tableau", out_multi)
        self.assertIn("p002-t200 · tableau (page 2, 1 lignes)", out_multi)
        self.assertIn('p001-t100 : ["Intitulé", "Montant"]', out_multi_champ)
        self.assertIn('p002-t200 : ["Libellé", "Valeur"]', out_multi_champ)
        self.assertIn("cible introuvable : p999-t999", str(ctx.exception))


class TestResumeStatutsEtTotaux(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        t1 = {
            "id": "p010-t100", "pages": [10], "en_tetes": [["Poste", "2025", "2026"]],
            "colonnes": ["Poste", "2025", "2026"],
            "lignes": [["A", "10", "20"], ["Total", "15", "21"]],
        }
        t2 = {
            "id": "p020-t200", "pages": [20], "en_tetes": [["Poste", "Montant"]],
            "colonnes": ["Poste", "Montant"],
            "lignes": [["B", "50"], ["Total", "51"]],
        }
        totaux = [
            {"tableau": "p010-t100", "ligne": 1, "colonne": 1, "total": "15", "somme": 10.0,
             "termes": 1, "lecture": "portee", "rangees": [0], "forme": "autre", "cause": "structure"},
            {"tableau": "p010-t100", "ligne": 1, "colonne": 2, "total": "21", "somme": 20.0,
             "termes": 1, "lecture": "portee", "rangees": [0], "forme": "arrondi", "cause": "source"},
            {"tableau": "p010-t100", "ligne": 1, "colonne": 2, "total": "21", "somme": 20.0,
             "termes": 1, "lecture": "portee", "rangees": [0], "forme": "arrondi", "cause": "source", "reconnu": True},
            {"tableau": "p020-t200", "ligne": 1, "colonne": 1, "total": "51", "somme": 50.0,
             "termes": 1, "lecture": "portee", "rangees": [0], "forme": "arrondi", "cause": "source"},
        ]
        verif_brut = {
            "statut": "brut",
            "controles": [{
                "nom": "totaux-tableaux", "resultat": "avertissement", "detail": "2 tableaux",
                "mesure": {"defauts": 2, "base": 10, "seuil": 0.01},
            }],
        }
        verif_ok = {"statut": "admis", "controles": [{"nom": "totaux-tableaux", "resultat": "ok", "detail": "ok"}]}
        verif_admis = {"statut": "admis", "controles": [{"nom": "totaux-tableaux", "resultat": "ok", "detail": "ok"}]}
        docs = [
            _make_doc(self.root, "demo-2024", verification=verif_ok),
            _make_doc(self.root, "demo-2025", verification=verif_admis),
            _make_doc(self.root, "demo-2026", tables=[t1, t2],
                      controles={"couverture_par_page": [], "totaux": totaux}, verification=verif_brut),
            {"id": "demo-2027", "collection": "demo", "fichier_local": "dummy.pdf"},
        ]
        with open(os.path.join(self.root, "catalogue.json"), "w") as f:
            json.dump({"documents": docs}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def test_resume_sans_doc_id_statuts_et_json(self):
        with mock.patch.object(cli, "ROOT", self.root):
            _, out = _capture(cli.main, ["resume"])
            _, out_json = _capture(cli.main, ["resume", "--json"])

        self.assertIn("Corpus (4 documents) : admis 2 · brut 1 · non-construit 1", out)
        self.assertIn("brut (1) : demo-2026", out)
        self.assertIn("non-construit (1) : demo-2027", out)
        data = json.loads(out_json)
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["statuts"]["brut"], ["demo-2026"])

    def test_resume_totaux_cause_et_json(self):
        with mock.patch.object(cli, "ROOT", self.root):
            _, out_struct = _capture(cli.main, ["resume", "demo-2026", "--controle", "totaux-tableaux", "--cause", "structure"])
            _, out_src = _capture(cli.main, ["resume", "demo-2026", "--controle", "totaux-tableaux", "--cause", "source"])
            _, out_json_all = _capture(cli.main, ["resume", "demo-2026", "--controle", "totaux-tableaux", "--json"])
            _, out_json_src = _capture(cli.main, ["resume", "--controle", "totaux-tableaux", "--cause", "source", "--json"])

        self.assertIn("p010-t100", out_struct)
        self.assertNotIn("p020-t200", out_struct)
        self.assertIn("p020-t200", out_src)
        self.assertIn("p010-t100", out_src)

        all_data = json.loads(out_json_all)
        self.assertEqual(len(all_data), 1)
        self.assertEqual(len(all_data[0]["ecarts"]), 3)
        self.assertEqual(all_data[0]["ecarts"][0]["ligne_libelle"], "Total")
        self.assertEqual(all_data[0]["ecarts"][0]["colonne_libelle"], "2025")

        src_data = json.loads(out_json_src)
        self.assertEqual([d["doc"] for d in src_data], ["demo-2026"])
        self.assertEqual(len(src_data[0]["ecarts"]), 2)
        self.assertTrue(all(e["cause"] == "source" for e in src_data[0]["ecarts"]))


class TestResumeControlePlafond(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        pages = [{"page": i, "caracteres": 1000, "manquants": 100 - i, "en_trop": 0} for i in range(1, 41)]
        verif = {
            "statut": "brut",
            "controles": [{
                "nom": "couverture-finale",
                "resultat": "avertissement",
                "detail": "40 pages",
                "mesure": {"defauts": 40, "base": 100, "seuil": 0.05},
            }],
        }
        docs = [
            _make_doc(self.root, f"demo-{2010 + k}", controles={"couverture_par_page": pages, "totaux": []}, verification=verif)
            for k in range(12)
        ]
        with open(os.path.join(self.root, "catalogue.json"), "w") as f:
            json.dump({"documents": docs}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def test_budget_global_et_max_zero(self):
        with mock.patch.object(cli, "ROOT", self.root):
            _, out_1 = _capture(cli.main, ["resume", "demo-2010", "--controle", "couverture-finale"])
            _, out_5 = _capture(cli.main, ["resume", *(f"demo-{2010 + k}" for k in range(5)), "--controle", "couverture-finale"])
            _, out_12 = _capture(cli.main, ["resume", *(f"demo-{2010 + k}" for k in range(12)), "--controle", "couverture-finale"])
            _, out_0 = _capture(cli.main, ["resume", "demo-2010", "--controle", "couverture-finale", "--max", "0"])

        self.assertEqual(sum(1 for l in out_1.splitlines() if l.startswith("  p")), 30)
        self.assertIn("… 10 de plus (--max 0 : tout)", out_1)

        # 5 docs -> max(3, 30 // 5) = 6 lignes par doc = 30 au total
        self.assertEqual(sum(1 for l in out_5.splitlines() if l.startswith("  p")), 30)
        self.assertIn("… 34 de plus (--max 0 : tout)", out_5)

        # 12 docs -> plancher de 3 lignes par doc = 36 au total
        self.assertEqual(sum(1 for l in out_12.splitlines() if l.startswith("  p")), 36)
        self.assertIn("… 37 de plus (--max 0 : tout)", out_12)

        # --max 0 -> sans limite (40 lignes)
        self.assertEqual(sum(1 for l in out_0.splitlines() if l.startswith("  p")), 40)
        self.assertNotIn("de plus", out_0)


class TestDiffCorpusPlafond(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        old_blocks = [{"id": f"p001-y{i:03d}", "type": "paragraphe", "page": 1, "texte": f"Ancien {i}"} for i in range(25)]
        new_blocks = [{"id": f"p001-y{i:03d}", "type": "paragraphe", "page": 1, "texte": f"Nouveau {i}"} for i in range(25)]
        self.entry = _make_doc(self.root, "demo-2026", blocks=new_blocks)
        ref_dir = os.path.join(self.root, ".cache", "ref", "corpus", "demo", "demo-2026")
        os.makedirs(ref_dir, exist_ok=True)
        with open(os.path.join(ref_dir, "blocs.jsonl"), "w") as f:
            for b in old_blocks:
                f.write(json.dumps(b, ensure_ascii=False) + "\n")
        with open(os.path.join(ref_dir, "tableaux.jsonl"), "w") as f:
            pass
        with open(os.path.join(self.root, "catalogue.json"), "w") as f:
            json.dump({"documents": [self.entry]}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def test_defaut_15_et_max_zero(self):
        with mock.patch.object(cli, "ROOT", self.root):
            _, out_def = _capture(cli.main, ["diff-corpus", "demo-2026"])
            _, out_all = _capture(cli.main, ["diff-corpus", "demo-2026", "--max", "0"])

        self.assertIn("demo-2026 : 25 changement(s) à relire", out_def)
        self.assertEqual(sum(1 for l in out_def.splitlines() if l.startswith("  ~ ")), 15)
        self.assertIn("… 10 de plus (--max 0 : tout)", out_def)

        self.assertIn("demo-2026 : 25 changement(s) à relire", out_all)
        self.assertEqual(sum(1 for l in out_all.splitlines() if l.startswith("  ~ ")), 25)
        self.assertNotIn("de plus", out_all)


class TestDiffCorpusBarriereEtGroupes(unittest.TestCase):
    """Sur des centaines de documents, la relecture se fait par sorte de changement, et une régression
    des contrôles (statut ou défauts mesurés) se voit sans rien relire : code 1."""

    def _doc(self, doc_id, col, verif_old, verif_new):
        old = [{"id": "p001-y010", "type": "paragraphe", "page": 1, "texte": "Crédits"}]
        new = [{"id": "p001-y010", "type": "titre", "niveau": 2, "page": 1, "texte": "Crédits"}]
        e = _make_doc(self.root, doc_id, blocks=new, col=col, verification=verif_new)
        ref = os.path.join(self.root, ".cache", "ref", "corpus", col, doc_id)
        os.makedirs(ref, exist_ok=True)
        with open(os.path.join(ref, "blocs.jsonl"), "w") as f:
            f.write("".join(json.dumps(b) + "\n" for b in old))
        open(os.path.join(ref, "tableaux.jsonl"), "w").close()
        with open(os.path.join(ref, "document.json"), "w") as f:
            json.dump({"id": doc_id, "verification": verif_old}, f)
        return e

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        tot = lambda n, statut: {"statut": statut, "controles": [
            {"nom": "totaux-tableaux", "resultat": "avertissement" if n else "ok", "mesure": {"defauts": n, "base": 100}}]}
        es = [self._doc("a-2020", "plf/a", tot(1, "admis"), tot(0, "admis")),
              self._doc("b-2020", "plf/b", tot(0, "admis"), tot(3, "brut"))]
        with open(os.path.join(self.root, "catalogue.json"), "w") as f:
            json.dump({"documents": es}, f)

    def tearDown(self):
        self.tmp.cleanup()

    def test_groupes(self):
        with mock.patch.object(cli, "ROOT", self.root):
            rc, out = _capture(cli.main, ["diff-corpus", "a-2020", "b-2020", "--groupes"])
        self.assertEqual(rc, 1)
        self.assertIn("1 × statut admis -> brut — 1 document(s), 1 collection(s)", out)
        self.assertIn("1 × totaux-tableaux — 1 document(s)", out.split("Améliorations")[1])
        # le même changement dans deux collections : un seul groupe, un exemple par collection
        self.assertIn("2 × type : paragraphe -> titre — 2 document(s), 2 collection(s)", out)
        self.assertIn("a-2020 ", out)
        self.assertIn("b-2020 ", out)
        self.assertIn("Barrière : régression(s) dans 1 document(s) : b-2020", out)

    def test_sans_regression(self):
        with mock.patch.object(cli, "ROOT", self.root):
            rc, out = _capture(cli.main, ["diff-corpus", "a-2020"])
        self.assertEqual(rc, 0)
        self.assertIn("✓ amélioration : totaux-tableaux : 1 -> 0 défaut(s)", out)
        self.assertIn("~ p001-y010 type : paragraphe -> titre", out)


class _FakePage:
    def __init__(self, n=100):
        self.rect = SimpleNamespace(width=595.0, height=842.0)
        self._n = n

    def get_text(self, mode=None):
        if mode == "dict":
            return {
                "blocks": [{
                    "lines": [
                        {"bbox": (10.0, float(i * 5), 200.0, float(i * 5 + 4)),
                         "spans": [{"text": f"ligne {i}", "size": 10.0, "font": "Times"}]}
                        for i in range(self._n)
                    ]
                }]
            }
        return "\n".join(f"pdf ligne {i}" for i in range(self._n))

    def get_drawings(self):
        items = [
            ("l", SimpleNamespace(x=10.0, y=float(i * 5)), SimpleNamespace(x=200.0, y=float(i * 5)))
            for i in range(self._n)
        ]
        return [{"items": items}]


class TestPagePlafonds(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.entry = _make_doc(self.root, "demo-2026")
        self.out_dir = os.path.join(self.root, "corpus", "demo", "demo-2026")

    def tearDown(self):
        self.tmp.cleanup()

    def _run_page(self, **kwargs):
        fake_pymupdf = SimpleNamespace(open=lambda _path: [_FakePage(100)])
        with mock.patch.dict("sys.modules", {"pymupdf": fake_pymupdf}):
            return _capture(outils.page, self.entry, self.root, self.out_dir, 1, **kwargs)

    def test_pdf_spans_filets_plafonnes_par_defaut(self):
        _, out_pdf = self._run_page(show_pdf=True)
        self.assertIn("pdf ligne 79", out_pdf)
        self.assertNotIn("pdf ligne 80", out_pdf)
        self.assertIn("… 20 lignes de plus (--y ou --complet)", out_pdf)

        _, out_pdf_full = self._run_page(show_pdf=True, full=True)
        self.assertIn("pdf ligne 99", out_pdf_full)
        self.assertNotIn("lignes de plus", out_pdf_full)

        _, out_spans = self._run_page(spans=True)
        self.assertIn("ligne 79", out_spans)
        self.assertNotIn("ligne 80", out_spans)
        self.assertIn("… 20 lignes de plus (--y ou --complet)", out_spans)

        _, out_spans_y = self._run_page(spans=True, ymin=0.0, ymax=1000.0)
        self.assertIn("ligne 99", out_spans_y)
        self.assertNotIn("lignes de plus", out_spans_y)

        _, out_filets = self._run_page(filets=True)
        self.assertIn("… 20 lignes de plus (--y ou --complet)", out_filets)

        _, out_filets_full = self._run_page(filets=True, full=True)
        self.assertNotIn("lignes de plus", out_filets_full)

    def test_pdf_page_demandee_apres_un_tableau(self):
        # Le nombre de groupes d'un tableau écrasait `n` : après un tableau sans groupe,
        # --pdf affichait doc[-1], la dernière page du PDF.
        entry = _make_doc(self.root, "demo-tab",
                          blocks=[{"id": "p002-t100", "type": "tableau", "page": 2}],
                          tables=[{"id": "p002-t100", "pages": [2], "colonnes": ["a"], "lignes": [["1"]], "rangees": []}])
        out_dir = os.path.join(self.root, "corpus", "demo", "demo-tab")
        pages = [SimpleNamespace(rect=SimpleNamespace(width=595.0, height=842.0),
                                 get_text=lambda mode=None, i=i: f"texte page {i + 1}") for i in range(3)]
        with mock.patch.dict("sys.modules", {"pymupdf": SimpleNamespace(open=lambda _path: pages)}):
            _, out = _capture(outils.page, entry, self.root, out_dir, 2, show_pdf=True)
        self.assertIn("texte page 2", out)
        self.assertNotIn("texte page 3", out)

    def test_page_multi_pages_et_plafond(self):
        blocks = [{"id": f"p{i:03d}-y010", "type": "paragraphe", "page": i, "texte": f"Texte p{i}"} for i in range(1, 16)]
        entry = _make_doc(self.root, "demo-multi", blocks=blocks)
        with open(os.path.join(self.root, "catalogue.json"), "w") as f:
            json.dump({"documents": [entry]}, f)
        with mock.patch.object(cli, "ROOT", self.root):
            _, out_range = _capture(cli.main, ["page", "demo-multi", "2-3"])
            _, out_list = _capture(cli.main, ["page", "demo-multi", "1,4"])
            _, out_cap = _capture(cli.main, ["page", "demo-multi", "1-15"])
            _, out_full = _capture(cli.main, ["page", "demo-multi", "1-15", "--complet"])
            with self.assertRaises(SystemExit) as ctx:
                _capture(cli.main, ["page", "demo-multi", "abc"])

        self.assertIn("demo-multi · page 2", out_range)
        self.assertIn("demo-multi · page 3", out_range)
        self.assertIn("demo-multi · page 1", out_list)
        self.assertIn("demo-multi · page 4", out_list)
        self.assertNotIn("demo-multi · page 2", out_list)
        self.assertIn("demo-multi · page 10", out_cap)
        self.assertNotIn("demo-multi · page 11", out_cap)
        self.assertIn("… 5 page(s) de plus (--complet)", out_cap)
        self.assertIn("demo-multi · page 15", out_full)
        self.assertIn("pages invalides", str(ctx.exception))


class TestSeriesFiltre(unittest.TestCase):
    def test_serie_filtree_ne_calcule_que_cette_serie(self):
        from lpa38 import series
        from lpa38.series import credits_budgetaires, depenses_fiscales, indicateurs_performance, recettes_fiscales

        with tempfile.TemporaryDirectory() as root:
            with mock.patch.object(depenses_fiscales, "charger", side_effect=AssertionError("df ne doit pas tourner")), \
                 mock.patch.object(indicateurs_performance, "charger", side_effect=AssertionError("ip ne doit pas tourner")), \
                 mock.patch.object(credits_budgetaires, "charger", side_effect=AssertionError("cb ne doit pas tourner")), \
                 mock.patch.object(recettes_fiscales, "charger", return_value=[]) as m_rf:
                msgs, an = series.construire_toutes(root, {}, lambda e: "", lambda e: ([], []), serie="recettes-fiscales")
            self.assertEqual((msgs, an), ([], []))
            m_rf.assert_called_once()
            with self.assertRaises(ValueError):
                series.construire_toutes(root, {}, lambda e: "", lambda e: ([], []), serie="inconnue")


class TestBuildSortieCompacte(unittest.TestCase):
    def test_grand_build_plie_brut_inchanges_et_groupe_mupdf(self):
        from lpa38 import cache, parallele, rapprochements, sortie
        from lpa38.parseur import source

        with tempfile.TemporaryDirectory() as root:
            cat = {}
            ref_lines = []
            # 12 documents : 8 admis inchangés, 3 brut inchangés, 1 admis -> brut (nouveau)
            for i in range(12):
                doc_id = f"doc-{i:02d}"
                statut = "brut" if i >= 8 else "admis"
                ref_statut = "admis" if i == 11 else statut
                controles = [] if statut == "admis" else [
                    {"nom": "pagination", "resultat": "avertissement", "detail": "1 page vide",
                     "mesure": {"defauts": 1, "base": 10}},
                    {"nom": "admission", "resultat": "avertissement", "detail": "brut : pagination"},
                ]
                e = _make_doc(root, doc_id, col="col/a", verification={"statut": statut, "controles": controles})
                cat[doc_id] = e
                ref_lines.append(json.dumps({"id": doc_id, "statut": ref_statut}))
            with open(os.path.join(root, "etat-corpus.jsonl"), "w") as f:
                f.write("\n".join(ref_lines) + "\n")

            def fake_construire(_fn, jobs, *_a, **_k):
                out = []
                for j in jobs:
                    mupdf = {"MuPDF error: library error: zlib error: invalid stored block lengths": 3} \
                        if j["id"] in ("doc-00", "doc-09") else {}
                    out.append({
                        "id": j["id"], "blocs": 1, "enregistrements": 0, "warnings": [], "mupdf": mupdf,
                        "duree": 0.1, "out": os.path.relpath(os.path.join(root, "corpus", j["collection"], j["id"]), root),
                    })
                return out

            ids = list(cat)
            with mock.patch.object(cli, "ROOT", root), \
                 mock.patch.object(cache, "a_construire", return_value=(list(cat.values()), set(), [], {})), \
                 mock.patch.object(source, "tableaux_en_cache", return_value=True), \
                 mock.patch.object(parallele, "construire", side_effect=fake_construire), \
                 mock.patch.object(rapprochements, "passe", return_value={}), \
                 mock.patch.object(sortie, "write_package"):
                _, out = _capture(cli.cmd_build, ids, cat)
                _, out_det = _capture(cli.cmd_build, ids, cat, details=True)

        # En mode compact : seul doc-11 (admis -> brut) est détaillé ; doc-08..10 (brut inchangés) sont pliés
        self.assertIn("doc-11: brut (publié : admis)", out)
        self.assertNotIn("doc-08: brut", out)
        self.assertIn("11 autre(s) document(s), statut inchangé (admis 8, brut 3)", out)
        self.assertIn("détail des brut : resume --anomalies", out)
        # Erreurs MuPDF regroupées par message avec doc-id
        self.assertIn("Erreurs MuPDF (2 document(s)) :", out)
        self.assertIn("zlib error: invalid stored block lengths : doc-00 (×3), doc-09 (×3)", out)
        # Les groupes d'agent ne citent que le nouveau brut (doc-11)
        self.assertIn("`doc-11`", out.split("Au-dessus des seuils")[1])
        self.assertNotIn("`doc-08`", out.split("Au-dessus des seuils")[1])
        # Avec --details : tout est affiché
        self.assertIn("doc-08: brut", out_det)


if __name__ == "__main__":
    unittest.main()
