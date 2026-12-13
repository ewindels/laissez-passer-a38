"""Tests du cache d'extraction PDF (étape 1) et de `write_package` hors boucle unitaire."""

import concurrent.futures
import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from unittest import mock

import pymupdf

from lpa38 import __main__ as cli, build as mod_build, cache as mod_cache, depot, structure, verification
from lpa38.parseur import modele, pipeline, titres


def _creer_pdf(path, texte="Exemple de page"):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), texte)
    doc.save(path)
    doc.close()


def _entree(doc_id="demo-2026", col="demo", profil=None):
    return {
        "id": doc_id,
        "collection": col,
        "titre": "Démo",
        "emetteur": "Test",
        "millesime": 2026,
        "fichier_local": f"archive/{doc_id}.pdf",
        "reutilisation": "Licence Ouverte 2.0",
        **({"profil": profil} if profil is not None else {}),
    }


def _faux_extraire(compteur):
    """Fausse étape 1 retournant une Cellule avec `.defaut` + `.cote_a_cote` et comptant une règle."""
    def fn(doc, entry, parser):
        compteur["n"] += 1
        pipeline.compte("regle-synthetique-etape1", 3)
        c_lbl = modele.Cellule("Total", morceaux=({"text": "Total", "bbox": [10, 10, 50, 20]},), cadre=(10, 10, 50, 20))
        c_val = modele.Cellule("100 200", morceaux=({"text": "100 200", "bbox": [60, 10, 120, 20]},), cadre=(60, 10, 120, 20))
        c_val.defaut = "deux-montants"
        c_val.cote_a_cote = True
        blocks = [{
            "id": "p001-t050",
            "page": 1,
            "type": "tableau",
            "bbox": [10, 50, 200, 120],
            "tableau": {
                "titre": "Tableau test",
                "colonnes": ["Libellé", "Montant"],
                "en_tetes": [["Libellé", "Montant"]],
                "lignes": [[c_lbl, c_val]],
                "pages": [1],
            },
        }]
        return {
            "blocks": blocks,
            "records": [],
            "warnings": [],
            "coverage": [{"page": 1, "caracteres": 10, "manquants": 0, "en_trop": 0}],
            "page_texts": {1: "Total 100 200"},
            "styles": titres.HeadingStyles(10.0, [14.0]),
            "offset": 0,
            "profil_change": entry.get("profil"),
        }
    return fn


class TestCacheExtraction(unittest.TestCase):
    def test_hit_fidelite_et_invalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "archive"))
            _creer_pdf(os.path.join(tmp, "archive", "demo-2026.pdf"))
            entry = _entree()
            appels = {"n": 0}

            with mock.patch.object(mod_build, "extraire_pdf", side_effect=_faux_extraire(appels)), \
                 mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("LPA38_SANS_CACHE", None)

                # 1. Passage froid : écrit le cache et produit la sortie complète.
                out1, _, _, _, _ = mod_build.build(entry, tmp)
                self.assertEqual(appels["n"], 1)
                sha1 = depot.dir_sha256(out1)
                cache_dir = os.path.join(tmp, ".cache", "extraction")
                pkls = [f for f in os.listdir(cache_dir) if f.endswith(".pkl")]
                self.assertEqual(len(pkls), 1)

                # 2. Passage chaud : hit du cache, sortie strictement identique (cellules .defaut/.cote_a_cote et regles).
                out2, _, _, _, _ = mod_build.build(entry, tmp)
                self.assertEqual(appels["n"], 1)
                self.assertEqual(depot.dir_sha256(out2), sha1)

                with open(os.path.join(out2, "controles.json")) as f:
                    ctrl = json.load(f)
                self.assertEqual(ctrl["regles"].get("regle-synthetique-etape1"), 3)
                with open(os.path.join(out2, "tableaux.jsonl")) as f:
                    tab = json.loads(f.readline())
                self.assertEqual(tab["defauts"], [[0, 1, "deux-montants"]])
                self.assertIsNone(tab["valeurs"][0][1])

                # 3. Option sans_cache=True : contourne le cache.
                mod_build.build(entry, tmp, sans_cache=True)
                self.assertEqual(appels["n"], 2)

                # 4. Invalidation si le profil change (et nettoyage de l'ancien pickle).
                mod_build.build(_entree(profil={"header_margin": 50}), tmp)
                self.assertEqual(appels["n"], 3)
                self.assertEqual(len([f for f in os.listdir(cache_dir) if f.endswith(".pkl")]), 1)

                # 5. Invalidation si l'empreinte du parseur change.
                with mock.patch.object(mod_cache, "empreinte_parseur", return_value="nouvelle-empreinte"):
                    mod_build.build(entry, tmp)
                self.assertEqual(appels["n"], 4)

    def test_extraction_independante_de_build(self):
        """Changer `build.py` (production, écriture) ne refait pas l'extraction : son code vit dans `parseur/`."""
        vus = []
        with mock.patch.object(mod_cache, "_hash_fichiers", side_effect=lambda fs, base: vus.extend(fs) or "x"):
            mod_cache.empreinte_parseur(None)
        noms = {os.path.relpath(f, os.path.dirname(mod_cache.__file__)) for f in vus}
        self.assertIn(os.path.join("parseur", "extraction.py"), noms)
        self.assertNotIn("build.py", noms)


class TestWritePackageBuild(unittest.TestCase):
    def test_write_package_selon_couverture_et_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            cat = {
                "demo-2025": _entree("demo-2025", "demo"),
                "demo-2026": _entree("demo-2026", "demo"),
            }
            for doc_id in cat:
                d = os.path.join(tmp, "corpus", "demo", doc_id)
                os.makedirs(d)
                with open(os.path.join(d, "document.json"), "w") as f:
                    json.dump({"verification": {"statut": "admis", "controles": []}}, f)

            def faux_build_one(entry, sans_cache=False, verifier_seul=frozenset()):
                return {"id": entry["id"], "blocs": 1, "enregistrements": 0, "warnings": [],
                        "duree": 0.01, "out": os.path.join("corpus", "demo", entry["id"])}

            with mock.patch.object(cli, "ROOT", tmp), \
                 mock.patch.object(cli, "_build_one", side_effect=faux_build_one), \
                 mock.patch.object(cli.parallele.concurrent.futures, "ProcessPoolExecutor", _PoolSync), \
                 mock.patch.object(cli.parallele.rapprochements, "passe", return_value={}), \
                 mock.patch.object(cli.parallele.sortie, "write_package") as wp:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    # Build partiel : write_package est sauté.
                    cli.cmd_build(["demo-2026"], cat)
                    self.assertEqual(wp.call_count, 0)

                    # Build partiel avec --paquet : write_package est exécuté.
                    cli.cmd_build(["demo-2026"], cat, paquet=True)
                    self.assertEqual(wp.call_count, 1)

                    # Build couvrant toute la collection : write_package est exécuté par défaut.
                    cli.cmd_build(["demo-2025", "demo-2026"], cat)
                    self.assertEqual(wp.call_count, 2)


class _PoolSync:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def submit(self, fn, *args, **kw):
        fut = concurrent.futures.Future()
        fut.set_result(fn(*args, **kw))
        return fut


class TestBuildIncremental(unittest.TestCase):
    def _setup_corpus(self, tmp):
        os.makedirs(os.path.join(tmp, "archive"))
        cat = {
            "demo-2025": _entree("demo-2025", "demo"),
            "demo-2026": _entree("demo-2026", "demo"),
            "autre-2026": _entree("autre-2026", "autre"),
        }
        cat["demo-2025"]["millesime"] = 2025
        for doc_id in cat:
            _creer_pdf(os.path.join(tmp, "archive", f"{doc_id}.pdf"), f"Texte {doc_id}")
        return cat

    def _faux_build_one(self, tmp, construits):
        def fn(entry, sans_cache=False, verifier_seul=frozenset()):
            construits.append(entry["id"])
            d = os.path.join(tmp, "corpus", entry["collection"], entry["id"])
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "document.json"), "w") as f:
                json.dump({"verification": {"statut": "admis", "controles": []}}, f)
            with open(os.path.join(d, "blocs.jsonl"), "w") as f:
                f.write('{"id":"p001-y010","page":1,"type":"paragraphe","texte":"ok","bbox":[0,0,10,10]}\n')
            with open(os.path.join(d, "controles.json"), "w") as f:
                json.dump({}, f)
            return {"id": entry["id"], "blocs": 1, "enregistrements": 0, "warnings": [],
                    "duree": 0.01, "out": os.path.join("corpus", entry["collection"], entry["id"])}
        return fn

    def test_saut_invalidation_ciblee_et_forcer(self):
        with tempfile.TemporaryDirectory() as tmp:
            cat = self._setup_corpus(tmp)
            construits = []
            ids = ["demo-2025", "demo-2026", "autre-2026"]

            with mock.patch.object(cli, "ROOT", tmp), \
                 mock.patch.object(cli, "_build_one", side_effect=self._faux_build_one(tmp, construits)), \
                 mock.patch.object(cli.parallele.concurrent.futures, "ProcessPoolExecutor", _PoolSync), \
                 mock.patch.object(cli.parallele.rapprochements, "passe", return_value={}) as rap, \
                 mock.patch.object(cli.parallele.sortie, "write_package") as wp, \
                 mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("LPA38_SANS_CACHE", None)

                # 1. Premier build : construit tout, passe + write_package sur les 2 collections.
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    cli.cmd_build(ids, cat)
                self.assertEqual(construits, ids)
                self.assertEqual(rap.call_count, 2)
                self.assertEqual(wp.call_count, 2)
                self.assertTrue(os.path.isfile(os.path.join(tmp, ".cache", "build-empreintes.json")))

                # 2. Deuxième build sans changement : tout sauté, ni passe ni write_package.
                construits.clear()
                rap.reset_mock()
                wp.reset_mock()
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    cli.cmd_build(ids, cat)
                self.assertEqual(construits, [])
                self.assertEqual(rap.call_count, 0)
                self.assertEqual(wp.call_count, 0)
                self.assertIn("3 document(s) inchangé(s) sauté(s)", buf.getvalue())

                # 3. Modification de corrections/demo-2026.jsonl : seul demo-2026 reconstruit,
                #    passe + write_package uniquement sur la collection "demo".
                os.makedirs(os.path.join(tmp, "corrections"), exist_ok=True)
                with open(os.path.join(tmp, "corrections", "demo-2026.jsonl"), "w") as f:
                    f.write('{"id": 1, "bloc": "p001-y010", "champ": "texte", "avant": "ok", "apres": "ok2"}\n')
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    cli.cmd_build(ids, cat)
                self.assertEqual(construits, ["demo-2026"])
                self.assertEqual(rap.call_count, 1)
                self.assertEqual(wp.call_count, 1)
                self.assertIn("2 document(s) inchangé(s) sauté(s)", buf.getvalue())

                # 4. Modification de signalements/autre-2026.jsonl : seul autre-2026 reconstruit.
                construits.clear()
                rap.reset_mock()
                os.makedirs(os.path.join(tmp, "signalements"), exist_ok=True)
                with open(os.path.join(tmp, "signalements", "autre-2026.jsonl"), "w") as f:
                    f.write('{"id": 1, "nature": "defaut", "constat": "test"}\n')
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.cmd_build(ids, cat)
                self.assertEqual(construits, ["autre-2026"])
                self.assertEqual(rap.call_count, 1)

                # 5. Modification de l'entrée catalogue de demo-2025 : seul demo-2025 reconstruit.
                construits.clear()
                cat["demo-2025"]["titre"] = "Démo modifié"
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.cmd_build(ids, cat)
                self.assertEqual(construits, ["demo-2025"])

                # 6. Changement d'empreinte d'un module lpa38/ : tous les docs touchés sont reconstruits.
                construits.clear()
                with mock.patch.object(mod_cache, "empreinte_code", return_value="nouveau-code"), \
                     contextlib.redirect_stdout(io.StringIO()):
                    cli.cmd_build(["demo-2025"], cat)
                self.assertEqual(construits, ["demo-2025"])

                # 7. --forcer reconstruit malgré empreinte identique.
                construits.clear()
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.cmd_build(["demo-2026", "autre-2026"], cat, forcer=True)
                self.assertEqual(construits, ["demo-2026", "autre-2026"])

                # 8. --paquet sur documents inchangés réécrit les paquets sans reconstruire.
                construits.clear()
                wp.reset_mock()
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.cmd_build(["demo-2026"], cat, paquet=True)
                self.assertEqual(construits, [])
                self.assertEqual(wp.call_count, 1)

                # 9. Sortie supprimée dans corpus/ : document reconstruit même si empreinte connue.
                construits.clear()
                os.remove(os.path.join(tmp, "corpus", "demo", "demo-2026", "blocs.jsonl"))
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.cmd_build(["demo-2026"], cat)
                self.assertEqual(construits, ["demo-2026"])



class TestVerificationSeule(unittest.TestCase):
    """Le code des contrôles ou un signalement change : seule la vérification rejoue, sur `corpus/`, sans
    repasser le parseur ni la structure, et la sortie est celle d'une construction complète."""

    def test_aiguillage(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "archive"))
            _creer_pdf(os.path.join(tmp, "archive", "demo-2026.pdf"))
            cat = {"demo-2026": _entree()}
            d = os.path.join(tmp, "corpus", "demo", "demo-2026")
            os.makedirs(d)
            for f in mod_cache.SORTIES_REQUISES:
                open(os.path.join(d, f), "w").close()
            mod_cache.enregistrer_empreintes(tmp, mod_cache.a_construire(["demo-2026"], cat, tmp)[3])
            vraie = mod_cache.empreinte_code
            controles_modifies = lambda modules, parser: vraie(modules, parser) + (
                "-modifie" if modules is mod_cache.MODULES_VERIFICATION else "")
            with mock.patch.object(mod_cache, "empreinte_code", side_effect=controles_modifies):
                jobs, seul, sautes, _ = mod_cache.a_construire(["demo-2026"], cat, tmp)
            self.assertEqual((len(jobs), seul, sautes), (1, {"demo-2026"}, []))
            os.makedirs(os.path.join(tmp, "signalements"))
            with open(os.path.join(tmp, "signalements", "demo-2026.jsonl"), "w") as f:
                f.write('{"id": 1, "nature": "defaut", "constat": "test"}\n')
            self.assertEqual(mod_cache.a_construire(["demo-2026"], cat, tmp)[1], {"demo-2026"})
            os.makedirs(os.path.join(tmp, "corrections"))
            with open(os.path.join(tmp, "corrections", "demo-2026.jsonl"), "w") as f:
                f.write('{"id": 1}\n')
            self.assertEqual(mod_cache.a_construire(["demo-2026"], cat, tmp)[1], set())

    def test_verifier_ne_repasse_pas_le_parseur(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "archive"))
            _creer_pdf(os.path.join(tmp, "archive", "demo-2026.pdf"))
            entry = _entree()
            appels = {"n": 0}
            with mock.patch.object(mod_build, "extraire_pdf", side_effect=_faux_extraire(appels)), \
                 mock.patch.object(mod_build, "structurer_tableaux", side_effect=mod_build.structurer_tableaux) as st, \
                 mock.patch.dict(os.environ, {"LPA38_SANS_CACHE": "1"}):
                out, meta, _, _, _ = mod_build.build(entry, tmp)
                sha = depot.dir_sha256(out)
                self.assertIsNotNone(meta["verification"]["statut"])
                # un signalement de plus : seule la vérification rejoue, et retrouve la sortie complète
                os.makedirs(os.path.join(tmp, "signalements"))
                with open(os.path.join(tmp, "signalements", "demo-2026.jsonl"), "w") as f:
                    f.write('{"id": 1, "nature": "defaut", "bloc": "p001-t050", "constat": "test"}\n')
                meta, _, _, _ = verification.verifier(entry, tmp)
                self.assertEqual((appels["n"], st.call_count), (1, 1))
                sha_verifie = depot.dir_sha256(out)
                mod_build.build(entry, tmp)
                self.assertEqual(depot.dir_sha256(out), sha_verifie)
                self.assertNotEqual(sha_verifie, sha)
                with open(os.path.join(out, "controles.json")) as f:
                    self.assertEqual(len(json.load(f)["signalements"]), 1)

    def test_production_sans_module_de_verification(self):
        """Les modules de la production n'importent aucun module de la vérification (sauf `build.py`, qui
        enchaîne les nœuds, et `cache.py`, qui en prend l'empreinte) : sinon un changement de contrôle
        changerait la production sans changer son empreinte."""
        pkg = os.path.dirname(mod_cache.__file__)
        noms = "|".join(m[:-3] for m in mod_cache.MODULES_VERIFICATION)
        importe = re.compile(rf"(?m)^\s*(from \.+ import .*\b({noms})\b|from \.+({noms}) import|import .*\b({noms})\b)")
        fichiers = [os.path.join(pkg, m) for m in mod_cache.MODULES_PRODUCTION if m not in ("build.py", "cache.py")]
        for p in fichiers + mod_cache._fichiers_parseur_generique(pkg):
            with open(p) as f:
                m = importe.search(f.read())
            self.assertIsNone(m, f"{os.path.relpath(p, pkg)} : {m and m.group(0).strip()}")

    def test_production_liste_ses_modules(self):
        """Un module de premier niveau qu'un module de la production importe est lui-même dans
        `MODULES_PRODUCTION` (ou dans la vérification) : sinon le changer ne change pas l'empreinte, et `build`
        saute des documents dont la sortie aurait changé (cas de `totaux_formules.py`, sorti de `totaux.py`)."""
        pkg = os.path.dirname(mod_cache.__file__)
        connus = {m[:-3] for m in mod_cache.MODULES_PRODUCTION + mod_cache.MODULES_VERIFICATION}
        premier_niveau = {fn[:-3] for fn in os.listdir(pkg) if fn.endswith(".py")}
        importe = re.compile(r"(?m)^\s*from \.(\w+) import|^\s*from \. import ([\w, ]+)")
        oublis = []
        for m in mod_cache.MODULES_PRODUCTION:
            if m in ("build.py", "cache.py"):
                continue
            with open(os.path.join(pkg, m)) as f:
                for a, b in importe.findall(f.read()):
                    noms = [a] if a else [n.strip() for n in b.split(",")]
                    oublis += [f"{m} -> {n}.py" for n in noms if n in premier_niveau and n not in connus]
        self.assertEqual(oublis, [], "Modules importés par la production, absents de MODULES_PRODUCTION")



class TestPointsMemorises(unittest.TestCase):
    def test_une_lecture_par_tableau_et_par_appel(self):
        """`milliers_points` relit tout le tableau ; pendant un appel de `totaux.calculs`, une fois suffit.
        Hors de l'appel, rien n'est gardé : un tableau corrigé ensuite est relu."""
        t = {"lignes": [["Total", "9.228.962"]], "unite": None}

        @structure.points_memorises
        def appel():
            avant = structure.milliers_points(t)
            t["lignes"][0][1] = "0.644"  # décimale : plus de milliers à points, mais déjà lu dans cet appel
            return avant, structure.milliers_points(t)

        self.assertEqual(appel(), (True, True))
        self.assertFalse(structure.milliers_points(t))


if __name__ == "__main__":
    unittest.main()
