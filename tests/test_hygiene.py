"""Garde-fous d'hygiène du dépôt : fichiers vides, anciens identifiants, carte du parseur et AGENTS.md."""

import ast
import os
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _defined_symbols(py_path):
    """Tous les noms de fonctions, classes, méthodes et constantes de haut niveau définis ou importés."""
    tree = ast.parse(py_path.read_text(encoding="utf-8"), str(py_path))
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, ast.ClassDef):
            names.add(node.name)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    names.add(item.name)
                    names.add(f"{node.name}.{item.name}")
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    names.add(t.id)
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                names.add(alias.asname or alias.name)
    return names


class TestHygieneDepot(unittest.TestCase):
    def test_aucun_jsonl_vide(self):
        vides = []
        for dossier in ("corrections", "signalements"):
            p = ROOT / dossier
            if not p.is_dir():
                continue
            for f in sorted(p.rglob("*.jsonl")):
                if f.stat().st_size == 0:
                    vides.append(str(f.relative_to(ROOT)))
        self.assertEqual(vides, [], f"Fichiers .jsonl vides : {vides}")

    def test_aucun_ancien_identifiant_dans_la_doc(self):
        legacy = re.compile(r"\bp\d{3}-(?:b\d+|t\d)\b")
        hits = []
        for rel in ("docs/format.md", "docs/collections.md", "README.md"):
            txt = (ROOT / rel).read_text(encoding="utf-8")
            for n, line in enumerate(txt.splitlines(), 1):
                for m in legacy.finditer(line):
                    hits.append(f"{rel}:{n}: {m.group(0)}")
        self.assertEqual(hits, [], f"Anciens identifiants trouvés : {hits}")

    def test_docs_parseur_fichiers_et_symboles_existent(self):
        txt = (ROOT / "docs/parseur.md").read_text(encoding="utf-8")

        def resolve_mod(ref):
            if ref.startswith("lpa38/"):
                p = ROOT / ref
                return p if p.is_file() else None
            if "/" in ref:
                p = ROOT / "lpa38" / ref
                return p if p.is_file() else None
            for base in ("lpa38", "lpa38/parseur", "lpa38/parseur/passes"):
                p = ROOT / base / ref
                if p.is_file():
                    return p
            return None

        # 1. Chaque chemin `.py` cité existe dans `lpa38/`.
        py_refs = sorted(set(re.findall(r"`((?:lpa38/)?[a-zA-Z0-9_/]+\.py)`", txt)))
        self.assertTrue(py_refs)
        manquants = [ref for ref in py_refs if resolve_mod(ref) is None]
        self.assertEqual(manquants, [], f"Fichiers introuvables dans docs/parseur.md : {manquants}")

        # 2. Symboles explicitement rattachés à un module dans `docs/parseur.md` :
        #    forme `` `symbole` (`fichier.py`) `` ou lignes de tableau `| … | `f1`, `f2` | `fichier.py` |`.
        manquants_sym = []
        for sym, mod in re.findall(r"`([A-Za-z_][A-Za-z0-9_.]*)`\s*\(`([a-zA-Z0-9_/]+\.py)`\)", txt):
            p = resolve_mod(mod)
            if p is None or sym not in _defined_symbols(p):
                manquants_sym.append(f"{mod}:{sym}")

        for line in txt.splitlines():
            if not line.startswith("|"):
                continue
            cols = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cols) != 3:
                continue
            mods = re.findall(r"`([a-zA-Z0-9_/]+\.py)`", cols[2])
            if not mods:
                continue
            defs = set()
            for mod in mods:
                p = resolve_mod(mod)
                if p is not None:
                    defs |= _defined_symbols(p)
            for sym in re.findall(r"`([A-Za-z_][A-Za-z0-9_.]*)`", cols[1]):
                if sym not in defs:
                    manquants_sym.append(f"{','.join(mods)}:{sym}")
        self.assertEqual(manquants_sym, [], f"Symboles introuvables dans docs/parseur.md : {manquants_sym}")

    def test_agents_md_reference_skills_et_referentiels(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for skill in sorted((ROOT / ".claude/skills").glob("*/SKILL.md")):
            rel = str(skill.relative_to(ROOT))
            self.assertIn(rel, agents, f"Skill non référencé dans AGENTS.md : {rel}")
        for d in sorted((ROOT / "referentiels").iterdir()):
            if d.is_dir():
                rel = f"referentiels/{d.name}/"
                self.assertIn(rel, agents, f"Répertoire non référencé dans AGENTS.md : {rel}")


if __name__ == "__main__":
    unittest.main()
