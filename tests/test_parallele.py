import concurrent.futures
import contextlib
import io
import unittest
from unittest import mock

from lpa38 import parallele


class _Pool:
    """Pool synchrone ; le premier pool « tue » le processus du job b pendant qu'il tourne, comme le noyau à court
    de mémoire : tout le pool casse, les jobs pas encore commencés aussi."""
    ouverts = 0
    toujours = False  # b tue son processus même seul

    def __init__(self, n, **k):
        self.casse = _Pool.ouverts == 0 or _Pool.toujours
        self.mort = False
        _Pool.ouverts += 1

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def submit(self, fn, *args, **kw):
        fut = concurrent.futures.Future()
        if self.casse and {"id": "b"} in args:
            parallele._ETATS[kw["k"]] = 1  # commencé, jamais fini
            self.mort = True
        if self.mort:
            fut.set_exception(concurrent.futures.process.BrokenProcessPool())
        else:
            fut.set_result(fn(*args, **kw))
        return fut


class _PoolSync(_Pool):
    def __init__(self, n, **k):
        self.casse = self.mort = False


class TestConstruireEnParallele(unittest.TestCase):
    def test_processus_tue_seul_le_document_en_cours_repasse_seul_a_la_fin(self):
        _Pool.ouverts, _Pool.toujours = 0, False
        appels = []
        jobs = [{"id": i} for i in "abc"]
        with mock.patch.object(parallele.concurrent.futures, "ProcessPoolExecutor", _Pool), \
             mock.patch.object(parallele, "processus_max", return_value=3), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            res = parallele.construire(lambda j: appels.append(j["id"]) or j["id"].upper(), jobs)
        self.assertEqual(res, ["A", "B", "C"])  # l'ordre des jobs, rien de perdu
        self.assertEqual(appels, ["a", "c", "b"])  # c, pas commencé, reprend avec les autres ; b, seul, à la fin
        self.assertIn("processus mort pendant b ", out.getvalue())
        self.assertEqual(_Pool.ouverts, 3)

    def test_document_qui_tue_son_processus_seul_en_echec_sans_arreter(self):
        _Pool.ouverts, _Pool.toujours = 0, True
        jobs = [{"id": i} for i in "abc"]
        with mock.patch.object(parallele.concurrent.futures, "ProcessPoolExecutor", _Pool), \
             mock.patch.object(parallele, "processus_max", return_value=3), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            res = parallele.construire(lambda j: j["id"].upper(), jobs)
        _Pool.toujours = False
        self.assertEqual(res, ["A", False, "C"])
        self.assertIn("b : échec · processus mort, seul en mémoire", err.getvalue())

    def test_pages_oubliees_apres_chaque_document(self):
        with mock.patch.object(parallele.source, "_TABLES", {}) as tables, \
             mock.patch.object(parallele.source, "_SHAPES", {}) as traits, \
             mock.patch.object(parallele.source, "_DISK", {}):
            parallele._un(lambda j: tables.update({(j, 0): []}) or traits.update({(j, 0): []}), "doc")
            self.assertEqual((tables, traits), ({}, {}))

    def test_budget_leger_quand_les_tableaux_sont_en_cache(self):
        """Tableaux PyMuPDF en cache : ni aide ni calcul de tableau, un document tient en 600 Mo au lieu de 2 Go."""
        meminfo = io.StringIO("MemTotal: 8000000 kB\nMemAvailable: 5000000 kB\n")
        with mock.patch.object(parallele.os, "cpu_count", return_value=12), \
             mock.patch("builtins.open", side_effect=lambda *a, **k: io.StringIO(meminfo.getvalue())):
            self.assertEqual(parallele.processus_max(), 2)
            self.assertEqual(parallele.processus_max(parallele.MO_DOCUMENT_EN_CACHE), 8)
        vus = []
        with mock.patch.object(parallele, "processus_max", side_effect=lambda mo: vus.append(mo) or 1), \
             mock.patch.object(parallele.concurrent.futures, "ProcessPoolExecutor", _PoolSync):
            res = parallele.construire(lambda j: j["id"], [{"id": "a"}, {"id": "b"}, {"id": "c"}], legers=[0, 2])
        # un seul document sans cache : il passe d'abord, à 2 Go ; les autres ensuite, à 600 Mo
        self.assertEqual(vus, [parallele.MO_DOCUMENT, parallele.MO_DOCUMENT_EN_CACHE])
        self.assertEqual(res, ["a", "b", "c"])

    def test_aides_dans_la_memoire_du_document(self):
        with mock.patch.object(parallele.os, "cpu_count", return_value=12):
            self.assertEqual([parallele.aides(n) for n in (1, 2, 3, 12)], [5, 5, 4, 1])
