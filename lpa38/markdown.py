"""Vue Markdown d'un document, générée depuis ses blocs."""

import json

# Italique en « _ » : un « * » collé à un « ** » donne « *** », que les lecteurs Markdown comprennent mal.
MD = {"gras": ("**", "**"), "italique": ("_", "_"), "exposant": ("<sup>", "</sup>")}


def apply_marks(text, marks, wrap, escape=lambda s: s, link=None):
    """Applique des marques (debut, fin) à un texte. `wrap[type]` donne (ouverture, fermeture).

    Les marques se chevauchent rarement ; on les ouvre et ferme dans l'ordre pour rester bien imbriqué.
    `link(mark)` peut renvoyer (ouverture, fermeture) supplémentaires, par exemple un lien vers une note.
    """
    if not marks:
        return escape(text)
    events = {}
    for m in marks:
        o, c = wrap[m["type"]]
        if link:
            extra = link(m)
            if extra:
                o, c = o + extra[0], extra[1] + c
        events.setdefault(m["debut"], []).append(("open", m["fin"], o, c))
    out, stack = [], []
    pos = 0
    bounds = sorted(set([0, len(text)] + [m["debut"] for m in marks] + [m["fin"] for m in marks]))
    for i, b in enumerate(bounds):
        if b > pos:
            out.append(escape(text[pos:b]))
            pos = b
        # fermer ce qui finit ici
        while stack and stack[-1][0] <= b:
            out.append(stack.pop()[1])
        for _, fin, o, c in sorted(events.get(b, []), key=lambda e: -e[1]):
            # une marque qui dépasse celle qui l'englobe est coupée à sa limite
            fin = min(fin, stack[-1][0]) if stack else fin
            out.append(o)
            stack.append((fin, c))
    while stack:
        out.append(stack.pop()[1])
    return "".join(out)


def _cell(c):
    return (c or "").replace("|", "\\|")


def numeric_columns(t):
    """Colonnes dont la plupart des cellules remplies sont des valeurs : alignées à droite."""
    from .parseur.tableaux import is_group_row, is_value
    rows = [r for r in t["lignes"] if not is_group_row(r)]
    width = max([len(t.get("colonnes") or [])] + [len(r) for r in rows] or [0])
    out = set()
    for i in range(width):
        cells = [r[i] for r in rows if i < len(r) and r[i]]
        if cells and sum(1 for c in cells if is_value(c)) / len(cells) >= 0.6:
            out.add(i)
    return out


def table_caption(t, pages, suite=None):
    parts = [p for p in (t.get("titre"), t.get("unite_brut")) if p]
    if len(pages) > 1:
        parts.append(f"tableau sur les pages {pages[0]} à {pages[-1]}")
        starts = [f"page {s['page']} à partir de la ligne {s['ligne'] + 1}" for s in (suite or []) if "ligne" in s]
        if starts:
            parts.append(", ".join(starts))
    return " · ".join(parts)


def _table(t, pages, suite=None):
    from .parseur.tableaux import is_group_row
    head = t.get("colonnes") or []
    rows = t["lignes"]
    width = max([len(head)] + [len(r) for r in rows]) if (head or rows) else 0
    if not width:
        return ""
    num = numeric_columns(t)
    head = list(head) + [""] * (width - len(head))
    out = []
    cap = table_caption(t, pages, suite)
    if cap:
        out.append(f"_{cap}_\n")
    out.append("| " + " | ".join(_cell(c) for c in head) + " |")
    out.append("|" + "".join(" ---: |" if i in num else " --- |" for i in range(width)))
    for r in rows:
        if is_group_row(r):
            out.append(f"| **{_cell(r[0])}** |" + " |" * (width - 1))
            continue
        r = list(r) + [""] * (width - len(r))
        out.append("| " + " | ".join(_cell(c) for c in r) + " |")
    for n in t.get("notes", []):
        out.append("")
        out.append(_cell(n).replace("*", "\\*", 1) if n.startswith("*") else n)
    return "\n".join(out)


def _note_link(m):
    # un appel de note renvoie à sa note, même si elle est imprimée plusieurs pages plus loin
    return ("[", f"](#{m['note']})") if m.get("note") else None


def _md_text(b):
    return apply_marks(b.get("texte", ""), b.get("marques"), MD, link=_note_link)


def render_markdown(meta, blocks):
    fm = {
        "id": meta["id"],
        "titre": meta["titre"],
        "sous_titre": meta.get("sous_titre"),
        "emetteur": meta["emetteur"],
        "millesime": meta.get("millesime"),
        "source": meta["provenance"].get("url_pdf"),
        "sha256": meta["provenance"]["sha256"],
        "statut": meta["verification"]["statut"],
    }
    out = ["---"] + [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in fm.items()] + ["---", ""]
    page = None
    for b in blocks:
        if b["type"] in ("entete-page", "pied-page"):
            continue
        if b["page"] != page:
            page = b["page"]
            out.append(f"<!-- page {page} -->\n")
        bid = b["id"]
        t = b["type"]
        if t == "titre":
            out.append(f"{'#' * min(6, b['niveau'] + 1)} {b['texte']} {{#{bid}}}\n")
        elif t == "liste":
            out.append(f"- {_md_text(b)} {{#{bid}}}\n")
        elif t == "note":
            out.append(f"> {_md_text(b)} {{#{bid}}}\n")
        elif t == "sommaire":
            for e in b["entrees"]:
                out.append(f"{'  ' * (e['niveau'] - 1)}- [{e['texte']}](#{e['cible']}) — p. {e['page']}")
            out.append(f"{{#{bid}}}\n")
        elif t == "tableau":
            pages = [b["page"]] + [x["page"] for x in b.get("suite", [])]
            out.append(_table(b["tableau"], pages, b.get("suite")))
            out.append(f"{{#{bid}}}\n")
        elif t == "champs":
            for c in b["champs"]:
                out.append(f"- **{c['libelle']}** : {c['valeur']}")
            out.append(f"{{#{bid}}}\n")
        else:
            out.append(f"{_md_text(b)} {{#{bid}}}\n")
    return "\n".join(out) + "\n"
