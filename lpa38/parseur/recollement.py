"""Ce qu'un changement de page a coupé : paragraphes, tableaux, unités, légendes et notes de tableau."""

import re

from .blocs import continues, merge_into
from .modele import joindre
from .pipeline import compte
from .tableaux import is_continuation_row, is_value, merge_header, set_notes
from .texte import join_lines, squash


def _first_body(items):
    return next((i for i, b in enumerate(items) if b["type"] not in ("entete-page", "pied-page")), None)


def _last_body(items):
    return next((b for b in reversed(items) if b["type"] not in ("entete-page", "pied-page", "note")), None)


def _meme_entete(pt, ct, rows, same_cols, width):
    """(même en-tête des deux côtés de la page, rangées de la page suivante) : l'en-tête répété, ou la première
    rangée réimprimée (`_entete_reimprime`)."""
    if ct["en_tetes"] and same_cols(ct["colonnes"], pt["colonnes"]):
        return True, rows
    sans_tete = _entete_reimprime(pt, ct, rows, same_cols, width)
    return (False, rows) if sans_tete is None else (True, sans_tete)


def _entete_reimprime(pt, ct, rows, same_cols, width):
    """Première rangée réimprimée en haut de la page suivante (« Opérateur de la catégorie | Statut ») : un en-tête,
    même du style du corps (`premiere-rangee-du-style-du-corps`) ; il sort des lignes et va dans `repetes`. Rend les
    rangées de la page suivante, sans lui ; None si la rangée n'est pas réimprimée."""
    if len(pt["en_tetes"]) > 1 or len(ct["en_tetes"]) > 1:
        return None
    tete = pt["en_tetes"][0] if pt["en_tetes"] else (pt["lignes"][0] if pt["lignes"] else None)
    haut = ct["en_tetes"][0] if ct["en_tetes"] else (rows[0] if rows else None)
    if tete is None or haut is None or not any(haut) or len(tete) != len(haut) or not same_cols(list(haut), list(tete)):
        return None
    if not pt["en_tetes"]:
        pt["en_tetes"], pt["lignes"] = [tete], pt["lignes"][1:]
        pt["colonnes"] = merge_header(pt["en_tetes"], width(pt))
    if not ct["en_tetes"]:
        ct["en_tetes"], rows = [haut], rows[1:]
    compte("premiere-rangee-reimprimee-en-tete")
    return rows


def merge_tables_across_pages(prev_items, items):
    """Recolle un tableau coupé par un changement de page.

    - Un tableau qui ouvre la page continue celui qui finit la page précédente s'il a le même
      nombre de colonnes et pas d'en-tête, ou le même en-tête répété (mêmes libellés de colonnes,
      même si leur découpe en rangées diffère). Une rangée qui suit l'en-tête répété et finit une
      cellule de la page précédente (`is_continuation_row`) est rendue aux lignes.
    - Une légende réimprimée au-dessus du tableau qui ouvre la page (`repeated_caption`) ne
      l'empêche pas d'ouvrir la page : elle sort du corps et va dans `repetes`.
    Le bloc rattaché est retiré (page courante).
    """
    i = _first_body(items)
    if i is None:
        return items
    prev = _last_body(prev_items)
    if prev is None:
        return items
    caption = None
    if items[i]["type"] == "paragraphe" and i + 1 < len(items) and items[i + 1]["type"] == "tableau" \
            and repeated_caption(prev_items, prev, items[i]):
        caption, i = items[i], i + 1
        compte("legende-repetee")
    cur = items[i]
    if cur["type"] != "tableau":
        return items
    if prev["type"] != "tableau":
        return items
    pt, ct = prev["tableau"], cur["tableau"]
    width = lambda t: max([len(r) for r in t["en_tetes"] + t["lignes"]] or [0])
    _serre = lambda x: "".join((x or "").split())
    _cle = lambda x: _serre(x).replace(".", "")
    same_cols = lambda a, b: a == b or (len(a) == len(b) and (
        all(sorted(x.split()) == sorted(y.split()) or _cle(x) == _cle(y) for x, y in zip(a, b))
        or (any(a) and " ".join(x for x in a if x) == " ".join(y for y in b if y))
        or (any(a) and _cle(a[0]) == _cle(b[0]) and sorted(" ".join(a).split()) == sorted(" ".join(b).split()))))
    saved = None
    if width(pt) != width(ct):
        # une colonne entièrement vide (artefact de grille) sur une des deux pages empêche le recollement
        keep = lambda t: [j for j in range(width(t)) if any(r[j] for r in t["en_tetes"] + t["lignes"] if j < len(r))]
        kp, kc = keep(pt), keep(ct)
        if len(kp) != len(kc) or not kp:
            return items
        pcols = [pt["colonnes"][j] for j in kp if j < len(pt["colonnes"])]
        ccols = [ct["colonnes"][j] for j in kc if j < len(ct["colonnes"])]
        prefix_col0 = (
            len(pcols) == len(ccols) > 1 and pcols[0] and ccols[0]
            and same_cols(ccols[1:], pcols[1:])
            and (_serre(pcols[0]).startswith(_serre(ccols[0]))
                 or _serre(ccols[0]).startswith(_serre(pcols[0])))
        )
        if ct["en_tetes"] and not (pcols and (same_cols(ccols, pcols) or prefix_col0)):
            return items
        saved = ((pt["en_tetes"], pt["lignes"], pt["colonnes"]),
                 (ct["en_tetes"], ct["lignes"], ct["colonnes"]))
        for t, ks in ((pt, kp), (ct, kc)):
            t["en_tetes"] = [[r[j] if j < len(r) else "" for j in ks] for r in t["en_tetes"]]
            t["lignes"] = [[r[j] if j < len(r) else "" for j in ks] for r in t["lignes"]]
            t["colonnes"] = [t["colonnes"][j] if j < len(t["colonnes"]) else "" for j in ks]
    rows = list(ct["lignes"])
    for short_t, full_t, is_cur in ((ct, pt, True), (pt, ct, False)):
        if short_t["en_tetes"] and full_t["en_tetes"] and len(short_t["colonnes"]) == len(full_t["colonnes"]) > 1 \
                and short_t["colonnes"][0] and same_cols(short_t["colonnes"][1:], full_t["colonnes"][1:]) \
                and _serre(full_t["colonnes"][0]).startswith(_serre(short_t["colonnes"][0])):
            # En-tête dont la légende de la colonne des libellés (« Prévision LFI », « Consommation »)
            # est lue dans les premières rangées, sans montants : elle retourne à l'en-tête.
            src = rows if is_cur else short_t["lignes"]
            reste, k = _serre(full_t["colonnes"][0])[len(_serre(short_t["colonnes"][0])):], 0
            while reste and k < len(src) and (src[k][0] or "").strip() and not any(src[k][1:]) \
                    and reste.startswith(_serre(src[k][0])):
                reste = reste[len(_serre(src[k][0])):]
                k += 1
            if k and not reste:
                short_t["en_tetes"] = short_t["en_tetes"] + src[:k]
                short_t["colonnes"] = list(full_t["colonnes"])
                if is_cur:
                    rows = src[k:]
                else:
                    short_t["lignes"] = src[k:]
                compte("legende-de-colonne-lue-dans-les-rangees")
                break
    same_head, rows = _meme_entete(pt, ct, rows, same_cols, width)
    if ct["en_tetes"] and not same_head:
        # En-tête répété suivi d'une rangée sans montants (suite de cellule ou rangée de groupe),
        # prise à tort pour une rangée d'en-tête : on garde l'en-tête répété, la suite retourne aux lignes.
        for k in range(1, len(ct["en_tetes"])):
            if same_cols(merge_header(ct["en_tetes"][:k], width(ct)), pt["colonnes"]):
                rows = ct["en_tetes"][k:] + rows
                ct["en_tetes"] = ct["en_tetes"][:k]
                same_head = True
                compte("suite-de-cellule-sous-entete-repete")
                break
            if same_cols(merge_header(ct["en_tetes"][k:], width(ct)), pt["colonnes"]):
                same_head = True
                compte("super-entete-non-repete")
                break
    if ct["en_tetes"] and not same_head and len(pt["en_tetes"]) > 1:
        # Même cas sur la page précédente (rangée sans montants avalée dans son en-tête),
        # ou en-tête multi-rangées répété partiellement sur la page suivante.
        for k in range(1, len(pt["en_tetes"])):
            head_k = merge_header(pt["en_tetes"][:k], width(pt))
            if same_cols(head_k, ct["colonnes"]):
                n_head = sum(1 for c in head_k if c)
                n_next = sum(1 for c in pt["en_tetes"][k] if c)
                if n_head > n_next and len(pt["en_tetes"]) - k <= 2 \
                        and not any(pt["en_tetes"][k][j] for j in range(len(head_k) // 2, len(head_k))):
                    pt["lignes"] = pt["en_tetes"][k:] + pt["lignes"]
                    pt["en_tetes"] = pt["en_tetes"][:k]
                    pt["colonnes"] = head_k
                same_head = True
                compte("suite-de-cellule-sous-entete-repete")
                break
            if same_cols(merge_header(pt["en_tetes"][k:], width(pt)), ct["colonnes"]):
                same_head = True
                compte("super-entete-non-repete")
                break
    if ct["en_tetes"] and not same_head:
        # Un « en-tête » qui commence par la fin d'une cellule de la page précédente n'en est pas un,
        # sauf s'il est suivi d'une rangée de libellés qui remplit toutes les colonnes (nouveau
        # tableau à sur-titre centré : « Dépenses de l'opérateur » puis « Destination | Personnel… »).
        full_head = lambda r: len(r) > 2 and all(c and not is_value(c) for c in r)
        if not is_continuation_row(ct["en_tetes"][0]) or any(full_head(r) for r in ct["en_tetes"][1:]):
            if saved is not None:
                (pt["en_tetes"], pt["lignes"], pt["colonnes"]), (ct["en_tetes"], ct["lignes"], ct["colonnes"]) = saved
            return items
        rows = ct["en_tetes"] + rows
        compte("faux-entete-suite-de-cellule")
    # La première rangée peut finir une cellule de la dernière rangée de la page précédente.
    if rows and is_continuation_row(rows[0]) and pt["lignes"]:
        last = pt["lignes"][-1]
        for k, c in enumerate(rows[0]):
            if c and k < len(last):
                last[k] = joindre([last[k], c], join_lines([last[k], c]))
        pt["rangees_recollees"] = pt.get("rangees_recollees", 0) + 1
        compte("cellule-continuee-page-suivante")
        rows = rows[1:]
    first_new_row = len(pt["lignes"])
    pt["lignes"].extend(rows)
    pt.setdefault("notes", []).extend(ct.get("notes", []))
    if not pt["notes"]:
        pt.pop("notes")
    set_notes(pt)
    # Ce qui est réimprimé en haut de page (en-tête, unité) sort du tableau, mais reste noté avec sa page.
    rep = {}
    if caption is not None:
        rep["legende"] = caption["texte"]
    if same_head:
        rep["en_tetes"] = ct["en_tetes"]
    if ct.get("unite_brut"):
        rep["unite_brut"] = ct["unite_brut"]
        if not pt.get("unite_brut"):
            pt["unite_brut"], pt["unite"] = ct["unite_brut"], ct["unite"]
    if rep:
        pt.setdefault("repetes", []).append({"page": cur["page"], **rep})
    compte("tableau-recolle-entre-pages")
    prev.setdefault("suite", []).append({"page": cur["page"], "bbox": cur["bbox"], "ligne": first_new_row})
    start = i - 1 if caption is not None else i
    return items[:start] + items[i + 1:]


def repeated_caption(prev_items, prev, para):
    """Vrai si `para` réimprime la légende du tableau `prev` : le paragraphe qui précède `prev` sur sa page.

    Exemple (PLF 2021 à 2024, bilan des mesures) : « Augmentation (+) ou diminution (-) des recettes
    fiscales de l'État en conséquence de la mesure (en M€) » au-dessus du tableau, sur chaque page.
    """
    if prev["type"] != "tableau":
        return False
    k = next((n for n, b in enumerate(prev_items) if b is prev), None)
    before = next((b for b in reversed(prev_items[:k] if k is not None else [])
                   if b["type"] not in ("entete-page", "pied-page")), None)
    return before is not None and before["type"] == "paragraphe" \
        and squash(before["texte"]) == squash(para["texte"])


def merge_across_pages(prev_items, items):
    """Rattache au dernier paragraphe de la page précédente un paragraphe qui le continue.

    Condition : le paragraphe précédent ne finit pas par une ponctuation finale et le
    suivant commence par une minuscule. Renvoie les blocs restants de la nouvelle page.
    """
    prev = _last_body(prev_items)
    first_i = _first_body(items)
    if prev is None or first_i is None:
        return items
    cur = items[first_i]
    if not continues(prev, cur):
        return items
    merge_into(prev, cur)
    compte("paragraphe-recolle-entre-pages")
    prev.setdefault("suite", []).append({"page": cur["page"], "bbox": cur["bbox"]})
    return items[:first_i] + items[first_i + 1:]


STAR_NOTE = re.compile(r"^(\*+)\s*\S")


def _has_star_mark(t, stars):
    """Vrai si le tableau porte l'appel « * » (exactement ce nombre d'étoiles) dans un titre, une colonne
    ou une cellule : « SOLDE* », « 620* », « Chiffrage pour 2021* »."""
    mark = re.compile(r"(?<!\*)" + re.escape(stars) + r"(?!\*)")
    cells = [t.get("titre") or ""] + (t.get("colonnes") or []) + [c for r in t["en_tetes"] + t["lignes"] for c in r]
    return any(mark.search(c or "") for c in cells)


def entetes_communs(blocks):
    """Un tableau sans en-tête dont la première rangée est l'en-tête d'un autre tableau du document : cette rangée
    est un en-tête (« Opérateur de la catégorie | Statut », un tableau par catégorie),
    même du style du corps (`premiere-rangee-du-style-du-corps`)."""
    cle = lambda r: tuple("".join((c or "").split()) for c in r)
    tables = [b["tableau"] for b in blocks if b["type"] == "tableau"]
    vus = {}
    for t in tables:
        if len(t["en_tetes"]) == 1 and sum(1 for c in t["en_tetes"][0] if c) >= 2:
            vus[cle(t["en_tetes"][0])] = True
    for t in tables:
        if not t["en_tetes"] and len(t["lignes"]) > 1 and cle(t["lignes"][0]) in vus:
            t["en_tetes"], t["lignes"] = [t["lignes"][0]], t["lignes"][1:]
            t["colonnes"] = merge_header(t["en_tetes"], max(len(r) for r in t["en_tetes"] + t["lignes"]))
            compte("premiere-rangee-commune-en-tete")
    return blocks


def attach_table_notes(blocks):
    """Rend à son tableau une note « * … » imprimée juste sous lui, hors de sa grille.

    Le paragraphe suit le tableau (ou une autre note du même tableau), sur la dernière page du tableau,
    et le tableau porte l'appel avec le même nombre d'étoiles (« SOLDE** » pour « ** Un signe… »).
    La note va dans `notes`, et le paragraphe sort du corps. Les identifiants des autres blocs ne
    bougent pas.
    """
    out, table = [], None
    for b in blocks:
        if b["type"] in ("entete-page", "pied-page"):
            out.append(b)
            continue
        if b["type"] == "tableau":
            table = b
            out.append(b)
            continue
        m = STAR_NOTE.match(b.get("texte") or "") if b["type"] == "paragraphe" else None
        if table is not None and m:
            t = table["tableau"]
            last_page = (table.get("suite") or [{"page": table["page"]}])[-1]["page"]
            if b["page"] == last_page and _has_star_mark(t, m.group(1)):
                t.setdefault("notes", []).append(b["texte"])
                compte("note-etoile-sous-tableau")
                continue
        table = None
        out.append(b)
    return out
