"""Ligne de commande.

    python -m lpa38 build [<doc-id>…]       construit les documents dans corpus/
    python -m lpa38 site [<doc-id>…]        génère le site HTML dans dist/site/
    python -m lpa38 resume <doc-id>         structure d'un document construit : plan, tableaux, notes, contrôles
    python -m lpa38 voir <doc-id> <cible> [<champ>]
                                            affiche un bloc (ou un enregistrement) et un de ses champs
    python -m lpa38 corriger <doc-id> <cible> <champ> <nouvelle valeur> --motif "…"
                             [--chercher "passage"] [--nature extraction|coquille-source] [--auteur "…"]
                                            enregistre une correction à la main dans corrections/<doc-id>.jsonl ;
                                            avec --chercher, ne remplace que ce passage (qui doit être unique)
    python -m lpa38 revue-preparer <doc-id> [--pages 1-40,61] [--par-lot 4]
                                            découpe le Markdown en lots pour la relecture par un modèle
    python -m lpa38 revue-fusionner <doc-id>
                                            vérifie et rassemble les constats des lots dans revues/<doc-id>.jsonl
    python -m lpa38 revue-pages <doc-id> <pages>
                                            produit les images des pages à revoir (dist/revue/<doc-id>/pages/)

Une cible est un identifiant de bloc (p015-t1) ou un numéro d'enregistrement (110256).
"""

import argparse
import datetime
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def catalogue():
    with open(os.path.join(ROOT, "catalogue.json")) as f:
        return {d["id"]: d for d in json.load(f)["documents"]}


def doc_dir(entry):
    return os.path.join(ROOT, "corpus", entry["collection"], entry["id"])


def load_output(entry):
    """Blocs (avec leurs tableaux) et enregistrements tels que publiés dans corpus/."""
    out = doc_dir(entry)
    blocks = [json.loads(l) for l in open(os.path.join(out, "blocs.jsonl"))]
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"] = json.load(open(os.path.join(out, "tableaux", f"{b['id']}.json")))
    rp = os.path.join(out, "enregistrements.jsonl")
    records = [json.loads(l) for l in open(rp)] if os.path.exists(rp) else []
    return blocks, records


def resolve(entry, cible, champ):
    from .corrections import _root, get_path, parse_path
    blocks, records = load_output(entry)
    is_block = cible.startswith("p") and "-" in cible
    target = next((b for b in blocks if b["id"] == cible), None) if is_block else \
        next((r for r in records if r.get("numero") == cible), None)
    if target is None:
        sys.exit(f"cible introuvable : {cible}")
    if not champ:
        return is_block, target, None
    toks = parse_path(champ)
    return is_block, target, get_path(_root(target, toks), toks)


def cmd_build(ids, cat):
    from .build import build
    for doc_id in ids:
        t = time.time()
        out, meta, blocks, records, warnings = build(cat[doc_id], ROOT)
        print(f"{doc_id}: {len(blocks)} blocs, {len(records)} enregistrements, "
              f"{len(warnings)} avertissements, {time.time() - t:.1f}s -> {os.path.relpath(out, ROOT)}")
        for c in meta["verification"]["controles"]:
            print(f"  [{c['resultat']}] {c['nom']} : {c['detail']}")
        for w in warnings[:20]:
            print("   ·", w)


def cmd_resume(entry):
    """Vue d'ensemble d'un document construit, pour repérer vite ce qui cloche."""
    import collections
    out = doc_dir(entry)
    meta = json.load(open(os.path.join(out, "document.json")))
    blocks, records = load_output(entry)
    print(f"{entry['id']} · {meta['provenance']['pages']} pages · statut {meta['verification']['statut']}")
    for c in meta["verification"]["controles"]:
        print(f"  [{c['resultat']}] {c['nom']} : {c['detail']}")
    if meta.get("a_completer"):
        print("  à compléter :", ", ".join(meta["a_completer"]))
    print("\nBlocs par type :", dict(collections.Counter(b["type"] for b in blocks).most_common()))
    print(f"Enregistrements : {len(records)}")
    print("\nPlan (titres de niveau 1 à 3) :")
    for b in blocks:
        if b["type"] == "titre" and b["niveau"] <= 3:
            print(f"  {'  ' * (b['niveau'] - 1)}{b['texte'][:90]}  [{b['id']}]")
    tables = [b for b in blocks if b["type"] == "tableau"]
    print(f"\nTableaux : {len(tables)} (dont {sum(1 for b in tables if len(b['tableau']['pages']) > 1)} sur plusieurs pages,"
          f" {sum(1 for b in tables if not b['tableau']['colonnes'])} sans en-tête)")
    for b in tables:
        t = b["tableau"]
        flags = []
        if len(t["pages"]) > 1:
            flags.append(f"pages {t['pages'][0]}-{t['pages'][-1]}")
        if not t["colonnes"]:
            flags.append("SANS EN-TÊTE")
        if t.get("unite"):
            flags.append(t["unite"])
        if t.get("groupes"):
            flags.append(f"{len(t['groupes'])} groupes")
        print(f"  {b['id']:9s} {len(t['lignes']):4d} lignes  {' | '.join(c[:18] for c in t['colonnes'][:5])}"
              + (f"   ({', '.join(flags)})" if flags else ""))
    som = [e for b in blocks if b["type"] == "sommaire" for e in b["entrees"]]
    if som:
        bad = [e for e in som if e["cible"].startswith("page-")]
        print(f"\nSommaire : {len(som)} entrées, {len(bad)} sans titre retrouvé"
              + (" : " + "; ".join(e["texte"][:40] for e in bad[:8]) if bad else ""))
    notes = [b for b in blocks if b["type"] == "note"]
    calls = sum(1 for b in blocks for m in b.get("marques", []) if m["type"] == "exposant")
    linked = sum(1 for b in blocks for m in b.get("marques", []) if m.get("note"))
    print(f"\nNotes : {len(notes)} ({sum(1 for n in notes if not n.get('appels'))} sans appel relié) ;"
          f" exposants : {calls}, dont {linked} reliés à une note")
    corr = [c for b in blocks for c in b.get("corrections", [])]
    print(f"Corrections appliquées : {len(corr)} {dict(collections.Counter(c.get('nature') for c in corr))}")
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cat = catalogue()
    cmd, rest = argv[1], argv[2:]
    if cmd == "build":
        cmd_build(rest or list(cat), cat)
    elif cmd == "site":
        from .site import build_site
        build_site([cat[i] for i in (rest or list(cat))], ROOT)
    elif cmd == "resume":
        return cmd_resume(cat[rest[0]])
    elif cmd == "voir":
        doc_id, cible = rest[0], rest[1]
        champ = rest[2] if len(rest) > 2 else None
        _, target, value = resolve(cat[doc_id], cible, champ)
        print(json.dumps(value if champ else target, ensure_ascii=False, indent=1))
    elif cmd == "corriger":
        from .corrections import append
        p = argparse.ArgumentParser(prog="lpa38 corriger")
        p.add_argument("doc_id")
        p.add_argument("cible")
        p.add_argument("champ")
        p.add_argument("apres")
        p.add_argument("--motif", required=True)
        p.add_argument("--auteur", default=None)
        p.add_argument("--chercher", default=None)
        p.add_argument("--nature", default="extraction", choices=["extraction", "coquille-source"])
        a = p.parse_args(rest)
        is_block, _, avant = resolve(cat[a.doc_id], a.cible, a.champ)
        key = "bloc" if is_block else "enregistrement"
        if a.chercher is not None:
            n = avant.count(a.chercher) if isinstance(avant, str) else 0
            if n != 1:
                sys.exit(f"« {a.chercher} » apparaît {n} fois dans {a.cible} {a.champ} : il faut un passage unique.")
            c = {key: a.cible, "champ": a.champ, "chercher": a.chercher, "remplacer": a.apres, "nature": a.nature,
                 "motif": a.motif, "auteur": a.auteur, "date": datetime.date.today().isoformat()}
            c = append(a.doc_id, ROOT, c)
            print(f"correction {c['id']} enregistrée ({a.nature}) : {a.cible} {a.champ}")
            print(f"  « {a.chercher} » -> « {a.apres} »")
            return 0
        try:
            apres = json.loads(a.apres)
        except json.JSONDecodeError:
            apres = a.apres
        if isinstance(avant, str) and not isinstance(apres, str):
            apres = a.apres
        c = {key: a.cible, "champ": a.champ, "avant": avant, "apres": apres, "nature": a.nature,
             "motif": a.motif, "auteur": a.auteur, "date": datetime.date.today().isoformat()}
        c = append(a.doc_id, ROOT, c)
        print(f"correction {c['id']} enregistrée : {a.cible} {a.champ}")
        print(f"  avant : {json.dumps(avant, ensure_ascii=False)}")
        print(f"  après : {json.dumps(apres, ensure_ascii=False)}")
        print("Reconstruisez le document pour l'appliquer : python -m lpa38 build " + a.doc_id)
    elif cmd in ("revue-preparer", "revue-fusionner", "revue-pages"):
        from . import revue
        return revue.main(cmd, rest, cat, ROOT)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
