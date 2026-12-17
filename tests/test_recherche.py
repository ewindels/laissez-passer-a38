"""Tests de l'endpoint `/recherche` (normalisation, ET/OR, 3 périmètres, HTTP `lpa38 servir` et `/llms.txt`)."""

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
import urllib.parse
import urllib.request
from unittest import mock

from lpa38 import depot, markdown, recherche, site
from lpa38 import vues as vues_mod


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


def _creer_fixture(root):
    """Construit un mini-dépôt avec catalogue, séries et deux documents."""
    catalogue = {
        "documents": [
            {
                "id": "plf-2026-vm-t2",
                "collection": "plf/voies-et-moyens-t2",
                "titre": "Évaluation des voies et moyens, tome II : dépenses fiscales",
                "sous_titre": "Allègements généraux et crédits d'impôt",
                "emetteur": "gouvernement",
                "millesime": 2026,
            },
            {
                "id": "plf-2025-vm-t2",
                "collection": "plf/voies-et-moyens-t2",
                "titre": "Évaluation des voies et moyens, tome II : dépenses fiscales",
                "sous_titre": "Annexe au PLF 2025",
                "emetteur": "gouvernement",
                "millesime": 2025,
            },
            {
                "id": "plr-2024-rap-justice",
                "collection": "plr/rap-justice",
                "titre": "Rapport annuel de performances : Justice",
                "sous_titre": "Annexe au PLR 2024",
                "emetteur": "gouvernement",
                "millesime": 2024,
            },
        ]
    }
    with open(os.path.join(root, "catalogue.json"), "w", encoding="utf-8") as f:
        json.dump(catalogue, f, ensure_ascii=False)

    # Série 1 : indicateurs-performance
    s1 = os.path.join(root, "series", "indicateurs-performance")
    os.makedirs(s1)
    with open(os.path.join(s1, "serie.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "serie": "indicateurs-performance",
                "editions": [{"id": "plf-2020-pap", "millesime": 2020}, {"id": "plf-2026-pap", "millesime": 2026}],
                "cles": [
                    {
                        "cle": "ind:p157:beneficiaires-aah",
                        "intitule": "Taux de bénéficiaires de l'AAH en activité",
                    },
                    {
                        "cle": "ind:p107:taux-occupation",
                        "intitule": "Taux d'occupation des établissements pénitentiaires",
                        "anciens": ["Densité carcérale moyenne"],
                    },
                ],
            },
            f,
            ensure_ascii=False,
        )

    # Série 2 : recettes-fiscales (avec clé contenant `/` et anciens intitulés)
    s2 = os.path.join(root, "series", "recettes-fiscales")
    os.makedirs(s2)
    with open(os.path.join(s2, "serie.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "serie": "recettes-fiscales",
                "editions": [{"id": "plf-2015-vm-t1", "millesime": 2015}, {"id": "plf-2026-vm-t1", "millesime": 2026}],
                "cles": [
                    {
                        "cle": "recette:impot/allegements-generaux",
                        "intitule": "Allègements généraux de cotisations sociales",
                        "anciens": ["Réduction Fillon sur les bas salaires"],
                    },
                    {
                        "cle": "recette:accises-energies",
                        "intitule": "Accises sur les énergies nettes",
                        "anciens": ["TIPP", "TICPE nette"],
                    },
                ],
            },
            f,
            ensure_ascii=False,
        )

    # Document 1 : plf-2026-vm-t2 (statut admis, avec texte.md + texte.vues.json)
    d1 = os.path.join(root, "corpus", "plf", "voies-et-moyens-t2", "plf-2026-vm-t2")
    os.makedirs(d1)
    blocs_d1 = [
        {"id": "p001-y100", "page": 1, "type": "titre", "niveau": 1, "texte": "Présentation générale"},
        {"id": "p001-y150", "page": 1, "type": "paragraphe", "texte": "Introduction aux dépenses fiscales."},
        {"id": "p002-y100", "page": 2, "type": "titre", "niveau": 2, "texte": "Crédit d'impôt recherche"},
        {
            "id": "p002-y160",
            "page": 2,
            "type": "paragraphe",
            "texte": "Le crédit d'impôt recherche soutient les dépenses de R&D des entreprises.\nSon coût atteint 7,6 Md€ en 2026.",
        },
        {"id": "p003-y100", "page": 3, "type": "titre", "niveau": 2, "texte": "Allègements généraux"},
        {
            "id": "p003-y160",
            "page": 3,
            "type": "paragraphe",
            "texte": "Les allègements généraux concernent les bas salaires et l'emploi.",
        },
    ]
    meta_d1 = {
        "id": "plf-2026-vm-t2",
        "collection": "plf/voies-et-moyens-t2",
        "titre": "Évaluation des voies et moyens, tome II : dépenses fiscales",
        "emetteur": "gouvernement",
        "millesime": 2026,
        "provenance": {"url_pdf": "https://exemple.fr/vm-t2.pdf", "sha256": "0" * 64},
        "verification": {"statut": "admis", "controles": []},
    }
    plages_d1 = {}
    md_d1, sections_d1 = markdown.render_markdown(meta_d1, blocs_d1, plages=plages_d1)
    vues_d1 = vues_mod.vues_texte(
        "/corpus/plf/voies-et-moyens-t2/plf-2026-vm-t2", meta_d1["titre"], md_d1, sections_d1, []
    )
    with open(os.path.join(d1, "document.json"), "w", encoding="utf-8") as f:
        json.dump(meta_d1, f, ensure_ascii=False)
    with open(os.path.join(d1, "texte.md"), "w", encoding="utf-8") as f:
        f.write(md_d1)
    with open(os.path.join(d1, "texte.octets.json"), "w", encoding="utf-8") as f:
        json.dump({**{s["id"]: s["octets"] for s in sections_d1}, **plages_d1}, f, ensure_ascii=False)
    with open(os.path.join(d1, "texte.vues.json"), "w", encoding="utf-8") as f:
        json.dump(vues_d1, f, ensure_ascii=False)

    # Document 2 : plr-2024-rap-justice (statut brut, avec blocs.jsonl seul pour tester le repli)
    d2 = os.path.join(root, "corpus", "plr", "rap-justice", "plr-2024-rap-justice")
    os.makedirs(d2)
    with open(os.path.join(d2, "document.json"), "w", encoding="utf-8") as f:
        json.dump(
            {"id": "plr-2024-rap-justice", "titre": "Rapport annuel de performances : Justice", "verification": {"statut": "brut"}},
            f,
            ensure_ascii=False,
        )
    with open(os.path.join(d2, "blocs.jsonl"), "w", encoding="utf-8") as f:
        for b in [
            {"id": "p001-y020", "page": 1, "type": "entete-page", "texte": "En-tête ignoré établissement"},
            {"id": "p012-y100", "page": 12, "type": "titre", "niveau": 2, "texte": "Établissements pénitentiaires"},
            {
                "id": "p012-y180",
                "page": 12,
                "type": "paragraphe",
                "texte": "Le taux d'occupation des maisons d'arrêt dépasse 140 % en 2024.",
            },
        ]:
            f.write(json.dumps(b, ensure_ascii=False) + "\n")


class TestRechercheUnitaire(unittest.TestCase):
    def test_normalisation_accents_casse_ligatures(self):
        self.assertEqual(recherche.normaliser("Allègements généraux — Cœur d'État"), "allegements generaux — coeur d'etat")
        self.assertEqual(recherche.extraire_termes("  Allègements,  généraux !  "), ["allegements", "generaux"])

    def test_recherche_unifiee_sans_accents_et_repli_or(self):
        with tempfile.TemporaryDirectory() as root:
            _creer_fixture(root)

            # Sans accents : "allegements generaux" trouve catalogue + série en ET strict
            st, ct, body = recherche.executer_recherche(root, "q=allegements+generaux&format=json")
            self.assertEqual(st, 200)
            self.assertEqual(ct, "application/json; charset=utf-8")
            data = json.loads(body.decode("utf-8"))
            self.assertEqual(data["perimetre"], "unifie")
            self.assertFalse(data["repli_or"])
            self.assertEqual([r["id"] for r in data["catalogue"]["resultats"]], ["plf-2026-vm-t2"])
            self.assertEqual([r["cle"] for r in data["series"]["resultats"]], ["recette:impot/allegements-generaux"])
            self.assertEqual(
                data["series"]["resultats"][0]["lien"],
                "/series/recettes-fiscales/resume/recette%3Aimpot%2Fallegements-generaux.md",
            )

            # Repli OR : un terme présent + un terme absent
            st, _, body = recherche.executer_recherche(root, "q=allegements+introuvablexyz&format=json")
            self.assertEqual(st, 200)
            data_or = json.loads(body.decode("utf-8"))
            self.assertTrue(data_or["repli_or"])
            self.assertTrue(data_or["catalogue"]["repli_or"])
            self.assertEqual(data_or["catalogue"]["resultats"][0]["id"], "plf-2026-vm-t2")
            self.assertGreaterEqual(data_or["catalogue"]["resultats"][0]["score"], 0)

            # Rendu Markdown signale explicitement le repli OR
            st, ct, md_body = recherche.executer_recherche(root, "q=allegements+introuvablexyz")
            self.assertEqual(st, 200)
            self.assertEqual(ct, "text/plain; charset=utf-8")
            self.assertIn("Repli OR", md_body.decode("utf-8"))

    def test_catalogue_filtres_collection_annee(self):
        with tempfile.TemporaryDirectory() as root:
            _creer_fixture(root)

            # Filtre collection préfixe + annee sans q (listage filtré)
            st, _, body = recherche.executer_recherche(root, "collection=plf&annee=2026&format=json")
            self.assertEqual(st, 200)
            data = json.loads(body.decode("utf-8"))
            self.assertEqual(data["perimetre"], "catalogue")
            self.assertNotIn("series", data)
            self.assertEqual([r["id"] for r in data["catalogue"]["resultats"]], ["plf-2026-vm-t2"])
            self.assertNotIn("statut", data["catalogue"]["resultats"][0])

            # Recherche catalogue ne retourne ni champ ni filtre statut
            st, _, md_body = recherche.executer_recherche(root, "collection=plf&annee=2026")
            self.assertEqual(st, 200)
            self.assertNotIn("statut", md_body.decode("utf-8").lower())

    def test_series_cle_intitule_et_anciens_intitules(self):
        with tempfile.TemporaryDirectory() as root:
            _creer_fixture(root)

            # Exemple clé : serie=indicateurs-performance&q=P157
            st, _, body = recherche.executer_recherche(root, "serie=indicateurs-performance&q=P157&format=json")
            self.assertEqual(st, 200)
            data = json.loads(body.decode("utf-8"))
            self.assertEqual(data["perimetre"], "series")
            self.assertEqual(len(data["series"]["resultats"]), 1)
            r0 = data["series"]["resultats"][0]
            self.assertEqual(r0["cle"], "ind:p157:beneficiaires-aah")
            self.assertEqual(r0["editions"], "2020–2026")
            self.assertEqual(r0["lien"], "/series/indicateurs-performance/resume/ind%3Ap157%3Abeneficiaires-aah.md")

            # Recherche sur ancien intitulé ("TICPE")
            st, _, body = recherche.executer_recherche(root, "type=series&q=TICPE&format=json")
            self.assertEqual(st, 200)
            data = json.loads(body.decode("utf-8"))
            r0 = data["series"]["resultats"][0]
            self.assertEqual(r0["cle"], "recette:accises-energies")
            self.assertEqual(r0["ancien_intitule"], "TICPE nette")

            # Série inconnue -> 404
            st, _, body = recherche.executer_recherche(root, "serie=inconnue&q=test")
            self.assertEqual(st, 404)
            self.assertIn("indicateurs-performance", body.decode("utf-8"))

    def test_series_requetes_souples_et_suggestion_index_cles(self):
        with tempfile.TemporaryDirectory() as root:
            _creer_fixture(root)

            # 1. Mots vides ignorés + pluriel -> singulier ("impots sur le" + "energies") en ET strict
            st, _, body = recherche.executer_recherche(
                root, "serie=recettes-fiscales&q=accise+sur+les+energies&format=json"
            )
            self.assertEqual(st, 200)
            ser = json.loads(body.decode("utf-8"))["series"]
            self.assertFalse(ser["repli_or"])
            self.assertEqual([r["cle"] for r in ser["resultats"]], ["recette:accises-energies"])
            # Petite série (2 clés <= 500) et peu de résultats (1 <= 3) -> suggestion cles/racine.md
            self.assertEqual(ser["index_cles"], "/series/recettes-fiscales/cles/racine.md")
            self.assertEqual(ser["nb_cles"], 2)

            # Rendu Markdown inclut la suggestion cles/racine.md
            st, _, md_body = recherche.executer_recherche(root, "serie=recettes-fiscales&q=accise+sur+les+energies")
            self.assertEqual(st, 200)
            self.assertIn("/series/recettes-fiscales/cles/racine.md", md_body.decode("utf-8"))

            # 2. Pluriel en -aux ("generaux" -> "general", "sociales" -> "sociale")
            st, _, body = recherche.executer_recherche(
                root, "serie=recettes-fiscales&q=allegement+general+cotisation&format=json"
            )
            self.assertEqual(st, 200)
            ser = json.loads(body.decode("utf-8"))["series"]
            self.assertFalse(ser["repli_or"])
            self.assertEqual([r["cle"] for r in ser["resultats"]], ["recette:impot/allegements-generaux"])

            # 3. Repli par radical quand la forme exacte ne correspond pas ("penitentiaire" / "carcerales" / "occuper")
            st, _, body = recherche.executer_recherche(
                root, "serie=indicateurs-performance&q=carcerales&format=json"
            )
            self.assertEqual(st, 200)
            ser = json.loads(body.decode("utf-8"))["series"]
            self.assertEqual([r["cle"] for r in ser["resultats"]], ["ind:p107:taux-occupation"])
            self.assertEqual(ser["resultats"][0]["ancien_intitule"], "Densité carcérale moyenne")

            st, _, body = recherche.executer_recherche(
                root, "serie=indicateurs-performance&q=occupant&format=json"
            )
            self.assertEqual(st, 200)
            ser = json.loads(body.decode("utf-8"))["series"]
            self.assertTrue(ser.get("repli_radical"))
            self.assertEqual([r["cle"] for r in ser["resultats"]], ["ind:p107:taux-occupation"])

            st, _, md_rad = recherche.executer_recherche(root, "serie=indicateurs-performance&q=occupant")
            self.assertEqual(st, 200)
            self.assertIn("correspondance élargie", md_rad.decode("utf-8"))

            # 4. 0 résultat sur une série filtrée -> suggère cles/racine.md + élargissement à toutes les séries
            st, _, body = recherche.executer_recherche(root, "serie=recettes-fiscales&q=malus&format=json")
            self.assertEqual(st, 200)
            ser0 = json.loads(body.decode("utf-8"))["series"]
            self.assertEqual(ser0["total"], 0)
            self.assertEqual(ser0["index_cles"], "/series/recettes-fiscales/cles/racine.md")

            st, _, md0 = recherche.executer_recherche(root, "serie=recettes-fiscales&q=malus")
            self.assertEqual(st, 200)
            md0_txt = md0.decode("utf-8")
            self.assertIn("/series/recettes-fiscales/cles/racine.md", md0_txt)
            self.assertIn("/recherche?type=series&q=malus", md0_txt)

    def test_plein_texte_intra_document_vues_et_repli(self):
        with tempfile.TemporaryDirectory() as root:
            _creer_fixture(root)

            # Document avec texte.vues.json + texte.md
            st, _, body = recherche.executer_recherche(root, "doc=plf-2026-vm-t2&q=credit+impot+recherche&format=json")
            self.assertEqual(st, 200)
            data = json.loads(body.decode("utf-8"))
            self.assertEqual(data["perimetre"], "texte")
            tx = data["texte"]
            self.assertNotIn("statut", tx)
            self.assertNotIn("avertissement_brut", tx)
            self.assertEqual(tx["resultats"][0]["bloc_id"], "p002-y100")
            self.assertEqual(tx["resultats"][0]["page"], 2)
            self.assertIn("dépenses de R&D", tx["resultats"][0]["extrait"])
            self.assertLessEqual(len(tx["resultats"][0]["extrait"].splitlines()), 2)
            self.assertEqual(
                tx["resultats"][0]["lien"],
                "/corpus/plf/voies-et-moyens-t2/plf-2026-vm-t2/texte/p002-y100.md",
            )

            # Repli blocs.jsonl sans champ statut ni bandeau brut
            st, _, md_body = recherche.executer_recherche(root, "doc=plr-2024-rap-justice&q=maisons+arret")
            self.assertEqual(st, 200)
            md = md_body.decode("utf-8")
            self.assertNotIn("Statut :", md)
            self.assertNotIn("> **Avertissement :**", md)
            self.assertIn("`p012-y100`", md)
            self.assertIn("p. 12", md)
            self.assertIn("/corpus/plr/rap-justice/plr-2024-rap-justice/texte/p012-y100.md", md)

            # Plein texte inter-documents (sans doc=)
            st, _, body = recherche.executer_recherche(root, "type=texte&q=credit+impot&format=json")
            self.assertEqual(st, 200)
            tx_all = json.loads(body.decode("utf-8"))["texte"]
            self.assertEqual(tx_all["resultats"][0]["doc"], "plf-2026-vm-t2")
            self.assertEqual(tx_all["resultats"][0]["bloc_id"], "p002-y100")

            # Document inexistant -> 404
            st, _, _ = recherche.executer_recherche(root, "doc=introuvable&q=test")
            self.assertEqual(st, 404)

    def test_plein_texte_collection_et_prefixe_et_annee(self):
        with tempfile.TemporaryDirectory() as root:
            _creer_fixture(root)
            # Ajoute deux éditions d'une collection `plf/evaluations-prealables` où "malus" est
            # uniquement dans le corps du texte (absent des titres de sections).
            cat_path = os.path.join(root, "catalogue.json")
            with open(cat_path, encoding="utf-8") as f:
                cat = json.load(f)
            ep_docs = [
                ("plf-2021-ep", 2021, [
                    {"id": "p010-y100", "page": 10, "type": "titre", "niveau": 1, "texte": "Article 12 : fiscalité automobile"},
                    {"id": "p010-y160", "page": 10, "type": "paragraphe",
                     "texte": "Le barème du malus CO2 est durci dès 2021 pour les véhicules thermiques."},
                ]),
                ("plf-2025-ep", 2025, [
                    {"id": "p020-y100", "page": 20, "type": "titre", "niveau": 1, "texte": "Article 15 : verdissement du parc"},
                    {"id": "p020-y160", "page": 20, "type": "paragraphe",
                     "texte": "Le seuil du malus masse est abaissé à 1 500 kg en 2025."},
                    {"id": "p021-y100", "page": 21, "type": "titre", "niveau": 2, "texte": "Effets budgétaires"},
                    {"id": "p021-y160", "page": 21, "type": "paragraphe",
                     "texte": "Le rendement du malus CO2 et du malus masse progresse de 200 M€."},
                ]),
            ]
            for did, mil, blocs in ep_docs:
                cat["documents"].append({
                    "id": did, "collection": "plf/evaluations-prealables",
                    "titre": "Évaluations préalables des articles du PLF",
                    "emetteur": "gouvernement", "millesime": mil,
                })
                ddir = os.path.join(root, "corpus", "plf", "evaluations-prealables", did)
                os.makedirs(ddir)
                meta = {
                    "id": did, "collection": "plf/evaluations-prealables",
                    "titre": "Évaluations préalables des articles du PLF",
                    "emetteur": "gouvernement", "millesime": mil,
                    "provenance": {"url_pdf": f"https://exemple.fr/{did}.pdf", "sha256": "0" * 64},
                    "verification": {"statut": "admis", "controles": []},
                }
                plages = {}
                md_txt, secs = markdown.render_markdown(meta, blocs, plages=plages)
                vues = vues_mod.vues_texte(f"/corpus/plf/evaluations-prealables/{did}", meta["titre"], md_txt, secs, [])
                with open(os.path.join(ddir, "document.json"), "w", encoding="utf-8") as f:
                    json.dump(meta, f, ensure_ascii=False)
                with open(os.path.join(ddir, "texte.md"), "w", encoding="utf-8") as f:
                    f.write(md_txt)
                with open(os.path.join(ddir, "texte.vues.json"), "w", encoding="utf-8") as f:
                    json.dump(vues, f, ensure_ascii=False)
            with open(cat_path, "w", encoding="utf-8") as f:
                json.dump(cat, f, ensure_ascii=False)

            # 1. Collection exacte : trouve "malus" dans le corps des deux millésimes, groupé par doc-id
            st, _, body = recherche.executer_recherche(
                root, "q=malus&collection=plf/evaluations-prealables&type=texte&format=json"
            )
            self.assertEqual(st, 200)
            tx = json.loads(body.decode("utf-8"))["texte"]
            self.assertEqual(tx["collection"], "plf/evaluations-prealables")
            self.assertEqual(tx["docs_parcourus"], 2)
            self.assertEqual(tx["docs_total"], 2)
            self.assertEqual(tx["docs_trouves"], 2)
            self.assertFalse(tx["repli_or"])
            self.assertEqual([d["doc"] for d in tx["documents"]], ["plf-2025-ep", "plf-2021-ep"])
            self.assertEqual(tx["documents"][1]["resultats"][0]["ancre"], "plf-2021-ep#p010-y100")
            self.assertIn("malus CO2", tx["documents"][1]["resultats"][0]["extrait"])

            # Rendu Markdown groupé par doc-id avec ancres doc-id#bloc-id
            st, _, md_body = recherche.executer_recherche(
                root, "q=malus&collection=plf/evaluations-prealables&type=texte"
            )
            self.assertEqual(st, 200)
            md = md_body.decode("utf-8")
            self.assertIn("## `plf-2025-ep`", md)
            self.assertIn("## `plf-2021-ep`", md)
            self.assertIn("`plf-2021-ep#p010-y100`", md)

            # 2. Filtre &annee= combiné
            st, _, body = recherche.executer_recherche(
                root, "q=malus&collection=plf/evaluations-prealables&annee=2021&type=texte&format=json"
            )
            self.assertEqual(st, 200)
            tx_2021 = json.loads(body.decode("utf-8"))["texte"]
            self.assertEqual(tx_2021["docs_parcourus"], 1)
            self.assertEqual([d["doc"] for d in tx_2021["documents"]], ["plf-2021-ep"])

            # 3. Préfixe de collection (`collection=plf`) couvre plusieurs sous-collections
            st, _, body = recherche.executer_recherche(root, "q=malus&collection=plf&type=texte&format=json")
            self.assertEqual(st, 200)
            tx_pref = json.loads(body.decode("utf-8"))["texte"]
            self.assertEqual([d["doc"] for d in tx_pref["documents"]], ["plf-2025-ep", "plf-2021-ep"])

            # 4. ET strict exclut les documents uniquement en repli OR ; repli OR si aucun ET strict
            st, _, body = recherche.executer_recherche(
                root, "q=malus+masse&collection=plf/evaluations-prealables&type=texte&format=json"
            )
            tx_et = json.loads(body.decode("utf-8"))["texte"]
            self.assertFalse(tx_et["repli_or"])
            self.assertEqual([d["doc"] for d in tx_et["documents"]], ["plf-2025-ep"])

            st, _, body = recherche.executer_recherche(
                root, "q=malus+inexistantxyz&collection=plf/evaluations-prealables&type=texte&format=json"
            )
            tx_or = json.loads(body.decode("utf-8"))["texte"]
            self.assertTrue(tx_or["repli_or"])
            self.assertEqual(len(tx_or["documents"]), 2)

            # 5. Collection sans document -> 200, 0 résultat
            st, _, body = recherche.executer_recherche(root, "q=malus&collection=inconnue&type=texte&format=json")
            self.assertEqual(st, 200)
            tx_vide = json.loads(body.decode("utf-8"))["texte"]
            self.assertEqual(tx_vide["docs_parcourus"], 0)
            self.assertEqual(tx_vide["documents"], [])

    def test_erreurs_400(self):
        with tempfile.TemporaryDirectory() as root:
            _creer_fixture(root)
            for qs in ("", "q=+++", "type=inconnu&q=a", "format=xml&q=a", "limite=abc&q=a", "type=texte"):
                st, _, _ = recherche.executer_recherche(root, qs)
                self.assertEqual(st, 400, f"Attendu 400 pour `{qs}`")


class TestRechercheHTTP(unittest.TestCase):
    def test_servir_recherche_http_get_head_et_erreurs(self):
        with tempfile.TemporaryDirectory() as root:
            _creer_fixture(root)
            with _serveur_local(root) as base:
                # 1. Markdown par défaut
                with urllib.request.urlopen(f"{base}/recherche?q=allegements+generaux") as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(r.headers.get("Content-Type"), "text/plain; charset=utf-8")
                    md = r.read().decode("utf-8")
                self.assertIn("## Catalogue", md)
                self.assertIn("## Clés de séries", md)
                self.assertIn("plf-2026-vm-t2", md)
                self.assertIn("recette:impot/allegements-generaux", md)

                # 2. JSON + filtre serie
                with urllib.request.urlopen(f"{base}/recherche?serie=indicateurs-performance&q=P157&format=json") as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(r.headers.get("Content-Type"), "application/json; charset=utf-8")
                    data = json.loads(r.read().decode("utf-8"))
                self.assertEqual(data["series"]["resultats"][0]["cle"], "ind:p157:beneficiaires-aah")

                # 3. Plein texte intra-document puis suivi du lien direct retourné
                with urllib.request.urlopen(f"{base}/recherche?doc=plf-2026-vm-t2&q=credit+impot&format=json") as r:
                    tx = json.loads(r.read().decode("utf-8"))["texte"]
                lien = tx["resultats"][0]["lien"]
                with urllib.request.urlopen(f"{base}{lien}") as r:
                    self.assertEqual(r.status, 200)
                    vue = r.read().decode("utf-8")
                self.assertIn("Crédit d'impôt recherche", vue)

                # 3b. Plein texte filtré par collection
                with urllib.request.urlopen(
                    f"{base}/recherche?q=bas+salaires&collection=plf&type=texte&format=json"
                ) as r:
                    self.assertEqual(r.status, 200)
                    tx_col = json.loads(r.read().decode("utf-8"))["texte"]
                self.assertEqual([d["doc"] for d in tx_col["documents"]], ["plf-2026-vm-t2"])
                self.assertEqual(tx_col["documents"][0]["resultats"][0]["ancre"], "plf-2026-vm-t2#p003-y100")

                # 4. Requête HEAD
                req = urllib.request.Request(f"{base}/recherche?q=allegements+generaux", method="HEAD")
                with urllib.request.urlopen(req) as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(int(r.headers.get("Content-Length")), len(md.encode("utf-8")))

                # 5. Requête vide -> 400
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{base}/recherche")
                self.assertEqual(ctx.exception.code, 400)

    def test_llms_txt_point_entree_recherche(self):
        with tempfile.TemporaryDirectory() as root:
            dist = os.path.join(root, "dist", "site")
            os.makedirs(dist)
            site._write_llms_txt(dist, root, [{"id": "plf-2026-vm-t2", "collection": "plf/voies-et-moyens-t2"}])
            with open(os.path.join(dist, "llms.txt"), encoding="utf-8") as f:
                llms = f.read()
            self.assertIn("/recherche", llms)
            self.assertIn("GET /recherche?q=allegements+generaux", llms)
            self.assertIn("GET /recherche?serie=indicateurs-performance&q=P157", llms)
            self.assertNotIn("&statut=", llms)
            self.assertIn("&format=json", llms)
            self.assertNotIn("cles/racine.md", llms)


if __name__ == "__main__":
    unittest.main()
