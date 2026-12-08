"""Pages de sommaire : entrées, numéros de page, niveaux."""

import re

from .blocs import text_block
from .geometrie import rows_by_y
from .gabarits import actif
from .pipeline import compte
from .texte import join_lines, union


# Entrée de sommaire en une ligne : libellé, points de conduite, numéro de page.
LEADER_ENTRY = re.compile(r"^\s*(\S.*?)\s*\.{3,}\s*(\d{1,4})\s*$")
# Libellé suivi de son numéro, dans une seule ligne, après une espace ou un ou deux points
# (« … développement.188 ») : les points restent au libellé.
TRAILING_NUMBER = re.compile(r"^\s*(\S.*?(?:\S\s|\.))\s*([1-9]\d{0,3})\s*$")


def page_number_rows(lines, width, compter=False):
    """Rangées d'une page de sommaire : (lignes du libellé, numéro de page, ligne du numéro).
    `compter` : compter les règles (sur une page de sommaire seulement, pas sur chaque page essayée)."""
    out = []
    bare = [l["bbox"][2] for l in lines
            if (re.fullmatch(r"[1-9]\d{0,3}", l["text"].strip()) and l["bbox"][0] > width * actif().toc_number_x)
            or (LEADER_ENTRY.match(l["text"]) and l["bbox"][2] > width * actif().toc_number_x)]
    # Bord droit de la colonne des numéros, s'il est net (trois numéros au moins, seuls ou après
    # des points de conduite, alignés à droite).
    right = sorted(bare)[len(bare) // 2] if len(bare) >= 3 else None
    for r in rows_by_y(lines):
        last = r[-1]
        lead = LEADER_ENTRY.match(last["text"])
        glued = TRAILING_NUMBER.match(last["text"])
        if glued and not lead and right is not None and abs(last["bbox"][2] - right) <= 1.5:
            # Libellé et numéro lus dans une seule ligne, sans points de conduite : la ligne finit
            # au bord droit de la colonne des numéros, et par un nombre.
            if compter:
                compte("numero-de-page-colle-au-libelle")
            out.append((r[:-1] + [dict(last, text=glued.group(1).strip())], int(glued.group(2)), last))
            continue
        # Aucune page n'est numérotée 0 : un « 0 » au bout de la rangée est un montant nul.
        number = re.fullmatch(r"[1-9]\d{0,3}", last["text"].strip()) and last["bbox"][0] > width * actif().toc_number_x
        if len(r) >= 2 and number:
            out.append((r[:-1], int(last["text"].strip()), last))
        elif len(r) == 1 and number and out and out[-1][1] is None and out[-1][0] \
                and last["bbox"][1] - out[-1][0][-1]["bbox"][3] < 6:
            # Libellé qui va jusqu'au bord droit : son numéro est imprimé seul juste en dessous.
            if compter:
                compte("numero-de-page-sous-le-libelle")
            out[-1] = (out[-1][0], int(last["text"].strip()), last)
        elif lead and last["bbox"][2] > width * actif().toc_number_x:
            # Libellé, points de conduite et numéro dans une seule ligne : « Introduction.....6 ».
            out.append((r[:-1] + [dict(last, text=lead.group(1))], int(lead.group(2)), last))
        else:
            out.append((r, None, None))
    return out


def is_toc_page(lines, width, n_pages, suite_de=None):
    """Sommaire : au moins six libellés suivis d'un numéro de page, croissants et dans le document.
    Ou la fin d'un sommaire, sur la page qui suit une page de sommaire (`suite_de` : son dernier
    numéro) : deux libellés au moins, numérotés à partir de là, et la dernière rangée numérotée
    (règle `fin-de-sommaire`). Les numéros n'y sont pas bornés par le nombre de pages : un sommaire
    peut renvoyer à une pagination plus longue que celle du PDF. Il faut six numéros distincts
    au moins : un tableau dont la dernière colonne porte de petits effectifs croissants (« Livraisons
    2 », « Commandes 2 ») n'est pas un sommaire."""
    looks = lambda ns: len(set(ns)) >= 6 and ns == sorted(ns) and max(ns) <= n_pages + 20
    rows = page_number_rows(lines, width)
    ns = [n for _, n, _ in rows if n is not None]
    if looks(ns):
        return True
    if suite_de and len(ns) >= 2 and ns == sorted(ns) and ns[0] >= suite_de and rows[-1][1] is not None:
        compte("fin-de-sommaire")
        return True
    # Tableau dont la dernière colonne porte des montants nuls : pas un sommaire.
    zero = lambda r: len(r) >= 2 and r[-1]["text"].strip() == "0" and r[-1]["bbox"][0] > width * actif().toc_number_x
    if looks([0 if zero(r) else n for r, n, _ in rows if n is not None or zero(r)]):
        compte("zero-pas-un-numero-de-page")
    return False


def toc_items(lines, width, styles):
    """Un titre « Sommaire » éventuel, puis un bloc `sommaire` avec ses entrées."""
    rows = page_number_rows(lines, width, compter=True)
    items, entries, pending = [], [], []
    for label, num, numline in rows:
        if num is None:
            if not entries and len(label) == 1 and styles.level(label[0]):
                items.append(text_block("titre", label, niveau=styles.level(label[0])))
            else:
                pending.extend(label)
            continue
        lab = pending + label
        pending = []
        entries.append({"texte": join_lines(l["text"] for l in lab), "page": num,
                        "_x": min(l["bbox"][0] for l in lab), "_bold": any(l["bold"] for l in lab),
                        "_size": max(l["size"] for l in lab),
                        "_lines": lab + [numline]})
    # Niveau : le retrait, puis, à retrait égal, le corps (une partie en 10 pt, ses entrées en 9 pt).
    keys = sorted({(round(e["_x"] / 4), -e["_size"]) for e in entries})
    for e in entries:
        e["niveau"] = keys.index((round(e["_x"] / 4), -e["_size"])) + 1
    all_lines = [l for e in entries for l in e["_lines"]] + pending
    if entries:
        items.append({"type": "sommaire", "bbox": union([l["bbox"] for l in all_lines]),
                      "entrees": [{"texte": e["texte"], "page": e["page"], "niveau": e["niveau"]} for e in entries]})
    if pending:
        items.append(text_block("paragraphe", pending))
    return items
