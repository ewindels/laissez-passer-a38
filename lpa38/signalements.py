"""Signalements : ce qu'on a vu dans un document et qu'aucun autre outil ne garde.

Une incohérence de la source qu'aucun contrôle ne détecte, une particularité du PDF, une limite du
format, un défaut d'extraction qu'on n'a pas su régler. Un par ligne, dans `signalements/<doc-id>.jsonl` :

    {"id": 1, "trouver": "Total", "type": "tableau", "nature": "incoherence-source",
     "etiquette": "total-different-de-la-somme", "constat": "Le total imprime -152, les lignes 150 et 2.",
     "auteur": "agent", "date": "2026-11-29"}

`nature` dit quoi en faire ; `etiquette` est libre, pour regrouper les cas semblables d'un document à
l'autre (`lpa38 signalements`). Quand une étiquette revient assez souvent, elle devient un contrôle, un
champ du format ou une règle du parseur (`docs/format.md`, section 12).
"""

import collections
import datetime
import json
import os
import re
import sys

from . import attentes

NATURES = {
    "incoherence-source": "le PDF se contredit, et aucun contrôle ne le détecte (sinon : ecarts_reconnus)",
    "particularite-source": "le PDF imprime quelque chose d'inhabituel, fidèlement extrait (note sans appel…)",
    "limite-format": "le PDF porte une information que le format ne sait pas rendre (grisé, couleur…)",
    "defaut-extraction": "la sortie s'écarte du PDF, et ce n'est pas encore réglé",
    "controle-admis": "un contrôle en avertissement sous son seuil, à trier en revue de collection (lpa38 admettre)",
    "a-trancher": "une décision qui revient à l'humain (choix de format, politique de correction)",
    "a-classer": "rien de ce qui précède",
}
ETIQUETTE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def path_for(doc_id, root):
    return os.path.join(root, "signalements", f"{doc_id}.jsonl")


def load(doc_id, root):
    p = path_for(doc_id, root)
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def _write(doc_id, root, items):
    p = path_for(doc_id, root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        for s in items:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")


def has_target(s):
    return any(k in s for k in ("bloc", "trouver", "trouver_exact", "enregistrement"))


def resolve(s, blocks, records):
    """La cible du signalement dans la sortie : (identifiant ou None, description)."""
    target, where = attentes._target(s, blocks, records)
    if target is None:
        return None, where
    return target.get("id") or target.get("numero"), where


def check(items, blocks, records):
    """Contrôle `signalements` : chaque cible existe encore. Une cible perdue veut dire qu'un identifiant a
    bougé, ou que le défaut est réglé : dans les deux cas, le signalement est à revoir."""
    results, lost = [], []
    for s in items:
        r = {k: s[k] for k in ("id", "nature", "etiquette", "constat") if k in s}
        if has_target(s):
            cible, where = resolve(s, blocks, records)
            r["cible"] = cible
            if cible is None:
                r["etat"] = "cible-introuvable"
                lost.append(r)
        results.append(r)
    counts = collections.Counter(s.get("nature") for s in items)
    detail = f"{len(items)} signalement(s)" + (
        " : " + ", ".join(f"{n} {k}" for k, n in counts.most_common()) if items else "")
    if lost:
        detail += f" ; cible introuvable : {[r['id'] for r in lost]}"
    check = {"nom": "signalements", "resultat": "avertissement" if lost else ("ok" if items else "non-lance"),
             "detail": detail}
    return check, results, lost


def validate(s, blocks, records):
    if s.get("nature") not in NATURES:
        return f"nature « {s.get('nature')} » inconnue ({', '.join(NATURES)})"
    if not ETIQUETTE.match(s.get("etiquette") or ""):
        return "etiquette manquante ou mal formée (minuscules et tirets : « note-sans-appel »)"
    if not (s.get("constat") or "").strip():
        return "constat manquant"
    if has_target(s) and resolve(s, blocks, records)[0] is None:
        return f"cible introuvable ({attentes._target(s, blocks, records)[1]})"
    return None


def add(root, entry, specs, blocks, records):
    """Ajoute des signalements, vérifiés sur la sortie actuelle (tout ou rien)."""
    from .outils import stabiliser
    errors = [f"  {n} : {err}" for n, s in enumerate(specs, 1) if (err := validate(s, blocks, records))]
    if errors:
        sys.exit("aucun signalement ajouté :\n" + "\n".join(errors))
    items = load(entry["id"], root)
    nxt = max([s["id"] for s in items] or [0]) + 1
    auteur = os.environ.get("LPA38_AUTEUR") or "agent"
    today = datetime.date.today().isoformat()
    for s in specs:
        s = stabiliser(dict(s), blocks, records) if "bloc" in s else dict(s)
        s = {"id": nxt, **s}
        s.setdefault("auteur", auteur)
        s.setdefault("date", today)
        items.append(s)
        nxt += 1
        print(f"  + {json.dumps(s, ensure_ascii=False)[:180]}")
    _write(entry["id"], root, items)
    print(f"{len(specs)} signalement(s) ajouté(s) ; {len(items)} au total.")
    return 0


def remove(root, entry, ids):
    items = load(entry["id"], root)
    keep = [s for s in items if s["id"] not in ids]
    missing = ids - {s["id"] for s in items}
    if missing:
        sys.exit(f"signalement(s) inconnu(s) : {sorted(missing)}")
    _write(entry["id"], root, keep)
    print(f"{len(items) - len(keep)} signalement(s) retiré(s) ; {len(keep)} restant(s).")
    return 0


def listing(root, entries, nature=None, etiquette=None):
    """Tous les signalements du corpus, regroupés par nature puis par étiquette : pour les revoir de temps
    en temps et reclasser une étiquette qui revient souvent."""
    groups = collections.defaultdict(list)
    for e in entries:
        for s in load(e["id"], root):
            if nature and s.get("nature") != nature or etiquette and s.get("etiquette") != etiquette:
                continue
            groups[(s.get("nature"), s.get("etiquette"))].append((e["id"], s))
    if not groups:
        print("aucun signalement.")
        return 0
    for nat in NATURES:
        keys = sorted((k for k in groups if k[0] == nat), key=lambda k: (-len(groups[k]), k[1]))
        if not keys:
            continue
        print(f"\n## {nat} — {NATURES[nat]}")
        for k in keys:
            docs = sorted({d for d, _ in groups[k]})
            print(f"\n  {k[1]} : {len(groups[k])} cas, {len(docs)} document(s)")
            for d, s in groups[k]:
                where = s.get("bloc") or s.get("trouver") or s.get("trouver_exact") or s.get("enregistrement") or "—"
                print(f"    {d} #{s['id']} [{str(where)[:40]}] {s['constat'][:110]}")
    return 0
