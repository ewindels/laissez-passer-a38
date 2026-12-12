"""Tests du statut de qualité exposé dans `catalogue.json` et `sommaire/racine.md` (#86)."""

import contextlib
import io
import json
import os
import pathlib
import socket
import tempfile
import threading
import unittest
import urllib.request
from unittest import mock

import pymupdf

from lpa38 import __main__ as cli
from lpa38 import cache, depot, markdown, outils

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATUTS_VALIDES = {"conforme", "admis", "brut"}


def _tranche(chemin, debut, fin):
    with open(chemin, "rb") as f:
        f.seek(debut)
        return f.read(fin - debut).decode("utf-8")


def _sections_exemple():
    sections = [
        {"id": "p001-y100", "page": 1, "niveau": 1, "titre": "Partie I", "octets": [100, 900]},
        {"id": "p002-y100", "page": 2, "niveau": 2, "titre": "Chapitre A", "octets": [200, 900]},
    ]
    tableaux = [
        {"id": "p002-t200", "pages": [2], "nom": "Crédits", "colonnes": ["Poste", "2026"],
         "lignes": 4, "octets": [300, 500]},
    ]
    return sections, tableaux


class TestSommaireStatut(unittest.TestCase):
    def test_entete_statut_conforme_admis_brut(self):
        sections, tableaux = _sections_exemple()
        base = "/corpus/demo/demo-2026"

        for st in ("conforme", "admis"):
            som, octets = markdown.sommaires(base, "Document test", sections, tableaux, statut=st)
            racine = som.encode("utf-8")[octets["racine"][0]:octets["racine"][1]].decode("utf-8")
            self.assertIn(f"Statut : `{st}`.", racine)
            self.assertNotIn("Avertissement", racine)

        som_brut, oct_brut = markdown.sommaires(base, "Document test", sections, tableaux, statut="brut")
        racine_brut = som_brut.encode("utf-8")[oct_brut["racine"][0]:oct_brut["racine"][1]].decode("utf-8")
        self.assertIn("Statut : `brut`.", racine_brut)
        self.assertIn("> **Avertissement :**", racine_brut)
        self.assertIn("document.json", racine_brut)

    def test_update_sommaire_statut_identique_a_generation_directe(self):
        sections, tableaux = _sections_exemple()
        base = "/corpus/demo/demo-2026"
        som_courant, _ = markdown.sommaires(base, "Document test", sections, tableaux, statut=None)
        for st in ("brut", "admis", "conforme", "brut", None):
            som_courant = markdown.update_sommaire_statut(som_courant, st)
            attendu, _ = markdown.sommaires(base, "Document test", sections, tableaux, statut=st)
            self.assertEqual(som_courant, attendu)

    def test_reecrire_entete_met_a_jour_sommaire_et_octets(self):
        sections, tableaux = _sections_exemple()
        base = "/corpus/demo/demo-2026"
        meta = {
            "id": "demo-2026", "collection": "demo", "titre": "Document test", "sous_titre": None,
            "emetteur": "État", "millesime": 2026,
            "provenance": {"url_pdf": None, "sha256": "0" * 64},
            "verification": {"statut": None},
        }
        with tempfile.TemporaryDirectory() as out:
            md, secs_md = markdown.render_markdown(
                meta, [{"id": "p001-y100", "page": 1, "type": "titre", "niveau": 1, "texte": "Partie I"}],
            )
            with open(os.path.join(out, "texte.md"), "w") as f:
                f.write(md)
            with open(os.path.join(out, "plan.json"), "w") as f:
                json.dump({"octets_md": len(md.encode("utf-8")), "sections": secs_md}, f)
            with open(os.path.join(out, "texte.octets.json"), "w") as f:
                json.dump({s["id"]: s["octets"] for s in secs_md}, f)
            som, som_oct = markdown.sommaires(base, meta["titre"], sections, tableaux, statut=None)
            with open(os.path.join(out, "sommaire.md"), "w") as f:
                f.write(som)
            with open(os.path.join(out, "sommaire.octets.json"), "w") as f:
                json.dump(som_oct, f)

            for st in ("brut", "conforme", "admis"):
                meta["verification"]["statut"] = st
                markdown.reecrire_entete(out, meta)
                attendu_som, attendu_oct = markdown.sommaires(base, meta["titre"], sections, tableaux, statut=st)
                with open(os.path.join(out, "sommaire.md")) as f:
                    self.assertEqual(f.read(), attendu_som)
                with open(os.path.join(out, "sommaire.octets.json")) as f:
                    oct_lus = json.load(f)
                self.assertEqual(oct_lus, attendu_oct)
                for k, (a, b) in oct_lus.items():
                    morceau = _tranche(os.path.join(out, "sommaire.md"), a, b)
                    self.assertTrue(morceau.startswith("# "))
                    if k == "racine":
                        self.assertIn(f"Statut : `{st}`.", morceau)
                        if st == "brut":
                            self.assertIn("> **Avertissement :**", morceau)
                        else:
                            self.assertNotIn("Avertissement", morceau)
                    else:
                        self.assertNotIn("Statut :", morceau)


class TestCatalogueStatut(unittest.TestCase):
    def _ecrire_doc(self, root, doc_id, col, statut):
        d = os.path.join(root, "corpus", col, doc_id)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "document.json"), "w") as f:
            json.dump({"id": doc_id, "collection": col, "verification": {"statut": statut, "controles": []}}, f)

    def test_maj_statuts_catalogue_depuis_dict_et_corpus(self):
        with tempfile.TemporaryDirectory() as root:
            cat = {"documents": [
                {"id": "doc-1", "collection": "demo", "titre": "Doc 1", "millesime": 2025,
                 "fichier_local": "archive/doc-1.pdf", "a_completer": []},
                {"id": "doc-2", "collection": "demo", "titre": "Doc 2", "millesime": 2026,
                 "fichier_local": "archive/doc-2.pdf", "a_completer": []},
            ]}
            cat_path = os.path.join(root, "catalogue.json")
            with open(cat_path, "w") as f:
                f.write(outils.dump_catalogue(cat))
            self._ecrire_doc(root, "doc-1", "demo", "conforme")
            self._ecrire_doc(root, "doc-2", "demo", "brut")

            # Depuis corpus/
            self.assertEqual(outils.maj_statuts_catalogue(root), 2)
            self.assertEqual(outils.maj_statuts_catalogue(root), 0)
            lus = {d["id"]: d for d in json.load(open(cat_path))["documents"]}
            self.assertEqual(lus["doc-1"]["statut"], "conforme")
            self.assertEqual(lus["doc-2"]["statut"], "brut")

            # Mise à jour ciblée depuis un dict + synchronisation en mémoire
            self.assertEqual(outils.maj_statuts_catalogue(root, {"doc-2": "admis"}, lus), 1)
            self.assertEqual(lus["doc-2"]["statut"], "admis")
            lus_disque = {d["id"]: d for d in json.load(open(cat_path))["documents"]}
            self.assertEqual(lus_disque["doc-2"]["statut"], "admis")
            self.assertEqual(lus_disque["doc-1"]["statut"], "conforme")

    def test_catalogue_ajouter_n_herite_pas_du_statut(self):
        with tempfile.TemporaryDirectory() as root:
            cat = {"documents": [
                {"id": "demo-2025", "collection": "demo", "titre": "Démo 2025", "sous_titre": "2025",
                 "millesime": 2025, "fichier_local": "archive/demo-2025.pdf", "a_completer": [],
                 "statut": "conforme"},
            ]}
            cat_path = os.path.join(root, "catalogue.json")
            with open(cat_path, "w") as f:
                f.write(outils.dump_catalogue(cat))
            with contextlib.redirect_stdout(io.StringIO()):
                outils.catalogue_ajouter(root, "demo-2026", "demo-2025")
            lus = {d["id"]: d for d in json.load(open(cat_path))["documents"]}
            self.assertNotIn("statut", lus["demo-2026"])
            self.assertEqual(lus["demo-2025"]["statut"], "conforme")

    def test_empreinte_build_ignore_statut(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "archive"))
            pdf = os.path.join(root, "archive", "demo-2026.pdf")
            doc = pymupdf.open()
            doc.new_page().insert_text((72, 72), "test")
            doc.save(pdf)
            doc.close()
            e1 = {"id": "demo-2026", "collection": "demo", "titre": "Démo", "fichier_local": "archive/demo-2026.pdf"}
            e2 = {**e1, "statut": "brut"}
            e3 = {**e1, "statut": "conforme"}
            self.assertEqual(cache.empreinte_build(e1, root), cache.empreinte_build(e2, root))
            self.assertEqual(cache.empreinte_build(e2, root), cache.empreinte_build(e3, root))

    def test_cmd_build_et_publier_maintiennent_statut_dans_catalogue(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "archive"))
            pdf = os.path.join(root, "archive", "demo-2026.pdf")
            doc = pymupdf.open()
            doc.new_page().insert_text((72, 72), "test")
            doc.save(pdf)
            doc.close()
            entree = {"id": "demo-2026", "collection": "demo", "titre": "Démo",
                      "fichier_local": "archive/demo-2026.pdf", "a_completer": []}
            cat_path = os.path.join(root, "catalogue.json")
            with open(cat_path, "w") as f:
                f.write(outils.dump_catalogue({"documents": [entree]}))

            def fake_build_one(entry, sans_cache=False, verifier_seul=frozenset()):
                self._ecrire_doc(root, entry["id"], entry["collection"], "admis")
                out = os.path.join(root, "corpus", entry["collection"], entry["id"])
                for fn in ("blocs.jsonl", "controles.json"):
                    open(os.path.join(out, fn), "w").close()
                return {"id": entry["id"], "blocs": 1, "enregistrements": 0, "warnings": [],
                        "duree": 0.0, "out": os.path.relpath(out, root)}

            cat_mem = {"demo-2026": dict(entree)}
            with mock.patch.object(cli, "ROOT", root), \
                 mock.patch.object(cli, "_build_one", side_effect=fake_build_one), \
                 mock.patch.object(cli.parallele, "construire",
                                   side_effect=lambda fn, jobs, *a, **k: [fn(j, *a) for j in jobs]), \
                 mock.patch.object(cli.rapprochements, "passe", return_value={"demo-2026": ("admis", "brut")}), \
                 mock.patch.object(cli.sortie, "write_package"), \
                 contextlib.redirect_stdout(io.StringIO()):
                # Met aussi document.json en brut comme le ferait rapprochements.passe
                def passe_brut(*a, **k):
                    self._ecrire_doc(root, "demo-2026", "demo", "brut")
                    return {"demo-2026": ("admis", "brut")}
                with mock.patch.object(cli.rapprochements, "passe", side_effect=passe_brut):
                    cli.cmd_build(["demo-2026"], cat_mem)

            lus = json.load(open(cat_path))["documents"]
            self.assertEqual(lus[0]["statut"], "brut")
            self.assertEqual(cat_mem["demo-2026"]["statut"], "brut")

            # Si document.json passe à conforme, publier --local resynchronise catalogue.json
            self._ecrire_doc(root, "demo-2026", "demo", "conforme")
            with contextlib.redirect_stdout(io.StringIO()):
                depot.publier(root, cat_mem, local_only=True)
            lus2 = json.load(open(cat_path))["documents"]
            self.assertEqual(lus2[0]["statut"], "conforme")

    def test_servir_expose_statut_catalogue_et_sommaire(self):
        sections, tableaux = _sections_exemple()
        with tempfile.TemporaryDirectory() as root:
            cat = {"documents": [
                {"id": "demo-2026", "collection": "demo", "titre": "Démo", "statut": "brut"},
            ]}
            with open(os.path.join(root, "catalogue.json"), "w") as f:
                f.write(outils.dump_catalogue(cat))
            out = os.path.join(root, "corpus", "demo", "demo-2026")
            os.makedirs(out)
            som, octets = markdown.sommaires("/corpus/demo/demo-2026", "Démo", sections, tableaux, statut="brut")
            with open(os.path.join(out, "sommaire.md"), "w") as f:
                f.write(som)
            with open(os.path.join(out, "sommaire.octets.json"), "w") as f:
                json.dump(octets, f)

            sock = socket.socket()
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            sock.close()

            serveurs = []
            import http.server
            orig_cls = http.server.ThreadingHTTPServer

            class CapturingServer(orig_cls):
                def __init__(self, *a, **kw):
                    super().__init__(*a, **kw)
                    serveurs.append(self)

            with mock.patch.object(http.server, "ThreadingHTTPServer", CapturingServer):
                def _run():
                    with contextlib.redirect_stdout(io.StringIO()):
                        depot.servir(root, "127.0.0.1", port)
                t = threading.Thread(target=_run, daemon=True)
                t.start()
                import time
                deadline = time.monotonic() + 5.0
                while not serveurs and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue(serveurs, "Le serveur HTTP n'a pas démarré")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/catalogue.json") as r:
                        data = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(data["documents"][0]["statut"], "brut")
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/corpus/demo/demo-2026/sommaire/racine.md"
                    ) as r:
                        racine = r.read().decode("utf-8")
                    self.assertIn("Statut : `brut`.", racine)
                    self.assertIn("> **Avertissement :**", racine)
                finally:
                    serveurs[0].shutdown()
                    t.join(timeout=2)


class TestCoherenceCatalogueDepot(unittest.TestCase):
    def test_catalogue_reel_statuts_valides_et_coherents(self):
        docs = json.loads((ROOT / "catalogue.json").read_text(encoding="utf-8"))["documents"]
        self.assertTrue(docs)
        manquants = [d["id"] for d in docs if d.get("statut") not in STATUTS_VALIDES]
        self.assertEqual(manquants, [], f"Entrées sans statut valide dans catalogue.json : {manquants[:10]}")

        etat_path = ROOT / "etat-corpus.jsonl"
        if etat_path.is_file():
            etat = {}
            for line in etat_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                if "id" in row and "statut" in row:
                    etat[row["id"]] = row["statut"]
            ecarts_etat = [
                (d["id"], d["statut"], etat[d["id"]])
                for d in docs if d["id"] in etat and d["statut"] != etat[d["id"]]
            ]
            self.assertEqual(ecarts_etat, [], f"Écarts catalogue.json vs etat-corpus.jsonl : {ecarts_etat[:10]}")

        ecarts_doc = []
        for d in docs:
            mp = ROOT / "corpus" / d["collection"] / d["id"] / "document.json"
            if mp.is_file():
                st = json.loads(mp.read_text(encoding="utf-8"))["verification"]["statut"]
                if st != d["statut"]:
                    ecarts_doc.append((d["id"], d["statut"], st))
        self.assertEqual(ecarts_doc, [], f"Écarts catalogue.json vs document.json : {ecarts_doc[:10]}")


if __name__ == "__main__":
    unittest.main()
