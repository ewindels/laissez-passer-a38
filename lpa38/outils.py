"""Outils de diagnostic et de préparation, pour éviter les scripts écrits à la volée.

    page <doc-id> <n> [--pdf] [--complet]       une page : couverture, blocs, tableaux (et texte brut du PDF)
    diff-corpus [<doc-id>…] [--max 40]          ce que la sortie a changé depuis le dernier commit, bloc par bloc
    catalogue-ajouter <nouvel-id> --depuis <id> une entrée du catalogue, sur le modèle d'une autre édition
    attentes-proposer <doc-id> [--depuis <id>]  un brouillon d'attentes : l'édition voisine adaptée, et les minimales
    attentes-trier <doc-id> [--confirmer …] [--retirer …]   trier ce brouillon par numéro
    attentes-ajouter <doc-id> '<json>'… | --lot f.jsonl     ajouter des attentes vérifiées sur la sortie
"""

import difflib
import json
import os
import re
import subprocess
import sys

from . import attentes as attentes_mod
from . import pdf


def _short(v, n=110):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    s = s.replace("\n", " ")
    return s if len(s) <= n else s[:n - 1] + "…"


# ---------------------------------------------------------------- page

def page(entry, root, out_dir, n, show_pdf=False, full=False):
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
            t = json.load(open(os.path.join(out_dir, "tableaux", f"{b['id']}.json")))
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
    if show_pdf:
        import pymupdf
        doc = pymupdf.open(pdf.source_path(root, entry["fichier_local"]))
        print("\n---- texte brut du PDF ----")
        print(doc[n - 1].get_text())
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
        for i in sorted(set(old) - set(new)):
            out.append(f"  - {i} retiré ({old[i]['type']}) : {_short(old[i].get('texte', ''), 80)}")
        for i in sorted(set(new) - set(old)):
            out.append(f"  + {i} ajouté ({new[i]['type']}) : {_short(new[i].get('texte', ''), 80)}")
        for i in sorted(set(old) & set(new)):
            a, b = old[i], new[i]
            if b["type"] == "tableau":
                ta = _git_show(root, f"{rel}/tableaux/{i}.json")
                tb_path = os.path.join(d, "tableaux", f"{i}.json")
                ta, tb = json.loads(ta) if ta else {}, json.load(open(tb_path))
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
    local = pdf.source_path(root, e["fichier_local"])
    if os.path.exists(local):
        print(f"  le fichier existe ; SHA-256 {pdf.sha256(local)}")
        # la détection des tableaux tourne en arrière-plan pendant qu'on vérifie la provenance
        os.makedirs(os.path.join(root, "dist", "cache"), exist_ok=True)
        log = open(os.path.join(root, "dist", "cache", f"prechauffage-{new_id}.log"), "w")
        subprocess.Popen([sys.executable, "-m", "lpa38", "cache-tableaux", new_id], cwd=root,
                         stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print("  cache des tableaux : rempli en arrière-plan (la première construction sera rapide)")
    else:
        print("  ATTENTION : le fichier n'existe pas. Corrige fichier_local, ou dépose le PDF.")
    print("  à compléter (vérifie chaque URL avec curl -sIL) : " + ", ".join(e["a_completer"]))
    return 0


# ---------------------------------------------------------------- attentes

ROW_PATH = re.compile(r"^lignes\[(\d+)\]\[(\d+)\](.*)$")


def _load_doc(root, entry):
    out = os.path.join(root, "corpus", entry["collection"], entry["id"])
    blocks = [json.loads(l) for l in open(os.path.join(out, "blocs.jsonl"))]
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"] = json.load(open(os.path.join(out, "tableaux", f"{b['id']}.json")))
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


def _pdf_hint(root, entry, blocks, e, value):
    """Le passage du PDF où la valeur proposée est imprimée, pour la confirmer sans autre commande."""
    import pymupdf
    from .coquilles import pdf_excerpt
    if not isinstance(value, (str, int, float)) or isinstance(value, bool) or str(value) == "":
        return None
    target, _ = attentes_mod._target(e, blocks, [])
    pages = []
    if isinstance(target, dict) and target.get("page"):
        pages = [target["page"]] + [x["page"] for x in target.get("suite", [])]
    if not pages:
        return None
    doc = pymupdf.open(pdf.source_path(root, entry["fichier_local"]))
    needle = str(value)[:60]
    hit = pdf_excerpt([(p, doc[p - 1].get_text()) for p in pages], needle, width=40)
    return f"PDF p.{hit[0]} : …{hit[1]}…" if hit else f"PDF p.{pages[0]} : « {needle} » introuvable tel quel"


def _minimales(entry, blocks, records, have, root):
    """Les attentes minimales du skill, tirées de la sortie actuelle, à confirmer sur le PDF."""
    out = []
    has = lambda pred: any(pred(e) for e in have)
    if records and not has(lambda e: e.get("compte") == "enregistrements"):
        out.append({"compte": "enregistrements", "egal": len(records),
                    "pourquoi": "Toutes les fiches sont lues.",
                    "a_confirmer": "compter les fiches du PDF (ou comparer à l'édition voisine)"})
    som = [b for b in blocks if b["type"] == "sommaire"]
    if som and not has(lambda e: e.get("champ", "").startswith("entrees")):
        b = som[0]
        out.append({"bloc": b["id"], "champ": "entrees", "longueur": len(b["entrees"]),
                    "pourquoi": "Toutes les entrées du sommaire sont lues.",
                    "a_confirmer": f"compter les entrées du sommaire, PDF p.{b['page']}"})
        k = next((i for i, x in enumerate(b["entrees"]) if not x["cible"].startswith("page-")), None)
        if k is not None:
            x = b["entrees"][k]
            out.append({"bloc": b["id"], "champ": f"entrees[{k}].cible", "egal": x["cible"],
                        "pourquoi": "Une entrée du sommaire renvoie à son titre.",
                        "a_confirmer": f"« {x['texte'][:60]} » renvoie bien à ce titre"})
    multi = [b for b in blocks if b["type"] == "tableau" and len(b["tableau"]["pages"]) > 1]
    for b in multi[:3]:
        if has(lambda e: e.get("bloc") == b["id"] and e.get("champ") == "pages"):
            continue
        t = b["tableau"]
        out.append({"bloc": b["id"], "champ": "pages", "egal": t["pages"],
                    "pourquoi": f"Tableau sur plusieurs pages recollé ({' | '.join(c[:20] for c in t['colonnes'][:3])}).",
                    "a_confirmer": f"le tableau continue bien jusqu'à la page {t['pages'][-1]}, sans en-tête parasite"})
    note = next((b for b in blocks if b["type"] == "note" and b.get("appels") and b.get("texte")), None)
    if note and not has(lambda e: e.get("type") == "note" or e.get("champ") == "appels"):
        chunk = _unique_passage(note["texte"], blocks, "note")
        if chunk:
            out.append({"trouver": chunk, "type": "note", "champ": "appels", "existe": True,
                        "pourquoi": "Une note est reliée à son appel.",
                        "a_confirmer": f"l'appel est imprimé dans {note['appels'][0]}"})
    return out


def attentes_proposer(root, entry, from_id, blocks, records, force=False):
    """Brouillon d'attentes : celles de l'édition voisine, adaptées à ce document, et les minimales.

    Pour chaque attente de l'édition voisine :
    - elle passe : reprise, avec une cible stabilisée (clé de rangée, passage cherché) ;
    - sa cible a changé d'identifiant : le bloc le plus ressemblant est essayé ;
    - sa valeur diffère : la valeur de ce document est proposée, avec le passage du PDF où elle est
      imprimée, et le champ `a_confirmer` ;
    - sa cible est introuvable : gardée avec `a_revoir`, à adapter ou retirer.
    S'y ajoutent les attentes minimales du skill (fiches, sommaire, tableaux sur plusieurs pages, note).
    """
    dest = attentes_mod.path_for(entry["id"], root)
    if os.path.exists(dest) and not force:
        sys.exit(f"{os.path.relpath(dest, root)} existe déjà (--forcer pour l'écraser).")
    src = attentes_mod.load(from_id, root) if from_id else []
    if from_id and not src:
        sys.exit(f"pas d'attentes pour {from_id}.")
    src_blocks = []
    if from_id:
        import json as _j
        cat = {d["id"]: d for d in _j.load(open(os.path.join(root, "catalogue.json")))["documents"]}
        if from_id in cat:
            src_blocks, _ = _load_doc(root, cat[from_id])
    src_by_id = {b["id"]: b for b in src_blocks}
    out, log = [], {"reprise": 0, "remappee": 0, "valeur": 0, "a_revoir": 0}
    for e in src:
        r = _ok(e, blocks, records)
        if r["ok"]:
            out.append(stabiliser(e, blocks, records))
            log["reprise"] += 1
            continue
        cand = e
        if "bloc" in e and e["bloc"] in src_by_id:
            twin, score = _equivalent(src_by_id[e["bloc"]], blocks)
            if twin is not None and score >= 0.5 and twin["id"] != e["bloc"]:
                moved = dict(e, bloc=twin["id"])
                if _ok(moved, blocks, records)["ok"]:
                    out.append(stabiliser(moved, blocks, records))
                    log["remappee"] += 1
                    print(f"  bloc {e['bloc']} -> {twin['id']} (ressemblance {score:.0%}) : passe")
                    continue
                # le bloc de même identifiant n'existe plus ou n'est plus le même : on suit le plus ressemblant,
                # s'il ressemble vraiment
                same = next((b for b in blocks if b["id"] == e["bloc"]), None)
                same_score = _equivalent(src_by_id[e["bloc"]], [same])[1] if same else 0.0
                if score >= 0.8 and score > same_score + 0.1:
                    cand = moved
        target, _ = attentes_mod._target(cand, blocks, records)
        value = target
        try:
            if target is not None and "champ" in cand:
                from .corrections import _root, get_path, parse_path
                toks = parse_path(cand["champ"])
                value = get_path(_root(target, toks), toks)
            found = target is not None
        except (KeyError, IndexError, TypeError, ValueError):
            found = False
        if found and ("egal" in cand or "longueur" in cand):
            new = dict(cand)
            if "egal" in cand:
                new["egal"] = value
                old = cand["egal"]
            else:
                new["longueur"] = len(value)
                old = cand["longueur"]
            hint = _pdf_hint(root, entry, blocks, new, value) if "egal" in cand else None
            shown = new["egal"] if "egal" in cand else new["longueur"]
            moved_note = f"bloc {e['bloc']} -> {cand['bloc']} ; " if cand is not e else ""
            new["a_confirmer"] = (f"{moved_note}{from_id} : {json.dumps(old, ensure_ascii=False)[:80]} ; ici : "
                                  f"{json.dumps(shown, ensure_ascii=False)[:80]}" + (f" ; {hint}" if hint else ""))
            out.append(new)
            log["valeur"] += 1
        else:
            out.append(dict(cand, a_revoir=r["detail"]))
            log["a_revoir"] += 1
    mins = _minimales(entry, blocks, records, out, root)
    out.extend(mins)
    with open(dest, "w") as f:
        json.dump({"document": entry["id"], "attentes": out}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{os.path.relpath(dest, root)} : {len(out)} attente(s). Reprises telles quelles : {log['reprise']} ;"
          f" bloc retrouvé : {log['remappee']} ; valeur à confirmer : {log['valeur']} ;"
          f" à revoir : {log['a_revoir']} ; minimales ajoutées : {len(mins)}.")
    _liste_brouillons(out)
    print("Trie : lpa38 attentes-trier <doc> --confirmer 3,5-8 --retirer 4 ;"
          " ajoute : lpa38 attentes-ajouter <doc> '<json>'.")
    return 0


def _liste_brouillons(items):
    for n, e in enumerate(items, 1):
        flag = e.get("a_confirmer") or e.get("a_revoir")
        if not flag:
            continue
        cible = e.get("bloc") or e.get("enregistrement") or e.get("trouver") or e.get("compte")
        kind = "à confirmer" if e.get("a_confirmer") else "À REVOIR"
        print(f"  {n:3d} {kind} : {_short(cible, 40)} {e.get('champ', '')} — {_short(flag, 160)}")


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


def attentes_trier(root, entry, confirmer=None, retirer=None):
    """Confirme (retire `a_confirmer`) ou retire des attentes par leur numéro ; sans option, liste les brouillons."""
    path = attentes_mod.path_for(entry["id"], root)
    data = json.load(open(path))
    items = data["attentes"]
    ok, rm = _ranges(confirmer), _ranges(retirer)
    bad = [n for n in ok | rm if not 1 <= n <= len(items)]
    if bad:
        sys.exit(f"numéros hors liste : {sorted(bad)} (1 à {len(items)})")
    for n in ok:
        if items[n - 1].get("a_revoir"):
            sys.exit(f"l'attente {n} est « à revoir » : adapte-la (attentes-ajouter) et retire celle-ci.")
        items[n - 1].pop("a_confirmer", None)
    data["attentes"] = [e for n, e in enumerate(items, 1) if n not in rm]
    with open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if ok or rm:
        print(f"{len(ok)} confirmée(s), {len(rm)} retirée(s) ; {len(data['attentes'])} attente(s). Les numéros ont changé.")
    _liste_brouillons(data["attentes"])
    left = sum(1 for e in data["attentes"] if e.get("a_confirmer") or e.get("a_revoir"))
    print(f"{left} brouillon(s) restant(s).")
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
