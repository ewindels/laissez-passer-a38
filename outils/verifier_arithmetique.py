"""Vérifications arithmétiques génériques sur les fichiers de points (`points/*.tsv`).

Outil autonome et rapide (ne lit que les `.tsv`, pas les Markdown) conçu pour attraper les erreurs
d'extraction, de facteur d'échelle ou de taggage dès l'écriture d'une PR :
  - `somme-axe`        : somme des feuilles sur un axe vs ligne total (absence de l'axe) ;
  - `part-100`         : parts (`calcul:part`) qui dépassent 100 % ou ne somment pas à 100 % sur un axe complet ;
  - `evolution-niveau` : cohérence entre `calcul:evolution-annuelle` / `variation` et les niveaux N-1 / N ;
  - `saut-facteur`     : saut d'un facteur >= 100 entre deux exercices consécutifs d'une même série.

Usage :
    python -m outils.verifier_arithmetique points/dares/cpf-tableurs/dares-2024-cpf-tableur.tsv
    python -m outils.verifier_arithmetique --depuis origin/main
    python -m outils.verifier_arithmetique --tout
"""

import argparse
import collections
import pathlib
import subprocess
import sys

from outils import points as op

RACINE = pathlib.Path(__file__).resolve().parent.parent
RATIO_SAUT_FACTEUR = 100.0

# Unités non additives (ratios, taux, durées moyennes, indices).
UNITES_NON_ADDITIVES = frozenset({
    "pourcentage", "pour-mille", "ratio", "point", "indice",
    "consultation-par-an-et-par-habitant", "litre-d-alcool-pur-par-habitant",
    "gramme-de-co2-par-kilometre",
})

# Partitions disjointes et complètes : si toutes les valeurs d'une partition sont présentes dans un tableau,
# leur somme doit égaler le total (ou 100 % pour `calcul:part`). Cela évite les faux positifs sur les axes
# hiérarchiques qui mêlent sous-totaux et détails (`diplome`, `soin`, `financeur`, `formation`).
PARTITIONS_COMPLETES = {
    "sexe": frozenset({"femmes", "hommes"}),
    "temps-de-travail": frozenset({"temps-complet", "temps-partiel"}),
    "couverture": frozenset({"beneficiaires-de-la-c2s", "hors-c2s"}),
    "modalite-pedagogique": frozenset({"presentiel", "mixte", "a-distance"}),
    "validation-du-dossier": frozenset({"avant-le-2-mai", "a-partir-du-2-mai"}),
    "mois": frozenset({
        "janvier", "fevrier", "mars", "avril", "mai", "juin",
        "juillet", "aout", "septembre", "octobre", "novembre", "decembre",
    }),
}


def _tol(p):
    """Tolérance d'arrondi conservatrice déduite de `facteur` et du nombre de décimales de `valeur`."""
    v = p["valeur"]
    fac = p["facteur"]
    if fac != 1.0:
        # Ex. 12,3 M€ -> facteur 1e6, 1 décimale -> 0.05 * 1e6 ; on prend 0.5 * fac au plus simple si entier.
        s = f"{v / fac:.6f}".rstrip("0").rstrip(".")
        dec = len(s.split(".")[1]) if "." in s else 0
        return 0.5 * (10 ** -dec) * fac
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    dec = len(s.split(".")[1]) if "." in s else 0
    return 0.5 * (10 ** -dec)


def _tags_effectifs(p, vocs):
    tags = op._remplacer(dict(p["tags"]), vocs)
    if "ligne-recette" in tags:
        for k, v in op._regles("ligne-recette", tags["ligne-recette"], vocs).items():
            tags.setdefault(k, v)
    return op._impliques(tags, vocs)


def verifier_points(pts, vocs):
    """Retourne une liste de diagnostics `{controle, tableau, detail}` pour les points d'un fichier."""
    anomalies = []
    par_tab = collections.defaultdict(list)
    compiles = []
    for p in pts:
        tags = _tags_effectifs(p, vocs)
        item = {"tableau": p["tableau"], "valeur": p["valeur"], "tol": _tol(p), "tags": tags}
        par_tab[p["tableau"]].append(item)
        compiles.append(item)

    for tab, tpts in sorted(par_tab.items()):
        anomalies.extend(_verifier_sommes_et_parts(tab, tpts))
        anomalies.extend(_verifier_evolutions(tab, tpts))

    anomalies.extend(_verifier_sauts_facteur(compiles))
    return anomalies


def _verifier_sommes_et_parts(tab, tpts):
    anomalies = []
    # Index des points par frozenset de tags pour retrouver un total (sans la clé K).
    par_cle_complete = {}
    for p in tpts:
        if "comparateur" in p["tags"]:
            continue
        par_cle_complete[frozenset(p["tags"].items())] = p

    # Grouper par (clé K de partition complète, contexte sans K).
    groupes = collections.defaultdict(list)
    for p in tpts:
        t = p["tags"]
        if "comparateur" in t:
            continue
        for k, partition in PARTITIONS_COMPLETES.items():
            if k in t and t[k] in partition:
                ctx = frozenset((a, b) for a, b in t.items() if a != k)
                groupes[(k, ctx)].append(p)

    for (k, ctx), membres in sorted(groupes.items(), key=lambda x: (x[0][0], len(x[1]))):
        if len(membres) < 2:
            continue
        vals_k = {m["tags"][k] for m in membres}
        if len(vals_k) != len(membres):
            continue  # cellules indiscernables déjà gérées ailleurs
        ctx_dict = dict(ctx)
        calc = ctx_dict.get("calcul")
        unite = ctx_dict.get("unite")
        est_complet = vals_k == PARTITIONS_COMPLETES[k]
        somme = sum(m["valeur"] for m in membres)
        tol_somme = sum(m["tol"] for m in membres)

        # 1. Parts à 100 % (uniquement quand `repartition` désigne explicitement cet axe, afin de ne pas
        # confondre une répartition sommant à 100 % avec des taux calculés au sein de chaque groupe).
        if calc == "part" and unite == "pourcentage":
            rep = ctx_dict.get("repartition")
            if rep != k and not (rep == "profil" and k == "sexe"):
                continue
            # Ignorer une colonne de totaux où chaque modalité vaut 100 % (elle somme sur un autre axe).
            if all(abs(m["valeur"] - 100.0) <= 0.5 for m in membres):
                continue
            tous_positifs = all(m["valeur"] >= 0 for m in membres)
            marge = max(tol_somme + 0.5, 1.0)
            if tous_positifs and somme > 100.0 + marge:
                anomalies.append({
                    "controle": "part-100",
                    "tableau": tab,
                    "detail": f"somme des parts sur `{k}` = {somme:.2f} % (> 100 %, {len(membres)} valeurs)",
                })
            elif est_complet and abs(somme - 100.0) > marge:
                anomalies.append({
                    "controle": "part-100",
                    "tableau": tab,
                    "detail": f"somme des parts sur l'axe complet `{k}` = {somme:.2f} % (attendu 100 %)",
                })
            continue

        # 2. Sommes sur un axe vs ligne total (sans `calcul`, unité additive)
        if calc is not None or unite in UNITES_NON_ADDITIVES:
            continue
        total = par_cle_complete.get(ctx)
        if total is None:
            continue
        marge = tol_somme + total["tol"] + 1e-6
        tous_positifs = all(m["valeur"] >= 0 for m in membres) and total["valeur"] >= 0
        # Pour éviter les faux positifs sur les arrondis de tableaux publiés, exiger aussi >= 0.5 % d'écart.
        marge_eff = max(marge, abs(total["valeur"]) * 0.005)
        if tous_positifs and somme > total["valeur"] + marge_eff:
            anomalies.append({
                "controle": "somme-axe",
                "tableau": tab,
                "detail": f"somme sur `{k}` ({somme:g}) > total ({total['valeur']:g}) ({len(membres)} valeurs)",
            })
        elif est_complet and abs(somme - total["valeur"]) > marge_eff:
            anomalies.append({
                "controle": "somme-axe",
                "tableau": tab,
                "detail": f"somme sur l'axe complet `{k}` ({somme:g}) != total ({total['valeur']:g})",
            })
    return anomalies


def _verifier_evolutions(tab, tpts):
    anomalies = []
    niveaux = {}
    for p in tpts:
        t = p["tags"]
        if "calcul" not in t and "exercice" in t and "comparateur" not in t:
            cle = frozenset((a, b) for a, b in t.items() if a != "exercice")
            niveaux[(cle, t["exercice"])] = p

    for p in tpts:
        t = p["tags"]
        calc = t.get("calcul")
        if calc not in ("evolution-annuelle", "variation") or "exercice" not in t or "comparateur" in t:
            continue
        ex = t["exercice"]
        # Pour evolution-annuelle (unite:pourcentage), l'unité du niveau diffère : on cherche sans `unite` ni `calcul`.
        if calc == "evolution-annuelle" and t.get("unite") == "pourcentage":
            base = {a: b for a, b in t.items() if a not in ("calcul", "exercice", "unite")}
            cands_n = [v for (c, e), v in niveaux.items() if e == ex and all(dict(c).get(a) == b for a, b in base.items()) and len(c) == len(base) + 1]
            cands_p = [v for (c, e), v in niveaux.items() if e == ex - 1 and all(dict(c).get(a) == b for a, b in base.items()) and len(c) == len(base) + 1]
            if len(cands_n) != 1 or len(cands_p) != 1:
                continue
            vn, vp = cands_n[0], cands_p[0]
            if vp["valeur"] == 0:
                continue
            attendu = 100.0 * (vn["valeur"] - vp["valeur"]) / vp["valeur"]
            # Tolérance large sur les taux (arrondi des niveaux + arrondi du taux).
            marge = max(p["tol"] + 0.5, abs(100.0 * (vn["tol"] + vp["tol"]) / abs(vp["valeur"])) + 0.5)
            if abs(p["valeur"] - attendu) > marge:
                anomalies.append({
                    "controle": "evolution-niveau",
                    "tableau": tab,
                    "detail": f"exercice {ex} : évolution={p['valeur']:g} %, attendu {attendu:.2f} % ({vp['valeur']:g} -> {vn['valeur']:g})",
                })
        elif calc == "variation":
            cle = frozenset((a, b) for a, b in t.items() if a not in ("calcul", "exercice"))
            vn = niveaux.get((cle, ex))
            vp = niveaux.get((cle, ex - 1))
            if vn is None or vp is None:
                continue
            attendu = vn["valeur"] - vp["valeur"]
            marge = max(p["tol"] + vn["tol"] + vp["tol"] + 1e-6, abs(attendu) * 0.01)
            if abs(p["valeur"] - attendu) > marge:
                anomalies.append({
                    "controle": "evolution-niveau",
                    "tableau": tab,
                    "detail": f"exercice {ex} : variation={p['valeur']:g}, attendu {attendu:g} ({vp['valeur']:g} -> {vn['valeur']:g})",
                })
    return anomalies


def _verifier_sauts_facteur(compiles):
    """Détecte un saut >= 100x entre deux exercices consécutifs d'une même série (erreur de facteur typique)."""
    anomalies = []
    series = collections.defaultdict(dict)
    for p in compiles:
        t = p["tags"]
        if "calcul" in t or "exercice" not in t or "comparateur" in t:
            continue
        if p["valeur"] <= 0:
            continue
        # Ignorer les tout petits nombres (< 100 en valeur absolue) où passer de 1 à 120 est normal.
        cle = frozenset((a, b) for a, b in t.items() if a != "exercice")
        series[cle][t["exercice"]] = p

    vus = set()
    for cle, par_ex in series.items():
        annees = sorted(par_ex)
        for a, b in zip(annees, annees[1:]):
            if b != a + 1:
                continue
            pa, pb = par_ex[a], par_ex[b]
            va, vb = pa["valeur"], pb["valeur"]
            if min(va, vb) < 100:
                continue
            ratio = max(va / vb, vb / va)
            if ratio >= RATIO_SAUT_FACTEUR:
                sig = (pa["tableau"], pb["tableau"], a, b, round(va, 2), round(vb, 2))
                if sig in vus:
                    continue
                vus.add(sig)
                anomalies.append({
                    "controle": "saut-facteur",
                    "tableau": pb["tableau"],
                    "detail": f"saut x{ratio:.0f} entre {a} ({va:g}) et {b} ({vb:g})",
                })
    return anomalies


def fichiers_depuis(depuis, racine=RACINE):
    sortie = subprocess.run(
        ["git", "-C", str(racine), "diff", "--name-only", "--diff-filter=d", f"{depuis}...HEAD", "--", "points/"],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    return [racine / f for f in sortie if f.endswith(".tsv")]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("fichiers", nargs="*", type=pathlib.Path, help="fichiers .tsv à vérifier")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--depuis", help="vérifier les .tsv modifiés depuis ce commit")
    mode.add_argument("--tout", action="store_true", help="vérifier tous les .tsv de points/")
    args = ap.parse_args(argv)
    if (args.tout or args.depuis) and args.fichiers:
        ap.error("ne pas combiner des fichiers avec --tout ou --depuis")
    if not (args.tout or args.depuis or args.fichiers):
        ap.error("indiquer des fichiers, --depuis <ref> ou --tout")

    if args.tout:
        cibles = sorted((RACINE / "points").rglob("*.tsv"))
    elif args.depuis:
        cibles = fichiers_depuis(args.depuis)
    else:
        cibles = args.fichiers
    if not cibles:
        print("Aucun fichier .tsv à vérifier.", file=sys.stderr)
        return 0

    vocs = op.charger_vocabulaires(RACINE)
    total = 0
    par_controle = collections.Counter()
    for f in cibles:
        pts, errs = op.lire(f.read_text(encoding="utf-8"))
        if errs:
            print(f"{f} : illisible ({errs[0]})", file=sys.stderr)
            continue
        anoms = verifier_points(pts, vocs)
        for a in anoms:
            total += 1
            par_controle[a["controle"]] += 1
            rel = f.resolve().relative_to(RACINE) if f.resolve().is_relative_to(RACINE) else f
            print(f"{rel} [{a['tableau']}] {a['controle']} : {a['detail']}")

    resume = ", ".join(f"{k}={v}" for k, v in sorted(par_controle.items())) or "aucune"
    print(f"{len(cibles)} fichier(s), {total} alerte(s) ({resume})", file=sys.stderr)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
