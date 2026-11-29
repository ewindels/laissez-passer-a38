"""Relecture d'une extraction par un modèle léger : préparation des lots, fusion des constats, images.

La relecture ne modifie jamais le corpus. Elle produit des constats, que l'humain trie :
règle du parseur, correction à la main, ou faux positif.

    dist/revue/<doc-id>/lots/lot-001.md          un lot de pages en Markdown, à relire
    dist/revue/<doc-id>/constats/lot-001.json    les constats du relecteur pour ce lot
    dist/revue/<doc-id>/pages/061.png            l'image d'une page à vérifier (passe 2)
    dist/revue/<doc-id>/verifs/page-061.json     les verdicts sur les constats de cette page
    revues/<doc-id>.jsonl                        les constats fusionnés et vérifiés (versionné)
"""

import argparse
import datetime
import glob
import json
import os
import re

TYPES = {
    "phrase-coupee": "un paragraphe s'arrête au milieu d'une phrase, ou une phrase est coupée en deux blocs",
    "titre-non-reconnu": "un intitulé qui a l'air d'un titre est rendu comme un paragraphe",
    "faux-titre": "un texte rendu comme titre n'en est pas un (phrase, fragment, chiffre)",
    "ordre-du-texte": "des morceaux de texte semblent dans le désordre",
    "mots-colles-ou-coupes": "des mots collés, coupés ou dupliqués par l'extraction",
    "tableau-colonnes": "des valeurs semblent dans la mauvaise colonne, ou le nombre de cellules ne colle pas",
    "tableau-en-tete": "en-tête de tableau incomplet, mal fusionné, ou rangée d'en-tête restée dans les lignes",
    "tableau-coupe": "un tableau semble coupé en deux, ou deux tableaux semblent collés",
    "texte-manquant": "il semble manquer du texte (phrase sans fin, liste interrompue, total sans lignes)",
    "valeur-suspecte": "un nombre ou une date paraît mal lu (chiffres collés, signe perdu, unité absente)",
    "note-ou-renvoi": "un appel de note, une note ou un renvoi du sommaire semble mal relié",
    "coquille-source": "une coquille de forme du document lui-même, à corriger pour la lecture",
    "autre": "toute autre chose qui ressemble à un défaut d'extraction",
}
GRAVITES = ("haute", "moyenne", "basse")
VERDICTS = ("confirme", "infirme", "incertain")


def _paths(root, doc_id):
    base = os.path.join(root, "dist", "revue", doc_id)
    return {k: os.path.join(base, k) for k in ("lots", "constats", "pages", "verifs")} | {"base": base}


def _pages_spec(spec):
    pages = set()
    for part in (spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            pages.update(range(int(a), int(b) + 1))
        else:
            pages.add(int(part))
    return pages


def split_pages(markdown):
    """Découpe le Markdown d'un document par page, d'après les marqueurs <!-- page N -->."""
    parts = re.split(r"^<!-- page (\d+) -->\s*$", markdown, flags=re.M)
    head, pages = parts[0], {}
    for i in range(1, len(parts), 2):
        pages[int(parts[i])] = parts[i + 1].strip()
    return head, pages


def prepare(entry, root, pages_spec=None, max_chars=12000):
    from .__main__ import doc_dir
    p = _paths(root, entry["id"])
    for k in ("lots", "constats", "pages", "verifs"):
        os.makedirs(p[k], exist_ok=True)
    for f in glob.glob(os.path.join(p["lots"], "*.md")) + glob.glob(os.path.join(p["constats"], "*.json")):
        os.remove(f)
    md = open(os.path.join(doc_dir(entry), "texte.md")).read()
    _, pages = split_pages(md)
    wanted = _pages_spec(pages_spec) or set(pages)
    lots, cur, size = [], [], 0
    for n in sorted(pages):
        if n not in wanted:
            continue
        text = pages[n]
        if cur and (size + len(text) > max_chars or n != cur[-1] + 1):
            lots.append(cur)
            cur, size = [], 0
        cur.append(n)
        size += len(text)
    if cur:
        lots.append(cur)
    index = []
    for i, lot in enumerate(lots, 1):
        name = f"lot-{i:03d}"
        body = [f"<!-- document {entry['id']} · {name} · pages {lot[0]} à {lot[-1]} -->", ""]
        for n in lot:
            body += [f"<!-- page {n} -->", "", pages[n], ""]
        path = os.path.join(p["lots"], f"{name}.md")
        with open(path, "w") as f:
            f.write("\n".join(body))
        index.append({"lot": name, "pages": lot, "fichier": os.path.relpath(path, root),
                      "constats": os.path.relpath(os.path.join(p["constats"], f"{name}.json"), root),
                      "caracteres": sum(len(pages[n]) for n in lot)})
    with open(os.path.join(p["base"], "lots.json"), "w") as f:
        json.dump({"document": entry["id"], "lots": index, "types": TYPES}, f, ensure_ascii=False, indent=1)
    return index


def _load_json(path):
    with open(path) as f:
        txt = f.read().strip()
    # tolère un bloc de code Markdown autour du JSON
    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt)
    return json.loads(txt)


def merge(entry, root, modele):
    """Valide les constats des lots et les verdicts de la passe 2, et écrit revues/<doc-id>.jsonl."""
    from .__main__ import doc_dir, load_output
    p = _paths(root, entry["id"])
    blocks, _ = load_output(entry)
    ids = {b["id"]: b for b in blocks}
    meta = json.load(open(os.path.join(doc_dir(entry), "document.json")))
    index = json.load(open(os.path.join(p["base"], "lots.json")))["lots"]
    findings, problems = [], []
    for lot in index:
        path = os.path.join(root, lot["constats"])
        if not os.path.exists(path):
            problems.append(f"{lot['lot']} : pas de constats (fichier absent)")
            continue
        try:
            data = _load_json(path)
        except json.JSONDecodeError as e:
            problems.append(f"{lot['lot']} : JSON illisible ({e})")
            continue
        for n, c in enumerate(data.get("constats", []), 1):
            fid = f"{lot['lot']}-{n:02d}"
            err = []
            if c.get("type") not in TYPES:
                err.append(f"type inconnu {c.get('type')!r}")
                c["type"] = "autre"
            if c.get("gravite") not in GRAVITES:
                c["gravite"] = "moyenne"
            if c.get("bloc") and c["bloc"] not in ids:
                err.append(f"bloc inconnu {c['bloc']!r}")
            page = c.get("page") or (ids[c["bloc"]]["page"] if c.get("bloc") in ids else None)
            if page not in lot["pages"]:
                page = lot["pages"][0] if page is None else page
            texte_bloc = ids[c["bloc"]].get("texte", "") if c.get("bloc") in ids else ""
            findings.append({
                "id": fid, "lot": lot["lot"], "page": page, "bloc": c.get("bloc"), "type": c["type"],
                "gravite": c["gravite"], "constat": c.get("constat", ""), "extrait": c.get("extrait", ""),
                "proposition": c.get("proposition"), "repete_dans_le_lot": bool(c.get("repete_dans_le_lot")),
                "anomalies_de_forme": err, "verdict": None,
                "contexte": {"version_parseur": meta["extraction"]["version"], "date_extraction": meta["extraction"]["date"],
                             "debut_texte_bloc": texte_bloc[:80]},
            })
    by_id = {f["id"]: f for f in findings}
    for vpath in sorted(glob.glob(os.path.join(p["verifs"], "page-*.json"))):
        try:
            data = _load_json(vpath)
        except json.JSONDecodeError as e:
            problems.append(f"{os.path.basename(vpath)} : JSON illisible ({e})")
            continue
        for v in data.get("verdicts", []):
            f = by_id.get(v.get("id"))
            if f and v.get("verdict") in VERDICTS:
                f["verdict"] = v["verdict"]
                f["verification"] = v.get("explication", "")
                if v.get("piste") in ("regle-parseur", "correction-a-la-main", "coquille-source", "a-trancher"):
                    f["piste"] = v["piste"]
    run = {"revue": datetime.datetime.now().isoformat(timespec="minutes"), "modele": modele,
           "document": entry["id"], "lots": len(index), "pages": sum(len(l["pages"]) for l in index)}
    os.makedirs(os.path.join(root, "revues"), exist_ok=True)
    out = os.path.join(root, "revues", f"{entry['id']}.jsonl")
    with open(out, "w") as f:
        f.write(json.dumps({"_revue": run}, ensure_ascii=False) + "\n")
        for x in findings:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return run, findings, problems, out


def render_pages(entry, root, pages):
    import pymupdf
    p = _paths(root, entry["id"])
    os.makedirs(p["pages"], exist_ok=True)
    doc = pymupdf.open(os.path.join(root, entry["fichier_local"]))
    out = []
    for n in sorted(pages):
        path = os.path.join(p["pages"], f"{n:03d}.png")
        doc[n - 1].get_pixmap(matrix=pymupdf.Matrix(1.6, 1.6)).save(path)
        out.append(os.path.relpath(path, root))
    return out


def main(cmd, rest, cat, root):
    if cmd == "revue-preparer":
        ap = argparse.ArgumentParser(prog="lpa38 revue-preparer")
        ap.add_argument("doc_id")
        ap.add_argument("--pages", default=None, help="par exemple 5-16,21,48-49")
        ap.add_argument("--max-car", type=int, default=12000, help="taille maximale d'un lot, en caractères")
        a = ap.parse_args(rest)
        index = prepare(cat[a.doc_id], root, a.pages, a.max_car)
        print(f"{len(index)} lot(s), {sum(len(l['pages']) for l in index)} page(s)")
        for l in index:
            print(f"  {l['lot']}  pages {l['pages'][0]}-{l['pages'][-1]}  {l['caracteres']} car.  -> {l['constats']}")
    elif cmd == "revue-fusionner":
        ap = argparse.ArgumentParser(prog="lpa38 revue-fusionner")
        ap.add_argument("doc_id")
        ap.add_argument("--modele", default="haiku")
        a = ap.parse_args(rest)
        run, findings, problems, out = merge(cat[a.doc_id], root, a.modele)
        print(f"{len(findings)} constat(s) sur {run['pages']} page(s) -> {os.path.relpath(out, root)}")
        for pb in problems:
            print("  ! " + pb)
        by_type = {}
        for f in findings:
            by_type[f["type"]] = by_type.get(f["type"], 0) + 1
        for t, n in sorted(by_type.items(), key=lambda x: -x[1]):
            print(f"  {n:3d}  {t}")
        verdicts = {}
        for f in findings:
            verdicts[f["verdict"]] = verdicts.get(f["verdict"], 0) + 1
        print("  verdicts :", verdicts)
        pages = sorted({f["page"] for f in findings if f["verdict"] is None and f["page"]})
        if pages:
            print("  pages à vérifier (passe 2) :", ",".join(map(str, pages)))
    elif cmd == "revue-pages":
        doc_id, spec = rest[0], rest[1]
        for path in render_pages(cat[doc_id], root, _pages_spec(spec)):
            print(path)
    return 0
