"""Contrôle `rapprochement-editions` : une édition comparée à ses deux voisines.

D'une édition à l'autre, la plupart des fiches reviennent, et beaucoup de leurs champs ne changent
pas (année de création, références juridiques, intitulé). Quand une édition diffère de ses deux
voisines, et que celles-ci s'accordent, c'est le plus souvent cette édition qui est mal lue :

- **fiche absente** : la mesure est dans l'édition précédente et dans la suivante, le document cite
  son numéro, mais aucune fiche n'est lue sous ce numéro (le parseur ne l'a pas reconnue). Une
  mesure citée dans la section « Déclassements » du document n'en est pas une : elle est sortie de
  la liste dans cette édition (`declassed_codes`), elle est comptée à part, pour information ;
- **champ isolé** : la valeur d'un champ diffère ici, alors qu'elle est la même dans les deux
  voisines (référence perdue ou mal coupée, intitulé abîmé par l'extraction, rubrique mal lue).

Ce qu'on fait d'un écart dépend de sa cause (docs/format.md, sections 11 et 12) :
- **mal lu** (parseur, extraction) : une règle du parseur, ou une correction `extraction`. On ne
  recopie jamais la valeur des voisines : la donnée doit venir du PDF de cette édition ;
- **faute de la source dans un texte** (intitulé), quand les voisines impriment la bonne forme :
  c'est la preuve qu'il faut, on corrige (`orthographe-source`), et l'écart disparaît ;
- **fond** (année, programme, montant) ou **vrai changement** d'une seule édition : on ne corrige
  pas, on le reconnaît par un signalement `source` (`{"controle": "rapprochement-editions",
  "numero": "…", "champ": "…", "constat": "…"}` ; `"champ": "fiche"` pour une fiche absente).

Les champs comparés sont donnés par le parseur de collection (`CHAMPS_STABLES` : nom → fonction (fiche,
millésime) → valeur comparable, ou None si le champ manque). Ils effacent la typographie
(casse, apostrophe, « oe », ponctuation), jamais l'orthographe : une lettre ou un accent qui
diffère reste un écart.

Les voisines sont lues dans `corpus/` telles qu'elles sont au lancement de la construction. Une
édition au bout de la collection (une seule voisine) n'est pas contrôlée : on ne saurait pas laquelle
des deux se trompe.
"""

import re

NOM = "rapprochement-editions"
CODE_IN_TEXT = re.compile(r"(?<!\d)\d{5,7}(?!\d)")


def cited_codes(blocks):
    """Les codes de 5 à 7 chiffres que le document imprime : texte, champs, tableaux."""
    parts = []
    for b in blocks:
        if b["type"] == "tableau":
            t = b["tableau"]
            parts += t.get("colonnes", []) + [c for r in t.get("lignes", []) for c in r]
        elif b["type"] == "champs":
            parts += [f"{c['libelle']} {c['valeur']}" for c in b["champs"]]
        else:
            parts.append(b.get("texte") or "")
    return set(CODE_IN_TEXT.findall(" ".join(p or "" for p in parts)))


DECLASS_OPEN = re.compile(r"^\s*D[ÉE]CLASSEMENTS?\b|\bD[ÉE]CLASS[ÉE]ES?\b", re.I)
DECLASS_PEER = re.compile(r"^\s*(RE)?CLASSEMENTS?\b", re.I)


def declassed_codes(blocks):
    """Les codes cités dans une section « Déclassements » (« Autres dépenses fiscales déclassées ») :
    des mesures sorties de la liste dans cette édition, qui n'y ont plus de fiche. La section s'ouvre
    sur un titre « Déclassements » (pas « Classements et déclassements ») et se ferme au titre de rang
    supérieur suivant, ou au titre de même rang « Classements » / « Reclassement »."""
    codes, level = set(), None
    for b in blocks:
        if b["type"] == "titre":
            t, n = b.get("texte") or "", b.get("niveau") or 9
            if DECLASS_OPEN.search(t) and not re.search(r"\bCLASSEMENTS?\s+ET\b", t, re.I):
                level = n if level is None else min(level, n)
                continue
            if level is not None and (n < level or (n == level and DECLASS_PEER.search(t))):
                level = None
            continue
        if level is not None:
            codes |= cited_codes([b])
    return codes


def _short(v, n=80):
    s = v if isinstance(v, str) else repr(v)
    return s if len(s) <= n else s[:n - 1] + "…"


def rapprochement_editions(entry, records, blocks, fiches_voisines, champs, known=()):
    """(contrôle, détails). `fiches_voisines` : {"edition-precedente" | "edition-suivante":
    {"id", "millesime", "fiches": {numéro: fiche}}}."""
    prec, suiv = fiches_voisines.get("edition-precedente"), fiches_voisines.get("edition-suivante")
    if not champs or not records:
        return {"nom": NOM, "resultat": "non-lance", "detail": "pas de fiches à rapprocher"}, {}
    if not prec or not suiv:
        return {"nom": NOM, "resultat": "non-lance",
                "detail": "il faut les deux éditions voisines construites (édition au bout de la collection)"}, {}
    mill = entry.get("millesime")
    fp, fs = prec["fiches"], suiv["fiches"]
    nums = {r["numero"] for r in records if r.get("numero")}
    cited = cited_codes(blocks)
    declassees = declassed_codes(blocks)
    ok = {(k.get("numero"), k.get("champ")) for k in known if k.get("controle") == NOM}

    absentes = []
    manque = set(fp) & set(fs) - nums
    declassees = sorted(manque & declassees)
    for n in sorted(manque - set(declassees)):
        if n in cited:
            absentes.append({"numero": n, "champ": "fiche", "reconnu": (n, "fiche") in ok})
    non_citees = sorted(n for n in manque if n not in cited)

    compared, isoles = 0, []
    for r in records:
        n = r.get("numero")
        if n not in fp or n not in fs:
            continue
        compared += 1
        for nom, fn in champs.items():
            a, c = fn(fp[n], prec.get("millesime")), fn(fs[n], suiv.get("millesime"))
            if a is None or a != c:
                continue
            b = fn(r, mill)
            if b != a:
                isoles.append({"numero": n, "champ": nom, "ici": b, "voisines": a, "reconnu": (n, nom) in ok})

    open_abs = [e for e in absentes if not e["reconnu"]]
    open_iso = [e for e in isoles if not e["reconnu"]]
    n_known = len(absentes) + len(isoles) - len(open_abs) - len(open_iso)
    par_champ = {}
    for e in open_iso:
        par_champ[e["champ"]] = par_champ.get(e["champ"], 0) + 1
    parts = [f"{compared} fiche(s) comparée(s) à {prec['id']} et {suiv['id']}"]
    parts.append(f"{len(open_abs)} fiche(s) absente(s) dont le document cite le numéro"
                 + (" : " + ", ".join(e["numero"] for e in open_abs[:10]) + (" …" if len(open_abs) > 10 else "")
                    if open_abs else ""))
    parts.append(f"{len(open_iso)} champ(s) isolé(s)"
                 + (" (" + ", ".join(f"{k} {v}" for k, v in sorted(par_champ.items())) + ") : "
                    + ", ".join(f"{e['numero']} {e['champ']} « {_short(e['ici'], 40)} »" for e in open_iso[:6])
                    if open_iso else ""))
    if n_known:
        parts.append(f"{n_known} écart(s) reconnu(s)")
    if declassees:
        parts.append(f"{len(declassees)} fiche(s) des deux voisines déclassée(s) dans ce document (pour information)")
    if non_citees:
        parts.append(f"{len(non_citees)} fiche(s) des deux voisines absente(s) et non citée(s) (pour information)")
    check = {"nom": NOM, "resultat": "ok" if not open_abs and not open_iso else "avertissement",
             "detail": " ; ".join(parts)}
    details = {"precedente": prec["id"], "suivante": suiv["id"], "comparees": compared,
               "fiches_absentes": absentes, "absentes_non_citees": non_citees,
               "declassees": declassees,
               "champs_isoles": [dict(e, ici=_short(e["ici"], 300), voisines=_short(e["voisines"], 300))
                                 for e in isoles]}
    return check, details


def mesure(details):
    """(défauts non reconnus, fiches comparées) pour l'admission."""
    if not details:
        return None
    d = sum(1 for e in details["fiches_absentes"] + details["champs_isoles"] if not e["reconnu"])
    return d, details["comparees"]
