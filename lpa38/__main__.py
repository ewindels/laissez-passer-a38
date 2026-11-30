"""Ligne de commande.

    python -m lpa38 build [<doc-id>…] [--details]
                                            construit les documents dans corpus/, en parallèle ; sortie
                                            courte (contrôles non « ok » seulement), sauf avec --details
    python -m lpa38 ingerer <doc-id>… [--depuis <doc-id>]
                                            fait entrer un ou plusieurs documents, sans agent : entrée du
                                            catalogue sur le modèle de l'édition construite la plus proche
                                            (ou de --depuis), construction (qui corrige d'office les coquilles
                                            de la source), attentes reprises de l'édition voisine, admission ;
                                            puis dit s'il faut un agent. Une collection : plf-{2006..2019}-vm-t2
    python -m lpa38 admettre [<doc-id>…]    signale (nature controle-admis) chaque contrôle en avertissement
                                            sous son seuil, retire ceux qui n'ont plus lieu, puis reconstruit
    python -m lpa38 site [<doc-id>…]        génère le site HTML dans dist/site/
    python -m lpa38 resume <doc-id> [--anomalies]
                                            structure d'un document construit : plan, tableaux, notes, contrôles ;
                                            avec --anomalies, seulement ce qui demande un examen
    python -m lpa38 page <doc-id> <n> [--pdf] [--complet] [--spans] [--filets] [--y 300-520]
                                            une page : couverture (caractères manquants ou en trop), blocs,
                                            tableaux ; --pdf ajoute le texte brut du PDF, --spans les lignes
                                            avec position, taille et police, --filets les traits dessinés ;
                                            --y limite ces deux vues à une bande de la page
    python -m lpa38 diff-corpus [<doc-id>…] [--max 40]
                                            ce que la sortie a changé depuis le dernier commit, bloc par bloc
                                            et cellule par cellule (à lire après une règle du parseur)
    python -m lpa38 regles [<doc-id>…]          combien de fois chaque règle du parseur a agi, par document
    python -m lpa38 coquilles [<doc-id>…] [--max 30]
                                            les coquilles de la source corrigées d'office au build, par règle
                                            et par forme, les plus rares (les plus suspectes) d'abord
    python -m lpa38 attentes-trier <doc-id> [--retirer 2,4-5]
                                            liste les attentes numérotées, en retire
    python -m lpa38 attentes-ajouter <doc-id> '<json>' […] | --lot fichier.jsonl
                                            ajoute des attentes, vérifiées sur la sortie (tout ou rien)
    python -m lpa38 voir <doc-id> <cible> [<champ>]
                                            affiche un bloc (ou un enregistrement) et un de ses champs
    python -m lpa38 corriger <doc-id> <cible> <champ> <nouvelle valeur> --motif "…"
                             [--nature extraction|coquille-source|orthographe-source] [--auteur "…"]
    python -m lpa38 corriger <doc-id> <cible> <champ> --chercher "passage" --remplacer "…" --motif "…"
    python -m lpa38 corriger <doc-id> <cible> --refuser <règle> [--passage "…"] --motif "…"
                                            écarte une coquille corrigée d'office au build (faux positif)
    python -m lpa38 corriger <doc-id> --lot fichier.jsonl     plusieurs corrections d'un coup (tout ou rien)
    python -m lpa38 corriger <doc-id> --retirer 6,7           retire des corrections
                                            enregistre une correction à la main dans corrections/<doc-id>.jsonl ;
                                            avec --chercher, ne remplace que ce passage (qui doit être unique) ;
                                            l'auteur par défaut est $LPA38_AUTEUR, sinon « agent »
    python -m lpa38 signaler <doc-id> '<json>' […] | --lot fichier.jsonl | --retirer 3,4
                                            enregistre ce qu'aucun autre outil ne garde (incohérence de la
                                            source hors contrôle, particularité, limite du format, défaut non
                                            réglé) dans signalements/<doc-id>.jsonl, cible vérifiée
    python -m lpa38 signalements [<doc-id>…] [--nature …] [--etiquette …]
                                            tous les signalements du corpus, par nature et par étiquette
    python -m lpa38 revue-preparer <doc-id> [--pages 1-40,61] [--par-lot 4]
                                            découpe le Markdown en lots pour la relecture par un modèle
    python -m lpa38 revue-fusionner <doc-id>
                                            vérifie et rassemble les constats des lots dans revues/<doc-id>.jsonl
    python -m lpa38 revue-constats <doc-id> [--tous]
                                            chaque constat de la relecture, avec le passage du texte brut du PDF
    python -m lpa38 revue-verdict <doc-id> <constat> confirme|infirme|incertain "explication" [--piste …]
                                            enregistre ton verdict sur un constat (puis revue-fusionner)
    python -m lpa38 revue-pages <doc-id> <pages>
                                            produit les images des pages à revoir (dist/revue/<doc-id>/pages/)

    python -m lpa38 series [--anomalies] [--serie <serie>] [--type aberrant|trou|somme-impot|…] [--max 50]
                                            recalcule les séries (series/<serie>/) à partir des enregistrements
                                            et des référentiels ; --anomalies liste ce que la construction
                                            fait apparaître (point aberrant, trou, rupture, renumérotation)

Une cible est un identifiant de bloc (p015-t1) ou un numéro d'enregistrement (110256).
"""

import argparse
import datetime
import json
import os
import re
import sys
import time

from . import sortie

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
    tables = sortie.load_tables(out)
    for b in blocks:
        if b["type"] == "tableau":
            b["tableau"] = tables[b["id"]]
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
    try:
        toks = parse_path(champ)
        return is_block, target, get_path(_root(target, toks), toks)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        sys.exit(f"champ introuvable dans {cible} : {champ} ({e})")


def _editions_liees(entry, cat):
    """(type de lien, entrée, fiches {numéro: fiche}) des éditions liées, telles qu'elles sont dans corpus/
    (avant cette construction).

    Une édition liée sans fiche lue (son parseur ne la reconnaît pas encore) ne sert pas de repère :
    on suit le lien dans la même direction jusqu'à une édition qui en a.
    """
    for lien in entry.get("liens", []):
        other, vus = cat.get(lien["cible"]), set()
        while other and other["id"] not in vus:
            vus.add(other["id"])
            rp = os.path.join(doc_dir(other), "enregistrements.jsonl")
            fiches = {}
            if os.path.exists(rp):
                with open(rp) as f:
                    for line in f:
                        if line.strip():
                            r = json.loads(line)
                            if r.get("numero"):
                                fiches[r["numero"]] = r
            if fiches:
                yield lien["type"], other, fiches
                break
            suite = next((l["cible"] for l in other.get("liens", []) if l["type"] == lien["type"]), None)
            other = cat.get(suite)


def voisins(entry, cat):
    """Numéros des fiches des éditions liées : {doc-id: ensemble des numéros}."""
    return {other["id"]: set(fiches) for _, other, fiches in _editions_liees(entry, cat)}


def fiches_voisines(entry, cat):
    """Fiches des éditions précédente et suivante (contrôle `rapprochement-editions`) :
    {type de lien: {"id", "millesime", "fiches"}}."""
    return {t: {"id": other["id"], "millesime": other.get("millesime"), "fiches": fiches}
            for t, other, fiches in _editions_liees(entry, cat)
            if t in ("edition-precedente", "edition-suivante")}


def _build_one(args):
    entry, nb, fv = args
    from .build import build
    t = time.time()
    out, meta, blocks, records, warnings = build(entry, ROOT, nb, fv)
    return {"id": entry["id"], "blocs": len(blocks), "enregistrements": len(records), "warnings": warnings,
            "controles": meta["verification"]["controles"], "statut": meta["verification"]["statut"],
            "duree": time.time() - t, "out": os.path.relpath(out, ROOT)}


def cmd_build(ids, cat, details=False):
    """Construit les documents, en parallèle (un processus par document).

    Sortie courte par défaut : une ligne par document, puis les seuls contrôles qui ne sont pas
    « ok » et les premiers avertissements. `--details` affiche tout.
    """
    t0 = time.time()
    jobs = [(cat[i], voisins(cat[i], cat), fiches_voisines(cat[i], cat)) for i in ids]
    if len(jobs) > 1:
        import concurrent.futures
        import multiprocessing
        from .parseur import source
        # les pages hors cache de chaque document se répartissent entre les cœurs restants
        workers, source.WORKERS = source.WORKERS, max(1, (os.cpu_count() or 1) // len(jobs))
        ctx = multiprocessing.get_context("fork")
        try:
            with concurrent.futures.ProcessPoolExecutor(max_workers=min(len(jobs), os.cpu_count() or 1),
                                                        mp_context=ctx) as ex:
                results = list(ex.map(_build_one, jobs))
        finally:
            source.WORKERS = workers
    else:
        results = [_build_one(j) for j in jobs]
    for r in results:
        print(f"{r['id']}: {r['statut']} · {r['blocs']} blocs, {r['enregistrements']} enregistrements, "
              f"{len(r['warnings'])} avertissements, {r['duree']:.1f}s -> {r['out']}")
        for c in r["controles"]:
            if details or c["resultat"] not in ("ok", "non-lance"):
                print(f"  [{c['resultat']}] {c['nom']} : {c['detail']}")
        shown = r["warnings"] if details else r["warnings"][:5]
        for w in shown:
            print("   ·", w)
        if len(shown) < len(r["warnings"]):
            print(f"   · … {len(r['warnings']) - len(shown)} de plus (--details)")
    if len(results) > 1:
        print(f"{len(results)} documents en {time.time() - t0:.1f}s")


def cmd_resume(entry, anomalies=False):
    """Vue d'ensemble d'un document construit, pour repérer vite ce qui cloche.

    Avec `anomalies`, n'affiche que ce qui demande un examen : contrôles non « ok », tableaux sans
    en-tête ou sur plusieurs pages, entrées de sommaire sans cible, notes sans appel.
    """
    import collections
    out = doc_dir(entry)
    meta = json.load(open(os.path.join(out, "document.json")))
    blocks, records = load_output(entry)
    print(f"{entry['id']} · {meta['provenance']['pages']} pages · statut {meta['verification']['statut']}")
    for c in meta["verification"]["controles"]:
        if not anomalies or c["resultat"] not in ("ok", "non-lance"):
            print(f"  [{c['resultat']}] {c['nom']} : {c['detail']}")
    if meta.get("a_completer"):
        print("  à compléter :", ", ".join(meta["a_completer"]))
    print("\nBlocs par type :", dict(collections.Counter(b["type"] for b in blocks).most_common()))
    print(f"Enregistrements : {len(records)}")
    if not anomalies:
        print("\nPlan (titres de niveau 1 à 3) :")
    for b in blocks:
        if not anomalies and b["type"] == "titre" and b["niveau"] <= 3:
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
        if anomalies and not (len(t["pages"]) > 1 or not t["colonnes"]):
            continue
        print(f"  {b['id']:9s} {len(t['lignes']):4d} lignes  {' | '.join(c[:18] for c in t['colonnes'][:5])}"
              + (f"   ({', '.join(flags)})" if flags else ""))
    som = [e for b in blocks if b["type"] == "sommaire" for e in b["entrees"]]
    if som:
        bad = [e for e in som if e["cible"].startswith("page-")]
        print(f"\nSommaire : {len(som)} entrées, {len(bad)} sans titre retrouvé"
              + (" : " + "; ".join(e["texte"][:40] for e in bad[:8]) if bad else ""))
    if anomalies:
        orphans = [b["id"] for b in blocks if b["type"] == "note" and not b.get("appels")]
        unlinked = [b["id"] for b in blocks for m in b.get("marques", []) if m["type"] == "exposant" and not m.get("note")]
        if orphans:
            print(f"Notes sans appel relié : {orphans[:15]}")
        if unlinked:
            print(f"Blocs avec un exposant non relié : {sorted(set(unlinked))[:15]}")
    notes = [b for b in blocks if b["type"] == "note"]
    calls = sum(1 for b in blocks for m in b.get("marques", []) if m["type"] == "exposant")
    linked = sum(1 for b in blocks for m in b.get("marques", []) if m.get("note"))
    print(f"\nNotes : {len(notes)} ({sum(1 for n in notes if not n.get('appels'))} sans appel relié) ;"
          f" exposants : {calls}, dont {linked} reliés à une note")
    corr = [c for b in blocks for c in b.get("corrections", [])]
    print(f"Corrections appliquées : {len(corr)} {dict(collections.Counter(c.get('nature') for c in corr))}")
    return 0


AUTEUR_DEFAUT = os.environ.get("LPA38_AUTEUR") or "agent"


def _make_refus(entry, spec):
    """Un refus prêt à écrire, à partir de {cible, refuser, champ?, passage?, motif} : il écarte une coquille
    que la construction corrige d'office (`coquilles.py`). Il doit viser une coquille corrigée aujourd'hui."""
    for k in ("cible", "motif"):
        if not spec.get(k):
            raise ValueError(f"« {k} » manque")
    blocks, _ = load_output(entry)
    b = next((x for x in blocks if x["id"] == spec["cible"]), None)
    if b is None:
        raise ValueError(f"bloc introuvable : {spec['cible']}")
    hits = [c for c in b.get("corrections", []) if c.get("regle")
            and spec["refuser"] in (c["regle"].split("/", 1)[1], "*")
            and (not spec.get("champ") or c["champ"] == spec["champ"])
            and (not spec.get("passage") or spec["passage"] in str(c.get("avant")))]
    if not hits:
        raise ValueError(f"aucune coquille « {spec['refuser']} » corrigée d'office dans {spec['cible']}"
                         + (f" sur « {spec['passage']} »" if spec.get("passage") else ""))
    c = {"bloc": spec["cible"], "refuser": spec["refuser"]}
    c.update({k: spec[k] for k in ("champ", "passage") if spec.get(k)})
    c.update(motif=spec["motif"], auteur=spec.get("auteur") or AUTEUR_DEFAUT, date=datetime.date.today().isoformat())
    return c


def _make_correction(entry, spec):
    """Une correction prête à écrire, à partir de {cible, champ, apres | chercher+remplacer, nature, motif}.

    La valeur actuelle est lue dans la sortie : on ne la recopie jamais à la main. Lève ValueError
    si la cible, le champ ou le passage ne conviennent pas.
    """
    from .corrections import NATURES
    if spec.get("refuser"):
        return _make_refus(entry, spec)
    for k in ("cible", "champ", "motif"):
        if not spec.get(k):
            raise ValueError(f"« {k} » manque")
    nature = spec.get("nature") or "extraction"
    if nature not in NATURES:
        raise ValueError(f"nature inconnue : {nature}")
    try:
        is_block, _, avant = resolve(entry, spec["cible"], spec["champ"])
    except SystemExit as e:
        raise ValueError(str(e))
    key = "bloc" if is_block else "enregistrement"
    c = {key: spec["cible"], "champ": spec["champ"]}
    if spec.get("chercher") is not None:
        if spec.get("remplacer") is None:
            raise ValueError("--chercher demande --remplacer")
        n = avant.count(spec["chercher"]) if isinstance(avant, str) else 0
        if n != 1:
            raise ValueError(f"« {spec['chercher']} » apparaît {n} fois dans {spec['cible']} {spec['champ']} :"
                             " il faut un passage unique")
        c.update(chercher=spec["chercher"], remplacer=spec["remplacer"])
    else:
        if "apres" not in spec:
            raise ValueError("il faut une nouvelle valeur, ou --chercher et --remplacer")
        apres = spec["apres"]
        if isinstance(apres, str) and not isinstance(avant, str):
            try:
                apres = json.loads(apres)
            except json.JSONDecodeError:
                pass
        c.update(avant=avant, apres=apres)
    c.update(nature=nature, motif=spec["motif"], auteur=spec.get("auteur") or AUTEUR_DEFAUT,
             date=datetime.date.today().isoformat())
    return c


def cmd_corriger(rest, cat):
    """Enregistre une ou plusieurs corrections, ou en retire.

        corriger <doc> <cible> <champ> <valeur> --motif "…"
        corriger <doc> <cible> <champ> --chercher "…" --remplacer "…" --motif "…"
        corriger <doc> <cible> --refuser point [--passage "M.Dupont"] [--champ texte] --motif "…"
                                                    écarte une coquille corrigée d'office au build
        corriger <doc> --lot corrections.jsonl      une correction par ligne (mêmes clés) ; tout ou rien
        corriger <doc> --retirer 6,7                retire des corrections par identifiant
    """
    from .corrections import NATURES, append, load, path_for
    p = argparse.ArgumentParser(prog="lpa38 corriger")
    p.add_argument("doc_id")
    p.add_argument("cible", nargs="?")
    p.add_argument("champ", nargs="?")
    p.add_argument("apres", nargs="?")
    p.add_argument("--motif")
    p.add_argument("--auteur", default=None)
    p.add_argument("--chercher", default=None)
    p.add_argument("--remplacer", default=None)
    p.add_argument("--nature", default="extraction", choices=list(NATURES))
    p.add_argument("--refuser", default=None, help="règle des coquilles à écarter (zero-de-tete, virgule, numero, point, *)")
    p.add_argument("--passage", default=None, help="avec --refuser : le passage visé")
    p.add_argument("--lot", default=None, help="fichier JSONL : cible, champ, apres ou chercher/remplacer, nature, motif"
                                              " (ou cible, refuser, passage, motif)")
    p.add_argument("--retirer", default=None, help="identifiants séparés par des virgules")
    a = p.parse_args(rest)
    entry = cat[a.doc_id]
    if a.retirer:
        ids = {int(x) for x in a.retirer.split(",") if x.strip()}
        existing = load(a.doc_id, ROOT)
        missing = ids - {c["id"] for c in existing}
        if missing:
            sys.exit(f"corrections inconnues : {sorted(missing)}")
        with open(path_for(a.doc_id, ROOT), "w") as f:
            for c in existing:
                if c["id"] not in ids:
                    f.write(json.dumps(c, ensure_ascii=False) + "\n")
        print(f"{len(ids)} correction(s) retirée(s) : {sorted(ids)}. Reconstruis : python -m lpa38 build {a.doc_id}")
        return 0
    if a.lot:
        specs = [json.loads(l) for l in open(a.lot) if l.strip()]
    elif a.refuser:
        if not (a.cible and a.motif):
            sys.exit("usage : corriger <doc> <cible> --refuser <règle> [--passage …] --motif …")
        specs = [{"cible": a.cible, "refuser": a.refuser, "champ": a.champ, "passage": a.passage,
                  "motif": a.motif, "auteur": a.auteur}]
    else:
        if not (a.cible and a.champ and a.motif):
            sys.exit("usage : corriger <doc> <cible> <champ> (<valeur> | --chercher … --remplacer …) --motif …")
        spec = {"cible": a.cible, "champ": a.champ, "motif": a.motif, "nature": a.nature, "auteur": a.auteur}
        if a.chercher is not None:
            spec.update(chercher=a.chercher, remplacer=a.remplacer if a.remplacer is not None else a.apres)
        elif a.apres is not None:
            spec["apres"] = a.apres
        specs = [spec]
    made, errors = [], []
    for n, spec in enumerate(specs, 1):
        try:
            made.append(_make_correction(entry, spec))
        except ValueError as e:
            errors.append(f"  ligne {n} ({spec.get('cible')} {spec.get('champ')}) : {e}")
    if errors:
        sys.exit("aucune correction enregistrée :\n" + "\n".join(errors))
    for c in made:
        c = append(a.doc_id, ROOT, c)
        cible = c.get("bloc") or c.get("enregistrement")
        if "refuser" in c:
            print(f"refus {c['id']} : coquille « {c['refuser']} » écartée dans {cible}"
                  + (f" sur « {c['passage']} »" if c.get("passage") else ""))
        elif "chercher" in c:
            print(f"correction {c['id']} ({c['nature']}) : {cible} {c['champ']} « {c['chercher']} » -> « {c['remplacer']} »")
        else:
            print(f"correction {c['id']} ({c['nature']}) : {cible} {c['champ']} "
                  f"{json.dumps(c['avant'], ensure_ascii=False)[:80]} -> {json.dumps(c['apres'], ensure_ascii=False)[:80]}")
    print(f"Reconstruis pour les appliquer : python -m lpa38 build {a.doc_id}")
    return 0


def _statut_actuel(entry):
    p = os.path.join(doc_dir(entry), "document.json")
    return json.load(open(p))["verification"]["statut"] if os.path.exists(p) else None


def _quiet(fn, *a):
    """Lance fn en gardant sa sortie ; rend (résultat, lignes de sortie)."""
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a)
    return r, buf.getvalue().splitlines()


def cmd_admettre(ids, cat):
    """Met à jour les signalements `controle-admis` de chaque document, puis le reconstruit."""
    from . import admission
    for i in ids:
        admission.admettre(ROOT, cat[i], doc_dir(cat[i]))
    _, lines = _quiet(cmd_build, ids, cat)
    for l in lines:
        if not l.startswith("   ·"):
            print(l)
    return 0


def _source_voisine(doc_id, cat):
    """L'édition construite la plus proche de `doc_id` dans la même collection (même identifiant, autre millésime)."""
    m = re.search(r"(19|20)\d\d", doc_id)
    if not m:
        return None
    forme = re.compile(re.escape(doc_id[:m.start()]) + r"((?:19|20)\d\d)" + re.escape(doc_id[m.end():]) + "$")
    annee = int(m.group(0))
    proches = sorted((abs(int(f.group(1)) - annee), i) for i in cat if i != doc_id and (f := forme.match(i))
                     and os.path.exists(os.path.join(doc_dir(cat[i]), "document.json")))
    return proches[0][1] if proches else None


def _ingerer_un(doc_id, src, cat):
    """Fait entrer un document ; rend (statut, catalogue à jour, lignes du compte rendu)."""
    from . import admission, attentes, outils
    out = []
    if doc_id not in cat:
        src = src or _source_voisine(doc_id, cat)
        if not src:
            raise SystemExit(f"{doc_id} n'est pas au catalogue, et aucune édition de sa collection n'est construite : "
                             "ajoute son entrée à la main, ou donne --depuis <édition voisine>.")
        _quiet(outils.catalogue_ajouter, ROOT, doc_id, src)
        cat = catalogue()
        from . import depot
        if not os.path.exists(depot.source_path(ROOT, cat[doc_id]["fichier_local"])):
            raise SystemExit(f"{doc_id} : PDF absent ({cat[doc_id]['fichier_local']}). "
                             "Dépose-le, ou corrige fichier_local dans catalogue.json.")
        out.append(f"inscrit au catalogue sur le modèle de {src}")
    entry = cat[doc_id]
    linked = [l["cible"] for l in entry.get("liens", [])
              if l["cible"] in cat and os.path.exists(os.path.join(doc_dir(cat[l["cible"]]), "document.json"))]
    src = src or _source_voisine(doc_id, cat)
    before = {i: _statut_actuel(cat[i]) for i in linked}

    _quiet(cmd_build, [doc_id], cat)
    blocks, records = load_output(entry)
    n = sum(1 for b in blocks for c in b.get("corrections", []) if c.get("regle", "").startswith("coquilles/"))
    out.append(f"coquilles de la source : {n} corrigée(s) d'office")
    if src and not os.path.exists(attentes.path_for(doc_id, ROOT)) and attentes.load(src, ROOT):
        _, lines = _quiet(outils.attentes_proposer, ROOT, entry, src, blocks, records)
        out.append(f"attentes reprises de {src} : " + (lines[0] if lines else "aucune"))
    _quiet(cmd_build, [doc_id], cat)
    _quiet(admission.admettre, ROOT, entry, doc_dir(entry))
    _quiet(cmd_build, [doc_id] + linked, cat)
    # une édition liée qui était admise peut voir changer un détail (codes connus de la collection)
    redo = [i for i in linked if before[i] == "admis" and _statut_actuel(cat[i]) == "brut"]
    if redo:
        _quiet(cmd_admettre, redo, cat)

    meta = json.load(open(os.path.join(doc_dir(entry), "document.json")))
    v = meta["verification"]
    out.insert(0, f"{doc_id} : {v['statut']} · {meta['provenance']['pages']} pages, {len(blocks)} blocs, "
                  f"{len(records)} enregistrements")
    for c in v["controles"]:
        if c["resultat"] not in ("ok", "non-lance"):
            out.append(f"  [{c['resultat']}] {c['nom']} : {c['detail'][:200]}")
    if meta.get("a_completer"):
        out.append("  à compléter : " + ", ".join(meta["a_completer"]))
    for i in redo:
        out.append(f"  édition liée {i} : admission refaite, {_statut_actuel(cat[i])}")
    return v["statut"], cat, out


def cmd_ingerer(rest, cat):
    """Fait entrer une ou plusieurs éditions, sans agent.

    Pour chaque document : 1. catalogue, sur le modèle de `--depuis` ou de l'édition construite la plus
    proche de la même collection ; 2. construction, qui corrige d'office les coquilles de la source
    (`coquille-source`, jamais silencieuses) ; 3. attentes de départ reprises de l'édition voisine, si le
    document n'en a pas ; 4. admission : les contrôles en avertissement sous leur seuil deviennent des
    signalements `controle-admis` ; 5. reconstruction du document et de ses éditions liées.
    Plusieurs documents se traitent en partant des éditions déjà construites : chacun sert de modèle au
    suivant. Un échec (PDF absent) n'arrête pas les autres. Sortie : le statut de chacun, puis le bilan.
    """
    src = rest[rest.index("--depuis") + 1] if "--depuis" in rest else None
    ids = [r for r in rest if not r.startswith("--") and r != src]
    if not ids:
        sys.exit("usage : lpa38 ingerer <doc-id>… [--depuis <doc-id>]")

    def distance(i):
        voisine = _source_voisine(i, cat)
        if i in cat or not voisine:
            return 0
        an = lambda x: int(re.search(r"(19|20)\d\d", x).group(0))
        return abs(an(i) - an(voisine))

    statuts, echecs, reste = {}, {}, list(ids)
    while reste:
        doc_id = min(reste, key=distance)  # l'édition la plus proche d'une édition construite d'abord
        reste.remove(doc_id)
        try:
            statuts[doc_id], cat, lines = _ingerer_un(doc_id, src if len(ids) == 1 else None, cat)
        except SystemExit as e:
            echecs[doc_id] = str(e)
            print(f"{doc_id} : échec · {e}")
            continue
        print("\n".join(lines if len(ids) == 1 else [l for l in lines if not l.startswith(("coquilles", "attentes", "inscrit"))]))
    if len(ids) > 1:
        par = {}
        for i, s in statuts.items():
            par.setdefault(s, []).append(i)
        print("\nBilan : " + " · ".join(f"{s} {len(v)}" for s, v in sorted(par.items()))
              + (f" · échec {len(echecs)}" if echecs else ""))
        if par.get("brut"):
            print("brut : " + " ".join(sorted(par["brut"])))
    bruts = [i for i, s in statuts.items() if s == "brut"]
    if bruts:
        print("Au-dessus des seuils : il faut un agent (skill nouveau-document, étape 3).")
    elif not echecs:
        print("Rien d'autre à faire. Ce qui reste est dans les signalements, pour la revue de collection.")
    return 1 if bruts or echecs else 0


def cmd_series(rest, cat):
    """Recalcule les séries ; avec --anomalies, liste ce que leur construction fait apparaître."""
    import collections
    from .series import depenses_fiscales as df
    opt = lambda k: rest[rest.index(k) + 1] if k in rest else None
    eds = df.charger(cat, doc_dir, load_output)
    ref = df.charger_referentiel(ROOT)
    from .series import indicateurs as ind
    iref = ind.charger_referentiel(ROOT)
    mesures, points, etats, anomalies = df.construire(eds, ref, ind.cle_mission(iref))
    sans_objet = df.reconnaitre(anomalies, ref)
    for e in eds:
        e["path"] = doc_dir(cat[e["id"]])
    aggr = ind.construire(eds, points, iref)
    ind.lignes_impot_des_etats(etats, eds, iref, aggr["depenses-fiscales-par-impot"][0])
    out = df.ecrire(ROOT, eds, mesures, points, etats)
    sans_preuve = [e["id"] for e in eds if e["nature_lue"] != "imprimee" and not e["preuve"]]
    print(f"{os.path.relpath(out, ROOT)} : {len(mesures)} mesure(s), {len(points)} point(s), "
          f"{len(etats)} état(s), {len(eds)} édition(s)")
    if sans_preuve:
        print("  nature sans preuve trouvée dans : " + ", ".join(sans_preuve))
    if sans_objet:
        print("  écarts reconnus sans objet (à retirer du référentiel) : "
              + ", ".join(" ".join(str(x) for x in k) for k in sans_objet))
    for serie, (ents, pts, an, meta) in aggr.items():
        d = ind.ecrire(ROOT, serie, ents, pts, meta)
        ouv = collections.Counter(a["type"] for a in an if not a.get("reconnu"))
        print(f"{os.path.relpath(d, ROOT)} : {len(ents)} entité(s), {len(pts)} point(s) ; anomalies : "
              + (", ".join(f"{k} {v}" for k, v in sorted(ouv.items())) or "aucune")
              + f" ; reconnues {sum(1 for a in an if a.get('reconnu'))}")
        anomalies = anomalies + an
    isans = ind.sans_objet(iref)
    if isans:
        print("  écarts reconnus sans objet (indicateurs, à retirer du référentiel) : "
              + "; ".join(" ".join(str(x) for x in k if x) for k in isans))
    if "--serie" in rest:
        anomalies = [a for a in anomalies if a.get("serie", df.SERIE) == opt("--serie")]
    info = {"revision-forte", "rupture-regle"}
    ouvertes = [a for a in anomalies if not a.get("reconnu") and a["type"] not in info]
    par_type = collections.Counter(a["type"] for a in ouvertes)
    print("  anomalies : " + (", ".join(f"{k} {v}" for k, v in sorted(par_type.items())) or "aucune")
          + f" ; reconnues {sum(1 for a in anomalies if a.get('reconnu'))}"
          + "".join(f" ; {k} {sum(1 for a in anomalies if a['type'] == k)} (pour information)" for k in sorted(info)))
    if "--anomalies" in rest:
        t, limit = opt("--type"), int(opt("--max") or 50)
        sel = [a for a in anomalies if (a["type"] == t if t else a in ouvertes)]
        for a in sel[:limit]:
            head = (a["serie"] + " " if a.get("serie") else "") + (a.get("cle") or a.get("numero") or "")
            where = " ".join(str(a[k]) for k in ("annee", "millesime", "avant", "apres", "edition") if k in a)
            print(f"  [{a['type']}] {head} {where} : {a['constat']}")
        if len(sel) > limit:
            print(f"  … {len(sel) - limit} de plus (--max)")
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cat = catalogue()
    cmd, rest = argv[1], argv[2:]
    if cmd == "build":
        details = "--details" in rest
        ids = [r for r in rest if not r.startswith("--")]
        cmd_build(ids or list(cat), cat, details)
    elif cmd == "ingerer":
        return cmd_ingerer(rest, cat)
    elif cmd == "admettre":
        return cmd_admettre(rest or [i for i in cat if os.path.exists(os.path.join(doc_dir(cat[i]), "document.json"))], cat)
    elif cmd == "site":
        from .site import build_site
        build_site([cat[i] for i in (rest or list(cat))], ROOT)
    elif cmd == "resume":
        return cmd_resume(cat[rest[0]], "--anomalies" in rest)
    elif cmd == "page":
        from . import outils
        entry = cat[rest[0]]
        ymin = ymax = None
        if "--y" in rest:
            ymin, ymax = (float(v) for v in rest[rest.index("--y") + 1].split("-"))
        return outils.page(entry, ROOT, doc_dir(entry), int(rest[1]), "--pdf" in rest, "--complet" in rest,
                           "--spans" in rest, "--filets" in rest, ymin, ymax)
    elif cmd == "diff-corpus":
        from . import outils
        limit = int(rest[rest.index("--max") + 1]) if "--max" in rest else 40
        ids = [r for i, r in enumerate(rest) if not r.startswith("--") and (i == 0 or rest[i - 1] != "--max")]
        return outils.diff_corpus([cat[i] for i in (ids or list(cat))], ROOT, doc_dir, limit)
    elif cmd == "regles":
        from . import outils
        return outils.regles([cat[i] for i in (rest or list(cat))], doc_dir)
    elif cmd == "coquilles":
        from . import outils
        limit = int(rest[rest.index("--max") + 1]) if "--max" in rest else 30
        ids = [r for i, r in enumerate(rest) if not r.startswith("--") and (i == 0 or rest[i - 1] != "--max")]
        return outils.coquilles([cat[i] for i in (ids or list(cat))], doc_dir, limit)
    elif cmd == "attentes-trier":
        from . import outils
        opt = lambda k: rest[rest.index(k) + 1] if k in rest else None
        return outils.attentes_trier(ROOT, cat[rest[0]], opt("--retirer"))
    elif cmd == "attentes-ajouter":
        from . import outils
        entry = cat[rest[0]]
        blocks, records = load_output(entry)
        if "--lot" in rest:
            specs = [json.loads(l) for l in open(rest[rest.index("--lot") + 1]) if l.strip()]
        else:
            specs = [json.loads(x) for x in rest[1:]]
        return outils.attentes_ajouter(ROOT, entry, specs, blocks, records)
    elif cmd == "voir":
        doc_id, cible = rest[0], rest[1]
        champ = rest[2] if len(rest) > 2 else None
        _, target, value = resolve(cat[doc_id], cible, champ)
        print(json.dumps(value if champ else target, ensure_ascii=False, indent=1))
    elif cmd == "corriger":
        return cmd_corriger(rest, cat)
    elif cmd == "signaler":
        from . import signalements
        entry = cat[rest[0]]
        if "--retirer" in rest:
            from .outils import _ranges
            return signalements.remove(ROOT, entry, set(_ranges(rest[rest.index("--retirer") + 1])))
        blocks, records = load_output(entry)
        if "--lot" in rest:
            specs = [json.loads(l) for l in open(rest[rest.index("--lot") + 1]) if l.strip()]
        else:
            specs = [json.loads(x) for x in rest[1:]]
        return signalements.add(ROOT, entry, specs, blocks, records)
    elif cmd == "signalements":
        from . import signalements
        opt = lambda k: rest[rest.index(k) + 1] if k in rest else None
        skip = {opt("--nature"), opt("--etiquette")}
        ids = [r for r in rest if not r.startswith("--") and r not in skip]
        return signalements.listing(ROOT, [cat[i] for i in (ids or list(cat))], opt("--nature"), opt("--etiquette"))
    elif cmd == "series":
        return cmd_series(rest, cat)
    elif cmd in ("revue-preparer", "revue-fusionner", "revue-pages", "revue-constats", "revue-verdict"):
        from . import revue
        return revue.main(cmd, rest, cat, ROOT)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
