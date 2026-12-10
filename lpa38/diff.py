"""`diff-corpus` : ce que la sortie a changé depuis l'état accepté (`.cache/accepte/`), sinon depuis la
référence publiée (`.cache/ref/`), blocs appariés par contenu ; régressions des contrôles (code 1) ; avec
`--groupes`, les changements regroupés par sorte sur tous les documents."""

import collections
import difflib
import json
import os
import re

from . import depot, sortie
from .outils import court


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


def _rows_diff(old, new, label, out):
    """Entrées (clé, ligne) : la clé nomme la sorte de changement, pour `--groupes`."""
    if old == new:
        return
    if len(old) == len(new):
        for i, (a, b) in enumerate(zip(old, new)):
            if a != b:
                cells = [f"[{j}] « {court(x, 50)} » -> « {court(y, 50)} »"
                         for j, (x, y) in enumerate(zip(a, b)) if x != y] if len(a) == len(b) else \
                    [f"{court(a, 80)} -> {court(b, 80)}"]
                out.append((f"tableau : {label}, cellules modifiées", f"    {label} ligne {i} : " + " ; ".join(cells)))
        return
    sm = difflib.SequenceMatcher(None, [tuple(r) for r in old], [tuple(r) for r in new], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        out.append((f"tableau : {label}, rangées ({tag})", f"    {label} lignes {i1}-{i2} -> {j1}-{j2} ({tag}) : "
                    f"{[court(list(r), 60) for r in old[i1:i2]][:3]} -> {[court(list(r), 60) for r in new[j1:j2]][:3]}"))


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
        # `doc` et `observations` se déduisent du reste du tableau (et du contrôle des totaux) : leur
        # changement se lit déjà dans les autres champs.
        t = {k: v for k, v in tables.get(b["id"], {}).items() if k not in ("id", "bbox", "doc", "observations")}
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


# Champs dérivés des cellules : ajoutés ou retirés d'un coup à tous les tableaux, résumés en une ligne
# par document au lieu d'être listés tableau par tableau. Un changement ensuite se lit comme une cellule.
CHAMPS_DERIVES = ("valeurs", "rangees", "colonnes_chemins", "calculs", "bloc_legende", "nom", "groupes", "defauts")


def _diff_tableau(label, ta, tb, out, counts):
    sub = []
    for k in sorted(set(ta) | set(tb)):
        if k in CHAMPS_DERIVES and (k not in ta) != (k not in tb):
            counts[("ajoute" if k in tb else "retire", k)] += 1
            continue
        if k == "valeurs" and ta.get("lignes") != tb.get("lignes"):
            continue  # reflet des cellules : le changement de `lignes` le dit déjà
        if k in ("lignes", "en_tetes") and isinstance(ta.get(k), list) and isinstance(tb.get(k), list):
            _rows_diff(ta[k], tb[k], k, sub)
        elif ta.get(k) != tb.get(k):
            sub.append((f"tableau : {k}", f"    {k} : {court(ta.get(k), 90)} -> {court(tb.get(k), 90)}"))
    if sub:
        # Une seule sorte par tableau : l'ensemble de ses champs changés (un tableau décollé change à la
        # fois `pages`, `suite` et `rangees_recollees` : c'est un seul changement à relire).
        # Les champs dérivés et les cellules suivent le reste : ils ne nomment la sorte que s'ils changent seuls.
        champs = {k.removeprefix("tableau : ") for k, _ in sub}
        propres = {c for c in champs if c not in CHAMPS_DERIVES and not c.startswith(("lignes", "en_tetes"))}
        cle = "tableau : " + ", ".join(sorted(propres or champs))
        out.append((None, f"  ~ {label} tableau :", ""))
        out.extend((cle, l, label) for k, l in sorted(sub, key=lambda kl: kl[0].removeprefix("tableau : ") not in propres))


# Champs de bloc à petites valeurs : leur changement se groupe avec ses valeurs (« type : paragraphe -> titre »).
CHAMPS_ENUM = ("type", "niveau", "puce", "suite")
RANG_STATUT = {"conforme": 0, "admis": 1, "brut": 2}
RANG_RESULTAT = {"ok": 0, "non-lance": 0, "avertissement": 1}


def _verification(base):
    t = _ref_read(base, "document.json")
    return json.loads(t).get("verification") if t else None


def _bilan(old, new):
    """Régressions et améliorations des contrôles entre deux `verification` : statut, puis défauts
    mesurés de chaque contrôle (sinon son résultat). Entrées (clé, ligne, contexte)."""
    if not old or not new:
        return [], []
    pire, mieux = [], []
    a, b = RANG_STATUT.get(old.get("statut"), 2), RANG_STATUT.get(new.get("statut"), 2)
    if a != b:
        (pire if b > a else mieux).append(
            (f"statut {old.get('statut')} -> {new.get('statut')}", f"statut : {old.get('statut')} -> {new.get('statut')}", ""))
    ca = {c["nom"]: c for c in old.get("controles", [])}
    for c in new.get("controles", []):
        o = ca.get(c["nom"])
        if not o:
            continue
        ma, mb = (o.get("mesure") or {}).get("defauts"), (c.get("mesure") or {}).get("defauts")
        if ma is not None and mb is not None:
            x, y, txt = ma, mb, f"{ma} -> {mb} défaut(s)"
        else:
            x, y = RANG_RESULTAT.get(o.get("resultat"), 2), RANG_RESULTAT.get(c.get("resultat"), 2)
            txt = f"{o.get('resultat')} -> {c.get('resultat')}"
        if x != y:
            (pire if y > x else mieux).append((c["nom"], f"{c['nom']} : {txt}", ""))
    return pire, mieux


def _grouper(groupes, doc, col, entrees, exemples=2):
    for k, line, ctx in entrees:
        if k is None:
            continue
        g = groupes.setdefault(k, {"n": 0, "docs": set(), "cols": set(), "ex": []})
        g["n"] += 1
        g["docs"].add(doc)
        g["cols"].add(col)
        # un exemple par collection d'abord : la même règle vue dans deux collections
        if len(g["ex"]) < exemples and all(c != col for c, _ in g["ex"]):
            g["ex"].append((col, f"{doc} {ctx + ' ' if ctx else ''}{line.strip()}"))


def _afficher_groupes(titre, groupes):
    if not groupes:
        return
    print(titre)
    for k, g in sorted(groupes.items(), key=lambda kv: (-len(kv[1]["docs"]), -kv[1]["n"], kv[0])):
        print(f"  {g['n']} × {k} — {len(g['docs'])} document(s), {len(g['cols'])} collection(s)")
        for _, ex in g["ex"]:
            print(f"      {court(ex, 150)}")


def diff_corpus(entries, root, doc_dir, limit=15, publie=False, groupes=False):
    """Ce que la sortie a changé depuis l'état accepté (`lpa38 accepter`), ou depuis la référence publiée
    pour un document sans état accepté (toujours avec `publie`). Les blocs sont appariés par contenu :
    une renumérotation seule est comptée, pas listée. Tout le reste est à relire.

    Barrière : un statut qui baisse ou un contrôle qui compte plus de défauts est une régression,
    listée en tête et rendue par le code 1. Avec `groupes`, les changements sont regroupés par sorte
    (champ, type de bloc, rangées…) sur tous les documents, avec un exemple par collection : la relecture
    se fait par sorte, pas document par document."""
    total, acceptes, nouveaux = 0, 0, 0
    g_chg, g_pire, g_mieux = {}, {}, {}
    regress = []
    for entry in entries:
        d = doc_dir(entry)
        rel = os.path.relpath(d, root)
        base = depot.base_doc(root, rel, publie)
        acceptes += base.startswith(depot.accepte_root(root))
        old_blocks = _ref_read(base, "blocs.jsonl")
        if old_blocks is None:
            nouveaux += 1
            if not groupes:
                print(f"{entry['id']} : nouveau document (absent de la publication)" if publie else
                      f"{entry['id']} : nouveau document (ni publié, ni accepté : lpa38 accepter {entry['id']})")
            continue
        old = [json.loads(l) for l in old_blocks.split("\n") if l]
        new = [json.loads(l) for l in open(os.path.join(d, "blocs.jsonl"))]
        old_tables_txt = _ref_read(base, sortie.TABLES)
        old_tables = sortie.parse_tables(old_tables_txt) if old_tables_txt is not None else {}
        new_tables = sortie.load_tables(d)
        pairs, gone, added = _apparier(old, new, old_tables, new_tables)
        idmap = {a["id"]: b["id"] for a, b in pairs}
        out, counts = [], collections.Counter()
        for b in gone:
            out.append((f"bloc retiré ({b['type']})", f"  - {b['id']} retiré ({b['type']}) : {court(b.get('texte', ''), 80)}", ""))
        for b in added:
            out.append((f"bloc ajouté ({b['type']})", f"  + {b['id']} ajouté ({b['type']}) : {court(b.get('texte', ''), 80)}", ""))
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
                    cle = f"{k} : {x} -> {y}" if k in CHAMPS_ENUM else f"{b['type']} : {k} modifié"
                    if isinstance(x, str) and isinstance(y, str):
                        x, y = _window(x, y)
                    out.append((cle, f"  ~ {label} {k} : {court(x, 90)} -> {court(y, 90)}", ""))
        rp = "enregistrements.jsonl"
        old_r = _ref_read(base, rp)
        if old_r is not None:  # un fichier disparu : toutes ses fiches retirées
            ra = {r["numero"]: r for r in (json.loads(l) for l in old_r.split("\n") if l)}
            rb = {r["numero"]: r for r in map(json.loads, open(os.path.join(d, rp)))} \
                if os.path.exists(os.path.join(d, rp)) else {}
            for num in sorted(set(ra) | set(rb)):
                if ra.get(num) != rb.get(num):
                    if num not in ra or num not in rb:
                        out.append((f"fiche {'ajoutée' if num in rb else 'retirée'}", f"  {'+' if num in rb else '-'} fiche {num}", ""))
                        continue
                    for k in sorted(set(ra[num]) | set(rb[num])):
                        if ra[num].get(k) != rb[num].get(k):
                            out.append((f"fiche : {k} modifié",
                                        f"  ~ fiche {num} {k} : {court(ra[num].get(k), 80)} -> {court(rb[num].get(k), 80)}", ""))
        pire, mieux = _bilan(_verification(base), _verification(d))
        notes = []
        if counts["renumerotes"]:
            notes.append(f"{counts['renumerotes']} bloc(s) renuméroté(s) sans autre changement")
        for (sens, k), n in sorted((c, n) for c, n in counts.items() if isinstance(c, tuple)):
            notes.append(f"champ « {k} » {'ajouté à' if sens == 'ajoute' else 'retiré de'} {n} tableau(x)")
        total += len(out)
        if pire:
            regress.append(entry["id"])
        if groupes:
            col = entry.get("collection", "")
            _grouper(g_chg, entry["id"], col, out)
            _grouper(g_chg, entry["id"], col, [(n.split(" ", 1)[1] if n[0].isdigit() else n, n, "") for n in notes])
            _grouper(g_pire, entry["id"], col, pire)
            _grouper(g_mieux, entry["id"], col, mieux)
            continue
        if not out and not notes and not pire and not mieux:
            continue
        print(f"{entry['id']} : {len(out)} changement(s) à relire" + (f" ({' ; '.join(notes)})" if notes else ""))
        for _, line, _ in pire:
            print(f"  ! régression : {line}")
        for _, line, _ in mieux:
            print(f"  ✓ amélioration : {line}")
        lines = [l for _, l, *_ in out]
        for line in (lines if not limit else lines[:limit]):
            print(line)
        if limit and len(lines) > limit:
            print(f"  … {len(lines) - limit} de plus (--max 0 : tout)")
    if groupes:
        _afficher_groupes("Régressions des contrôles :", g_pire)
        _afficher_groupes("Améliorations des contrôles :", g_mieux)
        _afficher_groupes("Changements, par sorte :", g_chg)
        if nouveaux:
            print(f"{nouveaux} nouveau(x) document(s), sans état de comparaison.")
    print(f"Total : {total} changement(s) à relire, dans {len(entries)} document(s) comparés"
          + (f" ({acceptes} à leur état accepté, les autres à la publication)." if acceptes else " à la publication."))
    if regress:
        print(f"Barrière : régression(s) dans {len(regress)} document(s) : {', '.join(regress[:10])}"
              + (" …" if len(regress) > 10 else ""))
        return 1
    return 0
