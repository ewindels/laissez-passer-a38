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
        json.dump({"id": doc_id, "provenance": {"pages": 1}, "verification": verification or {"statut": "conforme", "controles": []}}, f)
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
        blocks = [
            {"id": "p001-t100", "type": "tableau", "page": 1},
            {"id": "p001-y200", "type": "paragraphe", "page": 1, "texte": "Bonjour."},
        ]
        self.entry = _make_doc(self.root, "demo-2026", blocks=blocks, tables=[table])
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


if __name__ == "__main__":
    unittest.main()
