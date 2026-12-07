"""Résumés CLI (`lpa38 resume`) : statuts du corpus, détail d'un contrôle, vue d'ensemble d'un document."""

import collections
import json
import os
import sys

from . import admission, sortie


def _verification(out_dir):
    p = os.path.join(out_dir, "document.json")
    return json.load(open(p))["verification"] if os.path.exists(p) else None


def causes_totaux(out_dir):
    """{tableau: cause} des totaux qui ne retombent pas (écarts non reconnus) : `structure` si l'un de ses
    écarts a cette cause, sinon `source` (`controles.totaux_tableaux`)."""
    ctrl = json.load(open(os.path.join(out_dir, "controles.json")))
    out = {}
    for e in ctrl.get("totaux", []):
        if not e.get("reconnu"):
            out[e["tableau"]] = "structure" if "structure" in (out.get(e["tableau"]), e["cause"]) else "source"
    return out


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


def statuts(cat, doc_dir, as_json=False):
    """Bilan léger des statuts du corpus (`conforme`, `admis`, `brut`, `non-construit`) et liste des `brut`."""
    par = collections.defaultdict(list)
    for i, e in cat.items():
        v = _verification(doc_dir(e))
        par[v["statut"] if v else "non-construit"].append(i)
    ordre = [s for s in ("conforme", "admis", "brut", "non-construit") if par.get(s)]
    ordre += sorted(s for s in par if s not in ordre)
    if as_json:
        print(json.dumps({"total": len(cat), "statuts": {s: sorted(par[s]) for s in ordre}},
                         ensure_ascii=False, indent=1))
        return 0
    print(f"Corpus ({len(cat)} documents) : " + " · ".join(f"{s} {len(par[s])}" for s in ordre))
    for s in ("brut", "non-construit"):
        if par.get(s):
            print(f"  {s} ({len(par[s])}) : " + " ".join(sorted(par[s])))
    return 0


def controle(entry, out_dir, nom, n_max, cause=None, as_json=False):
    """Un contrôle d'un document : sa mesure et son seuil, puis ses défauts.

    `totaux-tableaux` : en texte, un tableau par ligne avec l'intitulé de la ligne et l'en-tête de la colonne
    du premier écart (filtrable par `--cause`) ; avec `as_json`, retourne un dict incluant tous les écarts.
    `couverture-*` : les pages qui perdent ou ajoutent le plus de caractères ; les autres : le détail.
    """
    v = _verification(out_dir)
    if v is None:
        if not as_json:
            print(f"{entry['id']} : pas construit")
        return {"doc": entry["id"], "statut": "non-construit", "controle": nom} if as_json else None
    c = next((c for c in v["controles"] if c["nom"] == nom), None)
    if c is None:
        sys.exit(f"contrôle inconnu : {nom} (connus : {', '.join(x['nom'] for x in v['controles'])})")
    m = c.get("mesure")
    ok = c["resultat"] in ("ok", "non-lance")
    ctrl = None if ok else json.load(open(os.path.join(out_dir, "controles.json")))
    ecarts = None
    if nom == "totaux-tableaux" and not ok:
        tables = sortie.load_tables(out_dir)
        ecarts = [e for e in ctrl.get("totaux", []) if not e.get("reconnu") and (not cause or e.get("cause") == cause)]
        if as_json:
            items = []
            for e in (ecarts[:n_max] if n_max else ecarts):
                t = tables.get(e["tableau"], {})
                rows, cols = t.get("lignes", []), t.get("colonnes", [])
                lab = next((x for x in (rows[e["ligne"]] if e["ligne"] < len(rows) else []) if x), "")
                col = cols[e["colonne"]] if e["colonne"] < len(cols) else ""
                items.append({**{k: val for k, val in e.items() if k != "reconnu"},
                              "ligne_libelle": lab, "colonne_libelle": col})
            return {"doc": entry["id"], "statut": v["statut"], "controle": nom, "resultat": c["resultat"],
                    "mesure": m, "ecarts": items}
    if as_json:
        res = {"doc": entry["id"], "statut": v["statut"], "controle": nom, "resultat": c["resultat"], "mesure": m}
        if nom == "totaux-tableaux":
            res["ecarts"] = []
        elif nom.startswith("couverture-") and ctrl and ctrl.get("couverture_par_page"):
            pages = sorted((p for p in ctrl["couverture_par_page"] if p["manquants"] or p["en_trop"]),
                           key=lambda p: -(p["manquants"] + p["en_trop"]))
            res["pages"] = pages[:n_max] if n_max else pages
        elif nom.startswith("couverture-"):
            res["pages"] = []
        else:
            res["detail"] = c["detail"]
        return res
    mesure = "" if ok else " · " + (
        f"{m['defauts']}/{m['base']} ({m['defauts'] / (m['base'] or 1):.2%}), non bloquant"
        if nom in admission.NON_BLOQUANTS and m else
        f"{m['defauts']}/{m['base']}, seuil {m['seuil']:.1%}, "
        + ("au-dessus" if admission.au_dessus(nom, (m["defauts"], m["base"])) else "sous le seuil")
        if m else "jamais admis")
    print(f"{entry['id']} · {v['statut']} · {nom} : {c['resultat']}{mesure}")
    if ok:
        return None
    lines = []
    if nom == "totaux-tableaux":
        causes = causes_totaux(out_dir)
        par = {}
        for e in ecarts:
            par.setdefault(e["tableau"], []).append(e)
        mal = sum(1 for x in causes.values() if x == "structure")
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
    elif nom in admission.NON_BLOQUANTS and isinstance(ctrl.get(nom), list):
        lines = ["  " + " · ".join(str(x[k]) for k in ("id", "sens", "precedent", "rangee", "extrait") if k in x)
                 for x in ctrl[nom]]
    else:
        lines = ["  " + c["detail"]]
    shown = lines if not n_max else lines[:n_max]
    if shown:
        print("\n".join(shown))
    if n_max and len(lines) > n_max:
        print(f"  … {len(lines) - n_max} de plus (--max 0 : tout)")
    return None


def document(entry, out_dir, load_output, anomalies=False):
    """Vue d'ensemble d'un document construit, pour repérer vite ce qui cloche.

    Avec `anomalies`, n'affiche que ce qui demande un examen : contrôles non « ok », tableaux sans
    en-tête ou sur plusieurs pages, entrées de sommaire sans cible, notes sans appel.
    """
    meta = json.load(open(os.path.join(out_dir, "document.json")))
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


def run(a, cat, doc_dir, load_output):
    if not a.doc_ids and not a.controle:
        return statuts(cat, doc_dir, a.json)
    ids = a.doc_ids or list(cat)
    if a.controle:
        n_max = a.max if a.max is not None else (0 if a.json else max(3, 30 // len(ids)))
        if a.json:
            out = []
            for i in ids:
                r = controle(cat[i], doc_dir(cat[i]), a.controle, n_max, a.cause, True)
                if a.doc_ids or (r.get("resultat") not in (None, "ok", "non-lance") and (not a.cause or r.get("ecarts"))):
                    out.append(r)
            print(json.dumps(out, ensure_ascii=False, indent=1))
            return 0
        for i in ids:
            d = doc_dir(cat[i])
            if not a.doc_ids:
                v = _verification(d)
                c = v and next((x for x in v["controles"] if x["nom"] == a.controle), None)
                if not c or c["resultat"] in ("ok", "non-lance"):
                    continue
                if a.cause and a.controle == "totaux-tableaux":
                    if not any(not e.get("reconnu") and e.get("cause") == a.cause
                               for e in json.load(open(os.path.join(d, "controles.json"))).get("totaux", [])):
                        continue
            controle(cat[i], d, a.controle, n_max, a.cause, False)
        return 0
    for i in ids:
        document(cat[i], doc_dir(cat[i]), load_output, a.anomalies)
    return 0
