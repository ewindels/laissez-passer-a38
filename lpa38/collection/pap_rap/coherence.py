"""Contrôle `coherence-credits` : les identités que tiennent les crédits lus par le schéma `credits-par-action`.

Chaque identité est déterministe et désigne la cellule en cause (issue #71) :
- `titres=total` : sur une rangée de la présentation par action et titre, la somme des titres donne le total
  (même référence). Une note « Consommations sur le titre N : x » sous le tableau compte comme un titre non
  imprimé ;
- `T2+horsT2=total` : de même dans la justification au premier euro ;
- `lfi<=lfi-yc-fdc` : sur une rangée, le total voté hors fonds de concours ne dépasse pas celui qui les inclut ;
- `T2:AE=CP` : sur le titre 2, AE et CP sont égaux, par entité, phase et référence ;
- `deux-lectures` : le même total (entité, référence, AE ou CP, exercice) lu par deux formes du schéma
  (récapitulatif, présentation par action et titre, premier euro…) concorde.

Une tolérance d'un demi-grain par terme (le grain : la puissance de 10 qui divise le nombre, au plus 10⁶),
plus 1 €, absorbe les arrondis imprimés. Le contrôle n'est pas bloquant (`admission.NON_BLOQUANTS`).
"""

import re
from collections import defaultdict
from itertools import combinations

from ... import schemas, sortie, structure

NOM = "coherence-credits"
NOTE_TITRE = re.compile(r"(?i)^consommations sur le titre \d+\s*:\s*(-?\d[\d  ]*)$")
# paires de formes qui impriment le même total ; une même forme lue dans deux tableaux peut être une double
# restitution imprimée (après ventilation, puis comptable brute) : elle n'est pas comparée
PAIRES = {("programme-et-action", "action-et-titre"), ("programme-et-action", "premier-euro"),
          ("action-et-titre", "premier-euro"), ("programme-et-action", "programme-et-titre"),
          ("programme-et-action", "total-mission"), ("programme-et-titre", "action-et-titre"),
          ("par-action", "action-et-titre"), ("par-action", "programme-et-action")}


def _grain(x):
    x, g = abs(round(x)), 1
    while x and g < 1e6 and x % (g * 10) == 0:
        g *= 10
    return g


def _proche(a, b, n=1):
    return abs(a - b) <= 0.5 * max(_grain(a), _grain(b)) * n + 1


def _n(x):
    return f"{x:,.0f}".replace(",", " ")


def _cellules(blocks):
    """Les montants en € des cellules de la famille : (tableau, rangée, colonne, forme, dimensions, montant)."""
    for b in blocks:
        t = b["tableau"] if b["type"] == "tableau" else {}
        if (t.get("famille") or {}).get("nom") != "credits-par-action":
            continue
        idx = schemas.index(t["famille"])
        for o in structure.observations(t):
            ligne = o.get("valeur") is not None and sortie.ligne_famille(t, idx, o, "€")
            if ligne and ligne["unite"] == "€":
                yield ligne


def coherence_credits(blocks, known=()):
    """(contrôle, détails, mesure) de `coherence-credits` ; `known` : les signalements qui portent `controle`."""
    notes, dernier = defaultdict(list), None
    for b in blocks:
        if b["type"] == "tableau":
            dernier = b["id"]
        elif dernier and (m := NOTE_TITRE.match(" ".join(b.get("texte", "").split()))):
            notes[dernier].append(float(re.sub(r"\s", "", m.group(1))))
    rangees, t2, totaux = defaultdict(dict), defaultdict(dict), defaultdict(lambda: defaultdict(list))
    for c in _cellules(blocks):
        cel, ent = (c["tableau"], c["rangee"], c["colonne"], c["montant"]), \
            c.get("sous_action") or c.get("action") or c.get("programme") or c["niveau"]
        if c["forme"] in ("action-et-titre", "premier-euro"):
            rangees[(c["forme"], c["tableau"], c["rangee"], c["grandeur"], c.get("exercice"), c["phase"])][
                (c["titre"], c["reference"])] = cel
            if c["titre"] == "T2":
                t2[(c["tableau"], ent, c["phase"], c["reference"], c.get("exercice"))][c["grandeur"]] = cel
        if c.get("titre") == "total":
            ref = "lfi-yc-fdc" if c["reference"] == "prevision-rap" else c["reference"]
            totaux[(c["niveau"], ent, ref, c["grandeur"], c.get("exercice"))][c["forme"]].append(cel)
    cas, n = [], 0

    def note(identite, ok, a, b, quoi=""):
        nonlocal n
        n += 1
        if not ok:
            cas.append({"id": a[0], "rangee": a[1], "colonne": a[2], "identite": identite, "valeur": a[3],
                        "attendu": b[3], "autre": list(b[:3]),
                        "extrait": f"{identite} · col. {a[2]} : {_n(a[3])} {quoi}≠ {_n(b[3])}"
                                   + (f" ({b[0]} r{b[1]} c{b[2]})" if b[:2] != a[:2] else "")})

    for (forme, *_), cells in rangees.items():
        base = next((r for r in ("lfi", "execution", "plf") if ("total", r) in cells), None)
        parts = [v for (ti, r), v in cells.items() if r == base and ti != "total"]
        if parts and (forme == "action-et-titre" or {("T2", base), ("hors-T2", base)} <= cells.keys()):
            tot, s = cells[("total", base)], sum(p[3] for p in parts)
            ok = _proche(s, tot[3], len(parts)) or any(_proche(tot[3] - s, x, len(parts)) for x in notes[tot[0]])
            note("titres=total" if forme == "action-et-titre" else "T2+horsT2=total", ok,
                 tot, (*parts[0][:3], s), "imprimé ")
        if {("total", "lfi"), ("total", "lfi-yc-fdc")} <= cells.keys():
            a, b = cells[("total", "lfi")], cells[("total", "lfi-yc-fdc")]
            note("lfi<=lfi-yc-fdc", a[3] <= b[3] + 0.5 * max(_grain(a[3]), _grain(b[3])) + 1, a, b, "> ")
    for g in t2.values():
        if "ae" in g and "cp" in g:
            note("T2:AE=CP", _proche(g["ae"][3], g["cp"][3]), g["cp"], g["ae"])
    for fs in totaux.values():
        for a, b in combinations(sorted(fs), 2):
            if (a, b) in PAIRES or (b, a) in PAIRES:
                note("deux-lectures", any(_proche(x[3], y[3]) for x in fs[a] for y in fs[b]), fs[b][0], fs[a][0])
    ok_tabs = {k.get("tableau") for k in known if k.get("controle") == NOM}
    for c in cas:
        c["reconnu"] = c["id"] in ok_tabs
    ouverts = [c for c in cas if not c["reconnu"]]
    parts = [f"{n - len(cas)}/{n} identité(s) tenue(s)"]
    if ouverts:
        par = defaultdict(int)
        for c in ouverts:
            par[c["identite"]] += 1
        parts.append("cassées : " + ", ".join(f"{k} {v}" for k, v in sorted(par.items()))
                     + f" ({', '.join(sorted({c['id'] for c in ouverts})[:10])})")
    if len(cas) > len(ouverts):
        parts.append(f"{len(cas) - len(ouverts)} écart(s) reconnu(s)")
    check = {"nom": NOM, "resultat": "avertissement" if ouverts else "ok", "detail": " ; ".join(parts)}
    return check, cas, (len(ouverts), max(n, 1))
