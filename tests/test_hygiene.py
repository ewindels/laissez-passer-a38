"""Garde-fous d'hygiène du dépôt : fichiers vides, anciens identifiants, frontières AST, taille des modules et docs."""

import ast
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

PLAFOND_NOEUDS_AST = 5500

# Plafonds décroissants en nœuds AST (hors docstrings et commentaires) pour les modules existants
# au-dessus de 5 500 nœuds : aucun nouveau dépassement, aucune croissance silencieuse, et retrait
# obligatoire dès qu'un module redescend sous le seuil. Mesurer sur l'AST (plutôt qu'en lignes
# physiques) empêche de contourner le seuil en tassant des lignes et ne pénalise jamais les
# commentaires ni les docstrings.
PLAFONDS_NOEUDS_EXISTANTS = {
    "lpa38/__main__.py": 6447,
    "lpa38/parseur/passes/tableaux_filets.py": 6882,
    "lpa38/parseur/passes/tableaux_rangees.py": 7388,
    "lpa38/series/depenses_fiscales.py": 6328,
    "lpa38/series/indicateurs.py": 5877,
    "lpa38/structure.py": 5890,
    "lpa38/totaux.py": 8271,
}

PLAFOND_COMPLEXITE_FONCTION = 100

# Plafonds décroissants de complexité cognitive (branches + profondeur d'imbrication) par fonction
# ou méthode : évite les monolithes coûteux à relire et risqués à éditer pour un agent sans contexte.
PLAFONDS_COMPLEXITE_EXISTANTS = {
    "lpa38/collection/pap_rap/credits.py:lire_niveaux": 147,
    "lpa38/collection/pap_rap/indicateurs.py:contexte_indicateurs": 205,
    "lpa38/collection/vm_t1.py:_extract_prose_lines_2023": 201,
    "lpa38/collection/vm_t1_schemas.py:assembler_rangees": 113,
    "lpa38/collection/vm_t2/__init__.py:_parse_card": 158,
    "lpa38/collection/vm_t2_liste/__init__.py:parse_page": 188,
    "lpa38/diff.py:diff_corpus": 155,
    "lpa38/parseur/blocs.py:block_items": 136,
    "lpa38/parseur/liens.py:resolve_links": 143,
    "lpa38/parseur/passes/tableaux_cases.py:cases_tables": 124,
    "lpa38/parseur/passes/tableaux_filets.py:ruled_tables": 219,
    "lpa38/parseur/passes/tableaux_filets.py:snap_separators": 124,
    "lpa38/parseur/passes/tableaux_filets.py:vertical_grid_rows": 122,
    "lpa38/parseur/passes/tableaux_rangees.py:_unmerge_numbers": 152,
    "lpa38/parseur/passes/tableaux_rangees.py:band_row": 109,
    "lpa38/parseur/passes/tableaux_rangees.py:split_stacked": 110,
    "lpa38/parseur/recollement.py:merge_tables_across_pages": 190,
    "lpa38/resume.py:controle": 129,
    "lpa38/series/depenses_fiscales.py:construire": 177,
    "lpa38/series/indicateurs.py:construire": 111,
    "lpa38/series/indicateurs_performance.py:construire": 115,
    "lpa38/structure.py:rangees": 224,
    "lpa38/totaux.py:_collapse": 101,
    "lpa38/totaux.py:calculs": 512,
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


def _noeuds_ast(tree):
    """Nombre de nœuds AST d'un module, hors docstrings de module, classe ou fonction."""
    docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                n.body
                and isinstance(n.body[0], ast.Expr)
                and isinstance(n.body[0].value, ast.Constant)
                and isinstance(n.body[0].value.value, str)
            ):
                docs.add(n.body[0])
                docs.add(n.body[0].value)
    return sum(1 for n in ast.walk(tree) if n not in docs)


def _complexite_cognitive(fn):
    """Complexité cognitive (type Sonar) d'une fonction : +1 par branche/rupture, +profondeur à chaque imbrication."""
    total = 0

    def walk_body(stmts, depth):
        for s in stmts:
            visit(s, depth)

    def visit(node, depth):
        nonlocal total
        if isinstance(node, ast.If):
            total += 1 + depth
            visit(node.test, depth)
            walk_body(node.body, depth + 1)
            cur = node.orelse
            while len(cur) == 1 and isinstance(cur[0], ast.If):
                el = cur[0]
                total += 1
                visit(el.test, depth)
                walk_body(el.body, depth + 1)
                cur = el.orelse
            if cur:
                total += 1
                walk_body(cur, depth + 1)
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            total += 1 + depth
            for child in ast.iter_child_nodes(node):
                if child in getattr(node, "body", ()) or child in getattr(node, "orelse", ()):
                    visit(child, depth + 1)
                else:
                    visit(child, depth)
        elif isinstance(node, ast.Try):
            walk_body(node.body, depth)
            for h in node.handlers:
                total += 1 + depth
                walk_body(h.body, depth + 1)
            walk_body(node.orelse, depth)
            walk_body(node.finalbody, depth)
        elif isinstance(node, ast.IfExp):
            total += 1 + depth
            visit(node.test, depth)
            visit(node.body, depth + 1)
            visit(node.orelse, depth + 1)
        elif isinstance(node, ast.BoolOp):
            total += 1
            for v in node.values:
                visit(v, depth)
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            for g in node.generators:
                total += 1 + depth
                visit(g.iter, depth)
                for cond in g.ifs:
                    total += 1 + depth
                    visit(cond, depth + 1)
                depth += 1
            for child in ast.iter_child_nodes(node):
                if not isinstance(child, ast.comprehension):
                    visit(child, depth)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            for child in ast.iter_child_nodes(node):
                visit(child, depth + 1)
        else:
            for child in ast.iter_child_nodes(node):
                visit(child, depth)

    walk_body(fn.body, 0)
    return total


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
            tree = ast.parse(py_path.read_text(encoding="utf-8"), rel)
            n = _noeuds_ast(tree)
            if rel in PLAFONDS_NOEUDS_EXISTANTS:
                vus.add(rel)
                if n > PLAFONDS_NOEUDS_EXISTANTS[rel]:
                    depassements.append(f"{rel}: {n} > {PLAFONDS_NOEUDS_EXISTANTS[rel]} (plafond existant)")
                elif n <= PLAFOND_NOEUDS_AST:
                    obsoletes.append(f"{rel}: {n} <= {PLAFOND_NOEUDS_AST} (à retirer de PLAFONDS_NOEUDS_EXISTANTS)")
            elif n > PLAFOND_NOEUDS_AST:
                depassements.append(f"{rel}: {n} > {PLAFOND_NOEUDS_AST}")

        manquants = sorted(set(PLAFONDS_NOEUDS_EXISTANTS) - vus)
        self.assertEqual(
            depassements, [],
            f"Modules dépassant le plafond de nœuds AST ({PLAFOND_NOEUDS_AST}) : {depassements}. "
            "Scinde le module ou extrais un sous-module ; ne compresse pas la syntaxe pour passer sous le seuil.",
        )
        self.assertEqual(obsoletes, [], f"Plafonds AST existants devenus inutiles : {obsoletes}")
        self.assertEqual(manquants, [], f"Fichiers absents dans PLAFONDS_NOEUDS_EXISTANTS : {manquants}")

    def test_plafond_complexite_fonctions(self):
        depassements = []
        obsoletes = []
        vues = set()

        for py_path in sorted((ROOT / "lpa38").rglob("*.py")):
            rel = str(py_path.relative_to(ROOT))
            tree = ast.parse(py_path.read_text(encoding="utf-8"), rel)
            fonctions = []
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fonctions.append((f"{rel}:{node.name}", node))
                elif isinstance(node, ast.ClassDef):
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            fonctions.append((f"{rel}:{node.name}.{item.name}", item))
            for cle, fn in fonctions:
                cc = _complexite_cognitive(fn)
                if cle in PLAFONDS_COMPLEXITE_EXISTANTS:
                    vues.add(cle)
                    if cc > PLAFONDS_COMPLEXITE_EXISTANTS[cle]:
                        depassements.append(f"{cle}: {cc} > {PLAFONDS_COMPLEXITE_EXISTANTS[cle]} (plafond existant)")
                    elif cc <= PLAFOND_COMPLEXITE_FONCTION:
                        obsoletes.append(f"{cle}: {cc} <= {PLAFOND_COMPLEXITE_FONCTION} (à retirer de PLAFONDS_COMPLEXITE_EXISTANTS)")
                elif cc > PLAFOND_COMPLEXITE_FONCTION:
                    depassements.append(f"{cle}: {cc} > {PLAFOND_COMPLEXITE_FONCTION}")

        manquantes = sorted(set(PLAFONDS_COMPLEXITE_EXISTANTS) - vues)
        self.assertEqual(
            depassements, [],
            f"Fonctions dépassant le plafond de complexité cognitive ({PLAFOND_COMPLEXITE_FONCTION}) : {depassements}. "
            "Extrais des fonctions auxiliaires aux entrées/sorties claires ; ne compresse pas les expressions pour passer sous le seuil.",
        )
        self.assertEqual(obsoletes, [], f"Plafonds de complexité devenus inutiles : {obsoletes}")
        self.assertEqual(manquantes, [], f"Fonctions absentes dans PLAFONDS_COMPLEXITE_EXISTANTS : {manquantes}")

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
