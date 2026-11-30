"""Repérer les coquilles de forme de la source, et les corriger à chaque construction.

Appelé par `build` (`appliquer`), juste avant les corrections à la main : c'est une règle du parseur
pour les erreurs de la source. Ce que l'outil cherche (des écarts de forme, jamais le fond) :
- `zero-de-tete` : un code de cinq chiffres (« 40101 ») qui n'existe que précédé d'un zéro
  (« 040101 ») dans les fiches du document ou des éditions voisines ;
- `virgule` : une virgule collée entre deux mots (« alinéa,156 bis ») ;
- `numero` : « n°2023 » pour « n° 2023 » ;
- `point` : un point collé à la phrase suivante (« ».Toute »).
- `oe` : un « œ » imprimé avec le glyphe d'un autre caractère (« d'ſuvres », « des ¿uvres ») : la
  police grasse de certaines éditions l'encode mal, et le PDF imprime bien ce glyphe. Seulement devant
  « u » et une lettre (œuvre, sœur, cœur, vœu, nœud).
- `epsilon` : un « ε » imprimé avec le glyphe « đ » (police symbole mal encodée, PLF 2006), seul
  entre deux séparateurs : une cellule de chiffrage, ou la légende « La lettre (ε) ».

Un nombre sans espace de millier (« 6589 ») n'est pas une coquille à corriger : la cellule garde le
texte imprimé, et sa valeur numérique est dans `valeurs` (tableaux) ou `valeur` (enregistrements).

Une coquille n'est corrigée que si le texte brut du PDF imprime bien le passage : c'est la preuve
qu'elle vient de la source, pas de l'extraction. La correction est notée dans le bloc, de nature
`coquille-source`, avec le nom de la règle (`regle`) : visible, jamais silencieuse. Rien n'est écrit
dans `corrections/`. Un faux positif s'écarte par un refus dans `corrections/<doc-id>.jsonl` :
`{"refuser": "point", "bloc": "p007-b09", "passage": "M.Dupont", "motif": "…"}`. `lpa38 coquilles`
relève les corrections de tout le corpus, les formes rares d'abord, pour repérer les cas suspects.

Une cellule est désignée par sa rangée (`lignes[0=Total][2]`) quand une colonne la désigne sans
ambiguïté, pour que la correction survive à un changement du nombre de rangées.
"""

import collections
import re

from . import controles, corrections

TEXT_RULES = [
    ("virgule", re.compile(r"(?<=[a-zà-ÿ]{2}),(?=[0-9]|[A-Za-zÀ-ÿ]{2})"), ", ",
     "Espace absente après la virgule dans le PDF."),
    ("numero", re.compile(r"n°(?=\d)"), "n° ",
     "Espace absente après « n° » dans le PDF."),
    ("point", re.compile(r"(?<=[a-zà-ÿ»)])\.(?=[A-ZÀ-Ý][a-zà-ÿ])"), ". ",
     "Espace absente après le point dans le PDF."),
    ("oe", re.compile(r"[ſ¿](?=u[a-zà-ÿ])"), "œ",
     "Le PDF imprime « ſ » ou « ¿ » à la place de « œ » (police mal encodée) ; "
     "les autres éditions impriment « œuvres », « sœurs »."),
    ("epsilon", re.compile(r"(?<![^\W\d_])đ(?![^\W\d_])"), "ε",
     "Le PDF dessine « ε » avec une police mal encodée (« đ » dans le texte brut) ; "
     "la légende définit « ε » (moins de 0,5 M€), et les éditions suivantes l'impriment."),
]
MOTIF_ZERO = ("Zéro de tête absent dans le PDF : les numéros de dépense fiscale ont six chiffres "
              "(« {attendu} » dans les fiches).")


def _row_path(rows, i, j, skip=()):
    """`lignes[c=valeur][j]` si une colonne c (autre que j) désigne la rangée i sans ambiguïté."""
    r = rows[i]
    for c in range(len(r)):
        if c == j or c in skip or not r[c] or "]" in r[c] or len(r[c]) > 120:
            continue
        if sum(1 for x in rows if c < len(x) and x[c] == r[c]) == 1:
            return f"lignes[{c}={r[c]}][{j}]"
    return f"lignes[{i}][{j}]"


def find(blocks, records, voisins):
    props = []
    nums = {r["numero"] for r in records if r.get("numero")}
    known = set(nums).union(*voisins.values()) if voisins else set(nums)
    width6 = collections.Counter(len(n) for n in nums).most_common(1)[0][0] if nums else 6
    for b in blocks:
        if b["type"] == "tableau":
            t = b["tableau"]
            rows = t["lignes"]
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
        elif b.get("champs"):
            # champs d'une fiche : la valeur entière, que la correction reporte sur l'enregistrement
            for i, c in enumerate(b["champs"]):
                v = c.get("valeur")
                for kind, rx, repl, motif in TEXT_RULES:
                    if isinstance(v, str) and rx.search(v) and controles.value(v) is None:
                        props.append({"type": kind, "bloc": b["id"], "champ": f"champs[{i}].valeur",
                                      "avant": v, "apres": rx.sub(repl, v), "motif": motif})
                        break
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


def _passage(p):
    """Le texte de la coquille, tel que l'outil le voit (sans espaces de début ou de fin)."""
    if "chercher" in p:
        return p["chercher"]
    return p["avant"]


def pdf_excerpt(pages_text, needle, width=60):
    """(page, passage) du texte brut du PDF où se trouve `needle`, sauts de ligne compris, ou None.

    La recherche tolère un saut de ligne ou une espace là où la sortie n'en a pas, et inversement :
    le passage montré dit ce que le PDF imprime vraiment.
    """
    toks = [t for t in re.split(r"\s+", needle.strip()) if t]
    if not toks:
        return None
    # dans un mot : un saut de ligne facultatif (pas dans un nombre) ; entre deux mots : des blancs facultatifs
    parts = [(r"" if t.isdigit() else r"\n?").join(re.escape(ch) for ch in t) for t in toks]
    body = r"\s*".join(parts)
    pre = r"(?<![\w])" if needle.strip()[0].isalnum() else ""
    post = r"(?![\w])" if needle.strip()[-1].isalnum() else ""
    rx = re.compile(pre + body + post)
    for pg, text in pages_text:
        m = rx.search(text)
        if m:
            a, z = max(0, m.start() - width), min(len(text), m.end() + width)
            show = lambda x: x.replace("\n", "⏎")
            return pg, show(text[a:m.start()]) + "【" + show(m.group(0)) + "】" + show(text[m.end():z])
    return None




def _needle(p):
    """Le passage à retrouver dans le PDF : pour une cellule longue, le voisinage de la coquille suffit."""
    needle = _passage(p)
    if len(needle) > 60 and "apres" in p:
        k = next((i for i, (x, y) in enumerate(zip(needle, p["apres"])) if x != y), 0)
        a, z = max(0, k - 25), min(len(needle), k + 25)
        while a > 0 and not needle[a - 1].isspace():
            a -= 1
        while z < len(needle) and not needle[z].isspace():
            z += 1
        needle = needle[a:z]
    return needle


def _refuse(r, p):
    """Un refus (`{"refuser": "point", "bloc": …, "champ"?: …, "passage"?: …}`) vise-t-il cette proposition ?"""
    if r["refuser"] not in (p["type"], "*") or r.get("bloc") != p["bloc"]:
        return False
    if r.get("champ") and r["champ"] != p["champ"]:
        return False
    return not r.get("passage") or r["passage"] in _passage(p)


def _key(p):
    return (p["bloc"], p["champ"], p["type"], _passage(p))


def appliquer(blocks, records, voisins, page_texts, refus=(), rederiver=None):
    """Applique les coquilles de la source, comme une règle du parseur, à chaque construction.

    Une proposition n'est appliquée que si le texte brut du PDF imprime bien le passage, et qu'aucun
    refus (`corrections/<doc-id>.jsonl`, clé `refuser`) ne la vise. Elle est notée dans le bloc, comme
    une correction à la main, avec le nom de la règle (`regle`) au lieu d'un numéro. Plusieurs coquilles
    dans le même champ se corrigent en plusieurs tours, jusqu'à ce qu'il n'y en ait plus.

    `page_texts` : {page: texte brut du PDF}. `rederiver` : la fonction du parseur de collection qui recalcule ce
    qu'un enregistrement tire d'un champ corrigé (`corrections.apply`). Rend (corrections appliquées,
    refus sans objet).
    """
    by_id = {b["id"]: b for b in blocks}
    done, seen, used = [], set(), set()
    for _ in range(6):
        todo = []
        for p in find(blocks, records, voisins):
            if _key(p) in seen:
                continue
            seen.add(_key(p))
            hit = next((i for i, r in enumerate(refus) if _refuse(r, p)), None)
            if hit is not None:
                used.add(hit)
                continue
            b = by_id.get(p["bloc"], {})
            pages = [b.get("page")] + [x["page"] for x in b.get("suite", [])]
            if not pdf_excerpt([(pg, page_texts.get(pg, "")) for pg in pages if pg], _needle(p)):
                continue
            c = {"bloc": p["bloc"], "champ": p["champ"], "regle": f"coquilles/{p['type']}",
                 "nature": "coquille-source", "motif": p["motif"]}
            c.update({"chercher": p["chercher"], "remplacer": p["remplacer"]} if "chercher" in p
                     else {"avant": p["avant"], "apres": p["apres"]})
            todo.append(c)
        if not todo:
            break
        for c, res in zip(todo, corrections.apply(todo, blocks, records, rederiver)):
            if res["etat"] == "appliquee":
                b = by_id[c["bloc"]]
                done.append({"bloc": c["bloc"], "page": b.get("page"), "champ": c["champ"], "regle": c["regle"],
                             "avant": c.get("chercher", c.get("avant")), "apres": c.get("remplacer", c.get("apres"))})
    stale = [r for i, r in enumerate(refus) if i not in used]
    return done, stale


def forme(c):
    """La forme d'une coquille corrigée : la classe des mots autour du signe (`Aa.Aa`, `a,9`…).

    Une forme rare dans tout le corpus est plus suspecte qu'une forme fréquente : c'est par elle que
    `lpa38 coquilles` trie le relevé.
    """
    a, z = c["avant"], c["apres"]
    k = next((i for i, (x, y) in enumerate(zip(a, z)) if x != y), min(len(a), len(z)))
    left = re.search(r"(\S*)$", a[:k]).group(1)
    right = re.match(r"(\S*)", a[k:]).group(1)

    def cls(w):
        return re.sub(r"[a-zà-ÿ]+", "a", re.sub(r"[A-ZÀ-Ý]+", "A", re.sub(r"\d+", "9", w)))
    return cls(left[-6:]) + cls(right[:6])
