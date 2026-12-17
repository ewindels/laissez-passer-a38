"""Sommaire et vues `texte/<bloc-id>.md` d'un document : leur index, construit depuis `texte.md`, et leur
mise en forme à la lecture (serveur local `depot.servir`, même format que `worker/index.js`)."""

import json
import os
import re

# Seuil (en octets de Markdown) au-delà duquel `texte/<bloc-id>.md` renvoie une vue bornée
# pour une section qui possède des sous-sections (texte complet via `?complet=1`).
SEUIL_SECTION_BORNE = 8192

_PAGE_FIN_RE = re.compile(r"(?:\s*<!-- page \d+ -->)+\s*$")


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
