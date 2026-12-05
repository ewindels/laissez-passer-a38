"""Ligne de commande : `python -m lpa38 -h`, puis `python -m lpa38 <commande> -h`."""

import argparse
import collections
import concurrent.futures
import contextlib
import datetime
import io
import json
import multiprocessing
import os
import re
import sys
import time

from . import admission, depot, outils, rapprochements, signalements, sortie, structure
from .build import build
from .corrections import NATURES, _root, append, get_path, load, parse_path, path_for
from .parseur import gabarits, source
from .series import credits_budgetaires as cb
from .series import depenses_fiscales as df
from .series import indicateurs as ind
from .series import indicateurs_performance as ip
from .series import recettes_fiscales as rf
from .site import build_site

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


def _build_one(entry):
    t = time.time()
    out, meta, blocks, records, warnings = build(entry, ROOT)
    return {"id": entry["id"], "blocs": len(blocks), "enregistrements": len(records), "warnings": warnings,
            "duree": time.time() - t, "out": os.path.relpath(out, ROOT)}


def _statuts_ref():
    """{doc-id: statut} du corpus publié (`etat-corpus.jsonl`)."""
    p = os.path.join(ROOT, "etat-corpus.jsonl")
    if not os.path.exists(p):
        return {}
    return {d["id"]: d["statut"] for d in map(json.loads, open(p)) if "statut" in d and "id" in d}


def _verification(entry):
    p = os.path.join(doc_dir(entry), "document.json")
    return json.load(open(p))["verification"] if os.path.exists(p) else None


def _groupes(ids, cat):
    """Les messages des agents metteur-au-point (skill nouveau-document, étape 3), un par contrôle au-dessus
    de son seuil dans les documents `brut` de `ids` : `continuite-collection` d'abord, puis du contrôle qui
    touche le plus de documents au moins. Les éditions au point : `conforme` ou `admis`, même collection,
    millésimes les plus proches.

    `totaux-tableaux` ne compte que les tableaux dont un écart a pour cause la structure : un document dont
    les autres écarts sont des fautes probables de la source n'a pas d'agent, il va à la revue de collection
    (dernière ligne)."""
    groupes, sources = {}, []
    for i in ids:
        v = _verification(cat[i])
        if not v or v["statut"] != "brut":
            continue
        for c in v["controles"]:
            if c["resultat"] in ("ok", "non-lance") or c["nom"] == "admission":
                continue
            m = c.get("mesure")
            if not admission.au_dessus(c["nom"], m and (m["defauts"], m["base"])):
                continue
            detail = f"{m['defauts']}/{m['base']}" if m else "jamais admis"
            if c["nom"] == "totaux-tableaux" and m:
                causes = _causes_totaux(cat[i])
                mal = [t for t, cause in causes.items() if cause == "structure"]
                if len(causes) - len(mal):
                    sources.append((i, len(causes) - len(mal)))
                if not admission.au_dessus(c["nom"], (len(mal), m["base"])):
                    continue
                detail = f"{len(mal)} tableau(x) à la structure en cause sur {m['base']}"
            groupes.setdefault(c["nom"], []).append((i, detail))
    out = []
    for nom, docs in sorted(groupes.items(), key=lambda g: (g[0] != "continuite-collection", -len(g[1]), g[0])):
        ans = [cat[i].get("millesime") or 0 for i, _ in docs]
        cols = {cat[i]["collection"] for i, _ in docs}
        prets = sorted((min(abs((e.get("millesime") or 0) - a) for a in ans), j) for j, e in cat.items()
                       if e["collection"] in cols and j not in dict(docs)
                       and (_verification(e) or {}).get("statut") in ("conforme", "admis"))
        out.append(f"Contrôle : `{nom}`. Documents au-dessus du seuil : "
                   + ", ".join(f"`{i}` ({d})" for i, d in docs) + "."
                   + (" Seuls les tableaux à la structure en cause relèvent du parseur (`resume <doc-id>… --controle "
                      "totaux-tableaux` les marque, avec la lecture que la structure a faite de chaque total)."
                      if nom == "totaux-tableaux" else "")
                   + (" Éditions au point les plus proches : " + ", ".join(f"`{j}`" for _, j in prets[:3]) + "."
                      if prets else ""))
    if sources:
        out.append("Sans agent, pour la revue de collection : totaux qui ne retombent pas, faute probable de la "
                   "source (à vérifier sur le PDF, puis à reconnaître) : "
                   + ", ".join(f"`{i}` ({n})" for i, n in sources) + ".")
    return out


def _causes_totaux(entry):
    """{tableau: cause} des totaux qui ne retombent pas (écarts non reconnus) : `structure` si l'un de ses
    écarts a cette cause, sinon `source` (`controles.totaux_tableaux`)."""
    ctrl = json.load(open(os.path.join(doc_dir(entry), "controles.json")))
    out = {}
    for e in ctrl.get("totaux", []):
        if not e.get("reconnu"):
            out[e["tableau"]] = "structure" if "structure" in (out.get(e["tableau"]), e["cause"]) else "source"
    return out


def _print_groupes(ids, cat):
    groupes = _groupes(ids, cat)
    if groupes:
        agents = [g for g in groupes if g.startswith("Contrôle")]
        print(f"\nAu-dessus des seuils, par contrôle : {len(agents)} groupe(s), chacun le message d'un agent "
              "metteur-au-point (skill nouveau-document, étape 3) :" if agents else "\nAucun groupe d'agent.")
        for g in groupes:
            print("  " + g)
    return groupes


def cmd_build(ids, cat, details=False):
    """Construit les documents, en parallèle (un processus par document).

    Puis la passe de collection (`rapprochements.passe`) sur les collections touchées : les contrôles
    entre éditions et le statut de chaque édition. Sortie courte par défaut : les documents `brut` ou dont
    le statut diffère du corpus publié (`etat-corpus.jsonl`), avec leurs contrôles non « ok » abrégés, puis
    le compte des autres et leurs contrôles admis, et les messages des agents s'il en faut. `--details` affiche tout, document par
    document. Rend {doc-id: (statut avant, statut après)} pour toutes les éditions des collections touchées.
    """
    t0 = time.time()
    jobs = [cat[i] for i in ids]
    if len(jobs) > 1:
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
    statuts = {}
    for col in sorted({cat[i]["collection"] for i in ids}):
        statuts.update(rapprochements.passe([e for e in cat.values() if e["collection"] == col], ROOT,
                                            load_output))
        sortie.write_package(ROOT, col, [e for e in cat.values() if e["collection"] == col])
    ref = _statuts_ref()
    calmes, admis = collections.Counter(), {}
    for r in results:
        v = json.load(open(os.path.join(ROOT, r["out"], "document.json")))["verification"]
        r["statut"], r["controles"] = v["statut"], v["controles"]
        change = ref.get(r["id"], r["statut"]) != r["statut"]
        if not details and len(results) > 1 and r["statut"] != "brut" and not change:
            calmes[r["statut"]] += 1
            for c in r["controles"]:
                if c["resultat"] not in ("ok", "non-lance") and c["nom"] != "admission":
                    admis.setdefault(c["nom"], []).append(r["id"])
            continue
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
    if calmes:
        print(f"{sum(calmes.values())} autre(s) document(s), statut inchangé ("
              + ", ".join(f"{s} {n}" for s, n in sorted(calmes.items())) + ")"
              + (" ; leurs contrôles admis (détail : resume <doc-id>… --controle <nom>) :" if admis else ""))
        for nom, docs in sorted(admis.items(), key=lambda x: (-len(x[1]), x[0])):
            print(f"  {nom} ({len(docs)}) : {' '.join(docs)}")
    for i, (avant, apres) in sorted(statuts.items()):
        if i not in ids and avant != apres:
            print(f"édition voisine {i} : {avant} -> {apres}")
    if len(results) > 1:
        print(f"{len(results)} documents en {time.time() - t0:.1f}s")
    _print_groupes(list(ids) + [i for i, (avant, apres) in sorted(statuts.items())
                                if apres == "brut" != avant and i not in ids], cat)
    return statuts


def _nombre(x):
    """Un nombre calculé, écrit comme un montant imprimé : « 171 131 025 », « 190,65 »."""
    s = f"{x:,.2f}".replace(",", " ").replace(".", ",")
    return s[:-3] if s.endswith(",00") else s


def _rangees(rs):
    """Des rangs de rangées, en plages : [3, 4, 5, 9] -> « 3-5, 9 » (« p012-t3:4 » pour un autre tableau)."""
    out, run = [], []
    for r in rs + [None]:
        if isinstance(r, int) and run and r == run[-1] + 1:
            run.append(r)
            continue
        if run:
            out.append(f"{run[0]}-{run[-1]}" if len(run) > 1 else str(run[0]))
        run = [r] if isinstance(r, int) else []
        if isinstance(r, str):
            out.append(r)
    return ", ".join(out)


def _resume_controle(entry, nom, n_max):
    """Un contrôle d'un document : sa mesure et son seuil, puis ses défauts. `totaux-tableaux` : un tableau
    par ligne, avec l'intitulé de la ligne et l'en-tête de la colonne du premier écart ; `couverture-*` :
    les pages qui perdent ou ajoutent le plus de caractères ; les autres : le détail du contrôle."""
    v = _verification(entry)
    if v is None:
        print(f"{entry['id']} : pas construit")
        return
    c = next((c for c in v["controles"] if c["nom"] == nom), None)
    if c is None:
        sys.exit(f"contrôle inconnu : {nom} (connus : {', '.join(x['nom'] for x in v['controles'])})")
    m = c.get("mesure")
    mesure = "" if c["resultat"] in ("ok", "non-lance") else " · " + (
        f"{m['defauts']}/{m['base']}, seuil {m['seuil']:.1%}, "
        + ("au-dessus" if admission.au_dessus(nom, (m["defauts"], m["base"])) else "sous le seuil")
        if m else "jamais admis")
    print(f"{entry['id']} · {v['statut']} · {nom} : {c['resultat']}{mesure}")
    if c["resultat"] in ("ok", "non-lance"):
        return
    ctrl = json.load(open(os.path.join(doc_dir(entry), "controles.json")))
    lines = []
    if nom == "totaux-tableaux":
        tables = sortie.load_tables(doc_dir(entry))
        causes = _causes_totaux(entry)
        par = {}
        for e in ctrl.get("totaux", []):
            if not e.get("reconnu"):
                par.setdefault(e["tableau"], []).append(e)
        mal = sum(1 for c in causes.values() if c == "structure")
        print(f"  cause : {mal} tableau(x) à la structure en cause (le parseur), {len(causes) - mal} faute(s) "
              "probable(s) de la source (à vérifier sur le PDF)")
        for tid, es in sorted(par.items(), key=lambda p: causes[p[0]] != "structure"):
            t, e = tables.get(tid, {}), es[0]
            rows, cols = t.get("lignes", []), t.get("colonnes", [])
            row = rows[e["ligne"]] if e["ligne"] < len(rows) else []
            lab = next((x for x in row if x), "")[:40]
            col = cols[e["colonne"]][:30] if e["colonne"] < len(cols) else ""
            lines.append(f"  {tid} ×{len(es)} · ligne {e['ligne']} « {lab} » · col. {e['colonne']} « {col} » : "
                         f"{e['total']} imprimé, {_nombre(e['somme'])} calculé ({e['termes']} termes)"
                         + (f" · {len(rows)} lignes, {len(t.get('en_tetes', []))} rangée(s) d'en-tête,"
                            f" pages {t['pages'][0]}-{t['pages'][-1]}" if len(t.get("pages", [])) > 1 else "")
                         + f" · lecture : {e['lecture']}, rangées {_rangees(e['rangees'])} · écart : {e['forme']}"
                         + f" · cause : {e['cause']}")
    elif nom.startswith("couverture-") and ctrl.get("couverture_par_page"):
        pages = sorted((p for p in ctrl["couverture_par_page"] if p["manquants"] or p["en_trop"]),
                       key=lambda p: -(p["manquants"] + p["en_trop"]))
        lines = [f"  p{p['page']} : {p['manquants']} manquant(s), {p['en_trop']} en trop sur {p['caracteres']}"
                 for p in pages]
    else:
        lines = ["  " + c["detail"]]
    print("\n".join(lines[:n_max]))
    if len(lines) > n_max:
        print(f"  … {len(lines) - n_max} de plus (--max)")


def cmd_resume(entry, anomalies=False):
    """Vue d'ensemble d'un document construit, pour repérer vite ce qui cloche.

    Avec `anomalies`, n'affiche que ce qui demande un examen : contrôles non « ok », tableaux sans
    en-tête ou sur plusieurs pages, entrées de sommaire sans cible, notes sans appel.
    """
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
        if n := sum(1 for r in t.get("rangees", []) if r.get("role") == "groupe"):
            flags.append(f"{n} groupes")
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


def _make_correction(entry, spec):
    """Une correction prête à écrire, à partir de {cible, champ, apres | chercher+remplacer, nature, motif}.

    La valeur actuelle est lue dans la sortie : on ne la recopie jamais à la main. Lève ValueError
    si la cible, le champ ou le passage ne conviennent pas.
    """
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


def cmd_corriger(a, cat):
    """Enregistre une ou plusieurs corrections (`--lot` : tout ou rien), ou en retire (`--retirer`)."""
    entry = cat[a.doc_id]
    if a.retirer:
        ids = outils._ranges(a.retirer)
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
        if "chercher" in c:
            print(f"correction {c['id']} ({c['nature']}) : {cible} {c['champ']} « {c['chercher']} » -> « {c['remplacer']} »")
        else:
            print(f"correction {c['id']} ({c['nature']}) : {cible} {c['champ']} "
                  f"{json.dumps(c['avant'], ensure_ascii=False)[:80]} -> {json.dumps(c['apres'], ensure_ascii=False)[:80]}")
    print(f"Reconstruis pour les appliquer : python -m lpa38 build {a.doc_id}")
    return 0


def _quiet(fn, *a):
    """Lance fn en gardant sa sortie ; rend (résultat, lignes de sortie)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a)
    return r, buf.getvalue().splitlines()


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


def _inscrire(doc_id, src, cat):
    """Inscrit `doc_id` au catalogue, sur le modèle de `src` ou de l'édition construite la plus proche ;
    rend (catalogue à jour, modèle)."""
    src = src or _source_voisine(doc_id, cat)
    if not src:
        raise SystemExit(f"{doc_id} n'est pas au catalogue, et aucune édition de sa collection n'est construite : "
                         "ajoute son entrée à la main, ou donne --depuis <édition voisine>.")
    _quiet(outils.catalogue_ajouter, ROOT, doc_id, src)
    cat = catalogue()
    if not os.path.exists(depot.source_path(ROOT, cat[doc_id]["fichier_local"])):
        raise SystemExit(f"{doc_id} : PDF absent ({cat[doc_id]['fichier_local']}). "
                         "Dépose-le, ou corrige fichier_local dans catalogue.json.")
    return cat, src


def _compte_rendu(entry):
    """(statut, lignes du compte rendu) d'un document construit."""
    blocks, records = load_output(entry)
    meta = json.load(open(os.path.join(doc_dir(entry), "document.json")))
    v = meta["verification"]
    out = [f"{entry['id']} : {v['statut']} · {meta['provenance']['pages']} pages, {len(blocks)} blocs, "
           f"{len(records)} enregistrements"]
    for c in v["controles"]:
        if c["resultat"] not in ("ok", "non-lance"):
            out.append(f"  [{c['resultat']}] {c['nom']} : {c['detail'][:200]}")
    if meta.get("a_completer"):
        out.append("  à compléter : " + ", ".join(meta["a_completer"]))
    n = sum(1 for b in blocks for c in b.get("corrections", []) if c.get("regle", "").startswith("coquilles/"))
    out.append(f"coquilles de la source : {n} corrigée(s) d'office")
    return v["statut"], out


def cmd_ingerer(a, cat):
    """Fait entrer une ou plusieurs éditions, sans agent.

    1. catalogue : chaque nouvelle édition sur le modèle de `--depuis`, ou de l'édition construite la
    plus proche de la même collection ; 2. construction de toutes, en parallèle, qui corrige d'office les
    coquilles de la source (`coquille-source`, jamais silencieuses), puis la passe de collection, qui
    calcule le statut de chaque édition (et celui des voisines). Un échec (PDF absent) n'arrête pas les
    autres. Sortie : le statut de chacun, puis le bilan.
    """
    ids, src = a.doc_ids, a.depuis
    echecs = {}
    for doc_id in ids:
        if doc_id in cat:
            continue
        try:
            cat, modele = _inscrire(doc_id, src, cat)
            if len(ids) == 1:
                print(f"inscrit au catalogue sur le modèle de {modele}")
        except SystemExit as e:
            echecs[doc_id] = str(e)
            print(f"{doc_id} : échec · {e}")
    ok = [i for i in ids if i not in echecs]
    changes = _quiet(cmd_build, ok, cat)[0] if ok else {}
    # la première construction d'une édition nouvelle est son état accepté : diff-corpus montrera
    # ce que chaque règle y change ensuite
    sans_base = [e for e in (cat[i] for i in ok) if not os.path.exists(
        os.path.join(depot.base_doc(ROOT, os.path.relpath(doc_dir(e), ROOT)), "blocs.jsonl"))]
    depot.accepter(ROOT, [os.path.relpath(doc_dir(e), ROOT) for e in sans_base
                          if os.path.exists(os.path.join(doc_dir(e), "blocs.jsonl"))])
    statuts = {}
    a_completer = collections.defaultdict(list)
    for doc_id in ok:
        statuts[doc_id], lines = _compte_rendu(cat[doc_id])
        if len(ids) == 1:
            print("\n".join(lines))
            continue
        # plusieurs éditions : la ligne du document et celle de l'admission ; « à compléter » à la fin
        for l in lines:
            if l.startswith("  à compléter : "):
                a_completer[l[len("  à compléter : "):]].append(doc_id)
            elif not l.startswith(("coquilles", "  [")) or l.startswith("  [avertissement] admission"):
                print(l)
    for champs, docs in sorted(a_completer.items()):
        print(f"à compléter : {champs} ({len(docs)} document(s)" + (f" : {' '.join(docs)})" if len(docs) < len(ok) else ")"))
    for i, (avant, apres) in sorted(changes.items()):
        if i not in statuts and avant != apres:
            print(f"  édition voisine {i} : {avant} -> {apres}")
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
        _print_groupes(bruts, cat)
    elif not echecs:
        print("Rien d'autre à faire. Ce qui reste est dans les signalements, pour la revue de collection.")
    return 1 if bruts or echecs else 0


def cmd_accepter(entries):
    """`diff-corpus` comparera désormais ces documents à leur sortie actuelle."""
    rels = [os.path.relpath(doc_dir(e), ROOT) for e in entries if os.path.exists(os.path.join(doc_dir(e), "blocs.jsonl"))]
    n = depot.accepter(ROOT, rels)
    print(f"État accepté : {len(rels)} document(s), dont {n} différent(s) de la publication.")


def cmd_series(a, cat):
    """Recalcule les séries ; avec --anomalies, liste ce que leur construction fait apparaître."""
    eds = df.charger(cat, doc_dir, load_output)
    ref = df.charger_referentiel(ROOT)
    iref = ind.charger_referentiel(ROOT)
    mesures, points, etats, anomalies = df.construire(eds, ref, ind.cle_mission(iref))
    sans_objet = df.reconnaitre(anomalies, ref)
    for e in eds:
        e["path"] = doc_dir(cat[e["id"]])
    aggr = ind.construire(eds, points, iref)
    ind.lignes_impot_des_etats(etats, eds, iref, aggr["depenses-fiscales-par-impot"][0])
    eval_eds = df.charger_evaluations(cat, doc_dir)
    evaluations = df.lier_evaluations(mesures, etats, eval_eds)
    out = df.ecrire(ROOT, eds, mesures, points, etats, evaluations, eval_eds)
    sans_preuve = [e["id"] for e in eds if e["nature_lue"] != "imprimee" and not e["preuve"]]
    print(f"{os.path.relpath(out, ROOT)} : {len(mesures)} mesure(s), {len(points)} point(s), "
          f"{len(etats)} état(s), {len(evaluations)} lien(s) d'évaluation ({len(eval_eds)} EP), {len(eds)} édition(s)")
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
    ip_eds = ip.charger(cat, doc_dir)
    if ip_eds:
        ip_ref = ip.charger_referentiel(ROOT)
        nom = ip.charger_nomenclature(ROOT)
        ip_ents, ip_pts, ip_etats, ip_an, ip_meta = ip.construire(ip_eds, ip_ref, nom, ind.cle_mission(iref))
        ip_sans = ip.reconnaitre(ip_an, ip_ref)
        ip_out = ip.ecrire(ROOT, ip_ents, ip_pts, ip_etats, ip_meta)
        ouv = collections.Counter(x["type"] for x in ip_an if not x.get("reconnu"))
        print(f"{os.path.relpath(ip_out, ROOT)} : {len(ip_ents)} entité(s), {len(ip_pts)} point(s), "
              f"{len(ip_etats)} état(s), {len(ip_eds)} édition(s) ; anomalies : "
              + (", ".join(f"{k} {v}" for k, v in sorted(ouv.items())) or "aucune")
              + f" ; reconnues {sum(1 for x in ip_an if x.get('reconnu'))}")
        if ip_sans:
            print("  écarts reconnus sans objet (indicateurs-performance) : "
                  + "; ".join(" ".join(str(x) for x in k if x) for k in ip_sans))
        anomalies = anomalies + ip_an
    cb_eds = cb.charger(cat, doc_dir)
    if cb_eds:
        cb_ref = cb.charger_referentiel(ROOT)
        nom = cb.charger_nomenclature(ROOT)
        cb_ents, cb_pts, cb_etats, cb_an, cb_meta = cb.construire(cb_eds, cb_ref, nom, ind.cle_mission(iref))
        cb_sans = cb.reconnaitre(cb_an, cb_ref)
        cb_out = cb.ecrire(ROOT, cb_ents, cb_pts, cb_etats, cb_meta)
        ouv = collections.Counter(x["type"] for x in cb_an if not x.get("reconnu"))
        print(f"{os.path.relpath(cb_out, ROOT)} : {len(cb_ents)} entité(s), {len(cb_pts)} point(s), "
              f"{len(cb_etats)} état(s), {len(cb_eds)} édition(s) ; anomalies : "
              + (", ".join(f"{k} {v}" for k, v in sorted(ouv.items())) or "aucune")
              + f" ; reconnues {sum(1 for x in cb_an if x.get('reconnu'))}")
        if cb_sans:
            print("  écarts reconnus sans objet (credits-budgetaires) : "
                  + "; ".join(" ".join(str(x) for x in k if x) for k in cb_sans))
        anomalies = anomalies + cb_an
    rf_eds = rf.charger(cat, doc_dir)
    if rf_eds:
        rf_ref = rf.charger_referentiel(ROOT)
        rf_ents, rf_pts, rf_etats, rf_an, rf_meta = rf.construire(rf_eds, rf_ref)
        rf_sans = rf.reconnaitre(rf_an, rf_ref)
        rf_out = rf.ecrire(ROOT, rf_ents, rf_pts, rf_etats, rf_meta)
        ouv = collections.Counter(x["type"] for x in rf_an if not x.get("reconnu") and x["type"] != "revision-forte")
        print(f"{os.path.relpath(rf_out, ROOT)} : {len(rf_ents)} entité(s), {len(rf_pts)} point(s), "
              f"{len(rf_etats)} état(s), {len(rf_eds)} édition(s) ; anomalies : "
              + (", ".join(f"{k} {v}" for k, v in sorted(ouv.items())) or "aucune")
              + f" ; reconnues {sum(1 for x in rf_an if x.get('reconnu'))}")
        if rf_sans:
            print("  écarts reconnus sans objet (recettes-fiscales) : "
                  + "; ".join(" ".join(str(x) for x in k if x) for k in rf_sans))
        anomalies = anomalies + rf_an
    if a.serie:
        anomalies = [x for x in anomalies if x.get("serie", df.SERIE) == a.serie]
    info = {"revision-forte", "rupture-regle"}
    ouvertes = [a for a in anomalies if not a.get("reconnu") and a["type"] not in info]
    par_type = collections.Counter(a["type"] for a in ouvertes)
    print("  anomalies : " + (", ".join(f"{k} {v}" for k, v in sorted(par_type.items())) or "aucune")
          + f" ; reconnues {sum(1 for a in anomalies if a.get('reconnu'))}"
          + "".join(f" ; {k} {sum(1 for a in anomalies if a['type'] == k)} (pour information)" for k in sorted(info)))
    if a.anomalies:
        t, limit = a.type, a.max
        sel = [x for x in anomalies if (x["type"] == t if t else x in ouvertes)]
        for a in sel[:limit]:
            head = (a["serie"] + " " if a.get("serie") else "") + (a.get("cle") or a.get("numero") or "")
            where = " ".join(str(a[k]) for k in ("annee", "millesime", "avant", "apres", "edition") if k in a)
            print(f"  [{a['type']}] {head} {where} : {a['constat']}")
        if len(sel) > limit:
            print(f"  … {len(sel) - limit} de plus (--max)")
    return 0


def cmd_page(a, cat):
    entry = cat[a.doc_id]
    ymin, ymax = (float(v) for v in a.y.split("-")) if a.y else (None, None)
    return outils.page(entry, ROOT, doc_dir(entry), a.n, a.pdf, a.complet, a.spans, a.filets, ymin, ymax)


def cmd_voir(a, cat):
    _, target, value = resolve(cat[a.doc_id], a.cible, a.champ)
    if a.a_plat:
        if not target.get("tableau"):
            print(f"{a.cible} n'est pas un tableau", file=sys.stderr)
            return 1
        ctrl = json.load(open(os.path.join(doc_dir(cat[a.doc_id]), "controles.json")))
        for o in structure.observations(target["tableau"], [e for e in ctrl.get("totaux", []) if e["tableau"] == a.cible]):
            ligne = f" [{o['ligne_nom'] or o['ligne']}]" if o["ligne"] else ""
            print(f"{o['rangee']:3d} {' › '.join(o['rangee_chemin'])}{ligne} | {' › '.join(o['colonne_chemin'])} = "
                  + (str(o["valeur"]) if o["valeur"] is not None else o["etat"])
                  + (f" {o['unite']}" if o["unite"] else "") + (" (agrégat)" if o["agregat"] else "")
                  + (f" · {o['controle']}" if o["controle"] else "") + (f" · {o['defaut']}" if o["defaut"] else ""))
        return 0
    print(json.dumps(value if a.champ else target, ensure_ascii=False, indent=1))


def cmd_signaler(a, cat):
    entry = cat[a.doc_id]
    if a.retirer:
        return signalements.remove(ROOT, entry, outils._ranges(a.retirer))
    specs = [json.loads(l) for l in open(a.lot) if l.strip()] if a.lot else [json.loads(x) for x in a.json]
    return signalements.add(ROOT, entry, specs, *load_output(entry))


def main(argv=None):
    p = argparse.ArgumentParser(prog="lpa38", epilog="Une cible est un identifiant de bloc (p015-t107) "
                                "ou un numéro d'enregistrement (110256).")
    sub = p.add_subparsers(metavar="<commande>", required=True)

    def cmd(nom, aide, fn, docs=None):
        """Une sous-commande ; `docs` : '*' (tous si vide), '+' (au moins un) ou '1' (un seul)."""
        c = sub.add_parser(nom, help=aide, description=aide)
        c.set_defaults(fn=fn)
        if docs == "1":
            c.add_argument("doc_id", metavar="doc-id")
        elif docs:
            c.add_argument("doc_ids", nargs=docs, metavar="doc-id")
        return c

    def sel_ids(a, cat):
        if getattr(a, "passe", None):
            noms = {n.strip() for p in a.passe for n in p.split(",") if n.strip()}
            ids = []
            for i, e in cat.items():
                ctrl = os.path.join(doc_dir(e), "controles.json")
                if os.path.isfile(ctrl):
                    reg = json.load(open(ctrl)).get("regles") or {}
                    if any(reg.get(n) for n in noms):
                        ids.append(i)
            if not ids:
                sys.exit(f"aucun document touché par la passe : {', '.join(sorted(noms))}")
            return ids
        if getattr(a, "gabarit", None):
            nom = a.gabarit
            if nom not in gabarits.GABARITS:
                sys.exit(f"gabarit inconnu : {nom} (connus : {', '.join(gabarits.GABARITS)})")
            return [i for i, e in cat.items()
                    if gabarits.nom_gabarit(e, collection.get(e.get("parseur"))) == nom]
        if getattr(a, "repere", False):
            return [i for i, e in cat.items() if e.get("repere")]
        return a.doc_ids or list(cat)

    def tous(f):
        """f(entrées, a) qui reçoit les entrées des documents nommés, ou de tout le catalogue."""
        return lambda a, cat: f([cat[i] for i in sel_ids(a, cat)], a)

    c = cmd("build", "construit les documents dans corpus/ (en parallèle), puis la passe de collection "
            "(contrôles entre éditions, statut) ; n'affiche que les contrôles non « ok »",
            lambda a, cat: cmd_build(sel_ids(a, cat), cat, a.details) and 0, "*")
    c.add_argument("--details", action="store_true", help="tous les contrôles et avertissements")
    c.add_argument("--repere", action="store_true", help="seulement les documents repères du catalogue")
    c.add_argument("--passe", action="append", metavar="nom",
                   help="seulement les documents où cette passe a agi (répétable ou séparé par virgules)")
    c.add_argument("--gabarit", metavar="nom", help="seulement les documents de ce gabarit")
    c = cmd("ingerer", "fait entrer des documents sans agent : catalogue (sur le modèle de l'édition "
            "construite la plus proche), construction, statut ; puis dit s'il faut un agent. "
            "Une collection : plf-{2006..2019}-vm-t2", cmd_ingerer, "+")
    c.add_argument("--depuis", metavar="doc-id", help="l'édition qui sert de modèle au catalogue")
    cmd("site", "génère le site HTML dans dist/site/",
        tous(lambda es, a: build_site(es, ROOT)), "*")
    c = cmd("resume", "structure d'un ou plusieurs documents construits : plan, tableaux, notes, contrôles ; "
            "avec --controle, un seul contrôle et ses défauts, pour toutes les éditions d'un groupe",
            lambda a, cat: [_resume_controle(cat[i], a.controle, a.max) if a.controle
                            else cmd_resume(cat[i], a.anomalies) for i in a.doc_ids] and 0, "+")
    c.add_argument("--anomalies", action="store_true", help="seulement ce qui demande un examen")
    c.add_argument("--controle", metavar="nom", help="un contrôle (totaux-tableaux, couverture-finale…) : "
                   "sa mesure, et ses défauts un par ligne")
    c.add_argument("--max", type=int, default=30, metavar="n", help="avec --controle : lignes par document")
    c = cmd("page", "une page : couverture (caractères manquants ou en trop), blocs, tableaux", cmd_page, "1")
    c.add_argument("n", type=int)
    c.add_argument("--pdf", action="store_true", help="ajoute le texte brut du PDF")
    c.add_argument("--complet", action="store_true", help="n'abrège pas les blocs ni les tableaux")
    c.add_argument("--spans", action="store_true", help="les lignes avec position, taille et police")
    c.add_argument("--filets", action="store_true", help="les traits dessinés")
    c.add_argument("--y", metavar="300-520", help="limite --spans et --filets à une bande de la page")
    c = cmd("diff-corpus", "ce que la sortie a changé depuis l'état accepté (lpa38 accepter), sinon depuis "
            "la référence publiée (.cache/ref/), bloc par bloc et cellule par cellule (blocs appariés par contenu) ; "
            "à lire en entier après toute modification du parseur",
            tous(lambda es, a: outils.diff_corpus(es, ROOT, doc_dir, a.max, a.publie)), "*")
    c.add_argument("--max", type=int, metavar="n")
    c.add_argument("--publie", action="store_true", help="contre la référence publiée seulement, "
                   "même pour les documents qui ont un état accepté (relecture avant publication)")
    c.add_argument("--repere", action="store_true", help="seulement les documents repères du catalogue")
    c.add_argument("--passe", action="append", metavar="nom",
                   help="seulement les documents où cette passe a agi")
    c.add_argument("--gabarit", metavar="nom", help="seulement les documents de ce gabarit")
    c = cmd("accepter", "garde la sortie actuelle comme état accepté, contre lequel diff-corpus compare "
            "jusqu'à la prochaine publication (après relecture de diff-corpus)",
            tous(lambda es, a: cmd_accepter(es)), "*")
    c.add_argument("--repere", action="store_true", help="seulement les documents repères du catalogue")
    cmd("regles", "combien de fois chaque règle du parseur a agi, par document",
        tous(lambda es, a: outils.regles(es, doc_dir)), "*")
    c = cmd("voir", "affiche un bloc (ou un enregistrement), ou un de ses champs", cmd_voir, "1")
    c.add_argument("cible")
    c.add_argument("champ", nargs="?")
    c.add_argument("--a-plat", action="store_true", help="un tableau à plat : une ligne par nombre, avec le "
                   "chemin de sa rangée et de sa colonne")
    c = cmd("corriger", "enregistre une correction à la main dans corrections/<doc-id>.jsonl (la valeur "
            "actuelle est lue dans la sortie)", cmd_corriger, "1")
    c.add_argument("cible", nargs="?")
    c.add_argument("champ", nargs="?")
    c.add_argument("apres", nargs="?", metavar="valeur", help="la nouvelle valeur du champ")
    c.add_argument("--motif")
    c.add_argument("--nature", default="extraction", choices=NATURES)
    c.add_argument("--auteur", help="par défaut $LPA38_AUTEUR, sinon « agent »")
    c.add_argument("--chercher", metavar="passage", help="ne remplace que ce passage, qui doit être unique")
    c.add_argument("--remplacer", metavar="texte")
    c.add_argument("--lot", metavar="fichier.jsonl", help="une correction par ligne (mêmes clés) ; tout ou rien")
    c.add_argument("--retirer", metavar="6,7", help="retire des corrections par identifiant")
    c = cmd("signaler", "enregistre ce qu'aucun autre fichier ne garde (défaut non réglé, écart de la source, "
            "question pour l'humain) dans signalements/<doc-id>.jsonl, cible vérifiée", cmd_signaler, "1")
    c.add_argument("json", nargs="*", metavar="'<json>'")
    c.add_argument("--lot", metavar="fichier.jsonl")
    c.add_argument("--retirer", metavar="3,4")
    c = cmd("signalements", "tous les signalements du corpus, par nature et par étiquette",
            tous(lambda es, a: signalements.listing(
                ROOT, es, a.nature, a.etiquette)), "*")
    c.add_argument("--nature")
    c.add_argument("--etiquette")
    c = cmd("series", "recalcule les séries (series/<serie>/) à partir des enregistrements, des tableaux nommés et des référentiels",
            cmd_series)
    c.add_argument("--anomalies", action="store_true", help="liste ce que la construction fait apparaître "
                   "(point aberrant, trou, rupture, renumérotation)")
    c.add_argument("--serie")
    c.add_argument("--type", help="aberrant, trou, somme-impot…")
    c.add_argument("--max", type=int, default=50)
    c = cmd("sync", "synchronise archive/ et .cache/ref/ depuis R2 (via rclone)",
            lambda a, cat: depot.sync(ROOT, a.remote, a.dry_run))
    c.add_argument("--remote", default=depot.R2_DEFAUT, help="remote rclone (défaut : $LPA38_R2 ou r2:lpa38)")
    c.add_argument("--dry-run", action="store_true", help="affiche sans transférer")
    c = cmd("publier", "publie archive/, corpus/, series/ et le site sur R2, met à jour .cache/ref/ et etat-corpus.jsonl",
            lambda a, cat: depot.publier(ROOT, cat, a.remote,
                                         None if a.sans_site else (lambda: build_site(list(cat.values()), ROOT)),
                                         a.local, a.dry_run))
    c.add_argument("--remote", default=depot.R2_DEFAUT, help="remote rclone (défaut : $LPA38_R2 ou r2:lpa38)")
    c.add_argument("--local", action="store_true", help="met à jour .cache/ref/ et etat-corpus.jsonl sans pousser sur R2")
    c.add_argument("--sans-site", action="store_true", help="ne régénère pas le site avant publication")
    c.add_argument("--dry-run", action="store_true", help="affiche sans transférer")
    c = cmd("servir", "sert l'interface publique A38 en local (HTTP avec Range, comme R2)",
            lambda a, cat: depot.servir(ROOT, a.host, a.port))
    c.add_argument("--host", default="127.0.0.1")
    c.add_argument("--port", type=int, default=8787)
    a = p.parse_args(argv)
    return a.fn(a, catalogue()) or 0


if __name__ == "__main__":
    sys.exit(main())
