"""Garde-fous d'hygiène du dépôt : fichiers vides, anciens identifiants, frontières AST, taille des modules et docs."""

import ast
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

PLAFOND_LIGNES = 500

# Plafonds décroissants des modules déjà au-dessus de 500 lignes : aucun nouveau dépassement,
# aucune croissance silencieuse, et retrait obligatoire dès qu'un fichier redescend sous 500 lignes.
PLAFONDS_EXISTANTS = {
    "lpa38/__main__.py": 618,
    "lpa38/collection/vm_t2_liste/__init__.py": 527,
    "lpa38/series/credits_budgetaires.py": 575,
    "lpa38/series/depenses_fiscales.py": 709,
    "lpa38/series/indicateurs.py": 535,
    "lpa38/series/indicateurs_performance.py": 585,
    "lpa38/series/recettes_fiscales.py": 556,
}

INTERDITS_PARSEUR = (
    "lpa38.collection",
    "lpa38.series",
    "lpa38.schemas",
    "lpa38.site",
    "lpa38.site_series",
    "lpa38.site_commun",
)

# Couplages hérités dans `lpa38/series/` (liste décroissante).
EXCEPTIONS_FRONTIERES_SERIES = set()

EXCEPTIONS_BLOCS_SERIES = set()


def _module_name(py_path):
    parts = py_path.relative_to(ROOT).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _resolve_import_from(cur_mod, is_pkg, node):
    if node.level == 0:
        return node.module or ""
    parts = cur_mod.split(".")
    if not is_pkg:
        parts = parts[:-1]
    up = node.level - 1
    if up > 0:
        parts = parts[:-up]
    if node.module:
        parts.append(node.module)
    return ".".join(parts)


def _iter_imported_modules(cur_mod, is_pkg, tree):
    """Produit `(lineno, target_module, imported_name)` pour chaque import AST."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name, None
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_import_from(cur_mod, is_pkg, node)
            for alias in node.names:
                yield node.lineno, base, alias.name


def _matches_prefix(mod, prefix):
    return mod == prefix or mod.startswith(prefix + ".")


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

    def test_frontieres_imports_entre_couches(self):
        violations_parseur = []
        violations_series = []
        exceptions_series_vues = set()
        blocs_series_vus = set()
        imports_prives = []

        for py_path in sorted((ROOT / "lpa38").rglob("*.py")):
            rel = str(py_path.relative_to(ROOT))
            mod = _module_name(py_path)
            is_pkg = py_path.name == "__init__.py"
            src = py_path.read_text(encoding="utf-8")
            tree = ast.parse(src, rel)

            if rel.startswith("lpa38/series/") and "blocs.jsonl" in src:
                blocs_series_vus.add(rel)

            for lineno, base, name in _iter_imported_modules(mod, is_pkg, tree):
                full = f"{base}.{name}" if (base and name) else base

                # 1. `lpa38/parseur/*` ne dépend ni des collections, ni des séries, ni des schémas, ni du site.
                if rel.startswith("lpa38/parseur/"):
                    for interdit in INTERDITS_PARSEUR:
                        if _matches_prefix(base, interdit) or _matches_prefix(full, interdit):
                            violations_parseur.append(f"{rel}:{lineno}: {full}")

                # 2. `lpa38/series/*` ne dépend ni de `lpa38.collection`, ni de `lpa38.parseur` (sauf `texte`).
                if rel.startswith("lpa38/series/"):
                    for prefix in ("lpa38.collection", "lpa38.parseur"):
                        if base == prefix and name:
                            cible = full
                        elif _matches_prefix(base, prefix):
                            cible = base
                        elif _matches_prefix(full, prefix):
                            cible = full
                        else:
                            continue
                        if cible == "lpa38.parseur.texte":
                            continue
                        cle = (rel, cible)
                        if cle in EXCEPTIONS_FRONTIERES_SERIES:
                            exceptions_series_vues.add(cle)
                        else:
                            violations_series.append(f"{rel}:{lineno}: {cible}")

                # 3. Aucun import de symbole privé (`_foo`, hors `__dunder__`) entre modules de `lpa38/`.
                if name and base.startswith("lpa38") and name.startswith("_") and not (
                    name.startswith("__") and name.endswith("__")
                ):
                    imports_prives.append(f"{rel}:{lineno}: from {base} import {name}")

        self.assertEqual(violations_parseur, [], f"Imports interdits dans lpa38/parseur/ : {violations_parseur}")
        self.assertEqual(violations_series, [], f"Imports interdits dans lpa38/series/ : {violations_series}")
        self.assertEqual(
            blocs_series_vus - EXCEPTIONS_BLOCS_SERIES,
            set(),
            f"Références à blocs.jsonl interdites dans lpa38/series/ : {sorted(blocs_series_vus - EXCEPTIONS_BLOCS_SERIES)}",
        )
        self.assertEqual(
            EXCEPTIONS_FRONTIERES_SERIES - exceptions_series_vues,
            set(),
            f"Exceptions obsolètes à retirer de EXCEPTIONS_FRONTIERES_SERIES : {sorted(EXCEPTIONS_FRONTIERES_SERIES - exceptions_series_vues)}",
        )
        self.assertEqual(
            EXCEPTIONS_BLOCS_SERIES - blocs_series_vus,
            set(),
            f"Exceptions obsolètes à retirer de EXCEPTIONS_BLOCS_SERIES : {sorted(EXCEPTIONS_BLOCS_SERIES - blocs_series_vus)}",
        )
        self.assertEqual(imports_prives, [], f"Imports privés inter-modules dans lpa38/ : {imports_prives}")

    def test_plafond_taille_modules(self):
        depassements = []
        obsoletes = []
        vus = set()

        for py_path in sorted((ROOT / "lpa38").rglob("*.py")):
            rel = str(py_path.relative_to(ROOT))
            n = len(py_path.read_text(encoding="utf-8").splitlines())
            if rel in PLAFONDS_EXISTANTS:
                vus.add(rel)
                if n > PLAFONDS_EXISTANTS[rel]:
                    depassements.append(f"{rel}: {n} > {PLAFONDS_EXISTANTS[rel]} (plafond existant)")
                elif n <= PLAFOND_LIGNES:
                    obsoletes.append(f"{rel}: {n} <= {PLAFOND_LIGNES} (à retirer de PLAFONDS_EXISTANTS)")
            elif n > PLAFOND_LIGNES:
                depassements.append(f"{rel}: {n} > {PLAFOND_LIGNES}")

        manquants = sorted(set(PLAFONDS_EXISTANTS) - vus)
        self.assertEqual(depassements, [], f"Modules dépassant le plafond de lignes : {depassements}")
        self.assertEqual(obsoletes, [], f"Plafonds existants devenus inutiles : {obsoletes}")
        self.assertEqual(manquants, [], f"Fichiers absents dans PLAFONDS_EXISTANTS : {manquants}")

    def test_reperes_couvrent_les_regles_sans_redondance(self):
        """Une règle du parseur se vérifie sur des PDF réels, pas par un test synthétique : chaque règle
        (`pipeline.compte`, dans le code ou relevée dans la sortie) agit dans au moins un document repère,
        si bien que `build --repere` puis `diff-corpus --repere` la rejouent à chaque itération. Et chaque
        document repère est le seul du jeu pour au moins une règle : le jeu reste minimal, donc rapide ;
        le reste du corpus se vérifie par une reconstruction en arrière-plan (`AGENTS.md`)."""
        def agit(e):
            p = ROOT / "corpus" / e["collection"] / e["id"] / "controles.json"
            if not p.exists():
                return None
            return {k for k, v in (json.loads(p.read_text(encoding="utf-8")).get("regles") or {}).items() if v}

        docs = json.loads((ROOT / "catalogue.json").read_text(encoding="utf-8"))["documents"]
        reperes = {e["id"]: agit(e) for e in docs if e.get("repere")}
        if not reperes or None in reperes.values():
            self.skipTest("documents repères non construits : lpa38 build --repere")
        dans_repere = set().union(*reperes.values())
        connues = set().union(dans_repere, *(agit(e) or set() for e in docs if not e.get("repere")))
        for py in (ROOT / "lpa38").rglob("*.py"):
            connues |= set(re.findall(r'compte\("([a-z0-9-]+)"', py.read_text(encoding="utf-8")))
        self.assertEqual(
            sorted(connues - dans_repere), [],
            "Règles qui n'agissent dans aucun document repère : construis les repères (lpa38 build --repere), "
            "marque un document où la règle agit (\"repere\": true dans catalogue.json), ou retire la règle.",
        )
        redondants = sorted(i for i, r in reperes.items()
                            if r <= set().union(*(x for j, x in reperes.items() if j != i)))
        self.assertEqual(
            redondants, [],
            "Documents repères sans règle qui leur soit propre : retire leur \"repere\": true "
            "(un à la fois, en commençant par le plus long, puis relance ce test).",
        )

    def test_schemas_json_declaratifs(self):
        interdits = {
            "contexte", "regles", "suivant", "arret", "efface", "pose",
            "coupe", "attend", "precedent", "lectures", "une_ligne", "assembler",
        }

        def chercher(obj, chemin, trouves):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k in interdits:
                        trouves.append(f"{chemin}.{k}")
                    chercher(v, f"{chemin}.{k}", trouves)
            elif isinstance(obj, list):
                for idx, v in enumerate(obj):
                    chercher(v, f"{chemin}[{idx}]", trouves)

        trouves = []
        for p in sorted((ROOT / "referentiels/schemas").glob("*.json")):
            chercher(json.loads(p.read_text(encoding="utf-8")), p.name, trouves)
        self.assertEqual(trouves, [], f"Clés d'automate interdites dans referentiels/schemas/ : {trouves}")


if __name__ == "__main__":
    unittest.main()
