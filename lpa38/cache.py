"""Caches locaux de construction : extraction PDF (`.cache/extraction/`) et empreintes de build (`.cache/build-empreintes.json`).

Un document passe par trois nœuds : extraction (cache `.cache/extraction/`), production (`corpus/` sans statut)
et vérification (contrôles et statut, sur `corpus/`). Chacun a son empreinte : un changement du code des
contrôles ou d'un signalement ne rejoue que la vérification."""

import hashlib
import json
import os
import pickle
import re
import sys

import pymupdf

from . import __version__, collection, corrections, depot, schemas, signalements

EXTRACTION_CACHE_VERSION = 1
BUILD_EMPREINTE_VERSION = 2

SORTIES_REQUISES = ("document.json", "blocs.jsonl", "controles.json")

# Production : extraction, surcouches, structure, écriture de `corpus/`. Aucun de ces modules n'importe ceux de
# la vérification (`build.py`, qui enchaîne les nœuds, et `cache.py` exceptés).
MODULES_PRODUCTION = (
    "build.py",
    "tableur.py",
    "totaux.py",
    "totaux_formules.py",
    "totaux_motifs.py",
    "structure.py",
    "coquilles.py",
    "corrections.py",
    "schemas.py",
    "markdown.py",
    "vues.py",
    "sortie.py",
    "cache.py",
)
# Vérification : contrôles, signalements, statut et passe de collection, sur la sortie déjà produite.
MODULES_VERIFICATION = (
    "verification.py",
    "controles.py",
    "admission.py",
    "signalements.py",
    "rapprochements.py",
)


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
    """Empreinte SHA-256 du code du nœud extraction (`parseur/extraction.py` et le reste de `parseur/`, parseur de
    collection) pour `parser`. `build.py` n'y entre pas : le changer ne refait pas l'extraction."""
    pkg = os.path.dirname(os.path.abspath(__file__))
    files = _fichiers_parseur_generique(pkg) + _fichiers_collection(parser)
    return _hash_fichiers(files, pkg)


def empreinte_code(modules, parser):
    """Empreinte SHA-256 des `modules` de `lpa38/`, du parseur générique et de celui de la collection (les
    contrôles d'une collection vivent dans son parseur)."""
    pkg = os.path.dirname(os.path.abspath(__file__))
    files = [os.path.join(pkg, m) for m in modules] + _fichiers_parseur_generique(pkg) + _fichiers_collection(parser)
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
    # les autres extractions de ce document seulement : « plf-2020-x-<clé>.pkl », pas « plf-2020-x-bis-<clé>.pkl »
    propre = re.compile(re.escape(doc_id) + r"-[0-9a-f]{24}\.pkl")
    for fn in os.listdir(d):
        if propre.fullmatch(fn) and os.path.join(d, fn) != path:
            try:
                os.remove(os.path.join(d, fn))
            except OSError:
                pass


_HORS_EMPREINTE = frozenset({"serie", "description", "source", "date", "auteur", "collections"})


def _pour_empreinte(s):
    """La part d'un schéma qui peut changer la sortie de `build` (hors section `serie` et métadonnées)."""
    out = {k: v for k, v in s.items() if k not in _HORS_EMPREINTE}
    if "lecteurs" in out:
        out["lecteurs"] = [{k: v for k, v in lc.items() if k not in _HORS_EMPREINTE} for lc in out["lecteurs"]]
    return out


def empreinte_schemas(parseur, root, col=None):
    """Empreinte SHA-256 des schémas de famille applicables à `parseur` ou `col`, réduits aux lecteurs qui visent
    `col` (`schemas.du_parseur`) et sans la section `serie`, et des modules Python de leurs lecteurs."""
    if (not parseur and not col) or not os.path.isdir(os.path.join(root, "referentiels", "schemas")):
        return ""
    h = hashlib.sha256()
    fichiers = []
    for s in schemas.du_parseur(parseur, root, col):
        h.update(json.dumps(_pour_empreinte(s), sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\0")
        lecteur = collection.LECTEURS_SCHEMAS.get(s.get("famille"))
        delegues = getattr(sys.modules.get(getattr(lecteur, "__module__", "")), "LECTEURS", {})
        for fn in [lecteur] + [delegues.get(lc["nom"]) for lc in s.get("lecteurs", ())]:  # None : lecteur déclaratif
            mfile = getattr(sys.modules.get(getattr(fn, "__module__", "")), "__file__", None)
            if mfile and mfile not in fichiers:
                fichiers.append(mfile)
    for mfile in fichiers:
        with open(mfile, "rb") as mf:
            h.update(mfile.encode("utf-8") + b"\0" + mf.read() + b"\0")
    return h.hexdigest()


def _hash_fichier_optionnel(path):
    return depot.sha256(path) if os.path.isfile(path) else None


def empreinte_build(entry, root, memo=None):
    """Empreintes SHA-256 `{"production": …, "verification": …}` d'un document, ou None si le PDF source est
    absent. Celle de la vérification contient celle de la production : produire, c'est aussi revérifier."""
    src = depot.source_path(root, entry["fichier_local"])
    if not os.path.isfile(src):
        return None
    memo = {} if memo is None else memo
    nom = entry.get("parseur") or ""
    col = entry.get("collection") or ""
    if ("code", nom, col) not in memo:
        parser = collection.get(entry.get("parseur"))
        memo[("code", nom, col)] = (empreinte_code(MODULES_PRODUCTION, parser),
                                    empreinte_code(MODULES_VERIFICATION, parser),
                                    empreinte_schemas(entry.get("parseur"), root, col))
    code_prod, code_verif, schemas_sha = memo[("code", nom, col)]
    h = lambda d: hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    production = h({
        "v": BUILD_EMPREINTE_VERSION,
        "version": __version__,
        "pymupdf": pymupdf.VersionBind,
        "pdf": depot.sha256(src),
        "catalogue": {k: v for k, v in entry.items() if k != "statut"},
        "corrections": _hash_fichier_optionnel(corrections.path_for(entry["id"], root)),
        "schemas": schemas_sha,
        "code": code_prod,
    })
    verification = h({
        "production": production,
        "signalements": _hash_fichier_optionnel(signalements.path_for(entry["id"], root)),
        "code": code_verif,
    })
    return {"production": production, "verification": verification}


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
    """Sépare `ids` selon `.cache/build-empreintes.json` et `corpus/` : `(jobs, verifier_seul, sautes, empreintes)`.
    `jobs` : les entrées à traiter ; `verifier_seul` : les identifiants de `jobs` dont la production n'a pas
    changé, à seulement revérifier."""
    forcer = forcer or bool(os.environ.get("LPA38_SANS_CACHE"))
    connues = {} if forcer else charger_empreintes(root)
    jobs, verifier_seul, sautes, empr, memo = [], set(), [], {}, {}
    for i in ids:
        entry = cat[i]
        fp = empreinte_build(entry, root, memo=memo)
        avant = connues.get(i) if isinstance(connues.get(i), dict) else {}
        present = sortie_presente(entry, root)
        if fp and present and avant == fp:
            sautes.append(i)
            continue
        jobs.append(entry)
        if fp and present and avant.get("production") == fp["production"]:
            verifier_seul.add(i)
        if fp:
            empr[i] = fp
    return jobs, verifier_seul, sautes, empr


def estampiller(ids, cat, root):
    """Tient pour à jour, sans les reconstruire, les documents nommés déjà construits : pour un changement qui
    ne peut pas toucher leur sortie (une branche qu'ils ne prennent pas). La prochaine reconstruction large le
    vérifie. Rend le nombre de documents estampillés."""
    maj = {i: empreinte_build(cat[i], root) for i in ids if sortie_presente(cat[i], root)}
    enregistrer_empreintes(root, maj)
    return len([v for v in maj.values() if v])
