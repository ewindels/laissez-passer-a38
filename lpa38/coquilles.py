"""Repérer les coquilles de forme de la source, et proposer leurs corrections.

    python -m lpa38 coquilles <doc-id> [--ecrire]

Ce que l'outil cherche (des écarts de forme, jamais le fond) :
- `millier` : un nombre sans espace de millier (« 1289 ») dans une colonne de nombres qui en a
  ailleurs (« 41 762 ») ;
- `zero-de-tete` : un code de cinq chiffres (« 40101 ») qui n'existe que précédé d'un zéro
  (« 040101 ») dans les fiches du document ou des éditions voisines ;
- `virgule` : une virgule collée entre deux mots (« alinéa,156 bis ») ;
- `numero` : « n°2023 » pour « n° 2023 » ;
- `point` : un point collé à la phrase suivante (« ».Toute »).

Sans `--ecrire`, l'outil liste ses propositions. Avec `--ecrire`, il les ajoute à
`corrections/<doc-id>.jsonl`, de nature `coquille-source`, avec un motif type : la correction reste
visible, jamais silencieuse. Les propositions déjà enregistrées sont ignorées. Relis la liste
avant d'écrire : un faux positif se retire ensuite de corrections/ à la main.

Une cellule est désignée par sa rangée (`lignes[0=Total][2]`) quand une colonne la désigne sans
ambiguïté, pour que la correction survive à un changement du nombre de rangées.
"""

import collections
import datetime
import json
import re

from . import controles, corrections

SPACED = re.compile(r"^[-−–+]?\d{1,3}(?:[   ]\d{3})+(?:,\d+)?$")
BARE = re.compile(r"^([-−–+]?)(\d{4,})(,\d+)?$")
YEAR = re.compile(r"^(19|20)\d\d$")
AMOUNT_HEADER = re.compile(r"(?i)r[ée]alisation|pr[ée]vision|chiffrage|co[uû]t")
TEXT_RULES = [
    ("virgule", re.compile(r"(?<=[a-zà-ÿ]{2}),(?=[0-9]|[A-Za-zÀ-ÿ]{2})"), ", ",
     "Espace absente après la virgule dans le PDF."),
    ("numero", re.compile(r"n°(?=\d)"), "n° ",
     "Espace absente après « n° » dans le PDF."),
    ("point", re.compile(r"(?<=[a-zà-ÿ»)])\.(?=[A-ZÀ-Ý][a-zà-ÿ])"), ". ",
     "Espace absente après le point dans le PDF."),
]
MOTIF_MILLIER = "Espace de millier absente dans le PDF, ajoutée pour la cohérence avec les autres cellules du tableau."
MOTIF_ZERO = ("Zéro de tête absent dans le PDF : les numéros de dépense fiscale ont six chiffres "
              "(« {attendu} » dans les fiches).")


def _group(digits):
    out = ""
    while len(digits) > 3:
        out = " " + digits[-3:] + out
        digits = digits[:-3]
    return digits + out


def _row_path(rows, i, j, skip=()):
    """`lignes[c=valeur][j]` si une colonne c (autre que j) désigne la rangée i sans ambiguïté."""
    r = rows[i]
    for c in range(len(r)):
        if c == j or c in skip or not r[c] or "]" in r[c] or len(r[c]) > 120:
            continue
        if sum(1 for x in rows if c < len(x) and x[c] == r[c]) == 1:
            return f"lignes[{c}={r[c]}][{j}]"
    return f"lignes[{i}][{j}]"


def _numeric_columns(rows, width, short=False, headers=()):
    """Colonnes où les cellules non vides sont surtout des nombres, et ne sont pas des années.

    `short` : un tableau de une ou deux rangées (l'impact budgétaire d'une fiche). Une colonne y est
    numérique si toutes ses cellules remplies sont des nombres ou « nc », « - », « ε ».
    """
    cols = []
    for j in range(width):
        cells = [r[j].strip() for r in rows if j < len(r) and r[j].strip()]
        nums = [c for c in cells if controles.value(c) is not None]
        amounts = j < len(headers) and bool(AMOUNT_HEADER.search(headers[j] or ""))
        if all(controles.CODE.match(c) for c in nums):
            continue  # une colonne de codes (« 230604 ») : pas des montants
        if short:
            if nums and all(controles.value(c) is not None or c in ("nc", "nd", "-", "ε") for c in cells) \
                    and (amounts or not all(YEAR.match(c) for c in nums)):
                cols.append(j)
            continue
        if len(cells) >= 3 and len(nums) >= 0.6 * len(cells) and not all(YEAR.match(c) for c in nums) \
                and not all(controles.CODE.match(c) for c in nums):
            cols.append(j)
    return cols


def find(blocks, records, voisins):
    props = []
    nums = {r["numero"] for r in records if r.get("numero")}
    known = set(nums).union(*voisins.values()) if voisins else set(nums)
    width6 = collections.Counter(len(n) for n in nums).most_common(1)[0][0] if nums else 6
    # le document écrit-il ses milliers avec une espace ? (pour les tableaux trop courts pour le dire)
    doc_spaced = sum(1 for b in blocks if b["type"] == "tableau"
                     for r in b["tableau"]["lignes"] for c in r if SPACED.match((c or "").strip()))
    for b in blocks:
        if b["type"] == "tableau":
            t = b["tableau"]
            rows = t["lignes"]
            width = max((len(r) for r in rows), default=0)
            short = len(rows) <= 2
            spaced = doc_spaced >= 20 if short else any(SPACED.match((c or "").strip()) for r in rows for c in r)
            numeric = _numeric_columns(rows, width, short, t["colonnes"]) if spaced else []
            for i, r in enumerate(rows):
                for j in numeric:
                    c = r[j].strip() if j < len(r) else ""
                    m = BARE.match(c)
                    if m:
                        amounts = j < len(t["colonnes"]) and AMOUNT_HEADER.search(t["colonnes"][j] or "")
                        if m.group(2) in known:
                            continue  # un numéro de fiche, pas un montant
                        if YEAR.match(m.group(2)) and not m.group(1) and not amounts:
                            continue  # « 2024 » seul : une année aussi bien qu'un montant, on ne tranche pas
                        new = m.group(1) + _group(m.group(2)) + (m.group(3) or "")
                        props.append({"type": "millier", "bloc": b["id"], "champ": _row_path(rows, i, j),
                                      "avant": r[j], "apres": new, "motif": MOTIF_MILLIER})
            for tid, i, j, code in controles.table_codes([b]):
                if code not in known and code.zfill(width6) in known:
                    props.append({"type": "zero-de-tete", "bloc": b["id"],
                                  "champ": _row_path(rows, i, j, skip=(j,)), "avant": rows[i][j],
                                  "apres": code.zfill(width6), "motif": MOTIF_ZERO.format(attendu=code.zfill(width6))})
            for i, r in enumerate(rows):
                for j, c in enumerate(r):
                    for kind, rx, repl, motif in TEXT_RULES:
                        if c and rx.search(c) and controles.value(c) is None:
                            props.append({"type": kind, "bloc": b["id"], "champ": _row_path(rows, i, j),
                                          "avant": c, "apres": rx.sub(repl, c), "motif": motif})
        elif isinstance(b.get("texte"), str) and b["type"] not in ("entete-page", "pied-page"):
            text = b["texte"]
            for kind, rx, repl, motif in TEXT_RULES:
                for m in rx.finditer(text):
                    # le plus court passage unique autour de la coquille
                    for k in range(3, 40):
                        a, z = max(0, m.start() - k), min(len(text), m.end() + k)
                        chunk = text[a:z]
                        if text.count(chunk) == 1:
                            break
                    else:
                        continue
                    # élargi aux mots entiers, pour que la correction se lise
                    while a > 0 and not text[a - 1].isspace():
                        a -= 1
                    while z < len(text) and not text[z].isspace():
                        z += 1
                    chunk = text[a:z]
                    fixed = chunk[:m.start() - a] + repl + chunk[m.end() - a:]
                    props.append({"type": kind, "bloc": b["id"], "champ": "texte", "chercher": chunk,
                                  "remplacer": fixed, "motif": motif})
    return props


def _already(existing, p):
    for c in existing:
        if c.get("bloc") != p["bloc"]:
            continue
        if "chercher" in p and c.get("chercher") == p["chercher"]:
            return True
        if "avant" in p and c.get("avant") == p["avant"] and c.get("apres") == p["apres"]:
            return True
    return False


def main(entry, root, blocks, records, voisins, write):
    props = find(blocks, records, voisins)
    existing = corrections.load(entry["id"], root)
    props = [p for p in props if not _already(existing, p)]
    by_type = collections.Counter(p["type"] for p in props)
    print(f"{entry['id']} : {len(props)} coquille(s) proposée(s) {dict(by_type)}")
    for p in props:
        if "chercher" in p:
            print(f"  [{p['type']}] {p['bloc']} texte : « {p['chercher']} » -> « {p['remplacer']} »")
        else:
            print(f"  [{p['type']}] {p['bloc']} {p['champ']} : « {p['avant']} » -> « {p['apres']} »")
    if write and props:
        today = datetime.date.today().isoformat()
        for p in props:
            c = {"bloc": p["bloc"], "champ": p["champ"]}
            if "chercher" in p:
                c.update(chercher=p["chercher"], remplacer=p["remplacer"])
            else:
                c.update(avant=p["avant"], apres=p["apres"])
            c.update(nature="coquille-source", motif=p["motif"], auteur="lpa38 coquilles", date=today)
            corrections.append(entry["id"], root, c)
        print(f"{len(props)} correction(s) ajoutée(s) à corrections/{entry['id']}.jsonl ; reconstruis le document.")
    elif props:
        print("Relis la liste, puis relance avec --ecrire pour les enregistrer.")
    return 0
