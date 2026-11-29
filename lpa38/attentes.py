"""Attentes écrites à la main : ce que la sortie d'un document doit contenir.

Elles vivent dans `attentes/<doc-id>.json` et sont vérifiées à chaque construction. Elles
protègent les cas déjà réglés contre une régression du parseur.

Cible (une seule par attente) :
- "bloc": "p015-t1"                       un bloc par son identifiant
- "trouver": "A des fins d’incitation"    le premier bloc dont le texte contient ce passage ; pour un
                                          tableau, ses colonnes ou une de ses cellules
- "trouver_exact": "Le concept"           le premier bloc dont le texte est exactement celui-ci
  (avec "type": "tableau", "note"… pour ne chercher que ces blocs)
- "enregistrement": "110256"              un enregistrement par son numéro
- "compte": {"type": "sommaire"}          le nombre de blocs ayant ces valeurs (ou "enregistrements")

Champ (facultatif) : "champ": "colonnes[2]", comme pour les corrections.

Vérification (une ou plusieurs) : "egal", "contient", "commence_par", "longueur", "existe".

Préférer une cible qui survit à une renumérotation : "trouver" plutôt qu'un identifiant de bloc
(« p011-b06 » change dès qu'une règle fusionne un bloc au-dessus), et une rangée désignée par sa clé
(`lignes[0=Total][3]`) plutôt que par son rang (`lignes[15][3]`).

Une attente qui porte encore `a_revoir` ou `a_confirmer` (brouillon d'`attentes-proposer`) est
en échec tant que le champ n'est pas retiré : le document ne passe pas au statut « controle »
sur des attentes que personne n'a vérifiées.
"""

import json
import os

from .corrections import _root, get_path, parse_path


def path_for(doc_id, root):
    return os.path.join(root, "attentes", f"{doc_id}.json")


def load(doc_id, root):
    p = path_for(doc_id, root)
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return json.load(f)["attentes"]


def load_known(doc_id, root):
    """Écarts de la source vus et reconnus : un contrôle les liste sans en faire un avertissement.

        "ecarts_reconnus": [{"controle": "coherence-chiffrages", "numero": "130201", "tableau": "p023-t1",
                             "pourquoi": "Le PDF imprime 1 836 dans le tableau et « nc » dans la fiche."}]
    """
    p = path_for(doc_id, root)
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return json.load(f).get("ecarts_reconnus", [])


def searchable(b):
    """Le texte où `trouver` cherche : le texte du bloc, ou les colonnes et cellules d'un tableau."""
    if b["type"] == "tableau" and isinstance(b.get("tableau"), dict):
        t = b["tableau"]
        return "\n".join(["\t".join(t.get("colonnes") or [])] + ["\t".join(r) for r in t["lignes"]])
    return b.get("texte", "") or ""


def _target(e, blocks, records):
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
    if "compte" in e:
        if e["compte"] == "enregistrements":
            return len(records), "nombre d'enregistrements"
        crit = e["compte"]
        n = sum(1 for b in blocks if all(b.get(k) == v for k, v in crit.items()))
        return n, f"nombre de blocs {crit}"
    return None, "cible non reconnue"


def check(expectations, blocks, records):
    results = []
    for i, e in enumerate(expectations, 1):
        label = e.get("pourquoi") or ""
        target, where = _target(e, blocks, records)
        res = {"n": i, "cible": where, "pourquoi": label}
        draft = e.get("a_revoir") or e.get("a_confirmer")
        if draft:
            results.append(dict(res, ok=False, detail=f"brouillon non vérifié : {draft}"))
            continue
        if target is None:
            results.append(dict(res, ok=False, detail="cible introuvable"))
            continue
        value = target
        if "champ" in e:
            try:
                toks = parse_path(e["champ"])
                value = get_path(_root(target, toks), toks)
            except (KeyError, IndexError, TypeError, ValueError):
                results.append(dict(res, ok=False, detail=f"champ {e['champ']} absent"))
                continue
        fails = []
        if "egal" in e and value != e["egal"]:
            fails.append(f"vaut {json.dumps(value, ensure_ascii=False)[:200]}, attendu {json.dumps(e['egal'], ensure_ascii=False)[:200]}")
        if "contient" in e and e["contient"] not in (value if isinstance(value, (str, list)) else str(value)):
            fails.append(f"ne contient pas « {e['contient']} »")
        if "commence_par" in e and not str(value).startswith(e["commence_par"]):
            fails.append(f"ne commence pas par « {e['commence_par']} » : « {str(value)[:80]} »")
        if "existe" in e and bool(value) != bool(e["existe"]):
            fails.append("absent" if e["existe"] else "présent alors qu'il ne devrait pas")
        if "longueur" in e and len(value) != e["longueur"]:
            fails.append(f"longueur {len(value)}, attendu {e['longueur']}")
        results.append(dict(res, ok=not fails, detail="; ".join(fails) or "ok"))
    return results
