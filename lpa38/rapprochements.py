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

Ce qu'on fait d'un écart dépend de sa cause (docs/format.md, sections 10 et 11) :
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

Ce contrôle et `continuite-collection` forment la passe de collection (`passe`), lancée après les
constructions : la construction d'un document ne lit jamais les autres. Une édition au bout de la
collection (une seule voisine) n'est pas contrôlée : on ne saurait pas laquelle des deux se trompe.
"""

import json
import os
import re

from . import admission, collection, controles, signalements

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
        return {"nom": NOM, "resultat": "non-lance",
                "detail": "pas de fiches à rapprocher" if not records else "aucun champ suivi d'une édition à l'autre"}, {}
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


ENTRE_EDITIONS = ("continuite-collection", NOM, "admission")


def passe(entries, root, load):
    """Passe de collection : les contrôles entre éditions, après les constructions.

    `entries` : les entrées du catalogue d'une collection ; `load(entry)` : (blocs, enregistrements)
    lus dans `corpus/`. Les voisines d'une édition : même collection, millésimes adjacents ; une
    édition sans fiche lue ne sert pas de repère, on passe à la suivante. Écrit dans chaque édition
    construite les contrôles `continuite-collection` et `rapprochement-editions`, les liens vers les
    éditions précédente et suivante, et le statut (`document.json`, `controles.json`, `texte.md`).
    Rend {doc-id: (statut avant, statut après)}.
    """
    eds = []
    for e in sorted(entries, key=lambda e: e.get("millesime") or 0):
        out = os.path.join(root, "corpus", e["collection"], e["id"])
        if not os.path.exists(os.path.join(out, "document.json")):
            continue
        rp = os.path.join(out, "enregistrements.jsonl")
        recs = [json.loads(l) for l in open(rp) if l.strip()] if os.path.exists(rp) else []
        eds.append((e, out, recs, {r["numero"]: r for r in recs if r.get("numero")}))
    res = {}
    for k, (e, out, recs, fiches) in enumerate(eds):
        prec = next((x for x in reversed(eds[:k]) if x[3]), None)
        suiv = next((x for x in eds[k + 1:] if x[3]), None)
        blocks = load(e)[0] if recs else []
        reconnus = [s for s in signalements.load(e["id"], root) if s.get("controle")]
        voisins = {x[0]["id"]: set(x[3]) for x in (prec, suiv) if x}
        champs = getattr(collection.get(e.get("parseur")), "CHAMPS_STABLES", None)
        if champs is None and (recs or voisins):
            # Une collection sans champ stable ne suit pas ses enregistrements d'une édition à
            # l'autre : l'« article 2 » d'un PLF n'est pas celui du suivant. Ni leur nombre : une
            # édition dont tout se lit dans les tableaux (VM tome I avant 2023) n'en a pas.
            cont_check, cont = {"nom": "continuite-collection", "resultat": "non-lance",
                                "detail": "numéros propres à chaque édition, qui ne suivent pas une entité"}, {}
        else:
            cont_check, cont = controles.continuite_collection(recs, blocks, voisins, prec and prec[0]["id"])
        fv = {t: {"id": x[0]["id"], "millesime": x[0].get("millesime"), "fiches": x[3]}
              for t, x in (("edition-precedente", prec), ("edition-suivante", suiv)) if x}
        rap_check, rap = rapprochement_editions(e, recs, blocks, fv, champs, reconnus)

        with open(os.path.join(out, "document.json")) as f:
            meta = json.load(f)
        avant = meta["verification"]["statut"]
        checks = [c for c in meta["verification"]["controles"] if c["nom"] not in ENTRE_EDITIONS]
        mesures = {c["nom"]: (c["mesure"]["defauts"], c["mesure"]["base"]) for c in checks if c.get("mesure")}
        mesures["continuite-collection"] = (1, 0) if cont.get("trop_peu") else \
            (len(cont.get("zero_de_tete", [])) + len(cont.get("longueur_anormale", [])), len(recs))
        mesures[NOM] = mesure(rap)
        i = next((i + 1 for i, c in enumerate(checks) if c["nom"] == "totaux-tableaux"), len(checks))
        checks[i:i] = [cont_check, rap_check]
        statut, acc = admission.statut(checks, mesures)
        meta["verification"] = {"statut": statut, "controles": checks + ([acc] if acc else [])}
        meta["liens"] = [{"type": t, "cible": eds[j][0]["id"]}
                         for t, j in (("edition-precedente", k - 1), ("edition-suivante", k + 1)) if 0 <= j < len(eds)]
        with open(os.path.join(out, "document.json"), "w") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        with open(os.path.join(out, "controles.json")) as f:
            ctl = json.load(f)
        ctl.update(continuite=cont, rapprochements=rap)
        with open(os.path.join(out, "controles.json"), "w") as f:
            json.dump(ctl, f, ensure_ascii=False, indent=1)
        md = os.path.join(out, "texte.md")
        with open(md) as f:
            text = f.read()
        with open(md, "w") as f:
            f.write(re.sub(r"^statut: .*$", "statut: " + json.dumps(statut), text, count=1, flags=re.M))
        res[e["id"]] = (avant, statut)
    return res
