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


class PageDocument(unittest.TestCase):
    """La page d'un document ne porte que l'en-tête et la liste des pages de lecture : `assets/lecteur.js`
    dessine le texte depuis le corpus. Les pages de lecture le portent en HTML. Le contrôle des liens connaît
    les blocs du lecteur et vérifie ses liens internes."""

    def test_page_legere_et_ancres_verifiees(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            out = os.path.join(root, "corpus", "demo", "doc-a")
            os.makedirs(out)
            meta = {"id": "doc-a", "collection": "demo", "titre": "Document A", "emetteur": "État",
                    "provenance": {"pages": 2, "sha256": "0" * 64, "octets": 10},
                    "verification": {"statut": "conforme", "controles": []},
                    "reutilisation": {"regime": "libre", "licence": "LO"},
                    "extraction": {"parseur": "p", "version": "1", "outils": []}}
            json.dump(meta, open(os.path.join(out, "document.json"), "w"))
            json.dump({"pages_tailles": {"1": [595, 842], "2": [842, 595]}}, open(os.path.join(out, "plan.json"), "w"))
            blocs = [{"id": "p001-y100", "page": 1, "type": "paragraphe", "texte": "Texte secret du corps", "bbox": [0, 0, 1, 1]},
                     {"id": "p002-y100", "page": 2, "type": "sommaire", "bbox": [0, 0, 1, 1],
                      "entrees": [{"niveau": 1, "texte": "A", "page": 1, "cible": "p001-y100"},
                                  {"niveau": 1, "texte": "B", "page": 9, "cible": "p009-y001"}]}]
            with open(os.path.join(out, "blocs.jsonl"), "w") as f:
                f.writelines(json.dumps(b) + "\n" for b in blocs)
            json.dump({}, open(os.path.join(out, "texte.octets.json"), "w"))
            entree = {"id": "doc-a", "collection": "demo", "titre": "Document A", "fichier_local": "archive/a.pdf"}
            json.dump({"documents": [entree]}, open(os.path.join(root, "catalogue.json"), "w"))
            with contextlib.redirect_stdout(io.StringIO()) as sortie:
                build_site([entree], root)
            page = open(os.path.join(root, "dist", "site", "d", "doc-a", "index.html")).read()
            self.assertNotIn("Texte secret du corps", page)
            self.assertIn('"taille": [595, 842], "autres": {"2": [842, 595]}', page)
            self.assertIn("assets/lecteur.js", page)
            self.assertIn('href="debut.html"', page)
            lecture = open(os.path.join(root, "dist", "site", "d", "doc-a", "debut.html")).read()
            self.assertIn("Texte secret du corps", lecture)
            # Seule l'entrée de sommaire vers un bloc absent est cassée (plus le PDF absent de l'archive).
            self.assertIn("d/doc-a/index.html -> #p009-y001", sortie.getvalue())
            self.assertNotIn("#p001-y100", sortie.getvalue())
