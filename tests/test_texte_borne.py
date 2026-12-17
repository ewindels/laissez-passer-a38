"""Tests des vues bornées `texte/<bloc-id>.md` et du paramètre `?complet=1` (#89)."""

import contextlib
import http.server
import io
import json
import os
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

from lpa38 import depot, markdown, site, verification
from lpa38 import vues as vues_mod


def _meta(statut="admis"):
    return {
        "id": "demo-2026",
        "collection": "demo",
        "titre": "Document budgétaire 2026",
        "sous_titre": None,
        "emetteur": "État",
        "millesime": 2026,
        "provenance": {"url_pdf": None, "sha256": "0" * 64},
        "verification": {"statut": statut},
    }


def _blocs_exemple():
    """Construit un document avec :
    - une grosse section parente (> SEUIL_SECTION_BORNE) avec chapeau et 2 sous-sections ;
    - une petite section parente (<= SEUIL_SECTION_BORNE) avec 1 sous-section ;
    - une grosse section feuille (> SEUIL_SECTION_BORNE) sans sous-section ;
    - un tableau dans une sous-section."""
    long_p1 = "Analyse détaillée des crédits du programme 107. " * 130  # ~6.2 Ko
    long_p2 = "Indicateurs de performance et résultats constatés. " * 130  # ~6.5 Ko
    long_feuille = "Annexe méthodologique complète sans sous-section. " * 200  # ~10 Ko
    return [
        {"id": "p001-y100", "page": 1, "type": "titre", "niveau": 1, "texte": "Partie I — Crédits"},
        {"id": "p001-y150", "page": 1, "type": "paragraphe",
         "texte": "Chapeau introductif de la partie I avant les chapitres."},
        {"id": "p002-y100", "page": 2, "type": "titre", "niveau": 2, "texte": "Chapitre A — Programme 107"},
        {"id": "p002-y150", "page": 2, "type": "paragraphe", "texte": long_p1},
        {"id": "p002-t300", "page": 2, "type": "tableau",
         "tableau": {"titre": "Crédits par titre", "colonnes": ["Titre", "2026"],
                     "lignes": [["Titre 2", "100"], ["Total", "100"]], "nom": "Crédits par titre"}},
        {"id": "p004-y100", "page": 4, "type": "titre", "niveau": 2, "texte": "Chapitre B — Indicateurs"},
        {"id": "p004-y150", "page": 4, "type": "paragraphe", "texte": long_p2},
        {"id": "p006-y100", "page": 6, "type": "titre", "niveau": 1, "texte": "Partie II — Synthèse"},
        {"id": "p006-y150", "page": 6, "type": "paragraphe", "texte": "Texte court de la partie II."},
        {"id": "p006-y200", "page": 6, "type": "titre", "niveau": 2, "texte": "Sous-partie courte"},
        {"id": "p006-y250", "page": 6, "type": "paragraphe", "texte": "Un seul paragraphe bref."},
        {"id": "p007-y100", "page": 7, "type": "titre", "niveau": 1, "texte": "Partie III — Annexe feuille"},
        {"id": "p007-y150", "page": 7, "type": "paragraphe", "texte": long_feuille},
    ]


def _construire_vues(statut="admis"):
    meta = _meta(statut=statut)
    blocks = _blocs_exemple()
    plages = {}
    md, sections = markdown.render_markdown(meta, blocks, plages=plages)
    tableaux = [
        {"id": "p002-t300", "pages": [2], "nom": "Crédits par titre",
         "colonnes": ["Titre", "2026"], "lignes": 2, "octets": plages["p002-t300"]}
    ]
    base = f"/corpus/{meta['collection']}/{meta['id']}"
    vues = vues_mod.vues_texte(base, meta["titre"], md, sections, tableaux)
    return meta, blocks, md, sections, plages, vues


def _lire_vue(vues, md, bloc_id, complet=False):
    debut, fin = vues_mod.plage_vue_texte(vues, bloc_id, complet=complet)
    corps = md.encode("utf-8")[debut:fin].decode("utf-8")
    return vues_mod.rendre_vue_texte(vues, bloc_id, corps, complet=complet)


@contextlib.contextmanager
def _serveur_local(root):
    """Lance `depot.servir` sur un port libre avec timeout de démarrage et arrêt propre."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    serveurs = []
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
        deadline = time.monotonic() + 5.0
        while not serveurs and time.monotonic() < deadline:
            time.sleep(0.01)
        if not serveurs:
            raise TimeoutError("Le serveur HTTP `lpa38 servir` n'a pas démarré à temps")
        try:
            yield f"http://127.0.0.1:{port}"
        finally:
            serveurs[0].shutdown()
            t.join(timeout=2)


class TestVueTexteBorne(unittest.TestCase):
    def test_entete_minimal_sans_statut_ni_bandeau_brut(self):
        _, _, md, _, _, vues = _construire_vues()
        self.assertNotIn("statut", vues)
        rendu = _lire_vue(vues, md, "p002-y100")
        self.assertTrue(rendu.startswith("# Chapitre A — Programme 107\n"))
        self.assertIn("Page : p. 2\n", rendu)
        self.assertNotIn("Statut :", rendu)
        self.assertIn("Fil d'Ariane : Document budgétaire 2026 › Partie I — Crédits", rendu)
        self.assertNotIn("Avertissement", rendu)

    def test_avertissements_localises_tableaux_et_pages(self):
        meta, blocks, md, sections, plages, vues = _construire_vues()
        tot_ecarts = [
            {"tableau": "p002-t300", "ligne": 1, "colonne": 1, "total": "100", "somme": 95.0, "reconnu": False}
        ]
        coverage = [
            {"page": 1, "caracteres": 1000, "manquants": 0},
            {"page": 2, "caracteres": 1000, "manquants": 35},  # 3.5 % > 2 % -> page incomplète
        ]
        par_tab, par_page = verification.avertissements_localises(blocks, coverage, tot_ecarts, ["p002-t300"])
        markdown.attacher_avertissements_vues(vues, blocks, par_tab, par_page)

        # Le tableau porte ses bandeaux totaux + en-tête + page incomplète
        tab = _lire_vue(vues, md, "p002-t300")
        self.assertIn("> ⚠ Tableau p002-t300 : écart de total détecté (ligne 1 col. 1 : 100 imprimé, 95 calculé) — vérifier sur le PDF source (p. 2).", tab)
        self.assertIn("> ⚠ Tableau p002-t300 : en-tête probablement lu dans une rangée de données — vérifier sur le PDF source (p. 2).", tab)
        self.assertIn("> ⚠ Page 2 : 35 caractère(s) manquant(s) par rapport au PDF source.", tab)

        # La section englobante porte aussi les bandeaux localisés
        sec = _lire_vue(vues, md, "p002-y100")
        self.assertIn("> ⚠ Tableau p002-t300 : écart de total détecté", sec)
        self.assertIn("> ⚠ Page 2 : 35 caractère(s) manquant(s)", sec)

        # Une section sans défaut ne porte aucun bandeau ⚠
        propre = _lire_vue(vues, md, "p006-y100")
        self.assertNotIn("⚠", propre)

    def test_section_feuille_et_petite_parente_renvoient_texte_complet(self):
        _, _, md, _, _, vues = _construire_vues()

        # Petite section parente (<= seuil) : pas bornée, contient sa sous-section
        self.assertFalse(vues_mod.est_bornee(vues, "p006-y100"))
        petite = _lire_vue(vues, md, "p006-y100")
        self.assertIn("# Partie II — Synthèse", petite)
        self.assertIn("Texte court de la partie II.", petite)
        self.assertIn("Sous-partie courte", petite)
        self.assertIn("Un seul paragraphe bref.", petite)
        self.assertNotIn("## Sous-sections", petite)
        self.assertNotIn("?complet=1", petite)

        # Grosse section feuille (> seuil, sans sous-sections) : pas bornée, texte complet
        b_feuille = vues["blocs"]["p007-y100"]
        self.assertGreater(b_feuille["octets"][1] - b_feuille["octets"][0], vues_mod.SEUIL_SECTION_BORNE)
        self.assertFalse(vues_mod.est_bornee(vues, "p007-y100"))
        feuille = _lire_vue(vues, md, "p007-y100")
        self.assertIn("# Partie III — Annexe feuille", feuille)
        self.assertIn("Annexe méthodologique complète sans sous-section.", feuille)
        self.assertNotIn("## Sous-sections", feuille)

    def test_grosse_section_parente_bornee_par_defaut_et_complet(self):
        _, _, md, _, _, vues = _construire_vues()
        b_parent = vues["blocs"]["p001-y100"]
        self.assertGreater(b_parent["octets"][1] - b_parent["octets"][0], vues_mod.SEUIL_SECTION_BORNE)
        self.assertTrue(vues_mod.est_bornee(vues, "p001-y100"))

        bornee = _lire_vue(vues, md, "p001-y100", complet=False)
        self.assertIn("# Partie I — Crédits", bornee)
        self.assertIn("Page : p. 1\n", bornee)
        self.assertNotIn("Statut :", bornee)
        self.assertIn("Fil d'Ariane : Document budgétaire 2026", bornee)
        # Chapeau présent, corps des sous-sections absent
        self.assertIn("Chapeau introductif de la partie I avant les chapitres.", bornee)
        self.assertNotIn("Analyse détaillée des crédits du programme 107.", bornee)
        self.assertNotIn("Indicateurs de performance et résultats constatés.", bornee)
        self.assertNotIn("<!-- page 2 -->", bornee)
        # Liste compacte des sous-sections avec id, page, taille et lien direct
        self.assertIn("## Sous-sections", bornee)
        self.assertIn("Chapitre A — Programme 107 · `p002-y100` · p. 2 ·", bornee)
        self.assertIn("`/corpus/demo/demo-2026/texte/p002-y100.md`", bornee)
        self.assertIn("Chapitre B — Indicateurs · `p004-y100` · p. 4 ·", bornee)
        self.assertIn("`/corpus/demo/demo-2026/texte/p004-y100.md`", bornee)
        self.assertIn("`/corpus/demo/demo-2026/texte/p001-y100.md?complet=1`", bornee)
        self.assertLess(len(bornee.encode("utf-8")), vues_mod.SEUIL_SECTION_BORNE)

        # Avec complet=True : texte complet + en-tête, sans section bornée
        self.assertFalse(vues_mod.est_bornee(vues, "p001-y100", complet=True))
        complet = _lire_vue(vues, md, "p001-y100", complet=True)
        self.assertIn("# Partie I — Crédits", complet)
        self.assertIn("Chapeau introductif de la partie I avant les chapitres.", complet)
        self.assertIn("Analyse détaillée des crédits du programme 107.", complet)
        self.assertIn("Indicateurs de performance et résultats constatés.", complet)
        self.assertNotIn("## Sous-sections", complet)

    def test_tableau_recoit_entete_minimal(self):
        _, _, md, _, _, vues = _construire_vues()
        tab = _lire_vue(vues, md, "p002-t300")
        self.assertTrue(tab.startswith("# Crédits par titre\n"))
        self.assertIn("Page : p. 2\n", tab)
        self.assertNotIn("Statut :", tab)
        self.assertIn("Fil d'Ariane : Document budgétaire 2026 › Partie I — Crédits › Chapitre A — Programme 107", tab)
        self.assertIn("| Titre | 2026 |", tab)

    def test_reecrire_entete_met_a_jour_avertissements_vues_json(self):
        meta, blocks, md, sections, plages, vues = _construire_vues(statut=None)
        with tempfile.TemporaryDirectory() as out:
            with open(os.path.join(out, "texte.md"), "w") as f:
                f.write(md)
            with open(os.path.join(out, "plan.json"), "w") as f:
                json.dump({"octets_md": len(md.encode("utf-8")), "sections": sections}, f)
            with open(os.path.join(out, "texte.octets.json"), "w") as f:
                json.dump({**{s["id"]: s["octets"] for s in sections}, **plages}, f)
            with open(os.path.join(out, "texte.vues.json"), "w") as f:
                json.dump(vues, f, ensure_ascii=False)

            meta["verification"]["statut"] = "admis"
            par_tab = {"p002-t300": ["⚠ Tableau p002-t300 : écart de total détecté — vérifier sur le PDF source (p. 2)."]}
            markdown.reecrire_entete(out, meta, avertissements=(blocks, par_tab, {}))
            with open(os.path.join(out, "texte.md")) as f:
                md_maj = f.read()
            with open(os.path.join(out, "texte.vues.json")) as f:
                vues_maj = json.load(f)
            self.assertNotIn("statut", vues_maj)
            tab = _lire_vue(vues_maj, md_maj, "p002-t300")
            self.assertIn("> ⚠ Tableau p002-t300 : écart de total détecté", tab)
            bornee = _lire_vue(vues_maj, md_maj, "p001-y100", complet=False)
            self.assertIn("Chapeau introductif de la partie I avant les chapitres.", bornee)


class TestServirTexteBorne(unittest.TestCase):
    def test_servir_texte_borne_et_complet_via_http(self):
        _, blocks, md, sections, plages, vues = _construire_vues()
        par_tab = {"p002-t300": ["⚠ Tableau p002-t300 : écart de total détecté (ligne 1 col. 1) — vérifier sur le PDF source (p. 2)."]}
        markdown.attacher_avertissements_vues(vues, blocks, par_tab, {})
        with tempfile.TemporaryDirectory() as root:
            out = os.path.join(root, "corpus", "demo", "demo-2026")
            os.makedirs(out)
            with open(os.path.join(out, "texte.md"), "w") as f:
                f.write(md)
            with open(os.path.join(out, "texte.octets.json"), "w") as f:
                json.dump({**{s["id"]: s["octets"] for s in sections}, **plages}, f)
            with open(os.path.join(out, "texte.vues.json"), "w") as f:
                json.dump(vues, f, ensure_ascii=False)

            with _serveur_local(root) as url_base:
                # 1. Par défaut : vue bornée avec en-tête, avertissement localisé, chapeau et sous-sections
                with urllib.request.urlopen(f"{url_base}/corpus/demo/demo-2026/texte/p001-y100.md") as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(r.headers.get("Content-Type"), "text/plain; charset=utf-8")
                    bornee = r.read().decode("utf-8")
                self.assertIn("# Partie I — Crédits", bornee)
                self.assertNotIn("Statut :", bornee)
                self.assertIn("> ⚠ Tableau p002-t300 : écart de total détecté", bornee)
                self.assertIn("Chapeau introductif de la partie I avant les chapitres.", bornee)
                self.assertIn("## Sous-sections", bornee)
                self.assertIn("`/corpus/demo/demo-2026/texte/p002-y100.md`", bornee)
                self.assertNotIn("Analyse détaillée des crédits du programme 107.", bornee)

                # 2. Avec ?complet=1 : texte complet avec en-tête
                with urllib.request.urlopen(f"{url_base}/corpus/demo/demo-2026/texte/p001-y100.md?complet=1") as r:
                    self.assertEqual(r.status, 200)
                    complet = r.read().decode("utf-8")
                self.assertIn("# Partie I — Crédits", complet)
                self.assertNotIn("Statut :", complet)
                self.assertIn("Analyse détaillée des crédits du programme 107.", complet)
                self.assertIn("Indicateurs de performance et résultats constatés.", complet)
                self.assertNotIn("## Sous-sections", complet)
                self.assertGreater(len(complet.encode("utf-8")), len(bornee.encode("utf-8")))

                # 3. Sous-section directe : texte complet + fil d'Ariane parent
                with urllib.request.urlopen(f"{url_base}/corpus/demo/demo-2026/texte/p002-y100.md") as r:
                    sous = r.read().decode("utf-8")
                self.assertIn("Fil d'Ariane : Document budgétaire 2026 › Partie I — Crédits", sous)
                self.assertIn("Analyse détaillée des crédits du programme 107.", sous)

                # 4. Requête HEAD sur vue bornée
                req = urllib.request.Request(f"{url_base}/corpus/demo/demo-2026/texte/p001-y100.md", method="HEAD")
                with urllib.request.urlopen(req) as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(int(r.headers.get("Content-Length")), len(bornee.encode("utf-8")))

    def test_llms_txt_documente_texte_borne_et_complet(self):
        with tempfile.TemporaryDirectory() as root:
            dist = os.path.join(root, "dist", "site")
            os.makedirs(dist)
            site._write_llms_txt(dist, root, [{"id": "demo-2026", "collection": "demo"}])
            with open(os.path.join(dist, "llms.txt")) as f:
                llms = f.read()
            self.assertIn("?complet=1", llms)
            self.assertIn("texte.vues.json", llms)
            self.assertIn("fil d'Ariane", llms)
            self.assertIn("⚠", llms)
            self.assertNotIn("`brut`", llms)
            self.assertNotIn("`conforme`", llms)


class TestResolutionBlocsFeuilles(unittest.TestCase):
    """Résolution des blocs feuilles et sections feuilles sur `/texte/<id>.md` et `/sommaire/<id>.md` (#105)."""

    def _preparer_doc(self, root):
        meta = _meta()
        blocks = [
            {"id": "p001-y050", "page": 1, "type": "paragraphe", "texte": "Note liminaire avant le premier titre."},
        ]
        for b in _blocs_exemple():
            blocks.append(b)
            if b["id"] == "p004-y150":
                blocks.append(
                    {"id": "p004-y200", "page": 4, "type": "champs",
                     "champs": [{"libelle": "Référence", "valeur": "CGI art. 787 B"}]}
                )
        plages = {}
        md, sections = markdown.render_markdown(meta, blocks, plages=plages)
        tableaux = [
            {"id": "p002-t300", "pages": [2], "nom": "Crédits par titre",
             "colonnes": ["Titre", "2026"], "lignes": 2, "octets": plages["p002-t300"]}
        ]
        base = f"/corpus/{meta['collection']}/{meta['id']}"
        vues = vues_mod.vues_texte(base, meta["titre"], md, sections, tableaux)
        som, som_octets = vues_mod.sommaires(base, meta["titre"], sections, tableaux)
        out = os.path.join(root, "corpus", "demo", "demo-2026")
        os.makedirs(out)
        with open(os.path.join(out, "blocs.jsonl"), "w") as f:
            for b in blocks:
                f.write(json.dumps(b, ensure_ascii=False) + "\n")
        with open(os.path.join(out, "texte.md"), "w") as f:
            f.write(md)
        with open(os.path.join(out, "texte.octets.json"), "w") as f:
            json.dump({**{s["id"]: s["octets"] for s in sections}, **plages}, f)
        with open(os.path.join(out, "texte.vues.json"), "w") as f:
            json.dump(vues, f, ensure_ascii=False)
        with open(os.path.join(out, "sommaire.md"), "w") as f:
            f.write(som)
        with open(os.path.join(out, "sommaire.octets.json"), "w") as f:
            json.dump(som_octets, f)
        return base

    def test_texte_et_sommaire_blocs_feuilles_via_http(self):
        with tempfile.TemporaryDirectory() as root:
            base = self._preparer_doc(root)
            with _serveur_local(root) as url_base:
                # 1. Bloc champs feuille dans une sous-section -> résolu vers la section parente
                with urllib.request.urlopen(f"{url_base}{base}/texte/p004-y200.md") as r:
                    self.assertEqual(r.status, 200)
                    fiche = r.read().decode("utf-8")
                self.assertTrue(fiche.startswith("# Chapitre B — Indicateurs\n"))
                self.assertIn("Fil d'Ariane : Document budgétaire 2026 › Partie I — Crédits", fiche)
                self.assertIn(
                    f"Ancre demandée : `p004-y200` (bloc `champs`, p. 4) → section `p004-y100` (`{base}/texte/p004-y100.md`)",
                    fiche,
                )
                self.assertIn("CGI art. 787 B", fiche)

                # 2. Bloc paragraphe dans le chapeau d'une grosse section parente -> vue bornée + ?complet=1
                with urllib.request.urlopen(f"{url_base}{base}/texte/p001-y150.md") as r:
                    bornee = r.read().decode("utf-8")
                self.assertIn("# Partie I — Crédits", bornee)
                self.assertIn("Ancre demandée : `p001-y150` (bloc `paragraphe`, p. 1) → section `p001-y100`", bornee)
                self.assertIn("Chapeau introductif de la partie I avant les chapitres.", bornee)
                self.assertIn("## Sous-sections", bornee)
                with urllib.request.urlopen(f"{url_base}{base}/texte/p001-y150.md?complet=1") as r:
                    complet = r.read().decode("utf-8")
                self.assertIn("Analyse détaillée des crédits du programme 107.", complet)
                self.assertNotIn("## Sous-sections", complet)

                # 3. Bloc feuille avant le premier titre -> vue d'introduction
                with urllib.request.urlopen(f"{url_base}{base}/texte/p001-y050.md") as r:
                    intro = r.read().decode("utf-8")
                self.assertIn("# Document budgétaire 2026", intro)
                self.assertIn("Ancre demandée : `p001-y050` (bloc `paragraphe`, p. 1)", intro)
                self.assertIn("Note liminaire avant le premier titre.", intro)

                # 4. Sommaire d'une section feuille (sans sous-section ni tableau) -> sommaire parent
                with urllib.request.urlopen(f"{url_base}{base}/sommaire/p004-y100.md") as r:
                    self.assertEqual(r.status, 200)
                    som_feuille = r.read().decode("utf-8")
                self.assertTrue(som_feuille.startswith("# Partie I — Crédits\n"))
                self.assertIn(
                    f"_Ancre demandée : `p004-y100` (section sans sous-section ni tableau, p. 4) "
                    f"→ sommaire parent `p001-y100` (`{base}/sommaire/p001-y100.md`). Texte : `{base}/texte/p004-y100.md`._",
                    som_feuille,
                )
                self.assertIn("Chapitre B — Indicateurs", som_feuille)

                # 5. Sommaire d'une section feuille de niveau 1 -> racine
                with urllib.request.urlopen(f"{url_base}{base}/sommaire/p007-y100.md") as r:
                    som_niv1 = r.read().decode("utf-8")
                self.assertTrue(som_niv1.startswith("# Document budgétaire 2026\n"))
                self.assertIn("→ sommaire parent `racine`", som_niv1)

                # 6. Sommaire d'un tableau -> section contenant le tableau
                with urllib.request.urlopen(f"{url_base}{base}/sommaire/p002-t300.md") as r:
                    som_tab = r.read().decode("utf-8")
                self.assertTrue(som_tab.startswith("# Chapitre A — Programme 107\n"))
                self.assertIn("`p002-t300` (tableau, p. 2) → sommaire parent `p002-y100`", som_tab)

                # 7. Sommaire d'un bloc feuille dans une section feuille -> remonte au sommaire parent
                with urllib.request.urlopen(f"{url_base}{base}/sommaire/p004-y200.md") as r:
                    som_bloc = r.read().decode("utf-8")
                self.assertTrue(som_bloc.startswith("# Partie I — Crédits\n"))
                self.assertIn("`p004-y200` (bloc `champs`, p. 4) → sommaire parent `p001-y100`", som_bloc)

                # 8. Requête HEAD sur une ancre résolue
                req = urllib.request.Request(f"{url_base}{base}/sommaire/p004-y100.md", method="HEAD")
                with urllib.request.urlopen(req) as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(int(r.headers.get("Content-Length")), len(som_feuille.encode("utf-8")))

                # 9. Identifiant inexistant -> 404 sur /texte et /sommaire
                for chemin in (f"{base}/texte/p999-y999.md", f"{base}/sommaire/p999-y999.md"):
                    with self.assertRaises(urllib.error.HTTPError) as ctx:
                        urllib.request.urlopen(f"{url_base}{chemin}")
                    self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
