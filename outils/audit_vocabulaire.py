"""Diagnostic déterministe de la santé du vocabulaire (`referentiels/vocabulaires/` et `points/`).

Outil volontairement autonome et cloisonné : aucun autre module du dépôt ne l'importe, et il ne dépend que de
la bibliothèque standard et des lecteurs existants (`outils.points`, `outils.vocabulaires`). Le supprimer ne
casse rien ailleurs.

Usage (depuis la racine du corpus) :
    python -m outils.audit_vocabulaire                  # rapport complet en texte
    python -m outils.audit_vocabulaire --cle population # zoom sur une clé
    python -m outils.audit_vocabulaire --json           # sortie JSON (comparaison avant/après)
    python -m outils.audit_vocabulaire --sans-git       # sans l'historique de croissance git
"""

import argparse
import collections
import json
import pathlib
import re
import subprocess
import sys

from outils import points as op
from outils import vocabulaires

RACINE = pathlib.Path(__file__).resolve().parent.parent

MOTS_VIDES = frozenset({
    "a", "au", "aux", "d", "dans", "de", "des", "du", "en", "et", "l", "la", "le", "les",
    "ou", "par", "pour", "sur", "un", "une", "n", "s", "c", "y",
})
CONNECTEURS = frozenset({"et", "ou", "hors", "avec", "sans", "par", "dans", "en"})

# Invariants documentés dans les YAML / README mais pas encore tous bloqués par la CI.
EXCLUSIONS_ATTENDUES = (
    ("exercice", "periode"),
    ("grandeur", "indicateur"),
    ("categorie-exoneration", "dispositif"),
    ("categorie-recette", "impot"),
    ("categorie-recette", "ligne-recette"),
)


def _tokens(slug):
    return [t for t in slug.split("-") if t]


def _tokens_significatifs(slug):
    return {t for t in _tokens(slug) if t not in MOTS_VIDES}


def _sans_chiffres(slug):
    return re.sub(r"\d+", "#", slug)


def _percentile(valeurs, p):
    if not valeurs:
        return 0
    s = sorted(valeurs)
    idx = min(len(s) - 1, int(round((len(s) - 1) * p)))
    return s[idx]


def collecter_usage(racine=RACINE):
    """Lit les vocabulaires et tous les `.tsv` sous `points/` (sans relire les Markdown)."""
    vocs = op.charger_vocabulaires(racine)
    pts_dir = racine / "points"

    nb_docs = 0
    nb_points = 0
    cle_pts = collections.Counter()
    cle_docs = collections.defaultdict(set)
    cle_fonds = collections.defaultdict(set)
    val_pts = collections.defaultdict(collections.Counter)
    val_docs = collections.defaultdict(lambda: collections.defaultdict(set))
    val_fonds = collections.defaultdict(lambda: collections.defaultdict(set))
    oov_cles = collections.Counter()
    oov_vals = collections.defaultdict(collections.Counter)
    exclusions = collections.Counter()
    sans_unite = 0
    sans_grandeur_ni_indicateur = 0
    # Comptage après `implique` pour savoir quelles valeurs ne sont utilisées qu'indirectement.
    val_pts_effectifs = collections.defaultdict(collections.Counter)

    for f in sorted(pts_dir.rglob("*.tsv")):
        nb_docs += 1
        rel = f.relative_to(pts_dir)
        doc_id = f.stem
        fonds = rel.parts[0] if len(rel.parts) > 1 else ""
        pts, _ = op.lire(f.read_text(encoding="utf-8"))
        for p in pts:
            nb_points += 1
            raw = p["tags"]
            for k, v in raw.items():
                vs = str(v)
                cle_pts[k] += 1
                cle_docs[k].add(doc_id)
                cle_fonds[k].add(fonds)
                val_pts[k][vs] += 1
                val_docs[k][vs].add(doc_id)
                val_fonds[k][vs].add(fonds)
                if k not in vocs:
                    oov_cles[k] += 1
                else:
                    voc = vocs[k]
                    if not voc.get("ouvert") and vs not in (voc.get("valeurs") or {}):
                        oov_vals[k][vs] += 1

            eff = op._impliques(dict(raw), vocs)
            if "ligne-recette" in eff:
                for rk, rv in op._regles("ligne-recette", eff["ligne-recette"], vocs).items():
                    eff.setdefault(rk, rv)
                eff = op._impliques(eff, vocs)
            for k, v in eff.items():
                val_pts_effectifs[k][str(v)] += 1
            if "unite" not in eff:
                sans_unite += 1
            if "grandeur" not in eff and "indicateur" not in eff:
                sans_grandeur_ni_indicateur += 1
            for a, b in EXCLUSIONS_ATTENDUES:
                if a in eff and b in eff:
                    exclusions[f"{a} + {b}"] += 1

    return {
        "vocs": vocs,
        "nb_docs": nb_docs,
        "nb_points": nb_points,
        "cle_pts": cle_pts,
        "cle_docs": cle_docs,
        "cle_fonds": cle_fonds,
        "val_pts": val_pts,
        "val_docs": val_docs,
        "val_fonds": val_fonds,
        "val_pts_effectifs": val_pts_effectifs,
        "oov_cles": oov_cles,
        "oov_vals": oov_vals,
        "exclusions": exclusions,
        "sans_unite": sans_unite,
        "sans_grandeur_ni_indicateur": sans_grandeur_ni_indicateur,
    }


def analyser_cles(data):
    """Calcule pour chaque clé réutilisation, mono-document, longueur et composition des slugs."""
    vocs = data["vocs"]
    lignes = []
    for k, v in sorted(vocs.items()):
        ouvert = bool(v.get("ouvert"))
        vals = list((v.get("valeurs") or {}).keys())
        n_def = len(vals) if not ouvert else None
        docs_k = len(data["cle_docs"][k])
        fonds_k = len(data["cle_fonds"][k])
        pts_k = data["cle_pts"][k]

        used_vals = list(data["val_docs"][k].keys())
        n_used = len(used_vals)
        mono_doc = sum(1 for vid in used_vals if len(data["val_docs"][k][vid]) == 1)
        mono_fonds = sum(1 for vid in used_vals if len(data["val_fonds"][k][vid]) == 1)
        pct_mono_doc = round(100.0 * mono_doc / n_used, 1) if n_used else 0.0
        pct_mono_fonds = round(100.0 * mono_fonds / n_used, 1) if n_used else 0.0

        unused_raw = []
        unused_eff = []
        longueurs = []
        n_composes = 0
        plus_longs = []
        if not ouvert:
            unused_raw = [vid for vid in vals if data["val_pts"][k][vid] == 0]
            unused_eff = [vid for vid in vals if data["val_pts_effectifs"][k][vid] == 0]
            for vid in vals:
                toks = _tokens(vid)
                longueurs.append(len(toks))
                if any(t in CONNECTEURS for t in toks):
                    n_composes += 1
            plus_longs = sorted(vals, key=lambda x: (-len(_tokens(x)), -len(x)))[:5]

        lignes.append({
            "cle": k,
            "type": "ouvert" if ouvert else "ferme",
            "absent_defini": bool(v.get("absent")),
            "valeurs_definies": n_def,
            "valeurs_utilisees": n_used,
            "valeurs_inutilisees_brut": unused_raw,
            "valeurs_inutilisees_effectif": unused_eff,
            "points": pts_k,
            "docs": docs_k,
            "fonds": fonds_k,
            "pct_valeurs_mono_doc": pct_mono_doc,
            "pct_valeurs_mono_fonds": pct_mono_fonds,
            "tokens_mediane": _percentile(longueurs, 0.5) if longueurs else None,
            "tokens_p90": _percentile(longueurs, 0.9) if longueurs else None,
            "pct_composes": round(100.0 * n_composes / len(vals), 1) if vals else None,
            "plus_longs": plus_longs,
        })
    return lignes


def detecter_collisions(data):
    """Valeurs identiques présentes dans au moins deux clés fermées différentes."""
    par_val = collections.defaultdict(list)
    for k, v in sorted(data["vocs"].items()):
        for vid in (v.get("valeurs") or {}):
            par_val[vid].append({
                "cle": k,
                "points": data["val_pts"][k][vid],
                "docs": len(data["val_docs"][k][vid]),
            })
    return {vid: infos for vid, infos in sorted(par_val.items()) if len(infos) > 1}


def detecter_quasi_doublons(data, seuil=0.6):
    """Paires de valeurs d'une même clé très proches lexicalement (hors variations purement numériques)."""
    out = {}
    for k, v in sorted(data["vocs"].items()):
        vals = sorted((v.get("valeurs") or {}).keys())
        if len(vals) < 2:
            continue
        toks = {vid: _tokens_significatifs(vid) for vid in vals}
        masques = {vid: _sans_chiffres(vid) for vid in vals}
        paires = []
        for i, a in enumerate(vals):
            ta = toks[a]
            if not ta:
                continue
            for b in vals[i + 1:]:
                if masques[a] == masques[b]:
                    # Même patron à un chiffre près (ex. 2020/2021, quintile-1/2, 10-19/20-49).
                    continue
                tb = toks[b]
                if not tb:
                    continue
                inter = ta & tb
                if not inter:
                    continue
                jaccard = len(inter) / len(ta | tb)
                if jaccard >= seuil:
                    paires.append({
                        "a": a,
                        "a_docs": len(data["val_docs"][k][a]),
                        "b": b,
                        "b_docs": len(data["val_docs"][k][b]),
                        "jaccard": round(jaccard, 2),
                    })
        if paires:
            paires.sort(key=lambda x: (-x["jaccard"], x["a"], x["b"]))
            out[k] = paires
    return out


def analyser_croissance_git(racine=RACINE, fenetre=20):
    """Mesure quelles clés ont reçu le plus d'ajouts dans les derniers commits touchant le vocabulaire."""
    try:
        r = subprocess.run(
            [
                "git", "-C", str(racine), "log", f"-n{fenetre}", "--numstat",
                "--format=COMMIT %h %cs %s", "--", vocabulaires.DOSSIER,
            ],
            capture_output=True, text=True, check=True,
        )
    except Exception:
        return None

    ajouts_par_cle = collections.Counter()
    commits_par_cle = collections.Counter()
    nb_commits = 0
    dates = []
    for ligne in r.stdout.splitlines():
        if ligne.startswith("COMMIT "):
            nb_commits += 1
            parts = ligne.split(" ", 3)
            if len(parts) >= 3:
                dates.append(parts[2])
        elif "\t" in ligne:
            parts = ligne.split("\t")
            if len(parts) == 3 and parts[0].isdigit() and parts[2].endswith(".yaml"):
                cle = pathlib.Path(parts[2]).stem
                ajouts_par_cle[cle] += int(parts[0])
                commits_par_cle[cle] += 1

    return {
        "commits_analyses": nb_commits,
        "periode": f"{dates[-1]} .. {dates[0]}" if dates else "",
        "top_cles_lignes_ajoutees": [
            {"cle": c, "lignes_ajoutees": n, "commits": commits_par_cle[c]}
            for c, n in ajouts_par_cle.most_common(12)
        ],
    }


def construire_rapport(racine=RACINE, avec_git=True, seuil_doublons=0.6):
    data = collecter_usage(racine)
    cles = analyser_cles(data)
    return {
        "resume": {
            "nb_cles": len(data["vocs"]),
            "nb_cles_fermees": sum(1 for c in cles if c["type"] == "ferme"),
            "nb_cles_ouvertes": sum(1 for c in cles if c["type"] == "ouvert"),
            "nb_valeurs_fermees": sum(c["valeurs_definies"] or 0 for c in cles),
            "nb_docs": data["nb_docs"],
            "nb_points": data["nb_points"],
        },
        "cles": cles,
        "cles_peu_reutilisees": [
            {"cle": c["cle"], "docs": c["docs"], "fonds": c["fonds"], "points": c["points"]}
            for c in sorted(cles, key=lambda x: (x["docs"], x["points"]))
            if c["docs"] <= 2
        ],
        "collisions_inter_cles": detecter_collisions(data),
        "quasi_doublons_intra_cle": detecter_quasi_doublons(data, seuil=seuil_doublons),
        "hygiene": {
            "cles_hors_vocabulaire": dict(data["oov_cles"]),
            "valeurs_hors_vocabulaire": {k: dict(v) for k, v in data["oov_vals"].items()},
            "cles_sans_absent": [c["cle"] for c in cles if not c["absent_defini"] and c["cle"] != "unite"],
            "points_sans_unite": data["sans_unite"],
            "points_sans_grandeur_ni_indicateur": data["sans_grandeur_ni_indicateur"],
            "exclusions_violees": dict(data["exclusions"]),
        },
        "croissance_git": analyser_croissance_git(racine) if avec_git else None,
    }


def afficher_texte(rapport, cle_cible=None):
    r = rapport["resume"]
    print(
        f"Vocabulaire : {r['nb_cles']} clés ({r['nb_cles_fermees']} fermées, {r['nb_cles_ouvertes']} ouvertes), "
        f"{r['nb_valeurs_fermees']} valeurs fermées | Corpus : {r['nb_points']} points dans {r['nb_docs']} docs"
    )

    if cle_cible:
        info = next((c for c in rapport["cles"] if c["cle"] == cle_cible), None)
        if not info:
            print(f"\nClé inconnue : {cle_cible}", file=sys.stderr)
            return 1
        print(f"\n=== Zoom : {cle_cible} ({info['type']}) ===")
        for k in (
            "valeurs_definies", "valeurs_utilisees", "points", "docs", "fonds",
            "pct_valeurs_mono_doc", "pct_valeurs_mono_fonds",
            "tokens_mediane", "tokens_p90", "pct_composes", "absent_defini",
        ):
            print(f"  {k:28} : {info[k]}")
        if info["valeurs_inutilisees_effectif"]:
            print(f"  inutilisées (même impliqué)  : {len(info['valeurs_inutilisees_effectif'])} -> {info['valeurs_inutilisees_effectif'][:10]}")
        if info["plus_longs"]:
            print(f"  slugs les plus longs         : {', '.join(info['plus_longs'])}")
        doublons = rapport["quasi_doublons_intra_cle"].get(cle_cible, [])
        if doublons:
            print(f"\n  Quasi-doublons ({len(doublons)}) :")
            for d in doublons[:20]:
                print(f"    [{d['jaccard']:.2f}] {d['a']} ({d['a_docs']}d)  <->  {d['b']} ({d['b_docs']}d)")
        return 0

    print("\n=== 1. Clés par compression d'axes & mono-document (clés fermées >= 5 valeurs) ===")
    print(f"{'cle':25} {'n_val':5} {'docs':4} {'fnds':4} {'%1doc':6} {'%1fnd':6} {'med':3} {'p90':3} {'%comp':6}")
    cibles = [c for c in rapport["cles"] if c["type"] == "ferme" and (c["valeurs_definies"] or 0) >= 5]
    for c in sorted(cibles, key=lambda x: (-(x["pct_composes"] or 0), -(x["valeurs_definies"] or 0))):
        print(
            f"{c['cle']:25} {c['valeurs_definies']:5} {c['docs']:4} {c['fonds']:4} "
            f"{c['pct_valeurs_mono_doc']:5.1f}% {c['pct_valeurs_mono_fonds']:5.1f}% "
            f"{c['tokens_mediane']:3} {c['tokens_p90']:3} {c['pct_composes']:5.1f}%"
        )

    print(f"\n=== 2. Clés peu réutilisées (<= 2 documents) : {len(rapport['cles_peu_reutilisees'])} ===")
    for c in rapport["cles_peu_reutilisees"]:
        print(f"  {c['cle']:25} {c['docs']} doc(s), {c['fonds']} fonds, {c['points']} pts")

    print(f"\n=== 3. Collisions inter-clés : {len(rapport['collisions_inter_cles'])} ===")
    for vid, infos in rapport["collisions_inter_cles"].items():
        detail = ", ".join(f"{x['cle']} ({x['points']} pts / {x['docs']}d)" for x in infos)
        print(f"  {vid:35} -> {detail}")

    total_qd = sum(len(v) for v in rapport["quasi_doublons_intra_cle"].values())
    print(f"\n=== 4. Quasi-doublons intra-clé (Jaccard >= seuil) : {total_qd} paires ===")
    for cle, paires in rapport["quasi_doublons_intra_cle"].items():
        print(f"  [{cle}] ({len(paires)} paires, top 5) :")
        for d in paires[:5]:
            print(f"    [{d['jaccard']:.2f}] {d['a']} ({d['a_docs']}d)  <->  {d['b']} ({d['b_docs']}d)")

    h = rapport["hygiene"]
    print("\n=== 5. Hygiène & invariants ===")
    print(f"  Clés hors vocabulaire              : {h['cles_hors_vocabulaire'] or 'aucune'}")
    print(f"  Valeurs hors vocabulaire           : {h['valeurs_hors_vocabulaire'] or 'aucune'}")
    print(f"  Clés sans champ `absent`           : {', '.join(h['cles_sans_absent']) or 'aucune'}")
    print(f"  Points sans `unite` (effectif)     : {h['points_sans_unite']}")
    print(f"  Points sans `grandeur`/`indicateur`: {h['points_sans_grandeur_ni_indicateur']}")
    print(f"  Exclusions attendues violées       : {h['exclusions_violees'] or 'aucune'}")

    cg = rapport["croissance_git"]
    if cg:
        print(f"\n=== 6. Croissance récente ({cg['commits_analyses']} derniers commits vocabulaire, {cg['periode']}) ===")
        for item in cg["top_cles_lignes_ajoutees"]:
            print(f"  {item['cle']:25} +{item['lignes_ajoutees']:4} lignes ({item['commits']} commits)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cle", help="zoomer sur une seule clé")
    ap.add_argument("--json", action="store_true", help="sortie JSON complète")
    ap.add_argument("--sans-git", action="store_true", help="ne pas lire l'historique git")
    ap.add_argument("--seuil-doublons", type=float, default=0.6, help="seuil Jaccard des quasi-doublons (défaut : 0.6)")
    args = ap.parse_args(argv)

    rapport = construire_rapport(avec_git=not args.sans_git, seuil_doublons=args.seuil_doublons)
    if args.json:
        json.dump(rapport, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return 0
    return afficher_texte(rapport, cle_cible=args.cle)


if __name__ == "__main__":
    sys.exit(main())
