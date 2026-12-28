"""Compile le corpus (`documents/`, `points/`, `referentiels/vocabulaires/`) en une base SQLite unique.

Usage (depuis la racine du corpus) :
    python -m outils.exporter                       # écrit `.cache/a38.sqlite`
    python -m outils.exporter --sortie /chemin.db

Ce module ne dépend que de la bibliothèque standard, de PyYAML (via `outils/format.py`) et des lecteurs du
corpus (`outils/format.py`, `outils/points.py`, `outils/vocabulaires.py`).
"""

import argparse
import datetime
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import time

from outils import format as fmt
from outils import points as op

RACINE = pathlib.Path(__file__).resolve().parent.parent
DEFAUT = RACINE / ".cache" / "a38.sqlite"

_PAGE = re.compile(r"^<!-- p\. (\d+) -->$", re.M)
_BLOC_ID = re.compile(r'^<!-- (tableau|figure|encadre|champs)\b[^>]*\bid=(?:"([^"]+)"|(\S+))', re.M)

SCHEMA = """
CREATE TABLE meta (
    cle TEXT PRIMARY KEY,
    valeur TEXT NOT NULL
);

CREATE TABLE documents (
    id TEXT PRIMARY KEY,
    chemin TEXT NOT NULL,
    titre TEXT NOT NULL,
    sous_titre TEXT,
    emetteur TEXT,
    millesime INTEGER NOT NULL,
    serie TEXT,
    type TEXT,
    date_publication TEXT,
    langue TEXT,
    page_publication TEXT,
    url TEXT,
    sha256 TEXT NOT NULL,
    pages INTEGER,
    regime TEXT,
    licence TEXT
);

CREATE TABLE blocs (
    doc TEXT NOT NULL,
    id TEXT NOT NULL,
    type TEXT NOT NULL,
    PRIMARY KEY (doc, id)
) WITHOUT ROWID;

CREATE TABLE points (
    rowid INTEGER PRIMARY KEY,
    id TEXT NOT NULL,
    valeur REAL NOT NULL,
    tolerance REAL NOT NULL,
    doc TEXT NOT NULL,
    bloc TEXT NOT NULL,
    rangee INTEGER NOT NULL,
    colonne INTEGER NOT NULL,
    brut TEXT NOT NULL,
    sens TEXT NOT NULL,
    rattachement TEXT NOT NULL
);

CREATE TABLE point_tags (
    cle TEXT NOT NULL,
    valeur TEXT NOT NULL,
    point_rowid INTEGER NOT NULL,
    rattachement INTEGER NOT NULL,
    PRIMARY KEY (cle, valeur, point_rowid)
) WITHOUT ROWID;

CREATE TABLE vocabulaires (
    cle TEXT NOT NULL,
    valeur TEXT NOT NULL,
    nom TEXT NOT NULL,
    PRIMARY KEY (cle, valeur)
) WITHOUT ROWID;
"""


def _git_head(racine):
    try:
        r = subprocess.run(
            ["git", "-C", str(racine), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
        return r.stdout.strip()
    except Exception:
        return ""


def exporter(sortie=DEFAUT, racine=RACINE):
    """Compile `documents/`, `points/` et `referentiels/vocabulaires/` dans la base SQLite `sortie`."""
    t0 = time.monotonic()
    racine = pathlib.Path(racine)
    sortie = pathlib.Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    tmp = sortie.with_suffix(sortie.suffix + ".tmp")
    if tmp.exists():
        tmp.unlink()

    vocs = op.charger_vocabulaires(racine)
    docs_dir = racine / "documents"
    pts_dir = racine / "points"

    conn = sqlite3.connect(str(tmp))
    try:
        conn.execute("PRAGMA journal_mode = OFF")
        conn.execute("PRAGMA synchronous = OFF")
        conn.executescript(SCHEMA)

        # 1. Vocabulaires
        voc_rows = []
        for cle, v in sorted(vocs.items()):
            for vid, info in sorted((v.get("valeurs") or {}).items()):
                voc_rows.append((cle, str(vid), str(info.get("nom") or vid)))
        conn.executemany("INSERT INTO vocabulaires VALUES (?, ?, ?)", voc_rows)

        # 2. Documents et ancres (tableaux, régions champs, nombre de pages)
        doc_rows = []
        bloc_rows = []
        md_par_rel = {}
        for md in sorted(docs_dir.rglob("*.md")):
            rel = md.relative_to(docs_dir).as_posix()
            texte = md.read_text(encoding="utf-8")
            meta = fmt.lire_entete(texte)
            doc_id = meta["id"]
            src = meta.get("source") or {}
            reut = meta.get("reutilisation") or {}
            pages_meta = src.get("pages")
            pages_max = max((int(m.group(1)) for m in _PAGE.finditer(texte)), default=0)
            pages = max(pages_meta or 0, pages_max) or None
            date_pub = meta.get("date_publication")
            doc_rows.append(
                (
                    doc_id,
                    rel,
                    meta["titre"],
                    meta.get("sous_titre"),
                    meta.get("emetteur"),
                    meta["millesime"],
                    meta.get("serie"),
                    meta.get("type"),
                    str(date_pub) if date_pub is not None else None,
                    meta.get("langue"),
                    src.get("page_publication"),
                    src.get("url"),
                    src["sha256"],
                    pages,
                    reut.get("regime"),
                    reut.get("licence"),
                )
            )
            for m in _BLOC_ID.finditer(texte):
                bloc_rows.append((doc_id, m.group(2) or m.group(3), m.group(1)))
            if (pts_dir / rel).with_suffix(".tsv").exists():
                md_par_rel[rel] = (doc_id, texte)

        conn.executemany(
            "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            doc_rows,
        )
        conn.executemany("INSERT INTO blocs VALUES (?, ?, ?)", bloc_rows)

        # 3. Points compilés + index inversé des tags
        n_points = 0
        n_docs_pts = 0
        pt_rows = []
        tag_rows = []
        cur_rowid = 0
        for rel, (doc_id, md_texte) in sorted(md_par_rel.items()):
            tsv_path = (pts_dir / rel).with_suffix(".tsv")
            tsv_texte = tsv_path.read_text(encoding="utf-8")
            pts, erreurs = op.compiler(doc_id, tsv_texte, md_texte, vocs)
            if erreurs:
                raise RuntimeError(f"points/{rel[:-3]}.tsv : {'; '.join(erreurs[:5])}")
            n_docs_pts += 1
            for p in pts:
                cur_rowid += 1
                pt_rows.append(
                    (
                        cur_rowid,
                        p["id"],
                        p["valeur"],
                        p["tolerance"],
                        p["doc"],
                        p["tableau"],
                        p["rangee"],
                        p["colonne"],
                        p["brut"],
                        json.dumps(p["sens"], ensure_ascii=False, separators=(",", ":")),
                        json.dumps(p["rattachement"], ensure_ascii=False, separators=(",", ":")),
                    )
                )
                for k, v in p["sens"].items():
                    tag_rows.append((k, str(v), cur_rowid, 0))
                for k, v in p["rattachement"].items():
                    tag_rows.append((k, str(v), cur_rowid, 1))
            n_points += len(pts)

        conn.executemany(
            "INSERT INTO points VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", pt_rows
        )
        conn.executemany("INSERT INTO point_tags VALUES (?, ?, ?, ?)", tag_rows)

        conn.execute("CREATE INDEX idx_points_doc ON points (doc)")

        conn.executemany(
            "INSERT INTO meta VALUES (?, ?)",
            [
                ("genere_le", datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")),
                ("commit", _git_head(racine)),
                ("nb_documents", str(len(doc_rows))),
                ("nb_blocs", str(len(bloc_rows))),
                ("nb_documents_points", str(n_docs_pts)),
                ("nb_points", str(n_points)),
            ],
        )
        conn.commit()
    except Exception:
        conn.close()
        if tmp.exists():
            tmp.unlink()
        raise
    conn.close()
    os.replace(tmp, sortie)
    duree = time.monotonic() - t0
    return {
        "sortie": str(sortie),
        "octets": sortie.stat().st_size,
        "documents": len(doc_rows),
        "blocs": len(bloc_rows),
        "documents_points": n_docs_pts,
        "points": n_points,
        "duree": duree,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sortie", type=pathlib.Path, default=DEFAUT, help=f"fichier SQLite (défaut : {DEFAUT})")
    args = ap.parse_args(argv)
    res = exporter(args.sortie)
    mo = res["octets"] / (1024 * 1024)
    print(
        f"{res['documents']} documents ({res['blocs']} blocs), "
        f"{res['points']} points ({res['documents_points']} docs) -> "
        f"{res['sortie']} ({mo:.1f} Mo, {res['duree']:.1f} s)"
    )


if __name__ == "__main__":
    main()
