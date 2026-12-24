"""Vérifie des documents du corpus (docs/format.md, section 8).

    python -m outils.verifier documents/plr/rap-defense/plr-2018-rap-defense.md …
    python -m outils.verifier --tout
    python -m outils.verifier --depuis origin/main   # ce qu'une pull request change (la CI)

Un document passe s'il est lu par `format.lire` et si son en-tête dit où il est rangé : `id` est le nom du
fichier, `collection` son dossier sous `documents/`. Avec `--depuis`, une modification du lecteur
(`outils/format.py`) fait vérifier tout le corpus. Code de sortie 1 au premier document refusé.
"""

import argparse
import pathlib
import subprocess
import sys

from outils import format as fmt

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOCUMENTS = RACINE / "documents"


def verifier(chemin):
    """Les erreurs d'un document : une liste de « ligne N : message », vide s'il passe."""
    chemin = pathlib.Path(chemin).resolve()
    try:
        rel = chemin.relative_to(DOCUMENTS)
    except ValueError:
        return ["le document n'est pas sous documents/"]
    if chemin.suffix != ".md":
        return ["un document est un fichier .md"]
    try:
        meta, _ = fmt.lire(chemin.read_text(encoding="utf-8"))
    except fmt.ErreurFormat as e:
        return [str(e)]
    except UnicodeDecodeError:
        return ["le fichier n'est pas en UTF-8"]
    erreurs = []
    if meta["id"] != chemin.stem:
        erreurs.append(
            f"ligne 2 : id: {meta['id']} ; le fichier s'appelle {chemin.name}"
        )
    if meta["collection"] != rel.parent.as_posix():
        erreurs.append(
            f"ligne 2 : collection: {meta['collection']} ; le fichier est dans {rel.parent.as_posix()}/"
        )
    return erreurs


def a_verifier(depuis):
    """Les documents qu'une modification depuis `depuis` touche (tous, si elle touche le lecteur)."""
    sortie = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=d", f"{depuis}...HEAD"],
        cwd=RACINE,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    if "outils/format.py" in sortie or "outils/verifier.py" in sortie:
        return sorted(DOCUMENTS.rglob("*.md"))
    return [RACINE / f for f in sortie if f.startswith("documents/")]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("fichiers", nargs="*")
    p.add_argument("--tout", action="store_true", help="tout le corpus")
    p.add_argument(
        "--depuis",
        help="les documents changés depuis ce commit (ou que le lecteur touche)",
    )
    args = p.parse_args(argv)
    if args.tout:
        fichiers = sorted(DOCUMENTS.rglob("*.md"))
    elif args.depuis:
        fichiers = a_verifier(args.depuis)
    else:
        fichiers = [pathlib.Path(f) for f in args.fichiers]
    refuses = 0
    for f in fichiers:
        for e in verifier(f):
            print(f"{f}: {e}")
            refuses += 1
    print(
        f"{len(fichiers)} document(s) vérifié(s), {refuses} erreur(s)", file=sys.stderr
    )
    return 1 if refuses else 0


if __name__ == "__main__":
    sys.exit(main())
