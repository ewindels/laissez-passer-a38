"""Signalements : ce qu'on a vu dans un document et qu'aucun autre outil ne garde.

Un par ligne, dans `signalements/<doc-id>.jsonl` :

    {"id": 1, "trouver": "Total", "type": "tableau", "nature": "source",
     "etiquette": "total-different-de-la-somme", "constat": "Le total imprime -152, les lignes 150 et 2.",
     "auteur": "agent", "date": "2026-11-29"}

`nature` dit quoi en faire (`NATURES`) ; `etiquette` est libre, pour regrouper les cas semblables d'un
document à l'autre (`lpa38 signalements`). Quand une étiquette revient assez souvent, elle devient un
contrôle, un champ du format ou une règle du parseur (`docs/format.md`, section 11).

Écart reconnu : un signalement `source` qui porte un champ `controle` reconnaît un écart de la source
levé par ce contrôle. Le contrôle le liste sans en faire un avertissement. Clés selon le contrôle :

    {"controle": "totaux-tableaux", "tableau": "p148-t1", "ligne": 12, "colonne": 1, ...}
    {"controle": "coherence-chiffrages", "numero": "130201", "tableau": "p023-t1", ...}
    {"controle": "rapprochement-editions", "numero": "…", "champ": "…", ...}  ("champ": "fiche" : fiche absente)
    {"controle": "pagination", "pages": [17, 18], ...}

Cible (facultative, une seule) :
- "bloc": "p015-t1"                       un bloc par son identifiant
- "trouver": "A des fins d’incitation"    le premier bloc dont le texte contient ce passage ; pour un
                                          tableau, ses colonnes ou une de ses cellules
- "trouver_exact": "Le concept"           le premier bloc dont le texte est exactement celui-ci
  (avec "type": "tableau", "note"… pour ne chercher que ces blocs)
- "enregistrement": "110256"              un enregistrement par son numéro
"""

import collections
import datetime
import json
import os
import re
import sys

NATURES = {
    "defaut": "la sortie s'écarte du PDF, à régler (règle du parseur, correction, format)",
    "source": "le PDF se contredit ; ou, avec `controle`, un écart levé par ce contrôle est reconnu",
    "question": "une décision qui revient à l'humain",
}
EXEMPLES = {
    "source": '{"nature": "source", "etiquette": "total-faux", "controle": "totaux-tableaux", "tableau": "p015-t1", "ligne": 12, "colonne": 1, "constat": "…"}',
    "defaut": '{"nature": "defaut", "etiquette": "note-sans-appel", "bloc": "p015-n1", "constat": "…"}',
    "question": '{"nature": "question", "etiquette": "choix-editorial", "constat": "…"}',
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
    if not items:
        if os.path.exists(p):
            os.remove(p)
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        for s in items:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")


BUILD_RATE = "build-rate"


def build_rate(doc_id, root):
    """Le document porte-t-il un signalement `build-rate` ? `build` le saute alors (sauf `--forcer`), jusqu'à ce
    que l'agent qui règle le problème retire le signalement."""
    return any(s.get("etiquette") == BUILD_RATE for s in load(doc_id, root))


def noter_build_rate(doc_id, root, cause):
    """Signalement `defaut / build-rate` d'un document en échec faute de ressources (un seul par document)."""
    items = load(doc_id, root)
    if any(s.get("etiquette") == BUILD_RATE for s in items):
        return
    items.append({"id": max([s["id"] for s in items] or [0]) + 1, "nature": "defaut", "etiquette": BUILD_RATE,
                  "constat": f"Construction en échec : {cause}. `build` saute ce document tant que ce signalement "
                             "reste ; le retirer une fois réglé (`build --forcer <doc-id>` pour essayer avant).",
                  "auteur": "build", "date": datetime.date.today().isoformat()})
    _write(doc_id, root, items)


def sans_build_rate(ids, root, forcer=False):
    """`(ids à construire, ids sautés)` : sans `forcer`, `build` saute les documents signalés `build-rate`."""
    bloques = [] if forcer else [i for i in ids if build_rate(i, root)]
    return [i for i in ids if i not in bloques], bloques


def bilan_build_rate(bloques, root):
    """Pose un signalement `build-rate` sur chaque document en échec faute de ressources pendant le dernier
    `construire`, et dit lesquels ont été sautés."""
    from .parallele import ECHECS_RESSOURCES as echecs  # ici : parallele importe, par depot, ce module
    for i, cause in echecs.items():
        noter_build_rate(i, root, cause)
    if echecs:
        print(f"{len(echecs)} signalement(s) build-rate posé(s), sautés aux prochains build : " + ", ".join(sorted(echecs)))
    if bloques:
        print(f"{len(bloques)} document(s) sauté(s), signalement build-rate (build --forcer pour essayer) : "
              + ", ".join(bloques[:10]) + (f", … (+{len(bloques) - 10})" if len(bloques) > 10 else ""))


def reconnus(doc_id, root):
    """Les écarts de la source reconnus : les signalements qui portent un champ `controle`."""
    return [s for s in load(doc_id, root) if s.get("controle")]


def searchable(b):
    """Le texte où `trouver` cherche : le texte du bloc, ou les colonnes et cellules d'un tableau."""
    if b["type"] == "tableau" and isinstance(b.get("tableau"), dict):
        t = b["tableau"]
        return "\n".join(["\t".join(t.get("colonnes") or [])] + ["\t".join(r) for r in t["lignes"]])
    return b.get("texte", "") or ""


def _target(e, blocks, records):
    """La cible désignée par `e` : (bloc ou enregistrement, ou None ; description)."""
    if "type" in e and ("trouver" in e or "trouver_exact" in e):
        blocks = [b for b in blocks if b["type"] == e["type"]]
    if "bloc" in e:
        return next((b for b in blocks if b["id"] == e["bloc"]), None), f"bloc {e['bloc']}"
    if "trouver" in e:
        return next((b for b in blocks if e["trouver"] in searchable(b)), None), f"bloc contenant « {e['trouver']} »"
    if "trouver_exact" in e:
        return next((b for b in blocks if b.get("texte", "").strip() == e["trouver_exact"]), None), \
            f"bloc « {e['trouver_exact']} »"
    if "enregistrement" in e:
        return next((r for r in records if r.get("numero") == str(e["enregistrement"])), None), \
            f"enregistrement {e['enregistrement']}"
    return None, "cible non reconnue"


def has_target(s):
    return any(k in s for k in ("bloc", "trouver", "trouver_exact", "enregistrement"))


def resolve(s, blocks, records):
    """La cible du signalement dans la sortie : (identifiant ou None, description)."""
    target, where = _target(s, blocks, records)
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
    if s.get("controle") and s["nature"] != "source":
        return "un écart reconnu (champ controle) est de nature « source »"
    if has_target(s) and resolve(s, blocks, records)[0] is None:
        return f"cible introuvable ({_target(s, blocks, records)[1]})"
    return None


def parse_specs(items, lot=None):
    """Lit les JSON passés en arguments ou depuis `--lot` ; quitte avec des exemples si JSON invalide."""
    if lot:
        with open(lot) as f:
            raw = [l for l in f if l.strip()]
    else:
        raw = list(items)
    specs = []
    for n, txt in enumerate(raw, 1):
        try:
            obj = json.loads(txt)
        except json.JSONDecodeError as e:
            sys.exit(f"JSON invalide (entrée {n}) : {e}\nExemples :\n"
                     + "\n".join(f"  {k} : {v}" for k, v in EXEMPLES.items()))
        if not isinstance(obj, dict):
            sys.exit(f"objet JSON attendu (entrée {n})\nExemples :\n"
                     + "\n".join(f"  {k} : {v}" for k, v in EXEMPLES.items()))
        specs.append(obj)
    return specs


def add(root, entry, specs, blocks, records):
    """Ajoute des signalements, vérifiés sur la sortie actuelle (tout ou rien)."""
    from .outils import stabiliser
    errors, natures = [], []
    for n, s in enumerate(specs, 1):
        if err := validate(s, blocks, records):
            errors.append(f"  {n} : {err}")
            if s.get("nature") in EXEMPLES and s["nature"] not in natures:
                natures.append(s["nature"])
    if errors:
        ex = [EXEMPLES[k] for k in (natures or EXEMPLES)]
        sys.exit("aucun signalement ajouté :\n" + "\n".join(errors)
                 + "\nExemple :\n" + "\n".join(f"  {e}" for e in ex))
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
                where = s.get("bloc") or s.get("trouver") or s.get("trouver_exact") or s.get("enregistrement") \
                    or s.get("numero") or s.get("tableau") or "—"
                print(f"    {d} #{s['id']} [{str(where)[:40]}] {s['constat'][:110]}")
    return 0
