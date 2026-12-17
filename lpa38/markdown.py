"""Vue Markdown d'un document, générée depuis ses blocs."""

import json
import os
import re

# Italique en « _ » : un « * » collé à un « ** » donne « *** », que les lecteurs Markdown comprennent mal.
MD = {"gras": ("**", "**"), "italique": ("_", "_"), "exposant": ("<sup>", "</sup>")}

# Seuil (en octets de Markdown) au-delà duquel `texte/<bloc-id>.md` renvoie une vue bornée
# pour une section qui possède des sous-sections (texte complet via `?complet=1`).
SEUIL_SECTION_BORNE = 8192

_PAGE_FIN_RE = re.compile(r"(?:\s*<!-- page \d+ -->)+\s*$")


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


def _ko(octets):
    return "< 1 Ko" if octets < 1000 else f"{round(octets / 1000):,} Ko".replace(",", " ")


def _arbre_sections(titre, sections, tableaux):
    """Arbre des sections et tableaux d'un document, avec le fil d'Ariane de chaque nœud."""
    racine = {"id": "racine", "titre": " ".join(titre.split()), "fil": [], "enfants": [], "tableaux": []}
    pile = [(-1, racine)]
    evenements = sorted([(s["octets"][0], 0, s) for s in sections] + [(t["octets"][0], 1, t) for t in tableaux],
                        key=lambda e: (e[0], e[1]))
    for _, nature, x in evenements:
        if nature == 0:
            while pile[-1][0] >= x["niveau"]:
                pile.pop()
            noeud = {**x, "titre": " ".join(x["titre"].split()), "fil": [n["titre"] for _, n in pile],
                     "enfants": [], "tableaux": []}
            pile[-1][1]["enfants"].append(noeud)
            pile.append((x["niveau"], noeud))
        else:
            pile[-1][1]["tableaux"].append(x)
    return racine


def sommaires(base, titre, sections, tableaux):
    """Le sommaire d'un document, découpé en morceaux qu'on lit un à un : `sommaire.md` et ses octets
    `{id: [debut, fin]}`. Le morceau `racine` (le document, avec le mode d'emploi) donne deux rangs de
    sections ; celui de chaque section qui a des sous-sections ou des tableaux en donne un : titre, id, page,
    taille dans `texte.md`, nombre de tableaux, « détail » si la section a son morceau. Suivent les tableaux
    rangés directement sous la section : id, nom (son dernier élément, ou ses colonnes), page, nombre de
    lignes. `base` est le chemin du document sur le site (`/corpus/<collection>/<doc-id>`) ; `tableaux` :
    dicts `id`, `pages`, `nom`, `colonnes`, `lignes` (nombre) et `octets` (dans `texte.md`)."""
    racine = _arbre_sections(titre, sections, tableaux)

    def n_tableaux(n):
        return len(n["tableaux"]) + sum(n_tableaux(e) for e in n["enfants"])

    def ligne(n, retrait):
        t = n_tableaux(n)
        infos = [f"`{n['id']}`", f"p. {n['page']}", _ko(n["octets"][1] - n["octets"][0])]
        if t:
            infos.append(f"{t} tableau{'x' if t > 1 else ''}")
        if n["enfants"] or n["tableaux"]:
            infos.append("détail")
        return f"{'  ' * retrait}- {n['titre']} · " + " · ".join(infos)

    def morceau(n):
        lignes = [f"# {n['titre']}", ""]
        if n is racine:
            lignes += [f"Lire une section ou un tableau : `{base}/texte/<id>.md`. Sommaire d'une section marquée "
                       f"« détail » : `{base}/sommaire/<id>.md`. Un tableau en données : "
                       f"`{base}/tableaux/<id>.json`.", ""]
        for e in n["enfants"]:
            lignes.append(ligne(e, 0))
            if n is racine:
                lignes.extend(ligne(f, 1) for f in e["enfants"])
        if n["tableaux"]:
            lignes += ["", "Tableaux :"] if n["enfants"] else ["Tableaux :"]
        for t in n["tableaux"]:
            dernier = (t.get("nom") or "").split(" › ")[-1]
            quoi = dernier if dernier and dernier != n["titre"] else \
                " | ".join(c for c in (t.get("colonnes") or [])[:4] if c)[:100] or "sans en-tête"
            lignes.append(f"- `{t['id']}` · {quoi} · p. {t['pages'][0]} · {t['lignes']} ligne{'s' if t['lignes'] > 1 else ''}")
        return "\n".join(lignes) + "\n\n"

    texte, octets, pos = [], {}, 0
    a_lire = [racine]
    while a_lire:
        n = a_lire.pop(0)
        if n is racine or n["enfants"] or n["tableaux"]:
            m = morceau(n).encode("utf-8")
            octets[n["id"]] = [pos, pos + len(m)]
            texte.append(m)
            pos += len(m)
        a_lire.extend(n["enfants"])
    return b"".join(texte).decode("utf-8"), octets


def vues_texte(base, titre, md, sections, tableaux, seuil=SEUIL_SECTION_BORNE):
    """Index des vues `texte/<bloc-id>.md` (`texte.vues.json`) : titre, page, fil d'Ariane, plage d'octets
    dans `texte.md`, et pour une section parente son chapeau et ses sous-sections directes."""
    racine = _arbre_sections(titre, sections, tableaux)
    md_bytes = md.encode("utf-8") if isinstance(md, str) else md
    blocs = {}

    def enregistrer(n):
        fil_tab = n["fil"] + [n["titre"]]
        for t in n["tableaux"]:
            dernier = (t.get("nom") or "").split(" › ")[-1]
            blocs[t["id"]] = {
                "titre": " ".join(dernier.split()) if dernier else f"Tableau {t['id']}",
                "page": t["pages"][0], "fil": fil_tab, "octets": list(t["octets"]),
            }
        if n is not racine:
            entree = {"titre": n["titre"], "page": n["page"], "fil": n["fil"], "octets": list(n["octets"])}
            if n["enfants"]:
                debut, fin_chap = n["octets"][0], n["enfants"][0]["octets"][0]
                propre = _PAGE_FIN_RE.sub("", md_bytes[debut:fin_chap].decode("utf-8")).rstrip()
                entree["chapeau"] = [debut, debut + len(propre.encode("utf-8"))]
                entree["enfants"] = [[e["id"], e["titre"], e["page"], e["octets"][1] - e["octets"][0]]
                                     for e in n["enfants"]]
            blocs[n["id"]] = entree
        for e in n["enfants"]:
            enregistrer(e)

    enregistrer(racine)
    return {"base": base, "titre": racine["titre"], "seuil": seuil, "blocs": blocs}


def est_bornee(vues, bloc_id, complet=False):
    """Vrai si `texte/<bloc-id>.md` doit renvoyer la vue bornée (section parente > seuil, sans `?complet=1`)."""
    if complet:
        return False
    bloc = (vues.get("blocs") or {}).get(bloc_id)
    if not bloc or not bloc.get("enfants"):
        return False
    return (bloc["octets"][1] - bloc["octets"][0]) > vues.get("seuil", SEUIL_SECTION_BORNE)


def plage_vue_texte(vues, bloc_id, complet=False):
    """Plage `[debut, fin]` dans `texte.md` à lire pour `texte/<bloc-id>.md`, ou None si introuvable."""
    bloc = (vues.get("blocs") or {}).get(bloc_id)
    if not bloc:
        return None
    return bloc["chapeau"] if est_bornee(vues, bloc_id, complet=complet) and bloc.get("chapeau") else bloc["octets"]


def trouver_bloc_parent(blocs_path, bloc_id, vues_blocs=None):
    """Cherche `bloc_id` dans `blocs.jsonl` et renvoie `(bloc, parent_titre_id)`, où `parent_titre_id` est
    l'identifiant du dernier titre précédent (présent dans `vues_blocs` si fourni), ou `None` s'il n'y en a
    aucun avant ce bloc. Renvoie `None` si `bloc_id` est absent de `blocs.jsonl`."""
    if not blocs_path or not os.path.isfile(blocs_path):
        return None
    dernier_titre = None
    with open(blocs_path, encoding="utf-8") as f:
        for ligne in f:
            if '"titre"' not in ligne and bloc_id not in ligne:
                continue
            try:
                b = json.loads(ligne)
            except json.JSONDecodeError:
                continue
            bid = b.get("id")
            if b.get("type") == "titre" and (vues_blocs is None or bid in vues_blocs):
                dernier_titre = bid
            if bid == bloc_id:
                return b, dernier_titre
    return None


def plage_intro_texte(md_bytes, vues):
    """Plage `[debut, fin]` dans `texte.md` entre la fin de l'en-tête YAML et la première section."""
    debut = 0
    if md_bytes.startswith(b"---\n"):
        fin_fm = md_bytes.find(b"\n---\n", 4)
        if fin_fm != -1:
            debut = fin_fm + 5
    blocs = vues.get("blocs") or {}
    fin = min((b["octets"][0] for b in blocs.values()), default=len(md_bytes))
    return [debut, max(debut, fin)]


def rendre_vue_texte(vues, bloc_id, corps, complet=False, ancre=None):
    """Met en forme la réponse Markdown de `texte/<bloc-id>.md` à partir de `texte.vues.json` et de la
    tranche lue dans `texte.md` (`corps`). Même format exactement que `worker/index.js`."""
    bloc = vues["blocs"][bloc_id]
    base = vues.get("base", "")
    lignes = [f"# {bloc['titre']}", "", f"Page : p. {bloc['page']}"]
    if bloc.get("fil"):
        lignes.append("Fil d'Ariane : " + " › ".join(bloc["fil"]))
    if ancre:
        lignes.append(
            f"Ancre demandée : `{ancre['id']}` (bloc `{ancre['type']}`, p. {ancre['page']}) "
            f"→ section `{bloc_id}` (`{base}/texte/{bloc_id}.md`)"
        )
    lignes.append("")
    if bloc.get("avertissements"):
        for av in bloc["avertissements"]:
            lignes.append(f"> {av}")
        lignes.append("")
    lignes += ["---", ""]
    if corps_propre := corps.strip("\n"):
        lignes += [corps_propre, ""]
    if est_bornee(vues, bloc_id, complet=complet):
        enfants = bloc["enfants"]
        n = len(enfants)
        lignes += ["## Sous-sections", ""] + [
            f"- {etitre} · `{eid}` · p. {epage} · {_ko(etaille)} · `{base}/texte/{eid}.md`"
            for eid, etitre, epage, etaille in enfants
        ] + [
            "",
            f"_Section bornée ({_ko(bloc['octets'][1] - bloc['octets'][0])} au total, "
            f"{n} sous-section{'s' if n > 1 else ''}). Texte complet : `{base}/texte/{bloc_id}.md?complet=1`._",
            "",
        ]
    return "\n".join(lignes)


def rendre_vue_intro(vues, corps, ancre):
    """Vue Markdown minimale pour un bloc feuille situé avant la première section du document."""
    lignes = [
        f"# {vues.get('titre') or ancre['id']}",
        "",
        f"Page : p. {ancre['page']}",
        f"Ancre demandée : `{ancre['id']}` (bloc `{ancre['type']}`, p. {ancre['page']})",
        "",
        "---",
        "",
    ]
    if corps_propre := corps.strip("\n"):
        lignes += [corps_propre, ""]
    return "\n".join(lignes)


def resoudre_sommaire_parent(som_octets, bloc_id, vues=None, blocs_path=None):
    """Quand `bloc_id` n'a pas son propre morceau dans `sommaire.octets.json` (section feuille, tableau ou
    bloc feuille de `blocs.jsonl`), renvoie `(section_parente, raison)` où `section_parente` est une clé de
    `som_octets`, ou `None` si `bloc_id` est introuvable dans le document."""
    vues_blocs = (vues or {}).get("blocs") or {}
    parent_de = {}
    for pid, pinfo in vues_blocs.items():
        for e in pinfo.get("enfants") or ():
            parent_de[e[0]] = pid

    def remonter(sec_id):
        cur, vus = sec_id, set()
        while cur and cur not in som_octets and cur not in vus:
            vus.add(cur)
            cur = parent_de.get(cur)
        if cur and cur in som_octets:
            return cur
        return "racine" if "racine" in som_octets else None

    if bloc_id in vues_blocs:
        info = vues_blocs[bloc_id]
        if bloc_id in parent_de:
            cible = remonter(parent_de[bloc_id])
            raison = f"section sans sous-section ni tableau, p. {info['page']}"
        else:
            deb, fin = info["octets"]
            englobant, taille_min = None, None
            for sid, sinfo in vues_blocs.items():
                if sid == bloc_id:
                    continue
                sdeb, sfin = sinfo["octets"]
                if sdeb <= deb and fin <= sfin and (taille_min is None or (sfin - sdeb) < taille_min):
                    englobant, taille_min = sid, sfin - sdeb
            if englobant:
                cible = remonter(englobant)
                raison = f"tableau, p. {info['page']}"
            else:
                cible = "racine" if "racine" in som_octets else None
                raison = f"section sans sous-section ni tableau, p. {info['page']}"
        return (cible, raison) if cible else None

    trouve = trouver_bloc_parent(blocs_path, bloc_id, vues_blocs or None)
    if not trouve:
        return None
    bloc, parent_id = trouve
    cible = remonter(parent_id) if parent_id else ("racine" if "racine" in som_octets else None)
    if not cible:
        return None
    return cible, f"bloc `{bloc['type']}`, p. {bloc['page']}"


def inserer_note_sommaire(corps, bloc_id, raison, resolved_id, url_base):
    """Insère la note de résolution d'ancre juste après le titre `# ...` d'un morceau de sommaire."""
    note = (
        f"_Ancre demandée : `{bloc_id}` ({raison}) → sommaire parent `{resolved_id}` "
        f"(`{url_base}/sommaire/{resolved_id}.md`). Texte : `{url_base}/texte/{bloc_id}.md`._"
    )
    if corps.startswith("# ") and "\n\n" in corps:
        titre, reste = corps.split("\n\n", 1)
        return f"{titre}\n\n{note}\n\n{reste}"
    return f"{note}\n\n{corps}"
