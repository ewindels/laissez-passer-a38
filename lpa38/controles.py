"""Contrôles déterministes sur la sortie : totaux des tableaux, continuité d'une collection annuelle, intertitres numérotés,
en-têtes de tableaux.

Ils ne corrigent rien. Ils disent ce qu'un relecteur aurait à vérifier, sans modèle de langue.
"""

import collections
import re

from . import structure, totaux
from .parseur.pipeline import compte
from .structure import ANNEE, value

CODE = re.compile(r"^\d{5,7}$")
CODE_HEADER = re.compile(r"(?i)^num[ée]ro")


def table_values(t):
    """`valeurs` d'un tableau : la valeur numérique de chaque cellule, ou None.

    Une cellule est un nombre si elle n'est faite que d'un nombre (« 1 289 », « 6589 », « -0,5 »).
    Un code (colonne « Numéro… », ou nombre à zéro de tête comme « 040101 ») n'est pas un nombre :
    il garde son zéro dans `lignes`. « nc », « ε », « - », un pourcentage, du texte : None. Un seul groupe
    après un point (« 340.289 ») n'est lu en milliers que si le tableau sépare ainsi les milliers
    (`structure.milliers_points`).
    """
    code_cols = {j for j, c in enumerate(t.get("colonnes") or []) if CODE_HEADER.match(c or "")}
    points = structure.milliers_points(t)
    out = []
    for r in t["lignes"]:
        row = []
        for j, c in enumerate(r):
            s = (c or "").strip()
            if j in code_cols or re.match(r"^0\d", s):
                row.append(None)
                continue
            v = value(s, points)
            if points and v is not None and structure.NUM_POINT.match(s):
                compte("milliers-points-du-tableau")
            row.append(int(v) if v is not None and v.is_integer() and "," not in s else v)
        out.append(row)
    return out


def forme_ecart(e, t):
    """La forme de l'écart entre le total imprimé et la somme calculée : une faute probable de la source
    (`arrondi`, `un-chiffre`, `chiffres-intervertis`, `un-signe`), ou une autre forme (`une-ligne-en-trop`,
    `une-ligne-en-moins`, `une-ligne-sur-deux`, `multiple`, `autre`), qui dit où chercher dans la structure."""
    points = structure.milliers_points(t)
    tv, s, j = value(e["total"], points), e["somme"], e["colonne"]
    if tv is None:
        return "autre"
    d = tv - s
    col = [value(r[j], points) if j < len(r) else None for r in t["lignes"]]
    vals = [v for k, v in enumerate(col) if v and k != e["ligne"]]
    if abs(d) <= max(3, e["termes"]):
        return "arrondi"
    if any(abs(abs(d) - 2 * abs(v)) <= 1 for v in vals):
        return "un-signe"
    if any(abs(abs(d) - abs(v)) <= 1 for v in vals):
        return "une-ligne-en-trop" if d < 0 else "une-ligne-en-moins"
    dessus = col[:e["ligne"]]
    for par in (0, 1):
        vs = [v for k, v in enumerate(dessus) if (e["ligne"] - 1 - k) % 2 == par and v is not None]
        if len(vs) >= 2 and abs(sum(vs) - tv) <= max(1, len(vs) / 2):
            return "une-ligne-sur-deux"
    for x, y in ((tv, s), (s, tv)):
        if y and round(x / y) >= 2 and abs(x / y - round(x / y)) < 1e-3:
            return "multiple"
    ad = abs(round(d))
    if ad and len(str(ad).rstrip("0")) == 1:
        return "un-chiffre"
    if sorted(str(abs(round(tv)))) == sorted(str(abs(round(s)))):
        return "chiffres-intervertis"
    return "autre"


SOURCE_PROBABLE = {"arrondi", "un-chiffre", "chiffres-intervertis", "un-signe"}


def totaux_tableaux(blocks, known=()):
    """Chaque total que la structure nomme (`calculs` de chaque bloc tableau, `structure.py`) retombe sur
    la somme de ses termes, colonne par colonne, à l'arrondi près (une demi-unité par terme, au moins une
    unité). Une colonne dont un terme n'est pas lisible (« nc », « nd ») n'est pas vérifiable.

    Chaque écart a une cause. `structure` : une cellule du total ou de ses termes viole un invariant de
    l'extraction (`defauts_grille` : deux montants dans une cellule, un montant hors de sa colonne), ou
    l'écart n'a pas la forme d'une faute de frappe : c'est le parseur, ou la structure qui ne lit pas ce
    total. `source` : les cellules sont saines et l'écart a la forme d'une faute (`SOURCE_PROBABLE`) : à
    vérifier sur le PDF, puis à reconnaître par un signalement `source`.
    """
    tables = [b for b in blocks if b["type"] == "tableau"]
    verifies, ecarts = 0, []
    for k, b in enumerate(tables):
        rows = b["tableau"]["lignes"]
        for c in b.get("calculs", ()):
            for j in c["colonnes"]:
                ok = totaux.retombe(tables, k, c, j)
                if ok is None:
                    continue
                verifies += 1
                if ok:
                    continue
                s, n = totaux.somme(tables, c, j)
                e = {"tableau": b["id"], "ligne": c["rangee"], "colonne": j, "total": rows[c["rangee"]][j],
                     "somme": round(s, 3), "termes": n, "lecture": c["lecture"],
                     "rangees": [t[1] if t[0] == k else f"{tables[t[0]]['id']}:{t[1]}" for t in c["termes"]]}
                e["forme"] = forme_ecart(e, b["tableau"])
                cells = [cl for t in [(k, c["rangee"])] + c["termes"] for cl in tables[t[0]]["tableau"]["lignes"][t[1]]]
                defaut = any(getattr(cl, "defaut", None) for cl in cells)
                e["cause"] = "source" if not defaut and e["forme"] in SOURCE_PROBABLE else "structure"
                ecarts.append(e)
    # Un total faux dans la source (on ne corrige pas le fond) se reconnaît par un signalement `source` :
    # {"controle": "totaux-tableaux", "tableau": "p148-t1", "ligne": 12, "colonne": 1, "constat": "…"}.
    # Sans "colonne", toute la ligne est reconnue. Un écart reconnu reste listé, mais ne compte plus.
    ks = [k for k in known if k.get("controle") == "totaux-tableaux"]
    match = lambda k, e: (k.get("tableau") == e["tableau"] and k.get("ligne") == e["ligne"]
                          and k.get("colonne", e["colonne"]) == e["colonne"])
    for e in ecarts:
        if any(match(k, e) for k in ks):
            e["reconnu"] = True
    sans_objet = [k for k in ks if not any(match(k, e) for e in ecarts)]
    ouverts = [e for e in ecarts if not e.get("reconnu")]
    reconnus = len(ecarts) - len(ouverts)
    check = {"nom": "totaux-tableaux",
             "resultat": "non-lance" if not verifies else ("ok" if not ouverts else "avertissement"),
             "detail": f"{verifies} total(s) vérifié(s), {len(ouverts)} écart(s)"
                       + (" : " + ", ".join(f"{e['tableau']} ligne {e['ligne']} col. {e['colonne']} "
                                             f"({e['total']} imprimé, {e['somme']:g} calculé)" for e in ouverts[:8])
                          if ouverts else "")
                       + (f" ; {reconnus} écart(s) de la source reconnu(s)" if reconnus else "")
                       + (" ; écarts reconnus sans objet : "
                          + ", ".join(f"{k['tableau']} ligne {k['ligne']}" for k in sans_objet) if sans_objet else "")}
    return check, ecarts


def table_codes(blocks):
    """Les codes (5 à 7 chiffres) des colonnes « Numéro… » des tableaux : (tableau, ligne, colonne, code)."""
    out = []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = b["tableau"]
        for j, col in enumerate(t["colonnes"]):
            if not CODE_HEADER.match(col or ""):
                continue
            for i, r in enumerate(t["lignes"]):
                c = (r[j] if j < len(r) else "").strip()
                if CODE.match(c):
                    out.append((b["id"], i, j, c))
    return out


def continuite_collection(records, blocks, voisins, prev):
    """Continuité d'une collection annuelle (passe de collection, `rapprochements.passe`).

    `voisins` : {doc-id: ensemble des numéros} des éditions voisines ; `prev` : l'édition précédente.
    - Compte les numéros apparus et disparus depuis l'édition précédente (pour information).
    - Signale les numéros de fiche dont la longueur s'écarte de celle de la collection.
    - Signale les codes cités dans un tableau qui ne sont connus d'aucune édition, mais le
      deviennent avec un zéro de tête (« 40101 » pour « 040101 ») : une coquille de la source.
    """
    nums = {r["numero"] for r in records if r.get("numero")}
    # Une édition qui lit bien moins de fiches que ses voisines a un parseur qui ne la reconnaît pas :
    # aucun autre contrôle ne le voit (pas de fiche, pas d'avertissement de lecture).
    voisines = [len(v) for v in voisins.values() if v]
    if voisines and len(nums) < 0.8 * min(voisines):
        return {"nom": "continuite-collection", "resultat": "avertissement",
                "detail": f"{len(nums)} fiche(s) lue(s), contre {min(voisines)} au moins dans les éditions voisines : "
                          "le parseur ne reconnaît sans doute pas les fiches de cette édition"}, {"trop_peu": True}
    if not nums:
        return {"nom": "continuite-collection", "resultat": "non-lance", "detail": "pas d'enregistrements numérotés"}, {}
    known = set(nums).union(*voisins.values()) if voisins else set(nums)
    lengths = {}
    for n in nums:
        lengths[len(n)] = lengths.get(len(n), 0) + 1
    usual = max(lengths, key=lengths.get)
    bad_len = sorted(n for n in nums if len(n) != usual)
    zero, unknown = [], []
    for tid, i, j, c in table_codes(blocks):
        if c in known:
            continue
        if c.zfill(usual) in known:
            zero.append({"tableau": tid, "ligne": i, "colonne": j, "code": c, "attendu": c.zfill(usual)})
        else:
            unknown.append({"tableau": tid, "ligne": i, "colonne": j, "code": c})
    parts = []
    details = {"zero_de_tete": zero, "codes_inconnus": unknown, "longueur_anormale": bad_len}
    if prev in voisins:
        new, gone = sorted(nums - voisins[prev]), sorted(voisins[prev] - nums)
        details.update(nouveaux=new, disparus=gone, edition_precedente=prev)
        parts.append(f"depuis {prev} : {len(new)} numéro(s) apparu(s), {len(gone)} disparu(s)")
    else:
        parts.append("édition précédente non construite")
    parts.append(f"{len(unknown)} code(s) de tableau inconnu(s) de la collection")
    if zero:
        parts.append(f"{len(zero)} code(s) sans zéro de tête : "
                     + ", ".join(f"{z['tableau']} ligne {z['ligne']} « {z['code']} »" for z in zero[:6]))
    if bad_len:
        parts.append(f"numéros de longueur inhabituelle : {bad_len[:6]}")
    check = {"nom": "continuite-collection", "resultat": "avertissement" if zero or bad_len else "ok",
             "detail": " ; ".join(parts)}
    return check, details


def pagination(empty_pages, blank_pages, known=()):
    """Contrôle `pagination` : chaque page du PDF a au moins un bloc.

    Une page sans bloc dont le contenu n'est pas extractible (un tableau en image, sans couche
    texte) se reconnaît par un signalement `source` : {"controle": "pagination", "pages": [17, 18],
    "constat": "…"}. Seules les pages listées sont reconnues ; une autre page sans bloc reste un
    avertissement. Une page listée qui a retrouvé des blocs est ignorée, comme tout écart reconnu
    qui ne correspond plus à rien, et le détail la cite."""
    ok_pages = {p for k in known if k.get("controle") == "pagination" for p in k.get("pages", [])}
    reconnues = [p for p in empty_pages if p in ok_pages]
    open_ = [p for p in empty_pages if p not in ok_pages]
    sans_objet = sorted(p for p in ok_pages if p not in empty_pages)
    parts = [f"pages sans bloc : {open_}" if open_ else "chaque page a au moins un bloc"
             + (", hors pages reconnues" if reconnues else "")]
    if reconnues:
        parts.append(f"pages sans bloc reconnues (contenu non extrait, absent de la sortie) : {reconnues}")
    if sans_objet:
        parts.append(f"pages reconnues qui ont un bloc (écart sans objet) : {sans_objet}")
    if blank_pages:
        parts.append(f"pages blanches dans le PDF : {blank_pages}")
    return {"nom": "pagination", "resultat": "ok" if not open_ else "avertissement", "detail": " ; ".join(parts)}


# Numéro d'intertitre à deux niveaux au moins (« 3.1 », « 4.1.2. »), suivi d'une majuscule. Un montant
# (« 1.500 »), une date (« 12.03.2015 ») ou une liste « 1. » n'y répondent pas.
INTERTITRE = re.compile(r"^(\d{1,2}(?:\.\d{1,2})+)\.?\s*[A-ZÀÂÇÉÈÊÎÔÛ]")
FIN_PHRASE = re.compile(r"[.;:,]\s*$")


def intertitres_numerotes(blocks):
    """Contrôle `intertitres-numerotes` : un intertitre numéroté n'est pas lu comme un paragraphe.

    Parmi les blocs `titre` et `paragraphe` qui commencent par un numéro « n.n », un paragraphe est
    un intertitre manqué s'il en a l'air (120 caractères au plus, sans ponctuation finale), ou si le
    plus proche de ses frères (« n.n-1 » avant lui, « n.n+1 » après lui) est un titre et qu'il ne
    finit pas par « ; » ou « : » (alinéa de loi numéroté). Le second cas attrape l'intertitre collé à
    sa première phrase. Rend (contrôle, (défauts, blocs numérotés))."""
    nums = []
    for b in blocks:
        m = b["type"] in ("titre", "paragraphe") and INTERTITRE.match(b.get("texte") or "")
        if m:
            nums.append((tuple(int(x) for x in m.group(1).split(".")), b))
    defauts = []
    for j, (k, b) in enumerate(nums):
        t = b["texte"]
        if b["type"] != "paragraphe" or len(t) > 200:
            continue
        manque = len(t) <= 120 and not FIN_PHRASE.search(t)
        if not manque and not re.search(r"[;:]\s*$", t):
            for autres, frere in ((reversed(nums[:j]), k[:-1] + (k[-1] - 1,)), (nums[j + 1:], k[:-1] + (k[-1] + 1,))):
                f = next((x for x in autres if x[0] == frere), None)
                if f and f[1]["type"] == "titre":
                    manque = True
        if manque:
            defauts.append(b["id"])
    detail = (f"{len(nums)} blocs numérotés « n.n » ; " +
              (f"{len(defauts)} intertitre(s) lu(s) comme paragraphe : {defauts[:12]}"
               + (" …" if len(defauts) > 12 else "") if defauts else "aucun intertitre lu comme paragraphe"))
    return ({"nom": "intertitres-numerotes", "resultat": "avertissement" if defauts else "ok", "detail": detail},
            (len(defauts), len(nums)))


UNITE = re.compile(r"(?i)^\(?en (?:milliers|millions|milliards|euros|M€|k€|%)")
MOT = re.compile(r"[^\W\d_]{2,}")


def _forme(c):
    """Forme d'une cellule : millésime, nombre, ou texte."""
    return "annee" if ANNEE.match(c) else "nombre" if value(c) is not None else "texte"


def en_tete_donnees(t):
    """L'en-tête d'un tableau est une rangée de données : chacune de ses cellules, hors de la première
    colonne et hors unité (« En milliers d'euros »), a la forme de sa colonne (millésime, nombre ou texte,
    la plus fréquente dans le corps) et le même premier mot qu'une cellule de cette colonne, sur une rangée
    dont l'intitulé est autre (« NON5 » sur « Saint-Martin », « NON » sur « Wallis et Futuna »)."""
    head, rows = t.get("colonnes") or [], t["lignes"]
    if len(t.get("en_tetes") or []) != 1 or len(rows) < 2:
        return False
    cells = [(j, c.strip()) for j, c in enumerate(head) if j and (c or "").strip()]
    if not cells or any(UNITE.match(c) for _, c in cells):
        return False
    h0 = (head[0] or "").strip()

    def mot(c):
        m = MOT.search(c)
        return m and m.start() == 0 and m.group(0).lower()

    def redite(j, c):
        col = [(r[j] or "").strip() for r in rows if j < len(r) and (r[j] or "").strip()]
        formes = [_forme(v) for v in col]
        # à égalité, la première forme dans l'ordre du tableau (l'ordre d'un `set` change d'une exécution à l'autre)
        if max(dict.fromkeys(formes), key=formes.count, default=None) != _forme(c):
            return False
        return any(j < len(r) and (r[0] or "").strip() not in ("", h0)
                   and ((r[j] or "").strip() == c or (mot(c) and mot((r[j] or "").strip()) == mot(c)))
                   for r in rows)
    return all(redite(j, c) for j, c in cells)


def en_tete_tableaux(blocks):
    """Contrôle `en-tete-tableaux` : l'en-tête d'un tableau n'est pas une rangée de données
    (`en_tete_donnees`). Rend (contrôle, (défauts, tableaux))."""
    tables = [b for b in blocks if b["type"] == "tableau"]
    defauts = [b["id"] for b in tables if en_tete_donnees(b["tableau"])]
    detail = (f"{len(tables)} tableaux ; " +
              (f"{len(defauts)} en-tête(s) lu(s) dans une rangée de données : {defauts[:12]}"
               + (" …" if len(defauts) > 12 else "") if defauts else "aucun en-tête lu dans une rangée de données"))
    return ({"nom": "en-tete-tableaux", "resultat": "avertissement" if defauts else "ok", "detail": detail},
            (len(defauts), len(tables)))


# Contrôles de forme non bloquants (`admission.NON_BLOQUANTS`) : ils comptent leurs cas et en listent le
# détail dans `controles.json`, sous leur nom, pour qu'on relise un échantillon avant de leur fixer un seuil.
FIN_FRAGMENT = re.compile(r"[.!?:;…»)\]]\s*$")
FIN_TITRE_PHRASE = re.compile(r"[.!?…]\s*$")
N_DETAIL = 12
SOUS_LIGNE = re.compile(r"dont\b|[a-z][.)]\s")


def _resultat(nom, cas, base, quoi, aucun):
    ids = list(dict.fromkeys(c["id"] for c in cas))
    detail = (f"{len(cas)} {quoi} sur {base} : {ids[:N_DETAIL]}" + (" …" if len(ids) > N_DETAIL else "")
              if cas else aucun)
    return {"nom": nom, "resultat": "avertissement" if cas else "ok", "detail": detail}, (len(cas), base), cas


def _coupe(a, b):
    """Deux fragments de texte où l'on lit une phrase coupée : le premier finit sans ponctuation et le
    second commence par une minuscule, sans être une sous-ligne « dont … » ni une énumération « b. … »."""
    a, b = (a or "").strip(), (b or "").strip()
    return bool(a and b and b[0].islower() and not FIN_FRAGMENT.search(a) and not SOUS_LIGNE.match(b))


def frontieres(blocks, lignes=None):
    """Contrôle `frontieres` : une limite de bloc correspond à une limite de texte, dans les deux sens.

    - `coupure` : deux blocs consécutifs en ordre de lecture (paragraphe, liste ou titre, en traversant
      les en-têtes de page et les notes, mais pas deux items de liste), ou deux rangées d'un tableau dont
      la seconde n'a qu'une cellule écrite, où le premier fragment finit sans ponctuation et le second
      commence par une minuscule : une phrase coupée en deux blocs ou en deux rangées.
    - `cachee` : dans un paragraphe de texte courant (250 pt de large au moins), une ligne du PDF
      (`lignes` : {page: [(x0, y0, x1, y1, texte)]}) qui s'arrête à plus de 30 pt du bord droit sans
      ponctuation finale, suivie d'une ligne qui commence par une majuscule : deux textes lus en un bloc.
    Rend (contrôle, (cas, blocs de texte + rangées de tableau), cas)."""
    cas, prev, base = [], None, 0
    for b in blocks:
        if b["type"] in ("entete-page", "note"):
            continue
        if b["type"] == "tableau":
            L = b["tableau"]["lignes"]
            base += len(L)
            for i in range(1, len(L)):
                pleines = [j for j, c in enumerate(L[i]) if (c or "").strip()]
                if len(pleines) == 1 and (j := pleines[0]) < len(L[i - 1]) and _coupe(L[i - 1][j], L[i][j]):
                    cas.append({"id": b["id"], "sens": "coupure", "rangee": i,
                                "extrait": f"{str(L[i - 1][j]).strip()[-40:]} | {str(L[i][j]).strip()[:40]}"})
        if b["type"] not in ("paragraphe", "liste", "titre"):
            prev = None
            continue
        base += 1
        if prev and not (prev["type"] == b["type"] == "liste") and _coupe(prev.get("texte"), b.get("texte")):
            cas.append({"id": b["id"], "sens": "coupure", "precedent": prev["id"],
                        "extrait": f"{prev['texte'].strip()[-40:]} | {b['texte'].strip()[:40]}"})
        prev = b
        if b["type"] != "paragraphe" or not b.get("bbox") or not lignes or b["bbox"][2] - b["bbox"][0] < 250:
            continue
        x0, y0, x1, y1 = b["bbox"]
        ls = sorted((ly0, lx0, lx1, t.strip()) for lx0, ly0, lx1, ly1, t in lignes.get(b["page"], ())
                    if t.strip() and x0 - 1 <= (lx0 + lx1) / 2 <= x1 + 1 and y0 - 1 <= (ly0 + ly1) / 2 <= y1 + 1)
        for (ya, _, xa1, a), (yb, _, _, t) in zip(ls, ls[1:]):
            if yb - ya >= 2 and x1 - xa1 > 30 and len(a) > 3 and not FIN_FRAGMENT.search(a) and t[:1].isupper():
                cas.append({"id": b["id"], "sens": "cachee", "extrait": f"{a[-40:]} | {t[:40]}"})
    ch, m, cas = _resultat("frontieres", cas, base, "frontière(s) douteuse(s) (coupure ou frontière cachée)",
                           "chaque limite de bloc tombe sur une limite de texte")
    if cas:
        n = sum(1 for c in cas if c["sens"] == "coupure")
        ch["detail"] = f"coupures : {n}, frontières cachées : {len(cas) - n} ; " + ch["detail"]
    return ch, m, cas


def forme_titres(blocks):
    """Contrôle `forme-titres` : un titre n'est pas une phrase (12 mots ou plus finis par « . ! ? … »)
    et ne commence pas par une minuscule (suite de phrase lue comme titre). Rend (contrôle, (cas, titres), cas)."""
    titres_ = [b for b in blocks if b["type"] == "titre"]
    cas = []
    for b in titres_:
        t = (b.get("texte") or "").strip()
        if (FIN_TITRE_PHRASE.search(t) and len(t.split()) >= 12) or t[:1].islower():
            cas.append({"id": b["id"], "extrait": t[:80]})
    return _resultat("forme-titres", cas, len(titres_), "titre(s) en forme de phrase ou de suite",
                     "aucun titre en forme de phrase ou de suite")


def gabarit(blocks):
    """Contrôle `gabarit` : un même texte court (moins de 150 caractères, chiffres normalisés) à la même
    hauteur (à 4 pt près) sur au moins max(5, 5 % des pages), non typé `entete-page` : un en-tête, un pied
    ou un numéro de page resté dans le corps. Un intertitre numéroté qui revient au même endroit (« Article 3 : »,
    « Article 4 : »), lu en titre avec un numéro différent à chaque fois, n'en est pas un.
    Rend (contrôle, (cas, blocs de texte), cas)."""
    pos, pages, base = collections.defaultdict(list), set(), 0
    for b in blocks:
        pages.add(b["page"])
        if b["type"] not in ("paragraphe", "titre", "liste"):
            continue
        base += 1
        t = (b.get("texte") or "").strip()
        if len(t) < 150 and b.get("bbox"):
            pos[(re.sub(r"\d+", "#", t.lower()), round(b["bbox"][1] / 4))].append(b)
    seuil = max(5, 0.05 * len(pages))
    cas = []
    for (k, y), bs in pos.items():
        if len({b["page"] for b in bs}) < seuil:
            continue
        if all(b["type"] == "titre" for b in bs) and len({b["texte"].strip() for b in bs}) == len(bs):
            continue
        cas += [{"id": b["id"], "extrait": f"« {b['texte'].strip()[:60]} » (y ≈ {y * 4}, {len(bs)} pages)"}
                for b in bs]
    return _resultat("gabarit", cas, base, "bloc(s) de gabarit (en-tête, pied ou numéro de page) dans le corps",
                     "aucun texte de gabarit dans le corps")
