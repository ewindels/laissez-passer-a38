"""Corrections à la main : une surcouche appliquée après le parseur.

Les corrections vivent dans `corrections/<doc-id>.jsonl`, hors du dossier généré, pour
survivre à chaque reconstruction. Chaque ligne vise un champ d'un bloc (ou d'un
enregistrement) et donne la valeur attendue avant correction (`avant`). Si le parseur ne
produit plus exactement cette valeur, la correction n'est pas appliquée : elle est
signalée comme obsolète, pour qu'un humain la revoie.

    {"id": 1, "bloc": "p017-t1", "champ": "colonnes[2]", "avant": "…", "apres": "…",
     "motif": "…", "auteur": "…", "date": "2026-11-29"}

Deux formes :
- remplacement du champ entier : `avant` (valeur exacte attendue) et `apres` ;
- remplacement ciblé dans un texte : `chercher` (doit apparaître exactement une fois) et
  `remplacer`. Les marques (gras, italique…) du texte sont décalées en conséquence ;
- insertion d'un tableau transcrit (`action: "inserer-tableau"`) : pour un tableau collé en
  image ou tracé en courbes vectorielles sans couche texte. Placé après `apres_bloc` (ou en fin
  de `page`) ; devient `obsolete` si le parseur extrait lui-même un tableau à cet endroit.

Trois natures (`nature`) :
- `extraction` (par défaut) : l'outil s'est trompé ;
- `coquille-source` : le PDF imprime une coquille de forme (glyphe mal encodé, zéro de tête d'un numéro
  de la collection), on la corrige pour la lecture. Jamais la ponctuation (publiée telle qu'imprimée), ni
  une espace de millier (la valeur est dans `valeurs`), ni une notation constante de la source ;
- `orthographe-source` : le PDF imprime une faute de frappe sûre (mot inexistant ou répété, une seule
  correction possible, sens inchangé). Un intitulé officiel, un nom propre ou une citation juridique
  seulement quand la forme correcte est prouvée ailleurs. Jamais le style, un sigle ni un code.
Dans les deux derniers cas, l'original reste noté dans le bloc et affiché.

Une correction du titre d'une fiche vaut aussi pour son `intitule`, une correction d'un de ses champs
(`champs[2].valeur`) pour les textes de l'enregistrement qui en sont tirés (`_report_champs`) ; le
parseur de collection recalcule ensuite ce qui en dérive (`rederiver`).
"""

NATURES = ("extraction", "coquille-source", "orthographe-source")
EXEMPLE_LOT = ('{"cible": "p015-t1", "champ": "lignes[5][6]", "apres": "…", "motif": "…"} '
               '(clés : cible, champ, apres ou chercher + remplacer, motif)')

import json
import os
import re
import sys

TOKEN = re.compile(r"\.?([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]|\[(\d+)=([^\]]*)\]")


class Key(tuple):
    """Une rangée désignée par le contenu d'une de ses cellules : `lignes[1=040101]` est la rangée
    dont la colonne 1 vaut « 040101 ». Elle résiste à l'ajout ou au retrait d'autres rangées."""

    def __new__(cls, col, val):
        return super().__new__(cls, (col, val))

    def index(self, rows):
        col, val = self
        hits = [i for i, r in enumerate(rows) if isinstance(r, list) and col < len(r) and r[col] == val]
        if len(hits) != 1:
            raise KeyError(f"[{col}={val}] désigne {len(hits)} rangée(s), il en faut une")
        return hits[0]


def parse_path(path):
    toks, pos = [], 0
    for m in TOKEN.finditer(path):
        if m.start() != pos:
            raise ValueError(f"chemin invalide : {path!r} (ex. lignes[5][6], en_tetes[0][2], texte)")
        if m.group(1) is not None:
            toks.append(m.group(1))
        elif m.group(2) is not None:
            toks.append(int(m.group(2)))
        else:
            toks.append(Key(int(m.group(3)), m.group(4)))
        pos = m.end()
    if pos != len(path) or not toks:
        raise ValueError(f"chemin invalide : {path!r} (ex. lignes[5][6], en_tetes[0][2], texte)")
    return toks


def load_lot(path):
    """Lit un fichier `--lot` de corrections (JSONL) ; quitte avec les clés attendues si JSON invalide."""
    specs = []
    with open(path) as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                sys.exit(f"JSON invalide (ligne {n}) : {e}\nExemple --lot : {EXEMPLE_LOT}")
            if not isinstance(obj, dict):
                sys.exit(f"objet JSON attendu (ligne {n})\nExemple --lot : {EXEMPLE_LOT}")
            specs.append(obj)
    return specs


def target_root(target, toks):
    """Un champ de tableau (`colonnes`, `lignes`…) se cherche dans `bloc.tableau`."""
    if isinstance(toks[0], str) and toks[0] not in target and isinstance(target.get("tableau"), dict) \
            and toks[0] in target["tableau"]:
        return target["tableau"]
    return target


def _step(obj, t):
    return t.index(obj) if isinstance(t, Key) else t


def get_path(obj, toks):
    # `valeurs[0=Total][3]` : la rangée se désigne par le texte de `lignes`, dont `valeurs` est le reflet
    if len(toks) > 1 and toks[0] == "valeurs" and isinstance(toks[1], Key) and isinstance(obj, dict) \
            and "lignes" in obj:
        return get_path(obj["valeurs"][toks[1].index(obj["lignes"])], toks[2:]) if len(toks) > 2 \
            else obj["valeurs"][toks[1].index(obj["lignes"])]
    for t in toks:
        obj = obj[_step(obj, t)]
    return obj


def set_path(obj, toks, value):
    if len(toks) > 1 and toks[0] == "valeurs" and isinstance(toks[1], Key) and isinstance(obj, dict) \
            and "lignes" in obj:
        idx = toks[1].index(obj["lignes"])
        if len(toks) > 2:
            set_path(obj["valeurs"][idx], toks[2:], value)
        else:
            obj["valeurs"][idx] = value
        return
    for t in toks[:-1]:
        obj = obj[_step(obj, t)]
    obj[_step(obj, toks[-1])] = value


def path_for(doc_id, root):
    return os.path.join(root, "corrections", f"{doc_id}.jsonl")


def load(doc_id, root):
    p = path_for(doc_id, root)
    if not os.path.exists(p):
        return []
    out = []
    with open(p) as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if line:
                c = json.loads(line)
                c.setdefault("id", n)
                out.append(c)
    return out


def find_target(c, blocks_by_id, records_by_num):
    if "bloc" in c:
        return blocks_by_id.get(c["bloc"])
    if "enregistrement" in c:
        return records_by_num.get(str(c["enregistrement"]))
    return None


def apply(corrections, blocks, records, rederiver=None):
    """Applique les corrections. Renvoie un état par correction : appliquee, obsolete, introuvable.

    `rederiver(fiche)` (facultatif, fourni par le parseur de collection) recalcule ce qu'un enregistrement tire d'un
    champ corrigé (l'`entite` d'une référence, par exemple)."""
    by_id = {b["id"]: b for b in blocks}
    by_num = {r["numero"]: r for r in records if "numero" in r}
    title_of = {}  # bloc de titre -> fiches dont il est le titre
    for r in records:
        src = (r.get("sources") or {}).get("titre")
        if src and "#" in src:
            title_of.setdefault(src.split("#", 1)[1], []).append(r)
    champs_of = {}  # bloc de champs -> fiches qu'il remplit
    for r in records:
        for role in ("champs", "champs_suite"):
            src = (r.get("sources") or {}).get(role)
            if src and "#" in src:
                champs_of.setdefault(src.split("#", 1)[1], []).append(r)
    results = []
    for c in corrections:
        if c.get("action") == "inserer-tableau":
            results.append(_apply_insert_table(c, blocks, by_id))
            continue
        res = {"id": c.get("id"), "cible": c.get("bloc") or c.get("enregistrement"), "champ": c["champ"]}
        target = find_target(c, by_id, by_num)
        if target is None:
            results.append(dict(res, etat="introuvable", detail="bloc ou enregistrement absent de la sortie"))
            continue
        try:
            toks = parse_path(c["champ"])
            obj = target_root(target, toks)
            current = get_path(obj, toks)
        except (KeyError, IndexError, TypeError, ValueError) as e:
            results.append(dict(res, etat="introuvable", detail=f"champ absent : {e}"))
            continue
        nature = c.get("nature", "extraction")
        if "chercher" in c:
            if not isinstance(current, str) or current.count(c["chercher"]) != 1:
                n = current.count(c["chercher"]) if isinstance(current, str) else 0
                results.append(dict(res, etat="obsolete",
                                    detail=f"« {c['chercher']} » apparaît {n} fois (attendu : une fois)"))
                continue
            pos = current.index(c["chercher"])
            set_path(obj, toks, current[:pos] + c["remplacer"] + current[pos + len(c["chercher"]):])
            if toks == ["texte"] and target.get("marques"):
                target["marques"] = shift_marks(target["marques"], pos, c["chercher"], c["remplacer"])
            avant, apres = c["chercher"], c["remplacer"]
        else:
            if current != c["avant"]:
                results.append(dict(res, etat="obsolete", detail="le parseur ne produit plus la valeur « avant »",
                                    valeur_actuelle=current))
                continue
            set_path(obj, toks, c["apres"])
            if toks == ["texte"] and target.get("marques"):
                # les positions des marques ne valent plus pour un texte remplacé en entier
                target.pop("marques")
            avant, apres = c["avant"], c["apres"]
        note = {"id": c["id"]} if "id" in c else {"regle": c["regle"]}
        target.setdefault("corrections", []).append({**note, "champ": c["champ"], "nature": nature,
                                                     "avant": avant, "apres": apres, "motif": c.get("motif")})
        res = dict(res, etat="appliquee", nature=nature)
        if "bloc" in c and toks == ["texte"]:
            reports = _report_on_records(c, nature, avant, apres, title_of.get(c["bloc"], []))
            if reports:
                res["reportee_sur"] = reports
        if "bloc" in c and toks[0] == "champs":
            reports = _report_champs(c, nature, avant, apres, champs_of.get(c["bloc"], []), rederiver)
            if reports:
                res["reportee_sur"] = reports
        results.append(res)
    return results


def _apply_insert_table(c, blocks, by_id):
    """Insère un bloc tableau transcrit manuellement (tableau en image ou vectorisé sans texte)."""
    page = c.get("page")
    t = c.get("tableau")
    apres = c.get("apres_bloc")
    res = {"id": c.get("id"), "cible": c.get("bloc") or apres or f"page-{page}", "champ": "tableau"}
    if not isinstance(page, int) or page < 1 or not isinstance(t, dict) or not isinstance(t.get("lignes"), list):
        return dict(res, etat="introuvable", detail="action inserer-tableau incomplète (page et tableau.lignes requis)")
    if apres is not None:
        idx = next((i for i, b in enumerate(blocks) if b["id"] == apres), None)
        if idx is None:
            return dict(res, etat="introuvable", detail=f"bloc « {apres} » absent de la sortie")
        insert_idx = idx + 1
        if (insert_idx < len(blocks) and blocks[insert_idx]["type"] == "tableau"
                and blocks[insert_idx]["page"] == page and not blocks[insert_idx].get("corrections")):
            return dict(res, etat="obsolete", detail="le parseur extrait désormais un tableau à cet endroit")
    else:
        insert_idx = 0
        for i, b in enumerate(blocks):
            if b["page"] <= page:
                insert_idx = i + 1
    bbox = list(c.get("bbox") or [0, 0, 0, 0])
    if c.get("bloc"):
        tid = c["bloc"]
        if tid in by_id:
            return dict(res, etat="obsolete", detail=f"un bloc porte déjà l'identifiant « {tid} »")
    else:
        y = int(round(bbox[1])) if len(bbox) >= 2 and bbox[1] else (
            int(round(blocks[insert_idx - 1]["bbox"][3])) if apres else 0)
        tid = f"p{page:03d}-t{y:03d}"
        while tid in by_id:
            y += 1
            tid = f"p{page:03d}-t{y:03d}"
    colonnes = list(t.get("colonnes") or [])
    en_tetes = [list(r) for r in t["en_tetes"]] if t.get("en_tetes") is not None else (
        [list(colonnes)] if colonnes else [])
    lignes = [list(r) for r in t["lignes"]]
    pages = list(t.get("pages") or [page])
    nature = c.get("nature", "extraction")
    note = {"id": c["id"]} if "id" in c else {"regle": c["regle"]}
    block = {
        "id": tid,
        "page": page,
        "type": "tableau",
        "bbox": bbox,
        "tableau": {
            "titre": t.get("titre"),
            "unite": t.get("unite"),
            "unite_brut": t.get("unite_brut"),
            "colonnes": colonnes,
            "en_tetes": en_tetes,
            "lignes": lignes,
            "notes": list(t.get("notes") or []),
            "pages": pages,
        },
        "corrections": [{**note, "champ": "tableau", "nature": nature, "avant": None,
                         "apres": f"tableau transcrit ({len(lignes)} lignes)", "motif": c.get("motif")}],
    }
    blocks.insert(insert_idx, block)
    by_id[tid] = block
    return dict(res, cible=tid, etat="appliquee", nature=nature)


def _report_on_records(c, nature, avant, apres, recs):
    """Une correction du texte d'un titre de fiche vaut aussi pour l'`intitule` de la fiche : le
    titre (`sources.titre`) imprime l'intitulé, qui en est tiré par le parseur. Le même passage
    y est remplacé, s'il y apparaît une seule fois ; la correction est notée dans l'enregistrement."""
    out = []
    for r in recs:
        cur = r.get("intitule")
        if not isinstance(cur, str) or cur.count(avant) != 1 or avant == apres:
            continue
        r["intitule"] = cur.replace(avant, apres)
        note = {"id": c["id"]} if "id" in c else {"regle": c["regle"]}
        r.setdefault("corrections", []).append({**note, "champ": "intitule", "nature": nature,
                                                "avant": avant, "apres": apres, "motif": c.get("motif"),
                                                "report_de": c["bloc"]})
        out.append(r["numero"])
    return out


def _passage_change(avant, apres):
    """Le plus petit passage, en mots entiers, qui distingue `avant` de `apres` : (ancien, nouveau)."""
    i = 0
    while i < min(len(avant), len(apres)) and avant[i] == apres[i]:
        i += 1
    j = 0
    while j < min(len(avant), len(apres)) - i and avant[-1 - j] == apres[-1 - j]:
        j += 1
    while i > 0 and not avant[i - 1].isspace():
        i -= 1
    while j > 0 and not avant[len(avant) - j].isspace():
        j -= 1
    return avant[i:len(avant) - j], apres[i:len(apres) - j]


def _report_champs(c, nature, avant, apres, recs, rederiver):
    """Une correction d'un champ de fiche vaut aussi pour l'enregistrement qui en est tiré : le passage
    changé est remplacé dans chaque texte de la fiche qui le contient une fois (`brut`, `article`…),
    puis le parseur de collection recalcule ce qui en dérive. La fiche note la correction, avec `report_de`."""
    if not isinstance(avant, str) or not isinstance(apres, str):
        return []
    old, new = _passage_change(avant, apres)
    if not old or old == new:
        return []
    out = []
    for r in recs:
        paths = []

        def walk(obj, path):
            items = obj.items() if isinstance(obj, dict) else enumerate(obj) if isinstance(obj, list) else ()
            for k, v in items:
                if path == "" and k in ("sources", "corrections", "intitule", "numero") or k == "entite":
                    continue  # l'`entite` se recalcule (`rederiver`), elle ne se corrige pas
                p = f"{path}.{k}" if isinstance(k, str) and path else (k if isinstance(k, str) else f"{path}[{k}]")
                if isinstance(v, str) and v.count(old) == 1:
                    obj[k] = v.replace(old, new)
                    paths.append(p)
                elif isinstance(v, (dict, list)):
                    walk(v, p)
        walk(r, "")
        if not paths:
            continue
        if rederiver:
            rederiver(r)
        note = {"id": c["id"]} if "id" in c else {"regle": c["regle"]}
        for p in paths:
            r.setdefault("corrections", []).append({**note, "champ": p, "nature": nature, "avant": old,
                                                    "apres": new, "motif": c.get("motif"), "report_de": c["bloc"]})
        out.append(r["numero"])
    return out


def shift_marks(marks, pos, old, new):
    """Décale les marques après le remplacement, à `pos`, du passage `old` par `new`.

    Les positions à l'intérieur du passage suivent un alignement caractère par caractère
    entre l'ancien et le nouveau passage : une marque qui commence sur « Toute » y reste.
    """
    import difflib
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    inner = {len(old): len(new)}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        for k in range(i1, i2):  # un insert (i1 == i2) ne déplace aucune position de l'ancien texte
            inner[k] = j1 + (k - i1) if tag == "equal" else j1 + min(k - i1, j2 - j1)
    delta = len(new) - len(old)

    def move(i):
        if i <= pos:
            return i
        if i >= pos + len(old):
            return i + delta
        return pos + inner.get(i - pos, len(new))

    out = []
    for m in marks:
        # la fin d'une marque suit son dernier caractère, pas le suivant (sinon elle avalerait un ajout)
        d, f = move(m["debut"]), move(m["fin"] - 1) + 1
        if f > d:
            out.append(dict(m, debut=d, fin=f))
    return out


def append(doc_id, root, correction):
    p = path_for(doc_id, root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    existing = load(doc_id, root)
    correction["id"] = max([c["id"] for c in existing] or [0]) + 1
    with open(p, "a") as f:
        f.write(json.dumps(correction, ensure_ascii=False) + "\n")
    return correction
