"""Ce que la vérification du corpus refuse et qu'aucun fichier seul ne montre (docs/format.md, sections 2 et 8)."""

import pathlib
import tempfile
import unittest

from outils import format as fmt
from outils import verifier


def doc(racine, chemin, **meta):
    meta = {"titre": "T", "source": {"sha256": chemin}, **meta}
    f = racine / chemin
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(fmt.ecrire_document(meta, []))


class TestVerifier(unittest.TestCase):
    def erreurs(self, *docs):
        with tempfile.TemporaryDirectory() as d:
            racine = pathlib.Path(d)
            for chemin, meta in docs:
                doc(racine, chemin, **meta)
            avant, verifier.DOCUMENTS = verifier.DOCUMENTS, racine
            try:
                erreurs, _ = verifier.verifier()
            finally:
                verifier.DOCUMENTS = avant
        return {str(r): " | ".join(e) for r, e in erreurs.items()}

    def test_corpus_juste(self):
        self.assertEqual(
            self.erreurs(
                (
                    "plf/pap-defense/plf-2024-pap-defense.md",
                    {
                        "id": "plf-2024-pap-defense",
                        "millesime": 2024,
                        "serie": "plf-pap-defense",
                    },
                ),
                (
                    "plf/pap-defense/plf-2025-pap-defense.md",
                    {
                        "id": "plf-2025-pap-defense",
                        "millesime": 2025,
                        "serie": "plf-pap-defense",
                    },
                ),
                (
                    "cdc/2024/cdc-2024-pinel.md",
                    {"id": "cdc-2024-pinel", "millesime": 2024},
                ),
                (
                    "cdc/2024/cdc-2024-pinel-synthese.md",
                    {
                        "id": "cdc-2024-pinel-synthese",
                        "millesime": 2024,
                        "relations": [{"partie-de": "cdc-2024-pinel"}],
                    },
                ),
            ),
            {},
        )

    def test_refus(self):
        e = self.erreurs(
            ("cdc/2024/autre-nom.md", {"id": "cdc-2024-a", "millesime": 2024}),
            ("cdc/2023/cdc-2024-b.md", {"id": "cdc-2024-b", "millesime": 2024}),
            (
                "cdc/2024/cdc-2024-c.md",
                {"id": "cdc-2024-c", "millesime": 2024, "serie": "cdc-c"},
            ),
            ("cdc/rapports/cdc-2024-d.md", {"id": "cdc-2024-d", "millesime": 2024}),
            (
                "cdc/2024/cdc-2024-e.md",
                {
                    "id": "cdc-2024-e",
                    "millesime": 2024,
                    "relations": [{"remplace": "cdc-2023-e"}],
                },
            ),
            (
                "plf/x/plf-2025-x.md",
                {"id": "plf-2025-x", "millesime": 2025, "serie": "plf-x"},
            ),
            (
                "plf/x/plf-2025-x-bis.md",
                {"id": "plf-2025-x-bis", "millesime": 2025, "serie": "plf-x"},
            ),
            (
                "plf/y/plf-2025-y.md",
                {"id": "plf-2025-y", "millesime": 2025, "serie": "plf-y"},
            ),
            (
                "plf/y/plf-2026-y.md",
                {"id": "plf-2026-y", "millesime": 2026, "serie": "plf-z"},
            ),
            (
                "plf/z/plf-2025-y.md",
                {"id": "plf-2025-y", "millesime": 2025, "serie": "plf-z"},
            ),
            ("plf/plf-2025-w.md", {"id": "plf-2025-w", "millesime": 2025}),
        )
        attendu = {
            "cdc/2024/autre-nom.md": "le fichier s'appelle",
            "cdc/2023/cdc-2024-b.md": "rangé sous 2023/",
            "cdc/2024/cdc-2024-c.md": "dans le dossier de sa série",
            "cdc/rapports/cdc-2024-d.md": "dossier d'une série",
            "cdc/2024/cdc-2024-e.md": "aucun document n'a cet id",
            "plf/x/plf-2025-x.md": "deux éditions 2025",
            "plf/y/plf-2026-y.md": "mêle plusieurs séries",
            "plf/z/plf-2025-y.md": "employé aussi par",
            "plf/plf-2025-w.md": "documents/<fonds>/<série ou année>/<id>.md",
        }
        for chemin, morceau in attendu.items():
            self.assertIn(morceau, e.get(chemin, ""), chemin)
        self.assertIn("rangée dans plusieurs dossiers", e["plf/z/plf-2025-y.md"])

    def test_source_en_double(self):
        source = {"sha256": "ab"}
        e = self.erreurs(
            ("cdc/2024/cdc-2024-a.md", {"id": "cdc-2024-a", "millesime": 2024, "source": source}),
            ("cdc/2024/cdc-2024-b.md", {"id": "cdc-2024-b", "millesime": 2024, "source": source}),
            ("cdc/2024/cdc-2024-c.md", {"id": "cdc-2024-c", "millesime": 2024}),
        )
        self.assertEqual(set(e), {"cdc/2024/cdc-2024-a.md", "cdc/2024/cdc-2024-b.md"})
        self.assertIn("même source (sha256) que cdc/2024/cdc-2024-b.md", e["cdc/2024/cdc-2024-a.md"])


if __name__ == "__main__":
    unittest.main()
