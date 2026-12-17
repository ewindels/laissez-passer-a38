"""Construction de l'index SQLite FTS5 (BM25) pour `/recherche` et export SQL pour Cloudflare D1.

Indexe :
- `catalogue_fts` : documents publiés du catalogue ;
- `series_meta` + `series_fts` : clés, intitulés courants et anciens intitulés de toutes les séries ;
- `texte_fts` (`detail=none`) : titres de sections et noms de tableaux (recherche inter-documents légère,
  sans stocker de corps de texte en base).
"""

import json
import os
import re
import sqlite3
import time
import unicodedata
import urllib.parse

INDEX_REL = os.path.join(".cache", "recherche.sqlite")
_CLES_ED_RE = re.compile(r"`([^`]+)`\s*·\s*(\d{4}(?:–\d{4})?)")
MOT_RE = re.compile(r"[a-z0-9]+")
_MOTS_VIDES = frozenset({
    "a", "au", "aux", "avec", "ce", "ces", "cette", "d", "dans", "de", "des", "dont", "du",
    "en", "est", "et", "l", "la", "le", "les", "ou", "par", "pour", "que", "qui", "s",
    "sa", "sans", "ses", "son", "sont", "sous", "sur", "un", "une",
})

SCHEMA_SQL = """
DROP TABLE IF EXISTS catalogue_fts;
DROP TABLE IF EXISTS docs_meta;
DROP TABLE IF EXISTS series_fts;
DROP TABLE IF EXISTS series_meta;
DROP TABLE IF EXISTS texte_fts;

CREATE TABLE docs_meta (
  doc_num INTEGER PRIMARY KEY,
  id TEXT UNIQUE,
  collection TEXT,
  titre TEXT,
  millesime INTEGER
);

CREATE VIRTUAL TABLE catalogue_fts USING fts5(
  id, collection, titre, sous_titre, emetteur,
  millesime UNINDEXED, type UNINDEXED, lien UNINDEXED,
  tokenize='unicode61 remove_diacritics 2'
);

CREATE TABLE series_meta (
  serie TEXT PRIMARY KEY,
  domaine TEXT,
  nb_cles INTEGER
);

CREATE VIRTUAL TABLE series_fts USING fts5(
  cle, intitule, anciens, serie,
  editions UNINDEXED, lien UNINDEXED,
  tokenize='unicode61 remove_diacritics 2'
);

CREATE VIRTUAL TABLE texte_fts USING fts5(
  titre, doc_num UNINDEXED, bloc_id UNINDEXED, page UNINDEXED,
  tokenize='unicode61 remove_diacritics 2', detail=none
);
"""


def normaliser(texte):
    """Normalise en minuscules sans accents ni ligatures œ/æ (`NFKD`)."""
    if not texte:
        return ""
    s = "".join(c for c in unicodedata.normalize("NFKD", str(texte)) if unicodedata.category(c) != "Mn")
    return s.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae").replace("Æ", "ae").lower()


def extraire_termes(requete):
    """Découpe une requête en termes alphanumériques normalisés, dédupliqués dans l'ordre."""
    vus, out = set(), []
    for m in MOT_RE.finditer(normaliser(requete)):
        t = m.group(0)
        if t not in vus:
            vus.add(t)
            out.append(t)
    return out


def termes_significatifs(termes):
    """Retire les mots vides français s'il reste au moins un terme significatif."""
    sig = [t for t in termes if t not in _MOTS_VIDES]
    return sig or termes


def variantes_terme(t):
    """Variantes morphologiques simples (singulier/pluriel français) pour élargir FTS5."""
    out = [t]
    if len(t) >= 5 and t.endswith("aux"):
        out.append(t[:-3] + "al")
    elif len(t) >= 5 and t.endswith("al"):
        out.append(t[:-2] + "aux")
    elif len(t) >= 5 and t.endswith("s") and not t.endswith(("us", "as", "os", "ss")):
        out.append(t[:-1])
    return out


def _clause_fts(t):
    vars_t = variantes_terme(t)
    if len(vars_t) == 1:
        return f"{vars_t[0]}*"
    return "(" + " OR ".join(f"{v}*" for v in vars_t) + ")"


def radicaux(termes):
    """Radicaux (5–6 caractères) pour repli élargi sur les séries quand la requête exacte ne rend rien."""
    vus, out = set(), []
    for t in termes_significatifs(termes):
        if len(t) >= 7:
            r = t[:min(6, len(t) - 2)]
            if r not in vus:
                vus.add(r)
                out.append(r)
    return out


def fts_query(termes, operateur="AND"):
    """Requête FTS5 sécurisée à partir de termes `[a-z0-9]+` (préfixe `*`, variantes simples, ET ou OR)."""
    sig = termes_significatifs(termes)
    if not sig:
        return ""
    return (" OR " if operateur == "OR" else " AND ").join(_clause_fts(t) for t in sig)


def lire_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def resoudre(root, ref, rel):
    for base in (root, ref):
        if base and os.path.exists(p := os.path.join(base, rel)):
            return p
    return None


def _charger_catalogue(root, ref=None):
    p = os.path.join(root, "catalogue.json")
    if not os.path.isfile(p):
        return []
    raw = lire_json(p)
    docs = raw.get("documents", raw) if isinstance(raw, dict) else raw
    return [
        d for d in docs
        if d.get("collection") and d.get("id")
        and resoudre(root, ref, os.path.join("corpus", d["collection"], d["id"], "document.json"))
    ]


def _editions_cles(root, ref, serie):
    p = resoudre(root, ref, os.path.join("series", serie, "cles.md"))
    if not p:
        return {}
    out = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            if (m := _CLES_ED_RE.search(line)):
                out[m.group(1)] = m.group(2)
    return out


def _lire_titres_doc(doc_dir):
    """Liste légère de `(bloc_id, titre, page)` des sections et tableaux d'un document, sans lire `texte.md`."""
    vues_path = os.path.join(doc_dir, "texte.vues.json")
    if os.path.isfile(vues_path):
        vues = lire_json(vues_path)
        return [
            (bid, info.get("titre") or bid, info.get("page") or 1)
            for bid, info in (vues.get("blocs") or {}).items()
            if info.get("titre") and len(info["titre"].strip()) >= 4
        ], vues.get("titre")
    plan_path = os.path.join(doc_dir, "plan.json")
    if os.path.isfile(plan_path):
        plan = lire_json(plan_path)
        out = [(s["id"], s["titre"], s.get("page") or 1) for s in (plan.get("sections") or ())
               if s.get("titre") and len(s["titre"].strip()) >= 4]
        for t in plan.get("tableaux") or ():
            nom = (t.get("nom") or "").split(" › ")[-1].strip()
            if len(nom) >= 4:
                out.append((t["id"], nom, (t.get("pages") or [1])[0]))
        return out, plan.get("titre")
    blocs_path = os.path.join(doc_dir, "blocs.jsonl")
    if not os.path.isfile(blocs_path):
        return [], None
    out = []
    with open(blocs_path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            b = json.loads(line)
            if b.get("type") == "titre" and len((b.get("texte") or "").strip()) >= 4:
                out.append((b["id"], b["texte"].strip(), b.get("page") or 1))
    return out, None


def indexer(root, ref=None, dest=None, avec_texte=True):
    """Construit l'index SQLite FTS5 (`catalogue_fts`, `series_fts`, `texte_fts`) dans `dest` (défaut :
    `<root>/.cache/recherche.sqlite`), de façon atomique. Rend `(dest, stats)`."""
    t0 = time.time()
    dest = dest or os.path.join(root, INDEX_REL)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = f"{dest}.{os.getpid()}.tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    conn = sqlite3.connect(tmp)
    try:
        conn.executescript(SCHEMA_SQL)
        docs = _charger_catalogue(root, ref)
        docs_rows = [(i, d["id"], d["collection"], d.get("titre") or d["id"], d.get("millesime"))
                     for i, d in enumerate(docs, 1)]
        conn.executemany("INSERT INTO docs_meta VALUES (?,?,?,?,?)", docs_rows)
        cat_rows = [
            (d["id"], d["collection"], d.get("titre") or d["id"], d.get("sous_titre") or "",
             d.get("emetteur") or "", d.get("millesime"), d.get("type") or "",
             f"/corpus/{d['collection']}/{d['id']}/sommaire/racine.md")
            for d in docs
        ]
        conn.executemany("INSERT INTO catalogue_fts VALUES (?,?,?,?,?,?,?,?)", cat_rows)

        n_ser = 0
        sdirs = set()
        for base in (root, ref):
            sd = os.path.join(base, "series") if base else ""
            if sd and os.path.isdir(sd):
                sdirs.update(d for d in os.listdir(sd) if os.path.isfile(os.path.join(sd, d, "serie.json")))
        for serie in sorted(sdirs):
            sp = resoudre(root, ref, os.path.join("series", serie, "serie.json"))
            if not sp:
                continue
            s = lire_json(sp)
            eds = _editions_cles(root, ref, serie)
            mils = sorted({e["millesime"] for e in (s.get("editions") or ()) if isinstance(e, dict) and e.get("millesime")})
            ed_defaut = f"{mils[0]}–{mils[-1]}" if len(mils) >= 2 else (str(mils[0]) if mils else "")
            cles = s.get("cles") or []
            conn.execute("INSERT INTO series_meta VALUES (?,?,?)", (serie, s.get("domaine"), len(cles)))
            rows = [
                (c["cle"], c.get("intitule") or c["cle"], " | ".join(c.get("anciens") or ()), serie,
                 eds.get(c["cle"], ed_defaut), f"/series/{serie}/resume/{urllib.parse.quote(c['cle'], safe='')}.md")
                for c in cles if c.get("cle")
            ]
            conn.executemany("INSERT INTO series_fts VALUES (?,?,?,?,?,?)", rows)
            n_ser += len(rows)

        n_tx = 0
        if avec_texte:
            tx_batch = []
            for doc_num, d in enumerate(docs, 1):
                col, did = d["collection"], d["id"]
                doc_dir = resoudre(root, ref, os.path.join("corpus", col, did))
                if not doc_dir:
                    continue
                titres, _ = _lire_titres_doc(doc_dir)
                for bid, sec_titre, page in titres:
                    tx_batch.append((sec_titre, doc_num, bid, page))
                if len(tx_batch) >= 5000:
                    conn.executemany("INSERT INTO texte_fts VALUES (?,?,?,?)", tx_batch)
                    n_tx += len(tx_batch)
                    tx_batch.clear()
            if tx_batch:
                conn.executemany("INSERT INTO texte_fts VALUES (?,?,?,?)", tx_batch)
                n_tx += len(tx_batch)

        conn.commit()
    finally:
        conn.close()
    os.replace(tmp, dest)
    return dest, {"catalogue": len(cat_rows), "series": n_ser, "texte": n_tx, "duree": round(time.time() - t0, 2)}


def exporter_d1(sqlite_path, sql_path):
    """Exporte `sqlite_path` en script SQL (schéma + `INSERT`) importable dans Cloudflare D1."""
    conn = sqlite3.connect(sqlite_path)
    try:
        with open(sql_path, "w", encoding="utf-8") as f:
            f.write(SCHEMA_SQL.strip() + "\n")
            for table in ("docs_meta", "catalogue_fts", "series_meta", "series_fts", "texte_fts"):
                for row in conn.execute(f"SELECT * FROM {table}"):
                    vals = ",".join("NULL" if v is None else str(v) if isinstance(v, (int, float))
                                    else "'" + str(v).replace("'", "''") + "'" for v in row)
                    f.write(f"INSERT INTO {table} VALUES ({vals});\n")
    finally:
        conn.close()
    return sql_path
