"""Outils de diagnostic et de préparation, pour éviter les scripts écrits à la volée.

    page <doc-id> <pages> [--pdf] [--complet] [--spans] [--filets] [--y 300-520]
                                                une page : couverture, blocs, tableaux ; texte brut, lignes avec
                                                position et style, filets dessinés (pour une règle du parseur)

`catalogue_ajouter` sert à `lpa38 ingerer`.
"""

import json
import os
import re
import sys

from . import depot, signalements, sortie


def court(v, n=110):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    s = s.replace("\n", " ")
    return s if len(s) <= n else s[:n - 1] + "…"


# ---------------------------------------------------------------- page

def _print_cap(lines, cap):
    for line in (lines if cap is None else lines[:cap]):
        print(line)
    if cap is not None and len(lines) > cap:
        print(f"  … {len(lines) - cap} lignes de plus (--y ou --complet)")


def _spans(pg, ymin=None, ymax=None, cap=None):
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
            rows.append((round(y0), x0, f"  {y0:6.1f} {x0:5.1f}–{x1:5.1f} · {' / '.join(styles)[:48]:48s} · {court(text, 70)}"))
    _print_cap([line for _, _, line in sorted(rows)], cap)


def _filets(pg, ymin=None, ymax=None, cap=None):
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
    _print_cap([f"  {y:6.1f} · {a:5.1f}–{b:5.1f}" for y, a, b in sorted(hs) if keep(y, y)], cap)
    cols = {}
    for x, a, b in vs:
        if keep(a, b):
            cols.setdefault(round(x), []).append((a, b))
    print(f"\n---- filets verticaux ({len(vs)}) : x · étendue en y ----")
    _print_cap([f"  {x:5d} · {segs[0][0]:.1f}–{max(b for _, b in segs):.1f} ({len(segs)} segment(s))"
                for x in sorted(cols) for segs in [sorted(cols[x])]], cap)


def page(entry, root, out_dir, n, show_pdf=False, full=False, spans=False, filets=False, ymin=None, ymax=None):
    if isinstance(n, str):
        try:
            ns = sorted(_ranges(n))
        except ValueError:
            sys.exit(f"pages invalides : {n} (ex. 12, 50-51, 479,483)")
        if not ns or ns[0] < 1:
            sys.exit(f"pages invalides : {n}")
        shown = ns if full else ns[:10]
        for i, p in enumerate(shown):
            if i:
                print()
            page(entry, root, out_dir, p, show_pdf, full, spans, filets, ymin, ymax)
        if not full and len(ns) > 10:
            print(f"\n… {len(ns) - 10} page(s) de plus (--complet)")
        return 0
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
                  + (f", {g} groupes" if (g := sum(1 for r in t.get("rangees", []) if r.get("role") == "groupe")) else "")
                  + (f", unité {t['unite']}" if t.get("unite") else ""))
            print(f"      colonnes : {[court(c, 40) for c in t['colonnes']] or 'SANS EN-TÊTE'}")
            rows = t["lignes"] if full else t["lignes"][:3]
            for i, r in enumerate(rows):
                print(f"      [{i}] {[court(c, 40) for c in r]}")
            if not full and len(t["lignes"]) > 3:
                print(f"      … {len(t['lignes']) - 3} lignes de plus (--complet)")
        else:
            txt = b.get("texte") or (f"{len(b.get('entrees', []))} entrées" if b["type"] == "sommaire" else
                                     " ; ".join(f"{c['libelle']} : {c['valeur']}" for c in b.get("champs", [])))
            extra = f" n{b['niveau']}" if b.get("niveau") else ""
            corr = f" ({len(b['corrections'])} corr.)" if b.get("corrections") else ""
            print(f"  {b['id']:9s} {b['type']}{extra}{corr} : {txt if full else court(txt)}")
    if show_pdf or spans or filets:
        import pymupdf
        from .parseur import source
        doc = pymupdf.open(depot.source_path(root, entry["fichier_local"]))
        pg = doc[n - 1]
        source.redresser_page(pg)
        print(f"\n(page de {pg.rect.width:.0f} × {pg.rect.height:.0f} pt)")
        cap = None if (full or ymin is not None or ymax is not None) else 80
        if show_pdf:
            print("\n---- texte brut du PDF ----")
            _print_cap(pg.get_text().splitlines(), cap)
        if spans:
            _spans(pg, ymin, ymax, cap)
        if filets:
            _filets(pg, ymin, ymax, cap)
    return 0


def voir_tableau(target, limite=30):
    """Vue tabulaire compacte d'un bloc tableau (tête+queue si plus de `limite` lignes)."""
    t = target["tableau"]
    pages = t.get("pages") or ([target["page"]] if "page" in target else [])
    pg = f"pages {pages[0]}-{pages[-1]}" if len(pages) > 1 else (f"page {pages[0]}" if pages else "")
    rows, headers, cols = t.get("lignes", []), t.get("en_tetes", []), t.get("colonnes", [])
    infos = [x for x in (pg, f"{len(rows)} lignes", f"unité {t['unite']}" if t.get("unite") else "") if x]
    print(f"{target['id']} · tableau ({', '.join(infos)})")
    if t.get("titre"):
        print(f"  titre : {court(t['titre'], 120)}")
    for i, h in enumerate(headers):
        print(f"  en_tetes[{i}] : {[court(c, 40) for c in h]}")
    if cols and (not headers or len(headers) > 1 or cols != headers[0]):
        print(f"  colonnes : {[court(c, 40) for c in cols]}")
    elif not headers and not cols:
        print("  colonnes : SANS EN-TÊTE")
    if limite and len(rows) > limite:
        head = (limite + 1) // 2
        idxs = list(range(head)) + [None] + list(range(len(rows) - (limite - head), len(rows)))
    else:
        idxs = list(range(len(rows)))
    for i in idxs:
        print(f"  … {len(rows) - limite} lignes de plus (--complet)" if i is None
              else f"  [{i}] {[court(c, 40) for c in rows[i]]}")
    return 0


# ---------------------------------------------------------------- catalogue

def dump_catalogue(c):
    """Le format de `catalogue.json` : JSON indenté de deux espaces, comme l'écrit tout outil."""
    return json.dumps(c, indent=2, ensure_ascii=False) + "\n"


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
    e.pop("statut", None)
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
    print("  à compléter (provenance, plus tard) : " + ", ".join(e["a_completer"]))
    return 0


# ---------------------------------------------------------------- cibles


def _ok(e, blocks, records):
    """La cible existe."""
    return signalements._target(e, blocks, records)[0] is not None


def _unique_passage(text, blocks, kind):
    """Le plus court début de `text` (30 à 80 caractères) qui ne se trouve que dans un bloc de ce type."""
    same = [signalements.searchable(b) for b in blocks if b["type"] == kind]
    for n in range(30, 81, 10):
        chunk = text[:n].strip()
        if len(chunk) >= 12 and sum(1 for t in same if chunk in t) == 1:
            return chunk
    return None


def stabiliser(e, blocks, records):
    """Récrit un signalement avec une cible qui survit à une renumérotation, si elle passe toujours :
    pour un paragraphe, titre ou note désigné par son identifiant, `bloc` devient `trouver` + `type`."""
    if "bloc" not in e:
        return e
    b = next((x for x in blocks if x["id"] == e["bloc"]), None)
    if b is None or b["type"] == "tableau" or not b.get("texte"):
        return e
    chunk = _unique_passage(b["texte"], blocks, b["type"])
    if not chunk:
        return e
    new = dict(e)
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


BUILD_SEUIL_COMPACT = 10  # au-delà (sans --details), les `brut` inchangés sont pliés dans la synthèse
BUILD_MAX_CHANGES = 30    # plafond de changements de statut détaillés sur un grand build (sans --details)


def mupdf_silencieux():
    """Coupe l'affichage direct C de MuPDF sur stderr ; les erreurs restent lisibles via `mupdf_erreurs()`."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pymupdf.TOOLS.mupdf_display_warnings(False)


def mupdf_erreurs():
    """Erreurs/avertissements MuPDF accumulés depuis le dernier reset, dédupliqués {message: occurrences}."""
    import collections
    import pymupdf
    raw = pymupdf.TOOLS.mupdf_warnings() or ""
    return dict(collections.Counter(l.strip() for l in raw.splitlines() if l.strip()))


def cmd_indexer(root, d1_sql=None):
    """Construit `.cache/recherche.sqlite` (FTS5 BM25) et exporte le script D1 si `d1_sql` est donné."""
    from . import recherche
    dest, st = recherche.indexer(root)
    print(f"index FTS5 : {st['catalogue']} doc(s), {st['series']} clé(s) de série, {st['texte']} tranche(s) de texte ({st['duree']}s) -> {dest}")
    if d1_sql:
        recherche.exporter_d1(dest, d1_sql)
        print(f"export D1 -> {d1_sql}")
    return 0


def voir_a_plat(target, cible, ctrl, plusieurs=False):
    """Affiche les observations à plat d'un bloc tableau (`lpa38 voir --a-plat`)."""
    from . import structure
    if not target.get("tableau"):
        print(f"{cible} n'est pas un tableau", file=sys.stderr)
        return 1
    if plusieurs:
        print(f"=== {cible} ===")
    for o in structure.observations(target["tableau"], [e for e in ctrl.get("totaux", []) if e["tableau"] == cible]):
        ligne = f" [{o['ligne_nom'] or o['ligne']}]" if o["ligne"] else ""
        print(f"{o['rangee']:3d} {' › '.join(o['rangee_chemin'])}{ligne} | {' › '.join(o['colonne_chemin'])} = "
              + (str(o["valeur"]) if o["valeur"] is not None else o["etat"])
              + (f" {o['unite']}" if o["unite"] else "") + (" (agrégat)" if o["agregat"] else "")
              + (f" · {o['controle']}" if o["controle"] else "") + (f" · {o['defaut']}" if o["defaut"] else ""))
    return 0


def afficher_bilan_build(results, rates, statuts, ids, ref, root, verifier_seul, sautes, duree, details=False,
                         bloques=()):
    """Affiche le bilan d'un `lpa38 build` (compact au-delà de `BUILD_SEUIL_COMPACT` documents sans `--details`).
    Rend `(compact, nouveaux_bruts)` pour choisir les cibles de `_print_groupes`."""
    import collections
    compact = not details and len(results) > BUILD_SEUIL_COMPACT
    calmes, admis = collections.Counter(), collections.Counter()
    changes_affiches, changes_caches, nouveaux_bruts = 0, 0, []
    for r in results:
        with open(os.path.join(root, r["out"], "document.json")) as f:
            v = json.load(f)["verification"]
        r["statut"], r["controles"] = v["statut"], v["controles"]
        change = ref.get(r["id"], r["statut"]) != r["statut"]
        if change and r["statut"] == "brut":
            nouveaux_bruts.append(r["id"])
        if not details and len(results) > 1 and not change and (compact or r["statut"] != "brut"):
            calmes[r["statut"]] += 1
            if r["statut"] != "brut":
                for c in r["controles"]:
                    if c["resultat"] not in ("ok", "non-lance") and c["nom"] != "admission":
                        admis[c["nom"]] += 1
            continue
        if compact and changes_affiches >= BUILD_MAX_CHANGES:
            changes_caches += 1
            continue
        if compact:
            changes_affiches += 1
        print(f"{r['id']}: {r['statut']}" + (f" (publié : {ref[r['id']]})" if change else "")
              + f" · {r['blocs']} blocs, {r['enregistrements']} enregistrements, "
              f"{len(r['warnings'])} avertissements, {r['duree']:.1f}s -> {r['out']}")
        for c in r["controles"]:
            if details or c["resultat"] not in ("ok", "non-lance"):
                d = c["detail"] if details or c["nom"] == "admission" or len(c["detail"]) <= 160 else \
                    c["detail"][:160] + f"… (resume <doc-id> --controle {c['nom']})"
                print(f"  [{c['resultat']}] {c['nom']} : {d}")
        if details:
            for w in r["warnings"]:
                print("   ·", w)
    if changes_caches:
        print(f"… et {changes_caches} autre(s) changement(s) de statut (--details pour tout)")
    if calmes:
        print(f"{sum(calmes.values())} autre(s) document(s), statut inchangé ("
              + ", ".join(f"{s} {n}" for s, n in sorted(calmes.items())) + ")"
              + (" ; détail des brut : resume --anomalies" if compact and calmes.get("brut") else "")
              + (" ; documents par contrôle admis (liste : resume [<doc-id>…] --controle <nom>) : "
                 + ", ".join(f"{nom} {n}" for nom, n in sorted(admis.items(), key=lambda x: (-x[1], x[0])))
                 if admis else ""))
    par_msg, docs_mupdf = collections.defaultdict(list), set()
    for r in results:
        for msg, n in (r.get("mupdf") or {}).items():
            par_msg[msg].append((r["id"], n))
            docs_mupdf.add(r["id"])
    if par_msg:
        print(f"Erreurs MuPDF ({len(docs_mupdf)} document(s)) :")
        for msg, docs in sorted(par_msg.items(), key=lambda x: (-len(x[1]), x[0])):
            docs.sort(key=lambda x: (-x[1], x[0]))
            lim = len(docs) if details else 10
            ext = ", ".join(f"{i} (×{n})" if n > 1 else i for i, n in docs[:lim])
            reste = f", … (+{len(docs) - lim} autre(s))" if len(docs) > lim else ""
            print(f"  {msg} : {ext}{reste}")
    if rates:
        ext = ", ".join(sorted(rates)[:10])
        reste = f", … (+{len(rates) - 10})" if len(rates) > 10 else ""
        print(f"{len(rates)} échec(s) : {ext}{reste}")
    signalements.bilan_build_rate(bloques, root)
    for i, (avant, apres) in sorted(statuts.items()):
        if i not in ids and avant != apres:
            print(f"édition voisine {i} : {avant} -> {apres}")
    if verifier_seul:
        print(f"{len(verifier_seul)} document(s) seulement revérifié(s) (production inchangée)")
    if sautes:
        print(f"{len(sautes)} document(s) inchangé(s) sauté(s)")
    if len(results) > 1:
        print(f"{len(results)} documents en {duree:.1f}s")
    return compact, nouveaux_bruts
