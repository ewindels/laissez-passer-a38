"""Vérifie le corpus (docs/format.md, section 8).

    python -m outils.verifier documents/plf/pap-defense/plf-2025-pap-defense.md …
    python -m outils.verifier --tout
    python -m outils.verifier --depuis origin/main   # ce qu'une pull request change (la CI)

Deux passes. Les documents nommés (ou changés depuis `--depuis`, ou tous avec `--tout`) sont lus en entier par
`format.lire`. Les en-têtes de tout le corpus sont lus pour ce qu'un fichier seul ne dit pas : un `id` unique,
une source lue une seule fois (`source.sha256`), des relations vers des documents qui existent, une série par
dossier, une édition par série et par année.
Une modification du lecteur ou du vérificateur fait lire tout le corpus. Les vocabulaires des tags
(`referentiels/vocabulaires/`) et la forme de l'état (`etat/`) sont toujours vérifiés (`outils/vocabulaires.py`,
`outils/etat.py`). Code de sortie 1 s'il y a une erreur.
"""

import argparse
import collections
import pathlib
import subprocess
import sys

from outils import format as fmt
from outils import etat, points, vocabulaires

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOCUMENTS = RACINE / "documents"


def entete(chemin):
    """Les lignes de l'en-tête seul, sans lire le reste du fichier."""
    lignes = []
    with open(chemin, encoding="utf-8", newline="") as f:
        for ligne in f:
            lignes.append(ligne.rstrip("\n"))
            if len(lignes) > 1 and lignes[-1] == "---" or lignes[0] != "---":
                break
    return "\n".join(lignes)


def place(rel, meta):
    """Ce qui ne va pas dans l'endroit où le document est rangé (section 2)."""
    if len(rel.parts) != 3:
        return ["un document est rangé en documents/<fonds>/<série ou année>/<id>.md"]
    erreurs = []
    if meta["id"] != rel.stem:
        erreurs.append(f"id: {meta['id']} ; le fichier s'appelle {rel.name}")
    dossier = rel.parts[1]
    if dossier.isdigit() and len(dossier) == 4:
        if meta.get("serie"):
            erreurs.append(
                f"un document de la série {meta['serie']} est rangé dans le dossier de sa série, pas sous {dossier}/"
            )
        elif meta["millesime"] != int(dossier):
            erreurs.append(
                f"millesime: {meta['millesime']} ; le document est rangé sous {dossier}/"
            )
    elif not meta.get("serie"):
        erreurs.append(
            f"{dossier}/ est le dossier d'une série : le document dit sa serie, ou va sous {rel.parts[0]}/<année>/"
        )
    return erreurs


def corpus(metas):
    """Ce qui ne se voit qu'en lisant tous les en-têtes : {chemin: [erreurs]}."""
    erreurs = collections.defaultdict(list)
    par_id = collections.defaultdict(list)
    par_source = collections.defaultdict(list)
    series_du_dossier, dossiers_de_serie = (
        collections.defaultdict(set),
        collections.defaultdict(set),
    )
    editions = collections.defaultdict(list)
    for rel, m in metas.items():
        par_id[m["id"]].append(rel)
        par_source[m["source"]["sha256"]].append(rel)
        if m.get("serie"):
            dossier = rel.parent.as_posix()
            series_du_dossier[dossier].add(m["serie"])
            dossiers_de_serie[m["serie"]].add(dossier)
            editions[(m["serie"], m["millesime"])].append(rel)
    for i, rels in par_id.items():
        if len(rels) > 1:
            for rel in rels:
                erreurs[rel].append(
                    f"id {i} employé aussi par {', '.join(str(r) for r in rels if r != rel)}"
                )
    for rels in par_source.values():
        if len(rels) > 1:
            for rel in rels:
                erreurs[rel].append(
                    f"même source (sha256) que {', '.join(str(r) for r in rels if r != rel)} : un document en double"
                )
    for (serie, annee), rels in editions.items():
        if len(rels) > 1:
            for rel in rels:
                erreurs[rel].append(
                    f"deux éditions {annee} de la série {serie} : deux séries, ou une erreur de millesime"
                )
    for rel, m in metas.items():
        if m.get("serie"):
            if len(series_du_dossier[rel.parent.as_posix()]) > 1:
                erreurs[rel].append(
                    f"le dossier {rel.parent.as_posix()}/ mêle plusieurs séries"
                )
            if len(dossiers_de_serie[m["serie"]]) > 1:
                erreurs[rel].append(
                    f"la série {m['serie']} est rangée dans plusieurs dossiers"
                )
        for r in m.get("relations") or []:
            ((sorte, cible),) = r.items()
            if cible not in par_id:
                erreurs[rel].append(f"{sorte}: {cible} ; aucun document n'a cet id")
    return erreurs


def a_verifier(depuis):
    """Les documents et fichiers de points qu'une modification depuis `depuis` touche (tous, si elle touche un
    lecteur ou le vérificateur)."""
    sortie = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=d", f"{depuis}...HEAD"],
        cwd=RACINE,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    if any(f in sortie for f in ("outils/format.py", "outils/verifier.py", "outils/points.py")):
        return None, None
    docs = [
        RACINE / f for f in sortie if f.startswith("documents/") and f.endswith(".md")
    ]
    pts = {
        RACINE / f for f in sortie if f.startswith("points/") and f.endswith(".tsv")
    }
    # un Markdown modifié peut désynchroniser son fichier de points
    for d in docs:
        p = RACINE / "points" / d.relative_to(DOCUMENTS).with_suffix(".tsv")
        if p.exists():
            pts.add(p)
    return docs, sorted(pts)


def verifier(fichiers=None):
    """{chemin relatif à documents/: [erreurs]} pour `fichiers` (tous si None) et pour le corpus entier."""
    documents = DOCUMENTS.resolve()
    erreurs = collections.defaultdict(list)
    metas = {}
    for chemin in sorted(documents.rglob("*")):
        if not chemin.is_file() or chemin.name == ".gitkeep":
            continue
        rel = chemin.relative_to(documents)
        if chemin.suffix != ".md":
            erreurs[rel].append("un document est un fichier .md")
            continue
        try:
            metas[rel] = fmt.lire_entete(entete(chemin))
        except fmt.ErreurFormat as e:
            erreurs[rel].append(str(e))
        except UnicodeDecodeError:
            erreurs[rel].append("le fichier n'est pas en UTF-8")
    for rel, m in metas.items():
        erreurs[rel] += place(rel, m)
    for rel, e in corpus(metas).items():
        erreurs[rel] += e
    for chemin in sorted(documents.rglob("*.md")) if fichiers is None else fichiers:
        chemin = pathlib.Path(chemin).resolve()
        try:
            rel = chemin.relative_to(documents)
        except ValueError:
            erreurs[pathlib.Path(chemin)].append(
                "le document n'est pas sous documents/"
            )
            continue
        if rel in metas:
            try:
                fmt.lire(open(chemin, encoding="utf-8", newline="").read())
            except fmt.ErreurFormat as e:
                erreurs[rel].append(str(e))
    return {rel: e for rel, e in erreurs.items() if e}, len(metas)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("fichiers", nargs="*", help="fichiers .md ou .tsv à vérifier")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--tout", action="store_true", help="lire tout le corpus en entier")
    mode.add_argument(
        "--depuis", help="lire en entier les documents changés depuis ce commit"
    )
    args = p.parse_args(argv)
    if (args.tout or args.depuis) and args.fichiers:
        p.error("ne pas combiner des fichiers avec --tout ou --depuis")
    if not (args.tout or args.depuis or args.fichiers):
        p.error("indiquer des fichiers, --depuis <ref> ou --tout")
    if args.tout:
        fichiers, fichiers_points = None, None
    elif args.depuis:
        fichiers, fichiers_points = a_verifier(args.depuis)
    else:
        fichiers = [f for f in args.fichiers if not str(f).endswith(".tsv")]
        fichiers_points = [f for f in args.fichiers if str(f).endswith(".tsv")]
    erreurs, n = verifier(fichiers)
    for rel, es in sorted(erreurs.items()):
        for e in es:
            print(f"documents/{rel}: {e}")
    voc = vocabulaires.verifier() | etat.verifier() | points.verifier(fichiers_points)
    for chemin, es in sorted(voc.items()):
        for e in es:
            print(f"{chemin}: {e}")
    lus = n if fichiers is None else len(fichiers)
    print(
        f"{n} en-tête(s), {lus} document(s) lu(s) en entier, {sum(map(len, erreurs.values()))} erreur(s) ; "
        f"vocabulaires, état et points : {sum(map(len, voc.values()))} erreur(s)",
        file=sys.stderr,
    )
    return 1 if erreurs or voc else 0


if __name__ == "__main__":
    sys.exit(main())
