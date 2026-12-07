import concurrent.futures
import contextlib
import io
import unittest
from unittest import mock

from lpa38 import parallele


class _Pool:
    """Pool synchrone ; le premier pool « tue » le processus du job b, comme le noyau à court de mémoire."""
    ouverts = 0

    def __init__(self, n, **k):
        self.casse = _Pool.ouverts == 0
        _Pool.ouverts += 1

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def submit(self, fn, *args):
        fut = concurrent.futures.Future()
        if self.casse and {"id": "b"} in args:
            fut.set_exception(concurrent.futures.process.BrokenProcessPool())
        else:
            fut.set_result(fn(*args))
        return fut


class TestConstruireEnParallele(unittest.TestCase):
    def test_processus_tue_le_reste_repasse_un_a_la_fois(self):
        _Pool.ouverts = 0
        appels = []
        jobs = [{"id": i} for i in "abc"]
        with mock.patch.object(parallele.concurrent.futures, "ProcessPoolExecutor", _Pool), \
             mock.patch.object(parallele, "processus_max", return_value=3), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            res = parallele.construire(lambda j: appels.append(j["id"]) or j["id"].upper(), jobs)
        self.assertEqual(res, ["A", "B", "C"])  # l'ordre des jobs, rien de perdu
        self.assertEqual(appels, ["a", "c", "b"])  # a et c ne sont pas reconstruits
        self.assertIn("mémoire épuisée pendant b", out.getvalue())
        self.assertEqual(_Pool.ouverts, 2)

    def test_pages_oubliees_apres_chaque_document(self):
        with mock.patch.object(parallele.source, "_TABLES", {}) as tables, \
             mock.patch.object(parallele.source, "_SHAPES", {}) as traits, \
             mock.patch.object(parallele.source, "_DISK", {}):
            parallele._un(lambda j: tables.update({(j, 0): []}) or traits.update({(j, 0): []}), "doc")
            self.assertEqual((tables, traits), ({}, {}))

    def test_aides_dans_la_memoire_du_document(self):
        with mock.patch.object(parallele.os, "cpu_count", return_value=12):
            self.assertEqual([parallele.aides(n) for n in (1, 2, 3, 12)], [5, 5, 4, 1])
