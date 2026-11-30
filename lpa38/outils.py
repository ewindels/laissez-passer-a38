"""Outils de diagnostic et de préparation, pour éviter les scripts écrits à la volée.

    page <doc-id> <n> [--pdf] [--complet] [--spans] [--filets] [--y 300-520]
                                                une page : couverture, blocs, tableaux ; texte brut, lignes avec
                                                position et style, filets dessinés (pour une règle du parseur)
    diff-corpus [<doc-id>…] [--max 40]          ce que la sortie a changé depuis le dernier commit, bloc par bloc
    attentes-trier <doc-id> [--retirer …]       lister les attentes numérotées, en retirer
    attentes-ajouter <doc-id> '<json>'… | --lot f.jsonl     ajouter des attentes vérifiées sur la sortie

`catalogue_ajouter` et `attentes_proposer` servent à `lpa38 ingerer`.
"""

import collections
import difflib
import json
import os
import re
import subprocess
import sys

from . import attentes as attentes_mod
from . import depot, sortie


def _short(v, n=110):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    s = s.replace("\n", " ")
    return s if len(s) <= n else s[:n - 1] + "…"


# ---------------------------------------------------------------- page

def _spans(pg, ymin=None, ymax=None):
    """Les lignes de la page avec leur position et leur style : ce qu'une règle du parseur voit."""
    print("\n---- lignes, de haut en bas (y0 x0–x1 · taille police · texte) ----")
    rows = []
    for b in pg.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            x0, y0, x1, y1 = ln["bbox"]
            if (ymin is not None and y1 < ymin) or (ymax is not None and y0 > ymax):
                continue
            sp = [s for s in ln["spans"] if s["text"].strip()]
            if not sp:
                continue
            styles = sorted({f"{s['size']:.1f} {s['font']}" for s in sp})
            text = "".join(s["text"] for s in ln["spans"])
            rows.append((round(y0), x0, f"  {y0:6.1f} {x0:5.1f}–{x1:5.1f} · {' / '.join(styles)[:48]:48s} · {_short(text, 70)}"))
    for _, _, line in sorted(rows):
        print(line)


def _filets(pg, ymin=None, ymax=None):
    """Les filets dessinés (traits et rectangles fins), regroupés : horizontaux par y, verticaux par x."""
    hs, vs = [], []
    for d in pg.get_drawings():
        for it in d["items"]:
            if it[0] == "l":
                a, b = it[1], it[2]
                r = (min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y))
            elif it[0] == "re":
                q = it[1]
                r = (q.x0, q.y0, q.x1, q.y1)
            else:
                continue
            w, h = r[2] - r[0], r[3] - r[1]
            if h <= 2.5 and w > 3:
                hs.append(((r[1] + r[3]) / 2, r[0], r[2]))
            elif w <= 2.5 and h > 3:
                vs.append(((r[0] + r[2]) / 2, r[1], r[3]))
    keep = lambda y0, y1: (ymin is None or y1 >= ymin) and (ymax is None or y0 <= ymax)
    print(f"\n---- filets horizontaux ({len(hs)}) : y · x0–x1 ----")
    for y, a, b in sorted(hs):
        if keep(y, y):
            print(f"  {y:6.1f} · {a:5.1f}–{b:5.1f}")
    cols = {}
    for x, a, b in vs:
        if keep(a, b):
            cols.setdefault(round(x), []).append((a, b))
    print(f"\n---- filets verticaux ({len(vs)}) : x · étendue en y ----")
    for x in sorted(cols):
        segs = sorted(cols[x])
        print(f"  {x:5d} · {segs[0][0]:.1f}–{max(b for _, b in segs):.1f} ({len(segs)} segment(s))")


def page(entry, root, out_dir, n, show_pdf=False, full=False, spans=False, filets=False, ymin=None, ymax=None):
    blocks = [json.loads(l) for l in open(os.path.join(out_dir, "blocs.jsonl"))]
    ctrl = json.load(open(os.path.join(out_dir, "controles.json")))
    cov = next((c for c in ctrl["couverture_par_page"] if c["page"] == n), None)
    print(f"{entry['id']} · page {n}")
    if cov:
        print(f"  couverture : {cov['caracteres']} car., {cov['manquants']} manquant(s), {cov['en_trop']} en trop"
              + (f"\n    manquants : {cov['manquants_car']}" if cov.get("manquants_car") else "")
              + (f"\n    en trop   : {cov['en_trop_car']}" if cov.get("en_trop_car") else ""))
    here = [b for b in blocks if b["page"] == n]
    cont = [b for b in blocks if any(s["page"] == n for s in b.get("suite", []))]
    for b in cont:
        print(f"  (suite de {b['id']}, commencé page {b['page']})")
    for b in here:
        if b["type"] == "tableau":
            t = sortie.load_tables(out_dir)[b["id"]]
            pages = f" pages {t['pages'][0]}-{t['pages'][-1]}" if len(t["pages"]) > 1 else ""
            print(f"  {b['id']:9s} tableau {len(t['lignes'])} lignes{pages}"
                  + (f", {len(t['groupes'])} groupes" if t.get("groupes") else "")
                  + (f", unité {t['unite']}" if t.get("unite") else ""))
            print(f"      colonnes : {[_short(c, 40) for c in t['colonnes']] or 'SANS EN-TÊTE'}")
            rows = t["lignes"] if full else t["lignes"][:3]
            for i, r in enumerate(rows):
                print(f"      [{i}] {[_short(c, 40) for c in r]}")
            if not full and len(t["lignes"]) > 3:
                print(f"      … {len(t['lignes']) - 3} lignes de plus (--complet)")
        else:
            txt = b.get("texte") or (f"{len(b.get('entrees', []))} entrées" if b["type"] == "sommaire" else
                                     " ; ".join(f"{c['libelle']} : {c['valeur']}" for c in b.get("champs", [])))
            extra = f" n{b['niveau']}" if b.get("niveau") else ""
            corr = f" ({len(b['corrections'])} corr.)" if b.get("corrections") else ""
            print(f"  {b['id']:9s} {b['type']}{extra}{corr} : {txt if full else _short(txt)}")
    if show_pdf or spans or filets:
        import pymupdf
        doc = pymupdf.open(depot.source_path(root, entry["fichier_local"]))
        pg = doc[n - 1]
        print(f"\n(page de {pg.rect.width:.0f} × {pg.rect.height:.0f} pt)")
        if show_pdf:
            print("\n---- texte brut du PDF ----")
            print(pg.get_text())
        if spans:
            _spans(pg, ymin, ymax)
        if filets:
            _filets(pg, ymin, ymax)
    return 0


# ---------------------------------------------------------------- diff-corpus

def _window(a, b, before=30, after=50):
    """Les deux textes autour de leur premier écart, pour qu'un long paragraphe reste lisible."""
    p = 0
    while p < min(len(a), len(b)) and a[p] == b[p]:
        p += 1
    start = max(0, p - before)
    pre = "…" if start else ""
    return pre + a[start:p + after], pre + b[start:p + after]


def _git_show(root, rel):
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=root, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def _rows_diff(old, new, label, out, limit):
    if old == new:
        return
    if len(old) == len(new):
        for i, (a, b) in enumerate(zip(old, new)):
            if a != b:
                cells = [f"[{j}] « {_short(x, 50)} » -> « {_short(y, 50)} »"
                         for j, (x, y) in enumerate(zip(a, b)) if x != y] if len(a) == len(b) else \
                    [f"{_short(a, 80)} -> {_short(b, 80)}"]
                out.append(f"    {label} ligne {i} : " + " ; ".join(cells))
        return
    sm = difflib.SequenceMatcher(None, [tuple(r) for r in old], [tuple(r) for r in new], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        out.append(f"    {label} lignes {i1}-{i2} -> {j1}-{j2} ({tag}) : "
                   f"{[_short(list(r), 60) for r in old[i1:i2]][:3]} -> {[_short(list(r), 60) for r in new[j1:j2]][:3]}")


def diff_corpus(entries, root, doc_dir, limit=40):
    for entry in entries:
        d = doc_dir(entry)
        rel = os.path.relpath(d, root)
        old_blocks = _git_show(root, f"{rel}/blocs.jsonl")
        if old_blocks is None:
            print(f"{entry['id']} : nouveau document (pas dans le dernier commit)")
            continue
        old = {b["id"]: b for b in map(json.loads, old_blocks.splitlines()) if b}
        new = {b["id"]: b for b in map(json.loads, open(os.path.join(d, "blocs.jsonl")))}
        out, added_vals = [], 0
        old_tables_txt = _git_show(root, f"{rel}/{sortie.TABLES}")
        old_tables = sortie.parse_tables(old_tables_txt) if old_tables_txt is not None else {}
        new_tables = sortie.load_tables(d)
        for i in sorted(set(old) - set(new)):
            out.append(f"  - {i} retiré ({old[i]['type']}) : {_short(old[i].get('texte', ''), 80)}")
        for i in sorted(set(new) - set(old)):
            out.append(f"  + {i} ajouté ({new[i]['type']}) : {_short(new[i].get('texte', ''), 80)}")
        for i in sorted(set(old) & set(new)):
            a, b = old[i], new[i]
            if b["type"] == "tableau":
                ta, tb = old_tables.get(i, {}), new_tables[i]
                if ta != tb:
                    sub = []
                    for k in sorted(set(ta) | set(tb)):
                        if k == "valeurs" and k not in ta:
                            added_vals += 1  # champ nouveau : résumé en une ligne, pas tableau par tableau
                            continue
                        if k == "valeurs" and ta.get("lignes") != tb.get("lignes"):
                            continue  # reflet des cellules : le changement de `lignes` le dit déjà
                        if k in ("lignes", "en_tetes") and isinstance(ta.get(k), list) and isinstance(tb.get(k), list):
                            _rows_diff(ta[k], tb[k], k, sub, limit)
                        elif ta.get(k) != tb.get(k):
                            sub.append(f"    {k} : {_short(ta.get(k), 90)} -> {_short(tb.get(k), 90)}")
                    if sub:
                        out.append(f"  ~ {i} tableau :")
                        out.extend(sub)
            if a != b:
                for k in sorted(set(a) | set(b)):
                    if a.get(k) != b.get(k) and k not in ("bbox",):
                        x, y = a.get(k), b.get(k)
                        if isinstance(x, str) and isinstance(y, str):
                            x, y = _window(x, y)
                        out.append(f"  ~ {i} {k} : {_short(x, 90)} -> {_short(y, 90)}")
        rp = "enregistrements.jsonl"
        old_r = _git_show(root, f"{rel}/{rp}")
        if old_r is not None and os.path.exists(os.path.join(d, rp)):
            ra = {r["numero"]: r for r in map(json.loads, old_r.splitlines()) if r}
            rb = {r["numero"]: r for r in map(json.loads, open(os.path.join(d, rp)))}
            for num in sorted(set(ra) | set(rb)):
                if ra.get(num) != rb.get(num):
                    if num not in ra or num not in rb:
                        out.append(f"  {'+' if num in rb else '-'} fiche {num}")
                        continue
                    for k in sorted(set(ra[num]) | set(rb[num])):
                        if ra[num].get(k) != rb[num].get(k):
                            out.append(f"  ~ fiche {num} {k} : {_short(ra[num].get(k), 80)} -> {_short(rb[num].get(k), 80)}")
        if added_vals:
            out.insert(0, f"  (champ « valeurs » ajouté à {added_vals} tableau(x))")
        print(f"{entry['id']} : {len(out)} changement(s)" + (" (aucun)" if not out else ""))
        for line in out[:limit]:
            print(line)
        if len(out) > limit:
            print(f"  … {len(out) - limit} de plus (--max {len(out)})")
    return 0


# ---------------------------------------------------------------- catalogue

def _dump(v, indent=0):
    """JSON au style du catalogue : les petits objets et listes de valeurs simples tiennent sur une ligne."""
    pad, inner = " " * indent, " " * (indent + 2)
    simple = lambda x: not isinstance(x, (dict, list))
    if isinstance(v, dict):
        if v and all(simple(x) for x in v.values()):
            one = "{ " + ", ".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(x, ensure_ascii=False)}"
                                   for k, x in v.items()) + " }"
            if len(one) + indent <= 100 and indent >= 8:
                return one
        if not v:
            return "{}"
        return "{\n" + ",\n".join(f"{inner}{json.dumps(k, ensure_ascii=False)}: {_dump(x, indent + 2)}"
                                  for k, x in v.items()) + f"\n{pad}}}"
    if isinstance(v, list):
        if all(simple(x) for x in v):
            return "[" + ", ".join(json.dumps(x, ensure_ascii=False) for x in v) + "]"
        return "[\n" + ",\n".join(f"{inner}{_dump(x, indent + 2)}" for x in v) + f"\n{pad}]"
    return json.dumps(v, ensure_ascii=False)


def dump_catalogue(c):
    return _dump(c) + "\n"


def catalogue_ajouter(root, new_id, from_id):
    path = os.path.join(root, "catalogue.json")
    raw = open(path).read()
    cat = json.loads(raw)
    if dump_catalogue(cat) != raw:
        sys.exit("catalogue.json n'est pas au format attendu : ajoute l'entrée à la main.")
    docs = {d["id"]: d for d in cat["documents"]}
    if new_id in docs:
        sys.exit(f"{new_id} est déjà au catalogue.")
    src = docs.get(from_id)
    if not src:
        sys.exit(f"{from_id} n'est pas au catalogue.")
    y_old = src.get("millesime")
    m = re.search(r"(19|20)\d\d", new_id)
    if not (y_old and m):
        sys.exit("les deux identifiants doivent porter un millésime (ex. plf-2024-vm-t2).")
    y_new = int(m.group(0))
    shift = lambda s, d: re.sub(r"(19|20)\d\d", lambda x: str(int(x.group(0)) + d), s)
    e = json.loads(json.dumps(src))
    e["id"] = new_id
    e["millesime"] = y_new
    for k in ("titre", "sous_titre", "fichier_local"):
        if isinstance(e.get(k), str):
            e[k] = e[k].replace(str(y_old), str(y_new))
    for k in ("date_publication", "page_publication", "url_pdf", "recupere_le"):
        e[k] = None
    e["a_completer"] = ["date_publication", "page_publication", "url_pdf", "recupere_le"]
    e["liens"] = [dict(l, cible=shift(l["cible"], y_new - y_old)) for l in src.get("liens", [])]
    cat["documents"].append(e)
    with open(path, "w") as f:
        f.write(dump_catalogue(cat))
    print(f"{new_id} ajouté au catalogue, sur le modèle de {from_id}.")
    print(f"  fichier_local : {e['fichier_local']}")
    local = depot.source_path(root, e["fichier_local"])
    if os.path.exists(local):
        print(f"  le fichier existe ; SHA-256 {depot.sha256(local)}")
    else:
        print("  ATTENTION : le fichier n'existe pas. Corrige fichier_local, ou dépose le PDF.")
    print("  à compléter (vérifie chaque URL avec curl -sIL) : " + ", ".join(e["a_completer"]))
    return 0


# ---------------------------------------------------------------- attentes

ROW_PATH = re.compile(r"^lignes\[(\d+)\]\[(\d+)\](.*)$")


def _load_doc(root, entry):
    out = os.path.join(root, "corpus", entry["collection"], entry["id"])
    blocks = [json.loads(l) for l in open(os.path.join(out, "blocs.jsonl"))]
    tables = sortie.load_tables(out)
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"] = tables[b["id"]]
    rp = os.path.join(out, "enregistrements.jsonl")
    return blocks, ([json.loads(l) for l in open(rp)] if os.path.exists(rp) else [])


def _ok(e, blocks, records):
    return attentes_mod.check([e], blocks, records)[0]


def _unique_passage(text, blocks, kind):
    """Le plus court début de `text` (30 à 80 caractères) qui ne se trouve que dans un bloc de ce type."""
    same = [attentes_mod.searchable(b) for b in blocks if b["type"] == kind]
    for n in range(30, 81, 10):
        chunk = text[:n].strip()
        if len(chunk) >= 12 and sum(1 for t in same if chunk in t) == 1:
            return chunk
    return None


def stabiliser(e, blocks, records):
    """Récrit une attente avec une cible qui survit à une renumérotation, si elle passe toujours.

    - rangée d'un tableau : `lignes[15][3]` devient `lignes[0=Total][3]` ;
    - paragraphe, titre ou note désigné par son identifiant : `bloc` devient `trouver` + `type`.
    """
    from .coquilles import _row_path
    if "bloc" not in e:
        return e
    b = next((x for x in blocks if x["id"] == e["bloc"]), None)
    if b is None:
        return e
    new = dict(e)
    m = ROW_PATH.match(e.get("champ", ""))
    if b["type"] == "tableau" and m:
        i, j, rest = int(m.group(1)), int(m.group(2)), m.group(3)
        rows = b["tableau"]["lignes"]
        if i < len(rows):
            path = _row_path(rows, i, j)
            if not path.startswith(f"lignes[{i}]"):
                new["champ"] = path + rest
    elif b["type"] != "tableau" and b.get("texte"):
        chunk = _unique_passage(b["texte"], blocks, b["type"])
        if chunk:
            new.pop("bloc")
            new = {"trouver": chunk, "type": b["type"], **new}
    return new if _ok(new, blocks, records)["ok"] else e


def _equivalent(src_block, blocks):
    """Le bloc du nouveau document qui ressemble le plus à `src_block` (même type), et la ressemblance."""
    ref = attentes_mod.searchable(src_block)[:400]
    best, score = None, 0.0
    for b in blocks:
        if b["type"] != src_block["type"]:
            continue
        sm = difflib.SequenceMatcher(None, ref, attentes_mod.searchable(b)[:400], autojunk=False)
        if sm.quick_ratio() <= score:
            continue
        r = sm.ratio()
        if r > score:
            best, score = b, r
    return best, score


def _minimales(blocks, records, have):
    """Les deux attentes minimales qu'aucune édition voisine ne donne : le nombre de fiches et le sommaire.

    Elles sont tirées de la sortie actuelle : l'agent les vérifie sur le PDF (nombre de fiches, entrées
    du sommaire) avant de rendre compte.
    """
    out = []
    has = lambda pred: any(pred(e) for e in have)
    if records and not has(lambda e: e.get("compte") == "enregistrements"):
        out.append({"compte": "enregistrements", "egal": len(records), "pourquoi": "Toutes les fiches sont lues."})
    som = [b for b in blocks if b["type"] == "sommaire"]
    if som and not has(lambda e: e.get("champ", "").startswith("entrees")):
        out.append({"bloc": som[0]["id"], "champ": "entrees", "longueur": len(som[0]["entrees"]),
                    "pourquoi": "Toutes les entrées du sommaire sont lues."})
    return out


def attentes_proposer(root, entry, from_id, blocks, records):
    """Attentes de départ d'un document : celles de l'édition voisine qui passent, et les minimales.

    Une attente de l'édition voisine est reprise si elle passe telle quelle, ou si elle passe sur le
    bloc le plus ressemblant (identifiant changé). Sinon elle n'est **pas** reprise : sa valeur et son
    `pourquoi` décrivent l'autre édition. La commande la liste, parce qu'une attente qui protégeait une
    règle du parseur et qui échoue ici peut signaler un défaut de ce document.
    """
    dest = attentes_mod.path_for(entry["id"], root)
    src = attentes_mod.load(from_id, root) if from_id else []
    if from_id and not src:
        sys.exit(f"pas d'attentes pour {from_id}.")
    src_blocks = []
    if from_id:
        cat = {d["id"]: d for d in json.load(open(os.path.join(root, "catalogue.json")))["documents"]}
        if from_id in cat:
            src_blocks, _ = _load_doc(root, cat[from_id])
    src_by_id = {b["id"]: b for b in src_blocks}
    out, dropped, moved = [], [], 0
    for e in src:
        r = _ok(e, blocks, records)
        if r["ok"]:
            out.append(stabiliser(e, blocks, records))
            continue
        if "bloc" in e and e["bloc"] in src_by_id:
            twin, score = _equivalent(src_by_id[e["bloc"]], blocks)
            if twin is not None and score >= 0.5 and twin["id"] != e["bloc"]:
                cand = dict(e, bloc=twin["id"])
                if _ok(cand, blocks, records)["ok"]:
                    out.append(stabiliser(cand, blocks, records))
                    moved += 1
                    continue
        dropped.append((e, r["detail"]))
    mins = _minimales(blocks, records, out)
    out.extend(mins)
    with open(dest, "w") as f:
        json.dump({"document": entry["id"], "attentes": out}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{os.path.relpath(dest, root)} : {len(out)} attente(s), dont {len(out) - len(mins) - moved} reprise(s)"
          f" telle(s) quelle(s), {moved} sur un bloc renuméroté, {len(mins)} minimale(s).")
    for e in mins:
        print(f"  à vérifier sur le PDF : {e.get('compte') or e.get('bloc')} {e.get('champ', '')} ="
              f" {e.get('egal', e.get('longueur'))}")
    if dropped:
        print(f"Non reprises ({len(dropped)}) : regarde celles qui protègent une règle du parseur.")
        for e, why in dropped:
            cible = e.get("bloc") or e.get("enregistrement") or e.get("trouver") or e.get("compte")
            print(f"  - {_short(cible, 40)} {e.get('champ', '')} — {_short(why, 90)} — {_short(e.get('pourquoi', ''), 90)}")
    return 0


def _ranges(spec):
    out = set()
    for part in (spec or "").split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def attentes_trier(root, entry, retirer=None):
    """Retire des attentes par leur numéro ; sans option, liste les attentes numérotées."""
    path = attentes_mod.path_for(entry["id"], root)
    data = json.load(open(path))
    items = data["attentes"]
    rm = _ranges(retirer)
    bad = [n for n in rm if not 1 <= n <= len(items)]
    if bad:
        sys.exit(f"numéros hors liste : {sorted(bad)} (1 à {len(items)})")
    if rm:
        data["attentes"] = [e for n, e in enumerate(items, 1) if n not in rm]
        with open(path, "w") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"{len(rm)} retirée(s) ; {len(data['attentes'])} attente(s). Les numéros ont changé.")
    for n, e in enumerate(data["attentes"], 1):
        cible = e.get("bloc") or e.get("enregistrement") or e.get("trouver") or e.get("compte")
        print(f"  {n:3d} {_short(cible, 40)} {e.get('champ', '')} — {_short(e.get('pourquoi', ''), 100)}")
    return 0


def attentes_ajouter(root, entry, specs, blocks, records):
    """Ajoute des attentes, après les avoir vérifiées sur la sortie actuelle (tout ou rien)."""
    errors, good = [], []
    for n, e in enumerate(specs, 1):
        if not e.get("pourquoi"):
            errors.append(f"  {n} : « pourquoi » manque")
            continue
        r = _ok(e, blocks, records)
        if not r["ok"]:
            errors.append(f"  {n} : {r['cible']} — {r['detail']}")
        else:
            good.append(stabiliser(e, blocks, records))
    if errors:
        sys.exit("aucune attente ajoutée :\n" + "\n".join(errors))
    path = attentes_mod.path_for(entry["id"], root)
    data = json.load(open(path)) if os.path.exists(path) else {"document": entry["id"], "attentes": []}
    data["attentes"].extend(good)
    with open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    for e in good:
        print(f"  + {json.dumps(e, ensure_ascii=False)[:160]}")
    print(f"{len(good)} attente(s) ajoutée(s) ; {len(data['attentes'])} au total.")
    return 0


def regles(entries, doc_dir):
    """Combien de fois chaque règle du parseur a agi, document par document (`controles.json`, `regles`).

    Une règle qui n'agit qu'une ou deux fois dans tout le corpus est marquée « ? » : c'est peut-être
    une correction propre à un document plutôt qu'une règle (docs/format.md, section 12).
    """
    counts = {}
    for e in entries:
        path = os.path.join(doc_dir(e), "controles.json")
        if os.path.exists(path):
            with open(path) as f:
                counts[e["id"]] = json.load(f).get("regles") or {}
    if not counts:
        print("aucun document construit")
        return 1
    names = sorted({n for c in counts.values() for n in c})
    ids = list(counts)
    short = [i.split("-")[1] if i.count("-") >= 1 else i for i in ids]
    width = max(len(n) for n in names) if names else 10
    print(" " * (width + 2) + " ".join(f"{s:>6}" for s in short) + "   total")
    for n in names:
        row = [counts[i].get(n, 0) for i in ids]
        flag = " ?" if sum(row) <= 2 else ""
        print(f"{n:<{width}}  " + " ".join(f"{v or '·':>6}" for v in row) + f"   {sum(row):>5}{flag}")
    return 0



def coquilles(entries, doc_dir, limit=30):
    """Les coquilles de la source corrigées d'office au build, sur tout le corpus (`controles.json`).

    Elles sont groupées par règle, puis par forme (la classe des mots autour du signe, `coquilles.forme`),
    les formes rares d'abord : une forme vue une ou deux fois dans le corpus est la plus suspecte. Un
    faux positif s'écarte par un refus (`{"refuser": …}` dans `corrections/<doc-id>.jsonl`).
    """
    from .coquilles import forme
    groups = {}
    for e in entries:
        path = os.path.join(doc_dir(e), "controles.json")
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for c in json.load(f).get("coquilles") or []:
                groups.setdefault((c["regle"], forme(c)), []).append((e["id"], c))
    if not groups:
        print("aucune coquille corrigée")
        return 0
    par_regle = collections.Counter()
    for (regle, _), cs in groups.items():
        par_regle[regle] += len(cs)
    print("Par règle : " + " · ".join(f"{r} {n}" for r, n in par_regle.most_common()))
    print(f"\nFormes, les plus rares d'abord ({len(groups)} formes) :")
    for (regle, f), cs in sorted(groups.items(), key=lambda kv: (len(kv[1]), kv[0]))[:limit]:
        docs = len({d for d, _ in cs})
        print(f"\n{regle}  « {f} »  {len(cs)} fois, {docs} document(s)")
        for d, c in cs[:3]:
            a, z = c["avant"], c["apres"]
            k = next((i for i, (x, y) in enumerate(zip(a, z)) if x != y), min(len(a), len(z)))
            cut = lambda t: ("…" if k > 30 else "") + t[max(0, k - 30):k + 30] + ("…" if len(t) > k + 30 else "")
            champ = c["champ"] if len(c["champ"]) <= 40 else c["champ"][:37] + "…"
            print(f"  {d} {c['bloc']} {champ} : « {cut(a)} » → « {cut(z)} »")
    rest = len(groups) - limit
    if rest > 0:
        print(f"\n… {rest} forme(s) plus fréquentes non montrées (--max).")
    return 0
