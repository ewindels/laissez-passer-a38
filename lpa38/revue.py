"""Relecture d'une extraction par un modèle léger : préparation des lots, fusion des constats, images.

La relecture ne modifie jamais le corpus. Elle produit des constats, que l'humain trie :
règle du parseur, correction à la main, ou faux positif.

    dist/revue/<doc-id>/lots/lot-001.md          un lot de pages en Markdown, à relire
    dist/revue/<doc-id>/constats/lot-001.json    les constats du relecteur pour ce lot
    dist/revue/<doc-id>/pages/061.png            l'image d'une page, au besoin (revue-pages)
    dist/revue/<doc-id>/verifs/page-061.json     les verdicts sur les constats de cette page (revue-verdict)
    revues/<doc-id>.jsonl                        les constats fusionnés et vérifiés (versionné)
"""

import argparse
import datetime
import glob
import json
import os
import re

from . import depot
from .markdown import render_markdown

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
    "incoherence": "le document se contredit, un nombre est hors d'échelle, ou une phrase n'a pas de sens",
    "faute-apparente": "un mot qui n'existe pas : faute de frappe du PDF, ou ligature, accent ou coupure perdus",
    "coquille-source": "une coquille de forme du document lui-même, à corriger pour la lecture",
    "autre": "toute autre chose qui ressemble à un défaut d'extraction",
}
GRAVITES = ("haute", "moyenne", "basse")
VERDICTS = ("confirme", "infirme", "incertain")
PISTES = ("regle-parseur", "correction-a-la-main", "coquille-source", "orthographe-source", "incoherence-source",
          "a-trancher")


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


def prepare(entry, root, pages_spec=None, max_chars=12000, mode=None):
    """Découpe le Markdown en lots.

    Une relecture déjà préparée n'est jamais effacée en silence : `mode="ajouter"` ajoute des lots à
    la suite (une seconde passe sur d'autres pages), `mode="nouvelle"` repart de zéro (lots, constats
    et verdicts effacés).
    """
    from .__main__ import doc_dir, load_output
    p = _paths(root, entry["id"])
    for k in ("lots", "constats", "pages", "verifs"):
        os.makedirs(p[k], exist_ok=True)
    index_path = os.path.join(p["base"], "lots.json")
    previous = _load_json(index_path)["lots"] if os.path.exists(index_path) else []
    if previous and mode is None:
        raise SystemExit(f"une relecture est déjà préparée ({len(previous)} lot(s)) : --ajouter pour une passe de plus,"
                         " --nouvelle pour tout effacer.")
    if mode != "ajouter":
        previous = []
        for f in glob.glob(os.path.join(p["lots"], "*.md")) + glob.glob(os.path.join(p["constats"], "*.json")) \
                + glob.glob(os.path.join(p["verifs"], "*.json")):
            os.remove(f)
    blocks, records = load_output(entry)
    meta = _load_json(os.path.join(doc_dir(entry), "document.json"))
    # les relecteurs citent les blocs : leurs lots portent les identifiants, que texte.md n'a pas
    md = render_markdown(meta, blocks, records, ids=True)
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
    done = {n for l in previous for n in l["pages"]}
    lots = [[n for n in lot if n not in done] for lot in lots]
    lots = [lot for lot in lots if lot]
    index = list(previous)
    for i, lot in enumerate(lots, len(previous) + 1):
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
    with open(index_path, "w") as f:
        json.dump({"document": entry["id"], "lots": index, "types": TYPES}, f, ensure_ascii=False, indent=1)
    return index[len(previous):]


def _load_json(path):
    with open(path) as f:
        txt = f.read().strip()
    # tolère un bloc de code Markdown autour du JSON
    txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt)
    return json.loads(txt)


def merge(entry, root, modele, force=False):
    """Valide les constats des lots et leurs verdicts, et écrit revues/<doc-id>.jsonl."""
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
                "proposition": c.get("proposition"), "indice": c.get("indice"),
                "repete_dans_le_lot": bool(c.get("repete_dans_le_lot")),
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
                if v.get("piste") in PISTES:
                    f["piste"] = v["piste"]
    run = {"revue": datetime.datetime.now().isoformat(timespec="minutes"), "modele": modele,
           "document": entry["id"], "lots": len(index), "pages": sum(len(l["pages"]) for l in index)}
    os.makedirs(os.path.join(root, "revues"), exist_ok=True)
    out = os.path.join(root, "revues", f"{entry['id']}.jsonl")
    if os.path.exists(out) and not force:
        before = sum(1 for l in open(out) if l.strip()) - 1
        if len(findings) < before:
            raise SystemExit(f"{os.path.relpath(out, root)} a {before} constat(s), la fusion n'en trouve que {len(findings)}"
                             f" (lots effacés ?) : rien n'est écrit. --forcer pour écraser.")
    with open(out, "w") as f:
        f.write(json.dumps({"_revue": run}, ensure_ascii=False) + "\n")
        for x in findings:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return run, findings, problems, out


def _pdf_context(text, extrait, width=90):
    """Le passage du texte brut du PDF qui ressemble le plus à l'extrait cité par le relecteur."""
    norm = lambda x: re.sub(r"[*_`|<>]|\{#[^}]*\}", " ", x)
    toks = {t.strip(".,") for t in re.findall(r"[\wÀ-ÿ°’'.,-]{4,}", norm(extrait or ""))}
    word = lambda t: re.compile(r"(?<![\w])" + re.escape(t) + r"(?![\w])")
    found = [(len(word(t).findall(text)), not any(ch.isdigit() for ch in t), -len(t), t) for t in toks if len(t) >= 4]
    found = [f for f in found if f[0]]
    if not found:
        return None
    best = min(found)  # le mot le plus rare de la page, puis le plus long : il situe l'extrait
    t = best[3]
    i = word(t).search(text).start()
    a = max(0, i - width)
    return best[:3], text[a:i + len(t) + width].replace("\n", " ⏎ ")


def constats(entry, root, only_open=True):
    """Chaque constat, avec la sortie du bloc et le passage correspondant du texte brut du PDF."""
    import pymupdf
    from .__main__ import load_output
    path = os.path.join(root, "revues", f"{entry['id']}.jsonl")
    rows = [json.loads(l) for l in open(path)][1:]
    blocks, _ = load_output(entry)
    ids = {b["id"]: b for b in blocks}
    doc = pymupdf.open(depot.source_path(root, entry["fichier_local"]))
    shown = 0
    for f in rows:
        if only_open and f.get("verdict"):
            continue
        shown += 1
        print(f"== {f['id']} · page {f['page']} · {f['bloc']} · {f['type']} ({f['gravite']})")
        print(f"   constat : {f['constat']}")
        print(f"   extrait : {f['extrait']}")
        if f.get("indice"):
            print(f"   indice  : {f['indice']}")
        b = ids.get(f["bloc"])
        pages = [f["page"]] + ([s["page"] for s in b.get("suite", [])] if b else [])
        hits = []
        for pg in pages:
            if pg and 1 <= pg <= doc.page_count:
                r = _pdf_context(doc[pg - 1].get_text(), f["extrait"])
                if r:
                    hits.append((r[0], pg, r[1]))
        if hits:
            _, pg, ctx = min(hits)
            print(f"   PDF p.{pg} : …{ctx}…")
        else:
            print("   PDF : extrait introuvable tel quel ; regarde la page (lpa38 page … --pdf) ou son image (revue-pages)")
    print(f"{shown} constat(s) à trancher" if only_open else f"{shown} constat(s)")
    return 0


def verdict(entry, root, fid, value, explication, piste=None):
    """Enregistre le verdict d'un constat dans verifs/page-NNN.json, puis il suffit de refusionner."""
    if value not in VERDICTS:
        raise SystemExit(f"verdict inconnu : {value} ({', '.join(VERDICTS)})")
    path = os.path.join(root, "revues", f"{entry['id']}.jsonl")
    rows = {r.get("id"): r for r in map(json.loads, open(path))}
    if fid not in rows:
        raise SystemExit(f"constat inconnu : {fid}")
    p = _paths(root, entry["id"])
    os.makedirs(p["verifs"], exist_ok=True)
    page = rows[fid]["page"]
    vpath = os.path.join(p["verifs"], f"page-{int(page):03d}.json")
    data = _load_json(vpath) if os.path.exists(vpath) else {"page": page, "verdicts": []}
    data["verdicts"] = [v for v in data["verdicts"] if v.get("id") != fid]
    data["verdicts"].append({"id": fid, "verdict": value, "piste": piste, "explication": explication})
    with open(vpath, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{fid} : {value}" + (f" ({piste})" if piste else "") + f" -> {os.path.relpath(vpath, root)}")
    return 0


def render_pages(entry, root, pages):
    import pymupdf
    p = _paths(root, entry["id"])
    os.makedirs(p["pages"], exist_ok=True)
    doc = pymupdf.open(depot.source_path(root, entry["fichier_local"]))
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
        g = ap.add_mutually_exclusive_group()
        g.add_argument("--ajouter", action="store_true", help="ajouter des lots à une relecture déjà préparée")
        g.add_argument("--nouvelle", action="store_true", help="effacer la relecture préparée et repartir de zéro")
        a = ap.parse_args(rest)
        index = prepare(cat[a.doc_id], root, a.pages, a.max_car,
                        "ajouter" if a.ajouter else "nouvelle" if a.nouvelle else None)
        print(f"{len(index)} lot(s), {sum(len(l['pages']) for l in index)} page(s)")
        for l in index:
            print(f"  {l['lot']}  pages {l['pages'][0]}-{l['pages'][-1]}  {l['caracteres']} car.  -> {l['constats']}")
    elif cmd == "revue-fusionner":
        ap = argparse.ArgumentParser(prog="lpa38 revue-fusionner")
        ap.add_argument("doc_id")
        ap.add_argument("--modele", default="haiku")
        ap.add_argument("--forcer", action="store_true")
        a = ap.parse_args(rest)
        run, findings, problems, out = merge(cat[a.doc_id], root, a.modele, a.forcer)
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
            print("  pages à vérifier :", ",".join(map(str, pages)),
                  f"\n  -> python -m lpa38 revue-constats {a.doc_id}, puis revue-verdict pour chaque constat")
    elif cmd == "revue-constats":
        return constats(cat[rest[0]], root, only_open="--tous" not in rest)
    elif cmd == "revue-verdict":
        ap = argparse.ArgumentParser(prog="lpa38 revue-verdict")
        ap.add_argument("doc_id")
        ap.add_argument("id")
        ap.add_argument("verdict", choices=VERDICTS)
        ap.add_argument("explication")
        ap.add_argument("--piste", default=None, choices=list(PISTES))
        a = ap.parse_args(rest)
        return verdict(cat[a.doc_id], root, a.id, a.verdict, a.explication, a.piste)
    elif cmd == "revue-pages":
        doc_id, spec = rest[0], rest[1]
        for path in render_pages(cat[doc_id], root, _pages_spec(spec)):
            print(path)
    return 0
