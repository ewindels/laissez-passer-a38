"""Outils de diagnostic et de préparation, pour éviter les scripts écrits à la volée.

    page <doc-id> <n> [--pdf] [--complet] [--spans] [--filets] [--y 300-520]
                                                une page : couverture, blocs, tableaux ; texte brut, lignes avec
                                                position et style, filets dessinés (pour une règle du parseur)
    diff-corpus [<doc-id>…] [--repere] [--max n] [--publie]
                                                ce que la sortie a changé depuis l'état accepté (.cache/accepte/),
                                                sinon depuis la référence publiée (.cache/ref/), blocs appariés par contenu

`catalogue_ajouter` sert à `lpa38 ingerer`.
"""

import collections
import difflib
import json
import os
import re
import sys

from . import depot, signalements, sortie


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


# ---------------------------------------------------------------- totaux qui ne retombent pas

_MOINS = str.maketrans({"\u2212": "-", "\u2013": "-"})
_NOMBRE = re.compile(r"[+\-\u2212\u2013]?\s?(?:\d{1,3}(?:\s\d{3})+|\d+)(?:,\d+)?")


def _chiffres(x):
    """Un nombre écrit réduit à ses chiffres, sans signe (« - 1 234,5 » -> « 1234.5 ») ; None sous deux chiffres."""
    x = re.sub(r"[\s\u00a0\u202f]", "", x.translate(_MOINS)).lstrip("+-").replace(",", ".")
    return x if sum(ch.isdigit() for ch in x) >= 2 else None


def _nombres_pdf(page, rect):
    """Les nombres seuls dans leur cellule du PDF, dans l'ordre de lecture : (chiffres, x0, x1). Une cellule :
    les mots d'une même ligne à moins de 4,5 pt l'un de l'autre (« SA 81 » n'est pas un nombre)."""
    import pymupdf
    words = sorted((w for w in page.get_text("words") if pymupdf.Rect(w[:4]).intersects(rect)),
                   key=lambda w: (round(w[3]), w[0]))
    cellules, last = [], None
    for w in words:
        if last and abs(w[3] - last[3]) < 1.5 and w[0] - last[2] < 4.5:
            cellules[-1].append(w)
        else:
            cellules.append([w])
        last = w
    return [(v, c[0][0], c[-1][2]) for c in cellules
            if _NOMBRE.fullmatch(x := " ".join(w[4] for w in c)) and (v := _chiffres(x))]


def lecture_tableau(t, doc):
    """Les nombres des cellules de `t` sont-ils ceux du PDF, dans le même ordre et dans leur colonne ?
    None si oui ; sinon (nombres du PDF sautés au milieu du tableau, cellules absentes du PDF ou pas à leur
    place, cellules hors de l'alignement de leur colonne). Un tableau sur plusieurs pages se lit jusqu'en bas
    de sa première page, puis sur les pages suivantes, sans leur haut ni leur bas (en-tête, numéro de page)."""
    import pymupdf
    pdf = []
    for k, p in enumerate(t.get("pages") or []):
        pg = doc[p - 1]
        r = pymupdf.Rect(t["bbox"]) if k == 0 else pymupdf.Rect(0, pg.rect.y1 * 0.06, pg.rect.x1, pg.rect.y1)
        if k or len(t["pages"]) > 1:
            r.y1 = pg.rect.y1 * 0.94
        pdf += _nombres_pdf(pg, r)
    cel = [(v, i, j) for i, r in enumerate(t["lignes"]) for j, c in enumerate(r)
           if _NOMBRE.fullmatch(x := (c or "").strip()) and (v := _chiffres(x))]
    blocs = [m for m in difflib.SequenceMatcher(None, [x[0] for x in pdf], [x[0] for x in cel],
                                                autojunk=False).get_matching_blocks() if m.size]
    if not blocs:
        return (0, len(cel), 0) if cel else None
    vus = sum(m.size for m in blocs)
    sautes, ailleurs = (blocs[-1].a + blocs[-1].size - blocs[0].a) - vus, len(cel) - vus
    cols = collections.defaultdict(list)
    for m in blocs:
        for k in range(m.size):
            cols[cel[m.b + k][2]].append(pdf[m.a + k][1:])
    decales = 0
    for xs in cols.values():
        if len(xs) >= 3:
            x0, x1 = sorted(x[0] for x in xs)[len(xs) // 2], sorted(x[1] for x in xs)[len(xs) // 2]
            decales += sum(1 for a, b in xs if b < x0 - 1 or a > x1 + 1)
    return (sautes, ailleurs, decales) if sautes or ailleurs or decales else None


def forme_ecart(e, t, value):
    """La forme de l'écart entre le total imprimé et la somme calculée, qui oriente vers sa cause :
    une faute de la source (`arrondi`, `un-chiffre`, `chiffres-intervertis`, `un-signe`) ou une lecture du
    tableau par le contrôle (`une-ligne-en-trop`, `une-ligne-en-moins`, `une-ligne-sur-deux`, `multiple`)."""
    tv, s, j = value(e["total"]), e["somme"], e["colonne"]
    d = tv - s
    col = [value(r[j]) if j < len(r) else None for r in t["lignes"]]
    vals = [v for k, v in enumerate(col) if v and k != e["ligne"]]
    if abs(d) <= max(3, e["termes"]):
        return "arrondi"
    if any(abs(abs(d) - 2 * abs(v)) <= 1 for v in vals):
        return "un-signe"
    if any(abs(abs(d) - abs(v)) <= 1 for v in vals):
        return "une-ligne-en-trop" if d < 0 else "une-ligne-en-moins"
    dessus = col[:e["ligne"]]
    for par in (0, 1):
        vs = [v for k, v in enumerate(dessus) if (e["ligne"] - 1 - k) % 2 == par and v is not None]
        if len(vs) >= 2 and abs(sum(vs) - tv) <= max(1, len(vs) / 2):
            return "une-ligne-sur-deux"
    for a, b in ((tv, s), (s, tv)):
        if b and round(a / b) >= 2 and abs(a / b - round(a / b)) < 1e-3:
            return "multiple"
    ad = abs(round(d))
    if ad and len(str(ad).rstrip("0")) == 1:
        return "un-chiffre"
    if sorted(str(abs(round(tv)))) == sorted(str(abs(round(s)))):
        return "chiffres-intervertis"
    return "autre"


SOURCE_PROBABLE = {"arrondi", "un-chiffre", "chiffres-intervertis", "un-signe"}


def diagnostic_totaux(entry, root, tables, ecarts, value):
    """Pour chaque tableau dont un total ne retombe pas (écarts non reconnus) : {tableau: (lecture, forme)},
    `lecture` celle de `lecture_tableau`, `forme` celle du premier écart du tableau. Un tableau fidèle au PDF
    (lecture None) ne relève pas du parseur : faute de la source, ou tableau que le contrôle lit mal."""
    import pymupdf
    doc = pymupdf.open(depot.source_path(root, entry["fichier_local"]))
    out = {}
    for e in ecarts:
        if e.get("reconnu") or e["tableau"] in out or e["tableau"] not in tables:
            continue
        t = tables[e["tableau"]]
        out[e["tableau"]] = (lecture_tableau(t, doc), forme_ecart(e, t, value))
    return out


def dire_lecture(l):
    if l is None:
        return "fidèle au PDF"
    noms = ("nombre(s) du PDF sauté(s)", "cellule(s) absente(s) du PDF ou déplacée(s)", "cellule(s) hors de leur colonne")
    return "mal extrait : " + ", ".join(f"{n} {nom}" for n, nom in zip(l, noms) if n)


# ---------------------------------------------------------------- diff-corpus

def _window(a, b, before=30, after=50):
    """Les deux textes autour de leur premier écart, pour qu'un long paragraphe reste lisible."""
    p = 0
    while p < min(len(a), len(b)) and a[p] == b[p]:
        p += 1
    start = max(0, p - before)
    pre = "…" if start else ""
    return pre + a[start:p + after], pre + b[start:p + after]


def _ref_read(base, f):
    p = os.path.join(base, f)
    return open(p).read() if os.path.exists(p) else None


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


_ID = re.compile(r"^p\d{3}-[yt]\d+(?:-x\d+(?:-\d+)?)?$")


def _ids(v, f):
    """`v` où chaque identifiant de bloc passe par `f` (cible d'un sommaire, tableau d'un bloc…)."""
    if isinstance(v, str):
        return f(v) if _ID.match(v) else v
    if isinstance(v, list):
        return [_ids(x, f) for x in v]
    if isinstance(v, dict):
        return {k: _ids(x, f) for k, x in v.items()}
    return v


def _contenu(b, tables):
    """Le bloc sans sa place (id, bbox), avec son tableau : ce qui doit rester stable."""
    c = {k: v for k, v in b.items() if k not in ("id", "bbox")}
    if b["type"] == "tableau":
        t = {k: v for k, v in tables.get(b["id"], {}).items() if k not in ("id", "bbox")}
        c = {k: v for k, v in c.items() if k not in t}  # un champ du tableau ne se lit qu'une fois
        c["_tableau"] = t
    return c


def _apparier(old, new, old_tables, new_tables):
    """Apparie les blocs par contenu, dans l'ordre : une renumérotation n'est pas un changement.
    Rend les paires (ancien, nouveau), les retirés et les ajoutés."""
    sig = lambda b, t: json.dumps(_ids(_contenu(b, t), lambda _: "#"), ensure_ascii=False, sort_keys=True)
    sa, sb = [sig(b, old_tables) for b in old], [sig(b, new_tables) for b in new]
    pairs, gone, added = [], [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, sa, sb, autojunk=False).get_opcodes():
        if tag == "equal":
            pairs += zip(old[i1:i2], new[j1:j2])
            continue
        # Bloc modifié : on l'apparie à un bloc du même type, au même rang dans le passage.
        ta, tb = [b["type"] for b in old[i1:i2]], [b["type"] for b in new[j1:j2]]
        for t2, k1, k2, l1, l2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
            a, b = old[i1 + k1:i1 + k2], new[j1 + l1:j1 + l2]
            n = min(len(a), len(b)) if t2 in ("equal", "replace") else 0
            pairs += zip(a[:n], b[:n])
            gone += a[n:]
            added += b[n:]
    return pairs, gone, added


def _diff_tableau(label, ta, tb, out, counts):
    sub = []
    for k in sorted(set(ta) | set(tb)):
        if k == "valeurs" and k not in ta:
            counts["valeurs"] += 1  # champ nouveau : résumé en une ligne, pas tableau par tableau
            continue
        if k == "valeurs" and ta.get("lignes") != tb.get("lignes"):
            continue  # reflet des cellules : le changement de `lignes` le dit déjà
        if k in ("lignes", "en_tetes") and isinstance(ta.get(k), list) and isinstance(tb.get(k), list):
            _rows_diff(ta[k], tb[k], k, sub, None)
        elif ta.get(k) != tb.get(k):
            sub.append(f"    {k} : {_short(ta.get(k), 90)} -> {_short(tb.get(k), 90)}")
    if sub:
        out.append(f"  ~ {label} tableau :")
        out.extend(sub)


def diff_corpus(entries, root, doc_dir, limit=None, publie=False):
    """Ce que la sortie a changé depuis l'état accepté (`lpa38 accepter`), ou depuis la référence publiée
    pour un document sans état accepté (toujours avec `publie`). Les blocs sont appariés par contenu :
    une renumérotation seule est comptée, pas listée. Tout le reste est à relire."""
    total, acceptes = 0, 0
    for entry in entries:
        d = doc_dir(entry)
        rel = os.path.relpath(d, root)
        base = depot.base_doc(root, rel, publie)
        acceptes += base.startswith(depot.accepte_root(root))
        old_blocks = _ref_read(base, "blocs.jsonl")
        if old_blocks is None:
            print(f"{entry['id']} : nouveau document (absent de la publication)" if publie else
                  f"{entry['id']} : nouveau document (ni publié, ni accepté : lpa38 accepter {entry['id']})")
            continue
        old = [json.loads(l) for l in old_blocks.splitlines() if l]
        new = [json.loads(l) for l in open(os.path.join(d, "blocs.jsonl"))]
        old_tables_txt = _ref_read(base, sortie.TABLES)
        old_tables = sortie.parse_tables(old_tables_txt) if old_tables_txt is not None else {}
        new_tables = sortie.load_tables(d)
        pairs, gone, added = _apparier(old, new, old_tables, new_tables)
        idmap = {a["id"]: b["id"] for a, b in pairs}
        out, counts = [], collections.Counter()
        for b in gone:
            out.append(f"  - {b['id']} retiré ({b['type']}) : {_short(b.get('texte', ''), 80)}")
        for b in added:
            out.append(f"  + {b['id']} ajouté ({b['type']}) : {_short(b.get('texte', ''), 80)}")
        for a, b in pairs:
            label = b["id"] if a["id"] == b["id"] else f"{a['id']}->{b['id']}"
            ca = _ids(_contenu(a, old_tables), lambda i: idmap.get(i, i))
            cb = _contenu(b, new_tables)
            if ca == cb:
                counts["renumerotes"] += a["id"] != b["id"]
                continue
            if b["type"] == "tableau":
                _diff_tableau(label, ca.pop("_tableau", {}), cb.pop("_tableau", {}), out, counts)
            for k in sorted(set(ca) | set(cb)):
                x, y = ca.get(k), cb.get(k)
                if x != y and k != "_tableau":
                    if isinstance(x, str) and isinstance(y, str):
                        x, y = _window(x, y)
                    out.append(f"  ~ {label} {k} : {_short(x, 90)} -> {_short(y, 90)}")
        rp = "enregistrements.jsonl"
        old_r = _ref_read(base, rp)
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
        notes = []
        if counts["renumerotes"]:
            notes.append(f"{counts['renumerotes']} bloc(s) renuméroté(s) sans autre changement")
        if counts["valeurs"]:
            notes.append(f"champ « valeurs » ajouté à {counts['valeurs']} tableau(x)")
        total += len(out)
        if not out and not notes:
            continue
        print(f"{entry['id']} : {len(out)} changement(s) à relire" + (f" ({' ; '.join(notes)})" if notes else ""))
        for line in out[:limit]:
            print(line)
        if limit is not None and len(out) > limit:
            print(f"  … {len(out) - limit} de plus (sans --max : tout)")
    print(f"Total : {total} changement(s) à relire, dans {len(entries)} document(s) comparés"
          + (f" ({acceptes} à leur état accepté, les autres à la publication)." if acceptes else " à la publication."))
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
    e = json.loads(json.dumps(src))
    e["id"] = new_id
    e["millesime"] = y_new
    for k in ("titre", "sous_titre", "fichier_local"):
        if isinstance(e.get(k), str):
            e[k] = e[k].replace(str(y_old), str(y_new))
    for k in ("date_publication", "page_publication", "url_pdf", "recupere_le"):
        e[k] = None
    e["a_completer"] = ["date_publication", "page_publication", "url_pdf", "recupere_le"]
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


# ---------------------------------------------------------------- cibles

ROW_PATH = re.compile(r"^lignes\[(\d+)\]\[(\d+)\](.*)$")


def _ok(e, blocks, records):
    """La cible existe, et son champ aussi s'il y en a un."""
    from .corrections import _root, get_path, parse_path
    target = signalements._target(e, blocks, records)[0]
    if target is None:
        return False
    if "champ" in e:
        try:
            toks = parse_path(e["champ"])
            get_path(_root(target, toks), toks)
        except (KeyError, IndexError, TypeError, ValueError):
            return False
    return True


def _unique_passage(text, blocks, kind):
    """Le plus court début de `text` (30 à 80 caractères) qui ne se trouve que dans un bloc de ce type."""
    same = [signalements.searchable(b) for b in blocks if b["type"] == kind]
    for n in range(30, 81, 10):
        chunk = text[:n].strip()
        if len(chunk) >= 12 and sum(1 for t in same if chunk in t) == 1:
            return chunk
    return None


def stabiliser(e, blocks, records):
    """Récrit un signalement avec une cible qui survit à une renumérotation, si elle passe toujours.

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
    return new if _ok(new, blocks, records) else e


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


def regles(entries, doc_dir):
    """Combien de fois chaque règle du parseur a agi, document par document (`controles.json`, `regles`).

    Une règle qui n'agit qu'une ou deux fois dans tout le corpus est marquée « ? » : c'est peut-être
    une correction propre à un document plutôt qu'une règle (docs/format.md, section 11).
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
