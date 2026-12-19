"""Vue Markdown d'un document, générée depuis ses blocs."""

import json
import os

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
    for b in bounds:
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
    if reg := t.get("registre"):
        parts.append(f"aperçu : {len(t.get('lignes') or [])} rangées sur {reg['rangees']} ; toutes dans "
                     f"{reg['fichier']}")
    if len(pages) > 1:
        parts.append(f"tableau sur les pages {pages[0]} à {pages[-1]}")
        starts = [f"page {s['page']} à partir de la ligne {s['ligne'] + 1}" for s in (suite or []) if "ligne" in s]
        if starts:
            parts.append(", ".join(starts))
    return " · ".join(parts)


def entetes_affiches(t):
    """L'en-tête d'une colonne tel qu'on l'affiche : `colonnes`, sauf quand une cellule d'en-tête fusionnée
    au-dessus (« Prévision LFI » sur « Titre 2 », « Autres titres », « Total ») n'y figure que sur la
    1re colonne. On écrit alors le chemin entier (`colonnes_chemins`), si les morceaux de `colonnes` y sont
    dans l'ordre : une correction portée par `colonnes` reste. Une colonne sans en-tête à elle reste vide,
    sans répéter le libellé d'une voisine."""
    head, rangs, chemins = t.get("colonnes") or [], t.get("en_tetes") or [], t.get("colonnes_chemins") or []
    if len(rangs) < 2:
        return head
    out = list(head)
    for j, col in enumerate(head):
        chemin = chemins[j] if j < len(chemins) else []
        morceaux = [" ".join(r[j].split()) for r in rangs if j < len(r) and (r[j] or "").strip()]
        if not morceaux or " ".join(morceaux) != " ".join(col.split()) or len(chemin) <= len(morceaux):
            continue
        reste = iter(chemin)
        if all(m in reste for m in morceaux):
            out[j] = " ".join(chemin)
    return out


def lignes_affichees(t):
    """Les rangées telles qu'on les affiche. Dans un tableau de RAP lu sur deux lignes (`rap-deux-lignes`),
    la 2e rangée de chaque action, sans libellé dans le PDF (« Prévision LFI » et « Consommation » sont
    dans l'en-tête), reçoit « Consommation » dans sa dernière colonne de libellé."""
    rows, fam = t["lignes"], t.get("famille") or {}
    if fam.get("lecture") != "rap-deux-lignes" or not fam.get("colonnes"):
        return rows
    k = min(j for j, _ in fam["colonnes"])
    if k < 1:
        return rows
    rows = list(rows)
    for i, r in fam.get("rangees") or ():
        if r.get("phase") == "execute" and i < len(rows) and not any((c or "").strip() for c in rows[i][:k]):
            rows[i] = list(rows[i])
            rows[i][k - 1] = "Consommation"
    return rows


def _table(t, pages, suite=None, label=None):
    from .parseur.tableaux import is_group_row
    head = entetes_affiches(t)
    rows = lignes_affichees(t)
    width = max([len(head)] + [len(r) for r in rows]) if (head or rows) else 0
    if not width:
        return ""
    num = numeric_columns(t)
    head = list(head) + [""] * (width - len(head))
    out = []
    cap = " · ".join(x for x in (label, table_caption(t, pages, suite)) if x)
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


def _md_text(b):
    return apply_marks(b.get("texte", ""), b.get("marques"), MD)


def _ecart(a, z, width=30):
    """Le passage autour du premier écart entre deux textes (pour une cellule longue), sans « -- »."""
    if len(a) > 2 * width + 10 or len(z) > 2 * width + 10:
        k = next((i for i, (x, y) in enumerate(zip(a, z)) if x != y), min(len(a), len(z)))
        cut = lambda t: ("…" if k > width else "") + t[max(0, k - width):k + width] + ("…" if len(t) > k + width else "")
        a, z = cut(a), cut(z)
    return a.replace("--", "‑‑"), z.replace("--", "‑‑")


def frontmatter(meta):
    """En-tête YAML de `texte.md`, construit depuis `document.json`."""
    fm = {
        "id": meta["id"],
        "titre": meta["titre"],
        "sous_titre": meta.get("sous_titre"),
        "emetteur": meta["emetteur"],
        "millesime": meta.get("millesime"),
        "source": meta["provenance"].get("url_pdf") or meta["provenance"].get("url_source"),
        "sha256": meta["provenance"]["sha256"],
        "statut": meta["verification"]["statut"],
    }
    return "\n".join(["---"] + [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in fm.items()] + ["---"])


def update_frontmatter(text, meta):
    """Remplace l'en-tête YAML d'un `texte.md` déjà écrit à partir de `meta`."""
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return frontmatter(meta) + text[end + 4:]
    return frontmatter(meta) + "\n\n" + text


def attacher_avertissements_vues(vues, blocks, par_tableau, par_page):
    """Rattache les avertissements localisés (`par_tableau: {tid: [msg]}`, `par_page: {page: msg}`)
    aux blocs de `vues['blocs']` (tableaux et sections englobantes)."""
    blocs_vues = vues.get("blocs") or {}
    # Pages couvertes par chaque bloc tableau et chaque section
    pages_tableau = {}
    pages_section = {}
    pile = []  # [(niveau, sid)]
    for b in blocks:
        if b["type"] in ("entete-page", "pied-page"):
            continue
        ps = [b["page"]] + [s["page"] for s in b.get("suite", [])]
        if b["type"] == "titre":
            niv = b["niveau"]
            while pile and pile[-1][0] >= niv:
                pile.pop()
            pile.append((niv, b["id"]))
            pages_section.setdefault(b["id"], set()).update(ps)
        if b["type"] == "tableau":
            pages_tableau[b["id"]] = ps
        for _, sid in pile:
            pages_section.setdefault(sid, set()).update(ps)

    for bid, info in blocs_vues.items():
        avs = []
        if bid in pages_tableau:
            avs.extend(par_tableau.get(bid, ()))
            for p in sorted(set(pages_tableau[bid])):
                if p in par_page:
                    avs.append(par_page[p])
        else:
            debut, fin = info["octets"]
            for tid, msgs in par_tableau.items():
                tinfo = blocs_vues.get(tid)
                if tinfo and tinfo["octets"][0] >= debut and tinfo["octets"][1] <= fin:
                    avs.extend(msgs)
            for p in sorted(pages_section.get(bid, ())):
                if p in par_page:
                    avs.append(par_page[p])
        avs = list(dict.fromkeys(avs))
        if avs:
            info["avertissements"] = avs
        else:
            info.pop("avertissements", None)


def reecrire_entete(out, meta, avertissements=None):
    """Réécrit l'en-tête YAML de `out/texte.md` à partir de `meta`, décale d'autant les octets de `plan.json`,
    `texte.octets.json` et `texte.vues.json`, et met à jour les avertissements localisés de `texte.vues.json`."""
    md_path, plan_path = os.path.join(out, "texte.md"), os.path.join(out, "plan.json")
    with open(md_path) as f:
        avant = f.read()
    md = update_frontmatter(avant, meta)
    with open(md_path, "w") as f:
        f.write(md)
    with open(plan_path) as f:
        plan = json.load(f)
    taille = len(md.encode("utf-8"))
    decalage = taille - len(avant.encode("utf-8"))
    plan["octets_md"] = taille
    for s in plan["sections"]:
        s["octets"] = [s["octets"][0] + decalage, s["octets"][1] + decalage]
    with open(plan_path, "w") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    octets_path = os.path.join(out, "texte.octets.json")
    if os.path.exists(octets_path):
        with open(octets_path) as f:
            octets = json.load(f)
        with open(octets_path, "w") as f:
            json.dump({k: [a + decalage, b + decalage] for k, (a, b) in octets.items()}, f, separators=(",", ":"))
    vues_path = os.path.join(out, "texte.vues.json")
    if os.path.exists(vues_path):
        with open(vues_path) as f:
            vues = json.load(f)
        vues.pop("statut", None)
        if decalage:
            for b in (vues.get("blocs") or {}).values():
                b["octets"] = [b["octets"][0] + decalage, b["octets"][1] + decalage]
                if "chapeau" in b:
                    b["chapeau"] = [b["chapeau"][0] + decalage, b["chapeau"][1] + decalage]
        if avertissements is not None:
            blocks, par_tableau, par_page = avertissements
            attacher_avertissements_vues(vues, blocks, par_tableau, par_page)
        with open(vues_path, "w") as f:
            json.dump(vues, f, ensure_ascii=False, separators=(",", ":"))


def render_markdown(meta, blocks, records=(), plages=None):
    """La vue Markdown d'un document. Si `plages` est un dict, il reçoit les octets `[debut, fin]` de chaque
    tableau dans le texte (sa légende et sa grille), qu'on sert par `texte/<id>.md`.

    Un tableau porte son identifiant dans sa légende : il mène à sa ligne de `tableaux.jsonl`. Les
    chiffrages des fiches n'en ont pas, leurs valeurs sont dans les enregistrements. Un bloc corrigé
    est suivi d'un commentaire par correction : ce que le PDF imprime, ce qu'on lit.
    """
    chiffrages = {r["sources"]["chiffrages"].split("#", 1)[1] for r in records if r["sources"].get("chiffrages")}
    out = [frontmatter(meta), ""]
    pos = len(("\n".join(out) + "\n").encode("utf-8"))
    sections = []
    page = None
    for b in blocks:
        if b["type"] in ("entete-page", "pied-page"):
            continue
        if b["page"] != page:
            page = b["page"]
            chunk = f"<!-- page {page} -->\n"
            out.append(chunk)
            pos += len((chunk + "\n").encode("utf-8"))
        bid = b["id"]
        t = b["type"]
        if t == "titre":
            sections.append({"id": bid, "page": b["page"], "niveau": b["niveau"], "titre": b["texte"], "octets": [pos, 0]})
            lines = [f"{'#' * min(6, b['niveau'] + 1)} {b['texte']}"]
        elif t == "liste":
            lines = [f"- {_md_text(b)}"]
        elif t == "note":
            lines = [f"> {_md_text(b)}"]
        elif t == "sommaire":
            lines = [f"{'  ' * (e['niveau'] - 1)}- {e['texte']} — p. {e['page']}" for e in b["entrees"]]
        elif t == "tableau":
            pages = [b["page"]] + [x["page"] for x in b.get("suite", [])]
            label = None if bid in chiffrages else f"Tableau {bid}"
            lines = [_table(b["tableau"], pages, b.get("suite"), label)]
        elif t == "champs":
            lines = [f"- **{c['libelle']}** : {c['valeur']}" for c in b["champs"]]
        else:
            lines = [_md_text(b)]
        for c in b.get("corrections", []):
            # chaque écart avec le PDF reste lisible : la page est donnée par le commentaire « page » au-dessus
            if c.get("avant") is None:
                motif = f" ({c['motif']})" if c.get("motif") else ""
                lines.append(f"<!-- corrigé ({c.get('nature')}) {c.get('champ')} : {c.get('apres')}{motif} -->")
            else:
                a, z = _ecart(str(c.get("avant")), str(c.get("apres")))
                lines.append(f"<!-- corrigé ({c.get('nature')}) {c.get('champ')} : le PDF imprime « {a} », on lit « {z} » -->")
        chunk = "\n".join(lines) + "\n"
        out.append(chunk)
        if t == "tableau" and plages is not None:
            plages[bid] = [pos, pos + len(chunk.encode("utf-8"))]
        pos += len((chunk + "\n").encode("utf-8"))
    md = "\n".join(out) + "\n"
    total = len(md.encode("utf-8"))
    for i, s in enumerate(sections):
        end = total
        for nxt in sections[i + 1:]:
            if nxt["niveau"] <= s["niveau"]:
                end = nxt["octets"][0]
                break
        s["octets"][1] = end
    return md, sections
