"""Fichiers du dépôt : chemins des PDF (y compris depuis un worktree) et empreintes."""

import hashlib
import os


def main_root(root):
    """Racine du dépôt principal, quand `root` est un worktree git (sinon `root` lui-même).

    `archive/` (les PDF), `.venv/` et `dist/` sont ignorés par git : un worktree neuf ne les a pas.
    """
    import subprocess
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


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
