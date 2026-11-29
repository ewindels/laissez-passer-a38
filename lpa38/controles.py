"""Contrôles déterministes sur la sortie : totaux des tableaux, continuité d'une série annuelle.

Ils ne corrigent rien. Ils disent ce qu'un relecteur aurait à vérifier, sans modèle de langue.
"""

import re

NUM = re.compile(r"^[-−–+]?\s?\d{1,3}(?:[   ]\d{3})*(?:,\d+)?$|^[-−–+]?\d+(?:,\d+)?$")
ZERO_LIKE = {"", "-", "–", "ε"}
TOTAL = re.compile(r"(?i)^(sous-)?total")
DONT = re.compile(r"(?i)^dont\b")
CODE = re.compile(r"^\d{5,7}$")
CODE_HEADER = re.compile(r"(?i)^num[ée]ro")


def value(cell):
    """Nombre lu dans une cellule (« 1 289 », « -0,5 »), ou None."""
    c = (cell or "").strip()
    if not NUM.match(c):
        return None
    c = c.replace("−", "-").replace("–", "-")
    return float(re.sub(r"[\s  ]", "", c).replace(",", "."))


def table_values(t):
    """`valeurs` d'un tableau : la valeur numérique de chaque cellule, ou None.

    Une cellule est un nombre si elle n'est faite que d'un nombre (« 1 289 », « 6589 », « -0,5 »).
    Un code (colonne « Numéro… », ou nombre à zéro de tête comme « 040101 ») n'est pas un nombre :
    il garde son zéro dans `lignes`. « nc », « ε », « - », un pourcentage, du texte : None.
    """
    code_cols = {j for j, c in enumerate(t.get("colonnes") or []) if CODE_HEADER.match(c or "")}
    out = []
    for r in t["lignes"]:
        row = []
        for j, c in enumerate(r):
            s = (c or "").strip()
            if j in code_cols or re.match(r"^0\d", s):
                row.append(None)
                continue
            v = value(s)
            row.append(int(v) if v is not None and v.is_integer() and "," not in s else v)
        out.append(row)
    return out


def _label(row):
    return next((c for c in row if c and c.strip()), "").strip()


def _is_group(row):
    return len(row) > 1 and bool(row[0]) and not any(row[1:])


def _sum(rows, j):
    """Somme de la colonne j, ou None si une cellule n'est pas lisible (« nc », « nd »…)."""
    total, n = 0.0, 0
    for r in rows:
        c = r[j] if j < len(r) else ""
        v = value(c)
        if v is None:
            if (c or "").strip() not in ZERO_LIKE:
                return None, 0
            continue
        total += v
        n += 1
    return total, n


def totaux_tableaux(blocks):
    """Pour chaque rangée « Total », la somme des lignes au-dessus doit retomber dessus.

    Les lignes « dont … » sont des détails, pas des termes de la somme. La somme se prend depuis
    la dernière rangée de regroupement, ou depuis le dernier total (un total général couvre
    plusieurs groupes). Une colonne qui contient « nc » ou « nd » n'est pas vérifiable.
    Tolérance : une demi-unité par terme (arrondis), au moins une unité.
    """
    verifies, ecarts = 0, []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        rows = b["tableau"]["lignes"]
        since_group = since_total = 0
        for i, r in enumerate(rows):
            if TOTAL.match(_label(r)):
                for j in range(1, len(r)):
                    tv = value(r[j])
                    if tv is None:
                        continue
                    best, unverifiable = None, False
                    for start in sorted({since_group, since_total}):
                        seg = [x for x in rows[start:i] if not TOTAL.match(_label(x)) and not DONT.match(_label(x))
                               and not _is_group(x)]
                        s, n = _sum(seg, j)
                        if s is None:
                            unverifiable = True
                            continue
                        if n < 2:
                            continue
                        ok = abs(s - tv) <= max(1.0, 0.5 * n)
                        if best is None or ok:
                            best = (ok, s, n)
                        if ok:
                            break
                    # un écart n'est sûr que si toutes les lectures possibles du total sont vérifiables
                    if best is None or (not best[0] and unverifiable):
                        continue
                    verifies += 1
                    if not best[0]:
                        ecarts.append({"tableau": b["id"], "ligne": i, "colonne": j, "total": r[j],
                                       "somme": round(best[1], 3), "termes": best[2]})
                since_total = since_group = i + 1
            elif _is_group(r):
                since_group = i + 1
    check = {"nom": "totaux-tableaux",
             "resultat": "non-lance" if not verifies else ("ok" if not ecarts else "avertissement"),
             "detail": f"{verifies} total(s) vérifié(s), {len(ecarts)} écart(s)"
                       + (" : " + ", ".join(f"{e['tableau']} ligne {e['ligne']} col. {e['colonne']} "
                                             f"({e['total']} imprimé, {e['somme']:g} calculé)" for e in ecarts[:8])
                          if ecarts else "")}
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


def continuite_serie(entry, records, blocks, voisins):
    """Continuité d'une collection annuelle.

    `voisins` : {doc-id: ensemble des numéros} pour les éditions liées déjà construites.
    - Compte les numéros apparus et disparus depuis l'édition précédente (pour information).
    - Signale les numéros de fiche dont la longueur s'écarte de celle de la série.
    - Signale les codes cités dans un tableau qui ne sont connus d'aucune édition, mais le
      deviennent avec un zéro de tête (« 40101 » pour « 040101 ») : une coquille de la source.
    """
    nums = {r["numero"] for r in records if r.get("numero")}
    if not nums:
        return {"nom": "continuite-serie", "resultat": "non-lance", "detail": "pas d'enregistrements numérotés"}, {}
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
    prev = next((l["cible"] for l in entry.get("liens", []) if l["type"] == "edition-precedente"), None)
    parts = []
    details = {"zero_de_tete": zero, "codes_inconnus": unknown, "longueur_anormale": bad_len}
    if prev in voisins:
        new, gone = sorted(nums - voisins[prev]), sorted(voisins[prev] - nums)
        details.update(nouveaux=new, disparus=gone, edition_precedente=prev)
        parts.append(f"depuis {prev} : {len(new)} numéro(s) apparu(s), {len(gone)} disparu(s)")
    else:
        parts.append("édition précédente non construite")
    parts.append(f"{len(unknown)} code(s) de tableau inconnu(s) de la série")
    if zero:
        parts.append(f"{len(zero)} code(s) sans zéro de tête : "
                     + ", ".join(f"{z['tableau']} ligne {z['ligne']} « {z['code']} »" for z in zero[:6]))
    if bad_len:
        parts.append(f"numéros de longueur inhabituelle : {bad_len[:6]}")
    check = {"nom": "continuite-serie", "resultat": "avertissement" if zero or bad_len else "ok",
             "detail": " ; ".join(parts)}
    return check, details


CHIFFRAGE_HEADER = re.compile(r"(?i)chiffrage\D*((?:19|20)\d\d)")


def coherence_chiffrages(records, blocks, known=()):
    """Le chiffrage d'une fiche et celui des tableaux récapitulatifs disent la même chose.

    Les tableaux dont une colonne s'intitule « Chiffrage 2025 » (annexes des *Voies et moyens*)
    reprennent, numéro par numéro, le chiffrage des fiches. Un écart vient d'une erreur
    d'extraction (colonne décalée, chiffres collés) ou d'une incohérence de la source : les deux
    méritent d'être vus. On compare la valeur lue, sinon le texte imprimé (« nc », « ε »).
    """
    by_num = {r["numero"]: r for r in records if r.get("numero") and r.get("chiffrages")}
    if not by_num:
        return {"nom": "coherence-chiffrages", "resultat": "non-lance", "detail": "pas de fiches chiffrées"}, []
    compared, seen, ecarts = 0, set(), []
    for b in blocks:
        if b["type"] != "tableau":
            continue
        t = b["tableau"]
        jc = next((j for j, c in enumerate(t["colonnes"]) if CHIFFRAGE_HEADER.search(c or "")), None)
        if jc is None:
            continue
        year = int(CHIFFRAGE_HEADER.search(t["colonnes"][jc]).group(1))
        jn = next((j for j, c in enumerate(t["colonnes"]) if CODE_HEADER.match(c or "")), 0)
        for i, r in enumerate(t["lignes"]):
            num = (r[jn] if jn < len(r) else "").strip()
            rec = by_num.get(num)
            if not CODE.match(num) or not rec:
                continue
            ch = next((c for c in rec["chiffrages"] if c.get("annee") == year), None)
            if not ch:
                continue
            cell = (r[jc] if jc < len(r) else "").strip()
            v = value(cell)
            compared += 1
            seen.add(num)
            if v is not None and ch.get("valeur") is not None:
                same = abs(v - ch["valeur"]) < 1e-9
            else:
                same = re.sub(r"\s", "", cell) == re.sub(r"\s", "", str(ch.get("brut", "")))
            if not same:
                ecarts.append({"tableau": b["id"], "ligne": i, "numero": num, "annee": year,
                               "tableau_imprime": cell, "fiche_imprime": ch.get("brut")})
    if not compared:
        return {"nom": "coherence-chiffrages", "resultat": "non-lance",
                "detail": "aucun tableau « Chiffrage <année> » à comparer"}, []
    missing = len(set(by_num) - seen)
    ok_keys = {(k.get("numero"), k.get("tableau")) for k in known if k.get("controle") == "coherence-chiffrages"}
    for e in ecarts:
        if (e["numero"], e["tableau"]) in ok_keys or (e["numero"], None) in ok_keys:
            e["reconnu"] = True
    n_known = sum(1 for e in ecarts if e.get("reconnu"))
    open_ = [e for e in ecarts if not e.get("reconnu")]
    check = {"nom": "coherence-chiffrages", "resultat": "ok" if not open_ else "avertissement",
             "detail": f"{compared} chiffrage(s) comparé(s) entre fiches et tableaux, {len(open_)} écart(s)"
                       + (f" et {n_known} écart(s) de la source reconnu(s)" if n_known else "")
                       + f" ; {missing} fiche(s) absente(s) des tableaux"
                       + (" : " + ", ".join(f"{e['numero']} ({e['tableau']} « {e['tableau_imprime']} », "
                                             f"fiche « {e['fiche_imprime']} »)" for e in open_[:6]) if open_ else "")}
    return check, ecarts
