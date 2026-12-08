"""Génération du site : une génération complète repart d'un `dist/site/` vide."""

import contextlib
import io
import os
import tempfile
import unittest

from lpa38.site import build_site


class ViderSite(unittest.TestCase):
    def test_orphelin_supprime_sauf_partiel(self):
        with tempfile.TemporaryDirectory() as root:
            with open(os.path.join(root, "catalogue.json"), "w") as f:
                f.write('{"documents": []}')
            orphelin = os.path.join(root, "dist", "site", "d", "ancien", "fichiers", "t1.csv")
            os.makedirs(os.path.dirname(orphelin))
            open(orphelin, "w").close()
            with contextlib.redirect_stdout(io.StringIO()):
                build_site([], root, partiel=True)
                self.assertTrue(os.path.exists(orphelin))  # partiel : on ne touche qu'aux documents demandés
                build_site([], root)
            self.assertFalse(os.path.exists(orphelin))
            self.assertTrue(os.path.exists(os.path.join(root, "dist", "site", "index.html")))


if __name__ == "__main__":
    unittest.main()
