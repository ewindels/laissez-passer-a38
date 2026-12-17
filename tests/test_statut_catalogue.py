"""Tests du modèle de qualité simplifié (#90) :
- 2 états internes (`admis` / `brut`), seuils recalibrés (défauts globaux uniquement) ;
- publication filtrée sur `admis` (R2, site HTML, `catalogue.json` public sans `statut`) ;
- `sommaire/racine.md` sans ligne `Statut :` ni bandeau `brut` ;
- garde-fou `non_verifie` sur les séries issues de tableaux en écart (`totaux-tableaux`, `coherence-credits`).
"""

import contextlib
import io
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from lpa38 import admission, depot, series, site
from lpa38 import vues as vues_mod
from lpa38.series import vues as series_vues

ROOT_DEPOT = pathlib.Path(__file__).resolve().parent.parent


class TestAdmissionDeuxEtats(unittest.TestCase):
    def test_deux_etats_uniquement(self):
        checks = [{"nom": "totaux-tableaux", "resultat": "ok", "detail": "ok"}]
        st, acc = admission.statut(checks, {})
        self.assertEqual(st, "admis")
        self.assertIsNone(acc)

    def test_totaux_tableaux_seuil_10_pourcent_et_min_3(self):
        c = lambda: [{"nom": "totaux-tableaux", "resultat": "avertissement", "detail": ""}]
        # 1/40 = 2.5 % -> admis (sous 10 % et < 3)
        self.assertEqual(admission.statut(c(), {"totaux-tableaux": (1, 40)})[0], "admis")
        # 2/10 = 20 % mais < 3 tableaux -> admis (minimum absolu 3)
        self.assertEqual(admission.statut(c(), {"totaux-tableaux": (2, 10)})[0], "admis")
        # 3/40 = 7.5 % < 10 % -> admis
        self.assertEqual(admission.statut(c(), {"totaux-tableaux": (3, 40)})[0], "admis")
        # 3/25 = 12 % >= 10 % et >= 3 -> brut
        self.assertEqual(admission.statut(c(), {"totaux-tableaux": (3, 25)})[0], "brut")

    def test_couverture_texte_seuil_2_pourcent(self):
        c = lambda: [{"nom": "couverture-texte", "resultat": "avertissement", "detail": ""}]
        # 1.5 % -> admis (avertissement localisé par page)
        self.assertEqual(admission.statut(c(), {"couverture-texte": (150, 10000)})[0], "admis")
        # 5 % -> brut (défaut global)
        self.assertEqual(admission.statut(c(), {"couverture-texte": (500, 10000)})[0], "brut")

    def test_surcouche_toujours_bloquante(self):
        for nom in ("corrections", "signalements"):
            checks = [{"nom": nom, "resultat": "avertissement", "detail": "à revoir"}]
            st, acc = admission.statut(checks, {})
            self.assertEqual(st, "brut")
            self.assertIn("jamais admis", acc["detail"])


class TestPublicationFiltreeSansStatut(unittest.TestCase):
    def _ecrire_doc(self, root, doc_id, collection, statut):
        out = os.path.join(root, "corpus", collection, doc_id)
        os.makedirs(out, exist_ok=True)
        meta = {
            "id": doc_id, "collection": collection, "titre": f"Doc {doc_id}", "emetteur": "État",
            "provenance": {"pages": 1, "sha256": "0" * 64, "octets": 10},
            "verification": {"statut": statut, "controles": []},
            "reutilisation": {"regime": "libre", "licence": "LO"},
            "extraction": {"parseur": "p", "version": "1", "outils": []},
        }
        with open(os.path.join(out, "document.json"), "w") as f:
            json.dump(meta, f)
        with open(os.path.join(out, "plan.json"), "w") as f:
            json.dump({"pages_tailles": {"1": [595, 842]}}, f)
        with open(os.path.join(out, "blocs.jsonl"), "w") as f:
            f.write(json.dumps({"id": "p001-y100", "page": 1, "type": "paragraphe", "texte": "OK", "bbox": [0, 0, 1, 1]}) + "\n")
        with open(os.path.join(out, "texte.octets.json"), "w") as f:
            json.dump({}, f)

    def test_exclusions_r2_et_catalogue_public_excluent_brut(self):
        with tempfile.TemporaryDirectory() as root:
            docs = [
                {"id": "doc-ok", "collection": "demo", "titre": "OK", "fichier_local": "archive/ok.pdf"},
                {"id": "doc-brut", "collection": "demo", "titre": "Brut", "fichier_local": "archive/brut.pdf"},
                {"id": "doc-absent", "collection": "demo", "titre": "Absent", "fichier_local": "archive/abs.pdf"},
            ]
            with open(os.path.join(root, "catalogue.json"), "w") as f:
                json.dump({"documents": docs}, f)
            self._ecrire_doc(root, "doc-ok", "demo", "admis")
            self._ecrire_doc(root, "doc-brut", "demo", "brut")

            cat = {d["id"]: d for d in docs}
            excl = depot.exclusions_brut(root, cat)
            self.assertIn("demo/doc-brut/**", excl)
            self.assertIn("demo/doc-absent/**", excl)
            self.assertNotIn("demo/doc-ok/**", excl)

            # build_site ne génère que les documents admis et un catalogue.json public filtré sans statut
            with contextlib.redirect_stdout(io.StringIO()):
                site.build_site(docs, root)
            self.assertTrue(os.path.exists(os.path.join(root, "dist", "site", "d", "doc-ok", "index.html")))
            self.assertFalse(os.path.exists(os.path.join(root, "dist", "site", "d", "doc-brut", "index.html")))
            with open(os.path.join(root, "dist", "site", "catalogue.json")) as f:
                pub = json.load(f)["documents"]
            self.assertEqual([d["id"] for d in pub], ["doc-ok"])
            self.assertNotIn("statut", pub[0])

            # publier passe bien les exclusions à rclone pour corpus/
            appels = []
            with mock.patch.object(depot, "_rclone", side_effect=lambda r, args: appels.append(args) or {}):
                with contextlib.redirect_stdout(io.StringIO()):
                    depot.publier(root, cat, remote="r2:test", dry_run=True)
            corpus_cmd = next(a for a in appels if "r2:test/corpus" in a)
            self.assertIn("demo/doc-brut/**", corpus_cmd)
            self.assertNotIn("demo/doc-ok/**", corpus_cmd)

            # archive/ ne se régénère pas : copie sans suppression, et --archive n'envoie qu'elle
            os.makedirs(os.path.join(root, "archive"), exist_ok=True)
            for seule in (False, True):
                appels.clear()
                with mock.patch.object(depot, "_rclone", side_effect=lambda r, args: appels.append(args) or {}):
                    with contextlib.redirect_stdout(io.StringIO()):
                        depot.publier(root, cat, remote="r2:test", dry_run=True, archive_seule=seule)
                        depot.sync(root, remote="r2:test", dry_run=True, archive_seule=seule)
                archive_cmds = [a for a in appels if any(x.endswith("archive") for x in a)]
                self.assertEqual([a[0] for a in archive_cmds], ["copy", "copy"])
                self.assertEqual(len(appels) == 2, seule)

            # catalogue_public inclut admis + cite-seulement et exclut brut/absent
            docs_cs = docs + [{"id": "etude-cs", "collection": "demo", "titre": "Étude",
                               "reutilisation": {"regime": "cite-seulement"}}]
            with open(os.path.join(root, "catalogue.json"), "w") as f:
                json.dump({"documents": docs_cs}, f)
            pub_mem = depot.catalogue_public(root)["documents"]
            self.assertEqual([d["id"] for d in pub_mem], ["doc-ok", "etude-cs"])

    def test_sommaire_sans_statut_ni_bandeau_brut(self):
        sections = [{"id": "p001-y100", "page": 1, "niveau": 1, "titre": "Intro", "octets": [0, 120]}]
        som, octets = vues_mod.sommaires("/corpus/demo/doc-ok", "Document test", sections, [])
        racine = som.encode("utf-8")[octets["racine"][0]:octets["racine"][1]].decode("utf-8")
        self.assertNotIn("Statut :", racine)
        self.assertNotIn("Avertissement", racine)
        self.assertIn("Lire une section ou un tableau :", racine)

    def test_catalogue_reel_sans_champ_statut(self):
        docs = json.loads((ROOT_DEPOT / "catalogue.json").read_text(encoding="utf-8"))["documents"]
        avec_statut = [d["id"] for d in docs if "statut" in d]
        self.assertEqual(avec_statut, [], f"Entrées avec champ statut dans catalogue.json : {avec_statut[:10]}")


class TestGardeFouSeries(unittest.TestCase):
    def test_marquer_non_verifies_et_bandeau_resume(self):
        with tempfile.TemporaryDirectory() as root:
            out = os.path.join(root, "corpus", "plf", "plf-2026-pap-test")
            os.makedirs(out)
            ctrl = {
                "totaux": [
                    {"tableau": "p010-t100", "reconnu": False},
                    {"tableau": "p011-t100", "reconnu": True},
                ],
                "coherence-credits": [
                    {"id": "p020-t200", "reconnu": False},
                ],
            }
            with open(os.path.join(out, "controles.json"), "w") as f:
                json.dump(ctrl, f)

            bad = series.ecarts_tableaux_doc(out)
            self.assertEqual(bad, {"p010-t100", "p020-t200"})

            points = [
                {"cle": "action:P100-01", "annee": 2025, "grandeur": "cp", "nature": "prevision", "reference": "lfi",
                 "valeur": 1000, "etat": "chiffre", "unite": "€", "edition": "plf-2026-pap-test", "millesime": 2026,
                 "source": "plf-2026-pap-test#p010-t100", "cellule": {"tableau": "p010-t100", "rangee": 1, "colonne": 1}},
                {"cle": "action:P100-01", "annee": 2024, "grandeur": "cp", "nature": "realisation", "reference": "execution",
                 "valeur": 900, "etat": "chiffre", "unite": "€", "edition": "plf-2026-pap-test", "millesime": 2026,
                 "source": "plf-2026-pap-test#p011-t100", "cellule": {"tableau": "p011-t100", "rangee": 1, "colonne": 1}},
            ]
            n = series.marquer_non_verifies(points, {("plf-2026-pap-test", tid) for tid in bad})
            self.assertEqual(n, 1)
            self.assertTrue(points[0].get("non_verifie"))
            self.assertNotIn("non_verifie", points[1])

            ent = {
                "cle": "action:P100-01",
                "intitule_courant": "Action test",
                "editions": {"premiere": 2024, "derniere": 2026},
            }
            md = series_vues.resume("credits-budgetaires", ent, points)
            self.assertIn("> ⚠ Données non vérifiées :", md)
            self.assertIn("`plf-2026-pap-test#p010-t100`", md)
            self.assertIn("1 000 ⚠", md)
            self.assertIn("| 900 |", md)


if __name__ == "__main__":
    unittest.main()
