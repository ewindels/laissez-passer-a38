"""Caches locaux de construction : lecture brute du PDF (`.cache/lecture/`), extraction (`.cache/extraction/`) et empreintes de build (`.cache/build-empreintes.json`)."""

import hashlib
import json
import os
import pickle
import sys

import pymupdf

from . import __version__, collection, corrections, depot, signalements

EXTRACTION_CACHE_VERSION = 1
LECTURE_CACHE_VERSION = 1
BUILD_EMPREINTE_VERSION = 1

SORTIES_REQUISES = ("document.json", "blocs.jsonl", "controles.json")

MODULES_BUILD = (
    "build.py",
    "totaux.py",
    "structure.py",
    "controles.py",
    "coquilles.py",
    "corrections.py",
    "signalements.py",
    "admission.py",
    "schemas.py",
    "markdown.py",
    "sortie.py",
    "rapprochements.py",
    "cache.py",
)

# Le code de la lecture brute (`source.lire_pages`) : `source.py` et ce qu'il importe de `lpa38`
# (`test_cache_build` vérifie la liste). Une règle de mise en blocs n'invalide pas `.cache/lecture/`.
MODULES_LECTURE = ("parseur/source.py", "parseur/gabarits.py", "parseur/pipeline.py", "parseur/texte.py", "depot.py")


def _fichiers_collection(parser):
    """Fichiers Python d'un parseur de collection (package ou module + dépendances `lpa38.collection.*`)."""
    if parser is None:
        return []
    files = []
    if hasattr(parser, "__path__"):
        for base, dirs, fns in os.walk(parser.__path__[0]):
            dirs.sort()
            files.extend(os.path.join(base, fn) for fn in sorted(fns) if fn.endswith(".py"))
    elif getattr(parser, "__file__", None):
        files.append(parser.__file__)
    for v in vars(parser).values():
        mod = sys.modules.get(getattr(v, "__module__", ""))
        if mod and mod.__name__.startswith("lpa38.collection.") and getattr(mod, "__file__", None):
            files.append(mod.__file__)
    return files


def _fichiers_parseur_generique(pkg):
    files = []
    for base, dirs, fns in os.walk(os.path.join(pkg, "parseur")):
        dirs.sort()
        files.extend(os.path.join(base, fn) for fn in sorted(fns) if fn.endswith(".py"))
    return files


def _hash_fichiers(files, base_dir):
    h = hashlib.sha256()
    for p in sorted({os.path.abspath(f) for f in files if os.path.isfile(f)}):
        h.update(os.path.relpath(p, base_dir).replace(os.sep, "/").encode("utf-8") + b"\0")
        with open(p, "rb") as f:
            h.update(f.read())
        h.update(b"\0")
    return h.hexdigest()


def empreinte_parseur(parser):
    """Empreinte SHA-256 du code qui exécute l'étape 1 (`extraire_pdf`) pour `parser`."""
    pkg = os.path.dirname(os.path.abspath(__file__))
    files = [os.path.join(pkg, "build.py")] + _fichiers_parseur_generique(pkg) + _fichiers_collection(parser)
    return _hash_fichiers(files, pkg)


def empreinte_code_build(parser):
    """Empreinte SHA-256 de tous les modules `lpa38/` en jeu lors du build d'un document."""
    pkg = os.path.dirname(os.path.abspath(__file__))
    files = [os.path.join(pkg, m) for m in MODULES_BUILD]
    files += _fichiers_parseur_generique(pkg) + _fichiers_collection(parser)
    return _hash_fichiers(files, pkg)


def chemin_extraction(root, pdf_sha, entry, parser):
    payload = json.dumps({
        "v": EXTRACTION_CACHE_VERSION,
        "pymupdf": pymupdf.VersionBind,
        "pdf": pdf_sha,
        "id": entry["id"],
        "parseur": entry.get("parseur") or "",
        "profil": entry.get("profil"),
        "code": empreinte_parseur(parser),
    }, sort_keys=True, ensure_ascii=False).encode("utf-8")
    cle = hashlib.sha256(payload).hexdigest()[:24]
    return os.path.join(depot.main_root(root), ".cache", "extraction", f"{entry['id']}-{cle}.pkl")


def empreinte_lecture():
    """Empreinte SHA-256 du code de la lecture brute du PDF (`MODULES_LECTURE`)."""
    pkg = os.path.dirname(os.path.abspath(__file__))
    return _hash_fichiers([os.path.join(pkg, m) for m in MODULES_LECTURE], pkg)


def chemin_lecture(root, pdf_sha, entry, parser):
    """Cache de la lecture brute du PDF (`source.lire_pages`), sous l'étape 1 : il survit aux règles de mise en blocs."""
    payload = json.dumps({
        "v": LECTURE_CACHE_VERSION,
        "pymupdf": pymupdf.VersionBind,
        "pdf": pdf_sha,
        "profil": [getattr(parser, "PROFIL", None), entry.get("profil")],
        "code": empreinte_lecture(),
    }, sort_keys=True, ensure_ascii=False).encode("utf-8")
    cle = hashlib.sha256(payload).hexdigest()[:24]
    return os.path.join(depot.main_root(root), ".cache", "lecture", f"{entry['id']}-{cle}.pkl")


def charger_extraction(path):
    if not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as f:
            return pickle.load(f)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ValueError):
        return None


def sauver_extraction(path, data, doc_id):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)
    prefix = f"{doc_id}-"
    for fn in os.listdir(d):
        if fn.startswith(prefix) and fn.endswith(".pkl") and os.path.join(d, fn) != path:
            try:
                os.remove(os.path.join(d, fn))
            except OSError:
                pass


def empreinte_schemas(parseur, root):
    """Empreinte SHA-256 des schémas de famille applicables à `parseur` sur le disque."""
    d = os.path.join(root, "referentiels", "schemas")
    if not parseur or not os.path.isdir(d):
        return ""
    h = hashlib.sha256()
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".json"):
            continue
        p = os.path.join(d, fn)
        with open(p, "rb") as f:
            raw = f.read()
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if parseur in data.get("parseurs", ()):
            h.update(fn.encode("utf-8") + b"\0" + raw + b"\0")
    return h.hexdigest()


def _hash_fichier_optionnel(path):
    return depot.sha256(path) if os.path.isfile(path) else None


def empreinte_build(entry, root, memo=None):
    """Empreinte SHA-256 complète des entrées d'un document, ou None si le PDF source est absent."""
    src = depot.source_path(root, entry["fichier_local"])
    if not os.path.isfile(src):
        return None
    parseur_nom = entry.get("parseur") or ""
    if memo is not None and ("code", parseur_nom) in memo:
        code_sha = memo[("code", parseur_nom)]
    else:
        code_sha = empreinte_code_build(collection.get(entry.get("parseur")))
        if memo is not None:
            memo[("code", parseur_nom)] = code_sha
    if memo is not None and ("schemas", parseur_nom) in memo:
        schemas_sha = memo[("schemas", parseur_nom)]
    else:
        schemas_sha = empreinte_schemas(entry.get("parseur"), root)
        if memo is not None:
            memo[("schemas", parseur_nom)] = schemas_sha
    payload = json.dumps({
        "v": BUILD_EMPREINTE_VERSION,
        "version": __version__,
        "pymupdf": pymupdf.VersionBind,
        "pdf": depot.sha256(src),
        "catalogue": entry,
        "corrections": _hash_fichier_optionnel(corrections.path_for(entry["id"], root)),
        "signalements": _hash_fichier_optionnel(signalements.path_for(entry["id"], root)),
        "schemas": schemas_sha,
        "code": code_sha,
    }, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def chemin_empreintes(root):
    """Chemin du registre d'empreintes de build, local au worktree/dépôt (`root/.cache/`)."""
    return os.path.join(root, ".cache", "build-empreintes.json")


def charger_empreintes(root):
    p = chemin_empreintes(root)
    if not os.path.isfile(p):
        return {}
    try:
        with open(p) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def enregistrer_empreintes(root, maj):
    if not maj:
        return
    data = charger_empreintes(root)
    data.update({k: v for k, v in maj.items() if v})
    p = chemin_empreintes(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = f"{p}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, p)


def sortie_presente(entry, root):
    d = os.path.join(root, "corpus", entry["collection"], entry["id"])
    return all(os.path.isfile(os.path.join(d, f)) for f in SORTIES_REQUISES)


def a_construire(ids, cat, root, forcer=False):
    """Sépare `ids` en `(jobs, sautes, empreintes)` selon `.cache/build-empreintes.json` et `corpus/`."""
    forcer = forcer or bool(os.environ.get("LPA38_SANS_CACHE"))
    connues = {} if forcer else charger_empreintes(root)
    jobs, sautes, empr, memo = [], [], {}, {}
    for i in ids:
        entry = cat[i]
        fp = empreinte_build(entry, root, memo=memo)
        if not forcer and fp and connues.get(i) == fp and sortie_presente(entry, root):
            sautes.append(i)
        else:
            jobs.append(entry)
            if fp:
                empr[i] = fp
    return jobs, sautes, empr
