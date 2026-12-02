"""Fichiers du dépôt : chemins des PDF (y compris depuis un worktree), empreintes, sync et publication R2."""

import hashlib
import json
import os
import shutil
import subprocess
import sys

R2_DEFAUT = os.environ.get("LPA38_R2") or "r2:lpa38"


def main_root(root):
    """Racine du dépôt principal, quand `root` est un worktree git (sinon `root` lui-même).

    `archive/`, `.cache/`, `.venv/` et `dist/` sont ignorés par git : un worktree neuf ne les a pas.
    """
    try:
        common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root,
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return root
    common = os.path.abspath(os.path.join(root, common))
    return os.path.dirname(common) if os.path.basename(common) == ".git" else root


def source_path(root, rel):
    """Chemin d'un PDF de `archive/` : dans le dépôt, sinon dans le dépôt principal (worktree)."""
    p = os.path.join(root, rel)
    if os.path.exists(p):
        return p
    alt = os.path.join(main_root(root), rel)
    return alt if os.path.exists(alt) else p


def ref_root(root):
    """Miroir local du dernier état publié (`.cache/ref/`), partagé avec les worktrees."""
    return os.path.join(main_root(root), ".cache", "ref")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_sha256(path):
    """Empreinte SHA-256 unique d'un dossier (noms triés et contenu de chaque fichier)."""
    h = hashlib.sha256()
    for base, dirs, files in os.walk(path):
        dirs.sort()
        for fn in sorted(files):
            p = os.path.join(base, fn)
            rel = os.path.relpath(p, path).replace(os.sep, "/")
            h.update(rel.encode("utf-8") + b"\0")
            with open(p, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            h.update(b"\0")
    return h.hexdigest()


def ecrire_etat(root, cat):
    """Écrit `etat-corpus.jsonl` : une ligne par document construit et par série (statut, avertissements, sha256)."""
    rows = []
    for doc_id in sorted(cat):
        e = cat[doc_id]
        d = os.path.join(root, "corpus", e["collection"], doc_id)
        mp = os.path.join(d, "document.json")
        if not os.path.exists(mp):
            continue
        v = json.load(open(mp))["verification"]
        av = {c["nom"]: c["resultat"] for c in v["controles"] if c["resultat"] not in ("ok", "non-lance")}
        rows.append({"id": doc_id, "statut": v["statut"], "avertissements": av, "sha256": dir_sha256(d)})
    sroot = os.path.join(root, "series")
    if os.path.isdir(sroot):
        for nom in sorted(os.listdir(sroot)):
            sd = os.path.join(sroot, nom)
            if os.path.isdir(sd) and os.path.exists(os.path.join(sd, "serie.json")):
                rows.append({"serie": nom, "sha256": dir_sha256(sd)})
    path = os.path.join(root, "etat-corpus.jsonl")
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path, len(rows)


def _rclone(root, args):
    if not shutil.which("rclone"):
        sys.exit("rclone est introuvable (ex. `brew install rclone`).")
    cfg = os.path.join(main_root(root), ".rclone.conf")
    cmd = ["rclone"] + (["--config", cfg] if os.path.exists(cfg) else []) + args
    r = subprocess.run(cmd)
    if r.returncode != 0:
        sys.exit(r.returncode)


def sync(root, remote=R2_DEFAUT, dry_run=False):
    """Synchronise `archive/` et `.cache/ref/` depuis R2, puis aligne `corpus/` et `series/` locaux."""
    main = main_root(root)
    ref = ref_root(root)
    flags = ["--checksum", "--progress"] + (["--dry-run"] if dry_run else [])
    for src, dst in [
        (f"{remote}/archive", os.path.join(main, "archive")),
        (f"{remote}/corpus", os.path.join(ref, "corpus")),
        (f"{remote}/series", os.path.join(ref, "series")),
    ]:
        os.makedirs(dst, exist_ok=True)
        print(f"sync : {src} -> {os.path.relpath(dst, main)}")
        _rclone(root, ["sync"] + flags + [src, dst])
    if not dry_run:
        _mirror_local(os.path.join(ref, "corpus"), os.path.join(root, "corpus"))
        _mirror_local(os.path.join(ref, "series"), os.path.join(root, "series"))


def _mirror_local(src, dst):
    if not os.path.isdir(src):
        return
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def publier(root, cat, remote=R2_DEFAUT, build_site_fn=None, local_only=False, dry_run=False):
    """Publie sur R2 (deltas par empreinte), met à jour `.cache/ref/` et `etat-corpus.jsonl`."""
    main = main_root(root)
    ref = ref_root(root)
    if build_site_fn and not local_only:
        build_site_fn()
    if not local_only:
        flags = ["--checksum", "--progress"] + (["--dry-run"] if dry_run else [])
        uploads = [
            (os.path.join(main, "archive"), f"{remote}/archive", ["--exclude", "**/.env", "--exclude", "**/.DS_Store"]),
            (os.path.join(root, "corpus"), f"{remote}/corpus", []),
            (os.path.join(root, "series"), f"{remote}/series", []),
            (os.path.join(root, "dist", "site"), remote,
             ["--exclude", "archive/**", "--exclude", "corpus/**", "--exclude", "series/**"]),
        ]
        for src, dst, extra in uploads:
            if not os.path.isdir(src):
                continue
            print(f"publier : {os.path.relpath(src, root)} -> {dst}")
            _rclone(root, ["sync"] + flags + extra + [src, dst])
    if dry_run:
        return 0
    _mirror_local(os.path.join(root, "corpus"), os.path.join(ref, "corpus"))
    _mirror_local(os.path.join(root, "series"), os.path.join(ref, "series"))
    path, n = ecrire_etat(root, cat)
    print(f"état : {os.path.relpath(path, root)} ({n} entrées) ; référence locale mise à jour dans .cache/ref/")
    return 0
