"""Totaux dont le libellé dit le calcul : formule à repères (« (e) = (c) – (d) », « TOTAL (A + B - C) »),
rangée « A déduire », exclusion « hors X », total imprimé en tête de ses détails. Lu par `calculs` (`totaux.py`)."""

from itertools import takewhile
import re

from .parseur.pipeline import compte
from .structure import DASH_SUB, DIFFERENCE, TOTAL, is_group, is_header, row_label, value
from .totaux_motifs import FORMULE, TERME, REPERE, REPERE_TETE, A_DEDUIRE, HORS, TETE_DONT, FONDS_CONCOURS, COUPE, FORMULE_RESULTAT, INCLUS, RATIO, ANNEE_CELLULE, ANNEE_TITRE, RENVOI


def _tag(t):
    return re.sub(r"[\s()\[\]]", "", t)


def formula_rows(rows, i, points=False):
    """Les termes signés d'un total à formule (« Total : CP [4] = [1]+[3] », « TOTAL (A + B - C) »,
    « (e) = (c) – (d) ») : chaque repère est la dernière rangée remplie qui le porte avant le total (sinon la
    première après) ; None si la formule ne se lit pas."""
    label = row_label(rows[i])
    if len(FORMULE.findall(label)) != 1:
        return None
    tags = {}
    for x, r in enumerate(rows):
        own = FORMULE.sub("", row_label(r)) if x != i else ""
        for t in {_tag(m) for m in REPERE.findall(own)} | {m.group(1) for m in [REPERE_TETE.match(own.strip())] if m}:
            tags.setdefault(t, []).append(x)
    out = []
    for sign, t in TERME.findall(FORMULE.search(label).group()):
        xs = tags.get(_tag(t), [])
        pleins = [x for x in xs if any(value(c, points) is not None for c in rows[x][1:])] or xs
        x = max((x for x in pleins if x < i), default=next(iter(pleins), None))
        if x is None:
            return None
        out.append((x, "-") if sign and sign != "+" else (x,))
    return out


def _deduit(rows, x, label, points=False):
    """La rangée x est-elle retranchée : « A déduire : remboursements… », ou première rangée sous un « A déduire : » vide ?"""
    return bool(A_DEDUIRE.match(label(x))) or x > 0 and bool(A_DEDUIRE.match(label(x - 1))) \
        and all(value(c, points) is None for c in rows[x - 1][1:])


def lectures_signees(rows, seg, label, lbl_tot, points=False):
    """Les lectures d'une portée `seg` que dicte son libellé : (nom, termes, min), un terme (x,) ou (x, "-")."""
    out = []
    if ded := [x for x in seg if _deduit(rows, x, label, points)]:
        out.append(("a-deduire", [(x, "-") if x in ded else (x,) for x in seg], 2))
        if apres := seg[seg.index(ded[-1]) + 1:]:
            out.append(("apres-deduction", [(x,) for x in apres], 1))
    if (mh := HORS.search(lbl_tot)) and (exclu := (mh.group(1) or "titre " + mh.group(2)[1:]).lower()) \
            and len(sans := [x for x in seg if exclu not in {RENVOI.sub("", t.strip().lower()) for t in [label(x), row_label(rows[x])] + [c or "" for c in rows[x][:2]]}]) < len(seg):
        out.append(("hors", [(x,) for x in sans], 1))  # « Total hors BACEA (2) » sans la rangée « BACEA (1) »
    if var := [x for x in seg if x - 1 in seg and label(x - 1) and re.match(re.escape(label(x - 1)) + r"\s*\(", label(x))]:
        compte("variante-de-rangee")  # « Programme 613 (hors remboursement d'emprunt) » sous « Programme 613 » : une variante, pas un terme
        out.append(("sans-variantes", [(x,) for x in seg if x not in var], 1))
    blocs = [[seg[0]]]  # la portée coupée par ses intertitres (« Recettes », « Dépenses »), écartés ou sans montant
    for a, b in zip(seg, seg[1:]):
        if b > a + 1 or all(value(c, points) is None for c in rows[b][1:]):
            blocs.append([b])
        else:
            blocs[-1].append(b)
    a_formule = lambda x: bool(FORMULE.search(row_label(rows[x])))
    if any(a_formule(x) for x in seg):  # « (g) = (e) + (f) » résume son bloc : le total reprend le dernier résultat et ce qui le suit
        out.append(("resultats-de-formule", [(x,) for bl in blocs
                                             for x in bl[max((n for n, x in enumerate(bl) if a_formule(x)), default=0):]], 1))
    return out


def sans_dont(idx, label, is_dont):
    """Retire les rangées « dont … », leurs sous-lignes immédiates à tiret (« - Personnel … ») et la suite d'un
    libellé « dont » coupé sur deux rangées (« … dépréciations et » puis « provisions »)."""
    out, in_dont, prec = [], False, ""
    for i in idx:
        lbl = label(i)
        if is_dont(i) or in_dont and (DASH_SUB.match(lbl) or lbl[:1].islower() and COUPE.search(prec)):
            in_dont, prec = True, lbl
            continue
        in_dont = False
        out.append(i)
    return out


def lectures_en_tete(rows, i, label, is_dont, lbl_tot, side, cols_titres, points=False):
    """Le total i en tête du groupe qu'il somme : les rangées qui le suivent, jusqu'au total ou au groupe suivant.
    Un seul détail suffit si la tête le dit : « total (M€) » dans une colonne à côté du libellé, ou « …, dont : »
    (dans le libellé ou sur la rangée suivante, seul ou avec le premier détail) ; sous « dont : », les fonds de concours et attributions de
    produits imprimés en fin de groupe peuvent en être exclus."""
    vide = lambda x: all(value(c, points) is None for c in rows[x][1:])
    seul = i + 1 < len(rows) and bool(TETE_DONT.match(label(i + 1)))
    dont = seul or bool(TETE_DONT.search(lbl_tot))  # sous « dont : », une rangée sans montant (« Virements ») n'arrête pas le groupe
    below = list(takewhile(lambda x: not (TOTAL.match(label(x)) or DIFFERENCE.match(label(x)) or FORMULE_RESULTAT.search(label(x))
                                          or is_group(rows[x]) and not dont or is_header(rows[x], cols_titres, points)),
                           range(i + 1 + (seul and vide(i + 1)), len(rows))))
    porte = seul and not vide(i + 1)  # « Dont : | Reports | 47,99 » : le premier détail sur la rangée de « dont : »
    if dont and any(vide(x) for x in below) or porte:
        compte("total-en-tete-dont")
        below = [x for x in below if not (dont and vide(x))]
    if not (below := [x for x in below if x == i + 1 and porte or x in sans_dont(below, label, is_dont)
                      if not INCLUS.search(label(x)) and not INCLUS.search(row_label(rows[x])) and not RATIO.search(label(x))]):
        return []
    tete = side > 0 or dont
    out = [("total-en-tete-de-groupe", below, 1 if tete else 2)]
    sans = list(below)
    while tete and sans and FONDS_CONCOURS.match(label(sans[-1])):
        sans.pop()
    if sans and len(sans) < len(below):
        out.append(("total-en-tete-hors-fonds-de-concours", sans, 1))
    return out



def details_du_precedent(out, rows, prev, i, label, points=False):
    """Les rangées que le total précédent `prev` somme seul, que le total i ne reprend pas : les termes de sa lecture
    retenue s'il ne somme qu'une partie (sous-total partiel juste au-dessus, total en tête de ses détails, « Dont : Reports »
    dessous) ; rien s'il est imprimé vide (ses détails comptent à sa place) ; toutes les rangées jusqu'à i s'il est suivi
    d'une tête « dont » (« Total des mouvements de crédits » / « Dont ») ; None sinon."""
    if deja := [c for c in out if c["rangee"] == prev and (c["lecture"] == "sous-total-partiel" and prev == i - 1
                                                           or c["lecture"].startswith("total-en-tete") or c["lecture"] == "detail-dont-dessous")]:
        return {t[1] for c in deja for t in c["termes"]}
    if not (prev + 1 < i and (TETE_DONT.match(label(prev + 1)) or re.fullmatch(r"(?i)dont", label(prev + 1)))):
        return None
    compte("total-precedent-dont")
    return set() if all(value(c, points) is None for c in rows[prev][1:]) else set(range(prev + 1, i))


def en_tete_retenue(out, n0, reste):
    """Si une lecture en tête que la tête dicte (« dont : », min 1) a été retenue (dans `out[n0:]`) pour une partie
    des colonnes d'un total, les colonnes `reste` où il ne retombe pas la gardent (écart de la source) : rend
    les colonnes encore à lire. Seulement si elle somme au moins deux détails et retombe sur au moins autant de
    colonnes qu'il en reste."""
    if not reste or not (tete := next((c for c in out[n0:] if c["lecture"].startswith("total-en-tete") and c["min"] == 1), None)):
        return reste
    if len(tete["termes"]) < 2 or len(tete["colonnes"]) < len(reste):  # un seul détail, ou une minorité de colonnes : rencontre fortuite
        return reste
    compte("total-en-tete-colonnes-en-ecart")
    out.append(dict(tete, colonnes=reste))
    return []


def colonnes_annees(rows, cols_titres):
    """Les colonnes d'années d'un tableau entité × année (« Année » : 2015, 2016, 2017) : un repère, pas un
    montant. Toutes leurs cellules remplies sont des années : au moins 4, ou sous le titre « Année »."""
    out = set()
    for j in range(1, max((len(r) for r in rows), default=0)):
        cells = [c for r in rows if j < len(r) and (c := (r[j] or "").strip())]
        if all(ANNEE_CELLULE.match(c) for c in cells) \
                and (len(cells) >= 4 or ANNEE_TITRE.match((cols_titres[j] if j < len(cols_titres) else "").strip())):
            out.add(j)
    return out


def meme_annee(rows, i, seg, annees):
    """Total d'un tableau entité × année (« Total » | 2016) : les rangées de la même année que lui."""
    for j in sorted(annees):
        y = (rows[i][j] if j < len(rows[i]) else "").strip()
        if y and 2 <= len(idx := [x for x in seg if j < len(rows[x]) and (rows[x][j] or "").strip() == y]) < len(seg):
            return [("meme-annee", idx)]
    return []
