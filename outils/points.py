"""Lit, vérifie et compile les points figés du corpus (`points/`, voir `docs/points.md`).

Un fichier `points/<fonds>/<série ou année>/<id>.tsv` par document. Ce module ne dépend que de la bibliothèque
standard, de `outils/format.py` et de `outils/vocabulaires.py`.
"""

import collections
import hashlib
import json
import math
import pathlib
import re

from outils import format as fmt
from outils import vocabulaires

RACINE = pathlib.Path(__file__).resolve().parent.parent
ENTETE = "tableau\trangee\tcolonne\tvaleur\tfacteur\ttags"
CLES_ENTIERES = {"exercice", "edition", "maquette"}
CLE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# Le signe peut être suivi d'une espace (« - 0,1 »), fréquent dans l'imprimé.
NUM_FR = re.compile(r"^[−–\-+]? ?\d{1,3}(?:[\s\u00a0\u202f]\d{3})*(?:,\d+)?$|^[−–\-+]? ?\d+(?:,\d+)?$")
NUM_DOT = re.compile(r"^[−–\-+]? ?\d+\.\d+$")
NUM_POINTS = re.compile(r"^[−–\-+]?\d{1,3}(?:\.\d{3}){2,}$")
NUM_POINT = re.compile(r"^[−–\-+]?\d{1,3}\.\d{3}$")
NOTE_FIN = re.compile(r"(?:\s*\([^)]*\)|\s*\*+)+$")
# « 6,4 Md€ », « 46 M € », « 461 euros », « 3 millions d'euros » : l'échelle est dans le facteur du point.
# « 85 h », « 61 heures », « 4,2 mois » : une durée.
UNITE_FIN = re.compile(
    r"(?<=\d)\s*(?:(?:Mds?|M|k)?\s?(?:€|[Ee]uros?)|(?:milliers?|millions?|milliards?)\s+d['’]\s?euros?|h|heures?|mois)$"
)
COMPARATEURS = (
    (re.compile(r"^(?:>=|≥|⩾)\s*"), "superieur-ou-egal"),
    (re.compile(r"^(?:<=|≤|⩽)\s*"), "inferieur-ou-egal"),
    (re.compile(r"^>\s*"), "superieur"),
    (re.compile(r"^<\s*"), "inferieur"),
)


NUM_POINTS_DEBUT = re.compile(r"^[−–\-+]?\d{1,3}(?:\.\d{3}){2,}(?=\s|$)")
NUM_POINT_DEBUT = re.compile(r"^[−–\-+]?\d{1,3}\.\d{3}(?=\s|$)")
NUM_FR_DEBUT = re.compile(
    r"^[−–\-+]? ?\d{1,3}(?:[\s\u00a0\u202f]\d{3})*(?:,\d+)?(?=\s|$)|^[−–\-+]? ?\d+(?:,\d+)?(?=\s|$)"
)
NUM_DOT_DEBUT = re.compile(r"^[−–\-+]? ?\d+\.\d+(?=\s|$)")


def extraire_valeur_debut(texte, point_milliers=False):
    """`(nombre, comparateur, morceau_nombre)` lus en tête d'un champ texte (« 17 079 Entreprises »,
    « 1,27 Millions », « 6.500 »), ou `(None, None, None)`.
    Avec `point_milliers=True`, un point unique suivi de trois chiffres (« 6.500 ») est lu comme
    séparateur de milliers plutôt que décimal (fallback utilisé par `compiler`)."""
    c = (texte or "").strip()
    comp = None
    for motif, nom in COMPARATEURS:
        m = motif.match(c)
        if m:
            comp = nom
            c = c[m.end():].strip()
            break
    if c.startswith((r"\+", r"\-")):
        c = c[1:]
    if m := NUM_POINTS_DEBUT.match(c):
        raw = m.group(0)
        s = raw.replace(".", "")
    elif point_milliers and (m := NUM_POINT_DEBUT.match(c)):
        raw = m.group(0)
        s = raw.replace(".", "")
    elif m := NUM_DOT_DEBUT.match(c):
        raw = s = m.group(0)
    elif m := NUM_FR_DEBUT.match(c):
        raw = s = m.group(0)
    else:
        return None, None, None
    s = s.replace("−", "-").replace("–", "-")
    return float(re.sub(r"[\s\u00a0\u202f]", "", s).replace(",", ".")), comp, raw


def extraire_valeur(cellule, point_milliers=False):
    """`(nombre, comparateur)` lus dans une cellule (« >1 », « 19.7 », « \\+4% », « 1 (provisoire) »,
    « 6,4 Md€ »), ou `(None, None)`. Avec `point_milliers=True`, un point unique suivi de trois chiffres
    est lu comme séparateur de milliers (fallback utilisé par `compiler`)."""
    c = (cellule or "").strip()
    comp = None
    for motif, nom in COMPARATEURS:
        m = motif.match(c)
        if m:
            comp = nom
            c = c[m.end():].strip()
            break
    c = UNITE_FIN.sub("", NOTE_FIN.sub("", c).strip())
    if c.endswith("%"):
        c = c[:-1].strip()
    if c.startswith((r"\+", r"\-")):
        c = c[1:]
    if NUM_POINTS.match(c) or (point_milliers and NUM_POINT.match(c)):
        c = c.replace(".", "")
    elif NUM_DOT.match(c):
        pass
    elif not NUM_FR.match(c):
        return None, None
    c = c.replace("−", "-").replace("–", "-")
    return float(re.sub(r"[\s\u00a0\u202f]", "", c).replace(",", ".")), comp


def nombre(cellule, point_milliers=False):
    """Nombre français lu dans une cellule (« 1 289 », « -0,5 », « 9.228.962.631 »), ou None.
    Avec `point_milliers=True`, un point unique suivi de trois chiffres est lu comme séparateur de milliers."""
    c = (cellule or "").strip()
    if c.endswith("%"):
        c = c[:-1].strip()
    if NUM_POINTS.match(c) or (point_milliers and NUM_POINT.match(c)):
        c = c.replace(".", "")
    elif not NUM_FR.match(c):
        return None
    c = c.replace("−", "-").replace("–", "-")
    return float(re.sub(r"[\s\u00a0\u202f]", "", c).replace(",", "."))


def _rangee_erratum(t, k, libelle):
    cell = t["lignes"][k][0].strip() if t["lignes"][k] else ""
    if libelle in (cell, cell.lstrip("› ").strip(), (t["rangees"][k].get("chemin") or [""])[-1]):
        return True
    textes = [c.strip().lstrip("› ").strip() for c in t["lignes"][k] if c.strip() and nombre(c) is None]
    return libelle in textes or libelle == " ".join(x for x in textes if x)


def _tables_et_champs(blocs):
    tables, champs_blocs = {}, {}
    for b in fmt.iterer_blocs(blocs):
        if b["type"] == "tableau":
            tables[b["tableau"]["id"]] = b["tableau"]
        elif b["type"] == "figure" and b["figure"].get("lignes"):
            tables[b["figure"]["id"]] = b["figure"]
        elif b["type"] == "champs":
            champs_blocs[b["id"]] = b["champs"]
    return tables, champs_blocs


def cellules_erratum(er, t):
    """Les cellules `(rangée, colonne)` du tableau `t` que désigne la `cellule` d'un erratum."""
    libelle, chemin = er["cellule"]
    js = [j for j, c in enumerate(t["chemins"]) if " › ".join(c) == chemin]
    return [
        (k, j)
        for k, ligne in enumerate(t["lignes"])
        if _rangee_erratum(t, k, libelle)
        for j in js
        if j < len(ligne) and ligne[j].strip() == str(er["imprime"])
    ]


def ecarts_sans_correction(meta, blocs):
    """Les cellules `(tableau, rangée, colonne)` des errata sans `correct` : la source s'y contredit, et la valeur
    juste n'est pas connue."""
    tables, _ = _tables_et_champs(blocs)
    return {
        (er["tableau"], k, j)
        for er in meta.get("errata") or ()
        if "correct" not in er and er.get("cellule") and er.get("tableau") in tables
        for k, j in cellules_erratum(er, tables[er["tableau"]])
    }


def appliquer_errata(meta, blocs):
    """Applique les `errata` de l'en-tête aux blocs lus par `format.lire`. Un erratum sans `correct` ne change rien."""
    tables, champs_blocs = _tables_et_champs(blocs)
    for er in meta.get("errata") or ():
        if "correct" not in er:
            continue
        imp, cor = str(er["imprime"]), str(er["correct"])
        t = tables.get(er.get("tableau"))
        ch = champs_blocs.get(er.get("tableau"))
        if t is not None and er.get("cellule"):
            for k, j in cellules_erratum(er, t):
                t["lignes"][k][j] = cor
        elif t is not None:
            for c in t["chemins"]:
                for s, x in enumerate(c):
                    if x == imp:
                        c[s] = cor
            for ligne in t["lignes"]:
                for j, x in enumerate(ligne):
                    if x.strip() == imp:
                        ligne[j] = cor
        elif ch is not None:
            for item in ch:
                if imp in item["libelle"]:
                    item["libelle"] = item["libelle"].replace(imp, cor)
                if imp in item["valeur"]:
                    item["valeur"] = item["valeur"].replace(imp, cor)
        else:
            for b in fmt.iterer_blocs(blocs):
                if b.get("page") != er.get("page"):
                    continue
                if imp in (b.get("texte") or ""):
                    b["texte"] = b["texte"].replace(imp, cor)
                if b["type"] == "champs":
                    for item in b["champs"]:
                        if imp in item["libelle"]:
                            item["libelle"] = item["libelle"].replace(imp, cor)
                        if imp in item["valeur"]:
                            item["valeur"] = item["valeur"].replace(imp, cor)


def _lire_tags(tags_s, n, erreurs, obligatoire=True):
    if not tags_s:
        if obligatoire:
            erreurs.append(f"ligne {n} : au moins un tag requis")
            return None
        return {}
    tags, cles_lues = {}, []
    for item in tags_s.split(" "):
        if ":" not in item:
            erreurs.append(f"ligne {n} : tag mal formé ({item!r}, attendu clé:valeur)")
            return None
        cle, sval = item.split(":", 1)
        if not CLE.fullmatch(cle) or not sval or ":" in sval:
            erreurs.append(f"ligne {n} : tag invalide ({item!r})")
            return None
        if cle in tags:
            erreurs.append(f"ligne {n} : clé répétée ({cle})")
            return None
        if cle in CLES_ENTIERES:
            try:
                tags[cle] = int(sval)
            except ValueError:
                erreurs.append(f"ligne {n} : {cle} doit être un entier ({sval!r})")
                return None
        else:
            tags[cle] = sval
        cles_lues.append(cle)
    if cles_lues != sorted(cles_lues):
        erreurs.append(f"ligne {n} : les tags doivent être triés par clé")
        return None
    return tags


def lire(texte):
    """Lit un fichier `.tsv` de points (avec ou sans lignes de portée `*`). Rend `(points, erreurs)`."""
    if "\r" in texte:
        return [], ["fins de ligne CRLF interdites (utiliser LF)"]
    lignes = texte.splitlines()
    if not lignes or lignes[0] != ENTETE:
        return [], [f"en-tête attendu : {ENTETE!r}"]
    bruts, erreurs = [], []
    portee_doc = None
    portee_tab, portee_col, portee_ran = {}, {}, {}
    portees_lignes = {}
    precedent = None

    for n, ligne in enumerate(lignes[1:], start=2):
        if not ligne:
            erreurs.append(f"ligne {n} : ligne vide interdite")
            continue
        champs = ligne.split("\t")
        if len(champs) != 6:
            erreurs.append(f"ligne {n} : 6 colonnes attendues, {len(champs)} trouvées")
            continue
        tab, r_s, c_s, v_s, k_s, tags_s = champs
        if not tab or any(ch.isspace() for ch in tab):
            erreurs.append(f"ligne {n} : identifiant de tableau invalide ({tab!r})")
            continue

        r_star, c_star = r_s == "*", c_s == "*"
        try:
            r = None if r_star else int(r_s)
            c = None if c_star else int(c_s)
            if (r is not None and r < 0) or (c is not None and c < 0):
                raise ValueError
        except ValueError:
            erreurs.append(f"ligne {n} : rangee/colonne doivent être des entiers positifs ou nuls, ou `*`")
            continue

        if tab == "*":
            if not (r_star and c_star):
                erreurs.append(f"ligne {n} : tableau `*` impose rangee=`*` et colonne=`*`")
                continue
            rang, pos = -1, ("", -1, -1, -1)
        elif r_star and c_star:
            rang, pos = 0, (tab, 0, -1, -1)
        elif r_star:
            rang, pos = 1, (tab, 1, -1, c)
        elif c_star:
            rang, pos = 2, (tab, 2, r, -1)
        else:
            rang, pos = 3, (tab, 3, r, c)

        if precedent is not None and pos <= precedent:
            erreurs.append(
                f"ligne {n} : ordre strict (tableau, portée, rangee, colonne) violé ou doublon ({tab} {r_s} {c_s})"
            )
            continue
        precedent = pos

        if rang < 3:
            if v_s != "" or k_s != "":
                erreurs.append(f"ligne {n} : valeur et facteur doivent être vides sur une ligne `*`")
                continue
            tags = _lire_tags(tags_s, n, erreurs, obligatoire=True)
            if tags is None:
                continue
            if rang == -1:
                portee_doc = tags
                portees_lignes[("*", "*", "*")] = n
            elif rang == 0:
                portee_tab[tab] = tags
                portees_lignes[(tab, "*", "*")] = n
            elif rang == 1:
                portee_col[(tab, c)] = tags
                portees_lignes[(tab, "*", c)] = n
            else:
                portee_ran[(tab, r)] = tags
                portees_lignes[(tab, r, "*")] = n
            continue

        try:
            val = float(v_s)
            if not math.isfinite(val):
                raise ValueError
        except ValueError:
            erreurs.append(f"ligne {n} : valeur numérique invalide ({v_s!r})")
            continue
        if k_s == "":
            fac = 1.0
        else:
            try:
                fac = float(k_s)
                if not math.isfinite(fac) or fac <= 0 or fac == 1.0:
                    raise ValueError
            except ValueError:
                erreurs.append(f"ligne {n} : facteur invalide ({k_s!r}, laisser vide si 1)")
                continue
        cell_tags = _lire_tags(tags_s, n, erreurs, obligatoire=False)
        if cell_tags is None:
            continue
        bruts.append((n, tab, r, c, val, fac, cell_tags))

    out = []
    utilisees = set()
    for n, tab, r, c, val, fac, cell_tags in bruts:
        tags = {}
        conflit = False
        for clef_portee, source in (
            (("*", "*", "*"), portee_doc),
            ((tab, "*", "*"), portee_tab.get(tab)),
            ((tab, "*", c), portee_col.get((tab, c))),
            ((tab, r, "*"), portee_ran.get((tab, r))),
            (None, cell_tags),
        ):
            if not source:
                continue
            if clef_portee is not None:
                utilisees.add(clef_portee)
            for k, v in source.items():
                if k in tags:
                    erreurs.append(f"ligne {n} : clé `{k}` définie dans plusieurs portées ({tab} r{r} c{c})")
                    conflit = True
                    break
                tags[k] = v
            if conflit:
                break
        if conflit:
            continue
        if not tags:
            erreurs.append(f"ligne {n} : au moins un tag requis")
            continue
        out.append(
            {
                "tableau": tab,
                "rangee": r,
                "colonne": c,
                "valeur": val,
                "facteur": fac,
                "tags": dict(sorted(tags.items())),
                "ligne": n,
            }
        )

    for clef_portee, n in portees_lignes.items():
        if clef_portee not in utilisees:
            tab, r_s, c_s = clef_portee
            erreurs.append(f"ligne {n} : portée `{tab} {r_s} {c_s}` inutilisée")

    return out, erreurs


def _fmt_nombre(v):
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def _fmt_tags(tags):
    return " ".join(f"{k}:{v}" for k, v in sorted(tags.items()))


def elaguer_tags_deduits(tags, vocs):
    """Retire de `tags` les paires déjà déduites par la hiérarchie (`sous-action` -> `action` -> `programme`),
    `implique` ou les règles de `ligne-recette` (en O(len(tags)), sans changer le résultat de `resoudre_tags`)."""
    deduits = {}
    sa = tags.get("sous-action")
    if sa is not None and re.fullmatch(r"p\d{3}-\d{2}-\d{2}", str(sa)):
        deduits["action"] = str(sa)[:7]
        deduits["programme"] = str(sa)[:4]
    act = tags.get("action")
    if act is not None and re.fullmatch(r"p\d{3}-\d{2}", str(act)):
        deduits["programme"] = str(act)[:4]
    if "ligne-recette" in tags:
        for rk, rv in _regles("ligne-recette", tags["ligne-recette"], vocs).items():
            deduits[rk] = rv
    # Propager `implique` à partir des clés non déduites (et des valeurs déduites)
    sources = dict(tags)
    sources.update(deduits)
    for k, v in sources.items():
        val = (vocs.get(k, {}).get("valeurs") or {}).get(v)
        if val:
            for ik, iv in (val.get("implique") or {}).items():
                if ik != k:
                    deduits[ik] = iv
    return {k: v for k, v in tags.items() if deduits.get(k) != v}


def ecrire(points, vocs=None):
    """Sérialise une liste de points (`tableau`, `rangee`, `colonne`, `valeur`, `facteur`, `tags`) en TSV
    canonique factorisé par document, tableau, colonne et rangée (`docs/points.md`).
    Si `vocs` est fourni, omet les tags déjà déduits par le vocabulaire (`elaguer_tags_deduits`)."""
    par_tab = collections.defaultdict(list)
    vus = set()
    for p in sorted(points, key=lambda x: (x["tableau"], x["rangee"], x["colonne"])):
        pos = (p["tableau"], p["rangee"], p["colonne"])
        if pos in vus:
            continue
        vus.add(pos)
        if vocs is not None:
            p = {**p, "tags": elaguer_tags_deduits(p["tags"], vocs)}
        par_tab[p["tableau"]].append(p)

    lignes = [ENTETE]
    doc_comm = (
        dict(set.intersection(*(set(p["tags"].items()) for tpts in par_tab.values() for p in tpts)))
        if len(par_tab) >= 2
        else {}
    )
    if doc_comm:
        lignes.append(f"*\t*\t*\t\t\t{_fmt_tags(doc_comm)}")

    for tab, tpts in sorted(par_tab.items()):
        t_comm = (
            {
                k: v
                for k, v in set.intersection(*(set(p["tags"].items()) for p in tpts))
                if k not in doc_comm
            }
            if len(tpts) >= 2
            else {}
        )
        if t_comm:
            lignes.append(f"{tab}\t*\t*\t\t\t{_fmt_tags(t_comm)}")

        par_col = collections.defaultdict(list)
        for p in tpts:
            par_col[p["colonne"]].append(p)
        c_comm = {}
        for c, cpts in sorted(par_col.items()):
            cc = (
                {
                    k: v
                    for k, v in set.intersection(*(set(p["tags"].items()) for p in cpts))
                    if k not in doc_comm and k not in t_comm
                }
                if len(cpts) >= 2
                else {}
            )
            c_comm[c] = cc
            if cc:
                lignes.append(f"{tab}\t*\t{c}\t\t\t{_fmt_tags(cc)}")

        par_ran = collections.defaultdict(list)
        for p in tpts:
            par_ran[p["rangee"]].append(p)
        r_comm = {}
        for r, rpts in sorted(par_ran.items()):
            cles_cols = {k for p in rpts for k in c_comm[p["colonne"]]}
            rc = (
                {
                    k: v
                    for k, v in set.intersection(*(set(p["tags"].items()) for p in rpts))
                    if k not in doc_comm and k not in t_comm and k not in cles_cols
                }
                if len(rpts) >= 2
                else {}
            )
            r_comm[r] = rc
            if rc:
                lignes.append(f"{tab}\t{r}\t*\t\t\t{_fmt_tags(rc)}")

        for p in tpts:
            propres = {
                k: v
                for k, v in p["tags"].items()
                if k not in doc_comm
                and k not in t_comm
                and k not in c_comm[p["colonne"]]
                and k not in r_comm[p["rangee"]]
            }
            k_str = "" if p["facteur"] == 1.0 else _fmt_nombre(p["facteur"])
            lignes.append(
                f"{tab}\t{p['rangee']}\t{p['colonne']}\t{_fmt_nombre(p['valeur'])}\t{k_str}\t{_fmt_tags(propres)}"
            )
    return "\n".join(lignes) + "\n"


def _impliques(tags, voc):
    for _ in range(3):
        for cle, vid in list(tags.items()):
            v = (voc.get(cle, {}).get("valeurs") or {}).get(vid)
            for k, val in ((v or {}).get("implique") or {}).items():
                tags.setdefault(k, val)
    return tags


def _regles(cle, code, voc):
    out = {}
    for r in voc.get(cle, {}).get("regles", ()):
        if re.fullmatch(r["motif"], str(code)):
            out.update(r.get("implique") or {})
    return out


def _remplacer(tags, voc):
    """Le dernier code à la place d'un code renuméroté (règles `remplace-par`)."""
    for cle, code in tags.items():
        for r in voc.get(cle, {}).get("regles", ()):
            if "remplace-par" in r and re.fullmatch(r["motif"], str(code)):
                tags[cle] = r["remplace-par"]
                break
    return tags


def _reciproques(tags, voc):
    if "ligne-recette" in tags:
        return tags
    for r in voc.get("ligne-recette", {}).get("regles", ()):
        if r.get("reciproque"):
            attendu = _impliques(_regles("ligne-recette", r["motif"], voc), voc)
            if all(tags.get(k) == v for k, v in attendu.items()):
                tags["ligne-recette"] = r["motif"]
    return tags


def _rattachement(tags, voc):
    return {
        k
        for k in tags
        if any(c in tags for c in (voc.get(k, {}).get("rattachement-avec") or ()))
    }


def resoudre_tags(tags, vocs):
    """Résout tous les tags déduits d'un point (`remplace-par`, hiérarchie budgétaire
    `sous-action` -> `action` -> `programme`, règles, `implique` et `reciproque`) sans muter l'entrée."""
    out = _remplacer(dict(tags), vocs)
    sa = out.get("sous-action")
    if sa is not None and re.fullmatch(r"p\d{3}-\d{2}-\d{2}", str(sa)):
        out.setdefault("action", str(sa)[:7])
    act = out.get("action")
    if act is not None and re.fullmatch(r"p\d{3}-\d{2}", str(act)):
        out.setdefault("programme", str(act)[:4])
    if "ligne-recette" in out:
        for k, v in _regles("ligne-recette", out["ligne-recette"], vocs).items():
            out.setdefault(k, v)
    return _reciproques(_impliques(out, vocs), vocs)


def tolerance(brut, k):
    """La moitié du dernier chiffre imprimé, dans l'unité canonique."""
    c = UNITE_FIN.sub("", NOTE_FIN.sub("", (brut or "").strip()).strip())
    m = re.search(r"[.,](\d+)\s*%?\s*$", c)
    return 0.5 * 10 ** -(len(m.group(1)) if m else 0) * k


def empreinte(sens):
    return hashlib.sha1(
        json.dumps(sorted(sens.items()), ensure_ascii=False).encode()
    ).hexdigest()[:16]


def charger_vocabulaires(racine=None):
    racine = pathlib.Path(racine or RACINE)
    dossier = racine / vocabulaires.DOSSIER
    textes = {f.name: f.read_text(encoding="utf-8") for f in sorted(dossier.glob("*.yaml"))}
    vocs, _ = vocabulaires.lire(textes)
    return vocs


def compiler(doc_id, tsv_texte, md_texte, vocs):
    """Vérifie le `.tsv` contre le Markdown (`format.lire` + errata) et compile les points complets.

    Rend `(points_complets, erreurs)`.
    """
    bruts, erreurs = lire(tsv_texte)
    if erreurs:
        return [], erreurs
    try:
        meta, blocs = fmt.lire(md_texte)
    except fmt.ErreurFormat as e:
        return [], [f"Markdown illisible : {e}"]
    appliquer_errata(meta, blocs)
    tables, champs_blocs = _tables_et_champs(blocs)

    out = []
    for p in bruts:
        n = p["ligne"]
        r, c = p["rangee"], p["colonne"]
        t = tables.get(p["tableau"])
        ch = champs_blocs.get(p["tableau"])
        if t is not None:
            if r >= len(t["lignes"]) or c >= len(t["lignes"][r]):
                erreurs.append(f"ligne {n} : cellule hors limites ({p['tableau']} r{r} c{c})")
                continue
            brut = t["lignes"][r][c]
            brut_tol = brut
            val_md, comp_md = extraire_valeur(brut)
            if val_md is None or round(val_md * p["facteur"], 6) != round(p["valeur"], 6):
                alt, alt_comp = extraire_valeur(brut, point_milliers=True)
                if alt is not None and round(alt * p["facteur"], 6) == round(p["valeur"], 6):
                    val_md, comp_md = alt, alt_comp
                else:
                    erreurs.append(
                        f"ligne {n} : désaccord avec le Markdown ({p['tableau']} r{r} c{c}) : "
                        f"{brut!r} × {p['facteur']:g} != {p['valeur']:g}"
                    )
                    continue
        elif ch is not None:
            if c != 0 or r >= len(ch):
                erreurs.append(f"ligne {n} : champ hors limites ({p['tableau']} r{r} c{c})")
                continue
            brut = ch[r]["valeur"]
            val_md, comp_md, brut_tol = extraire_valeur_debut(brut)
            if val_md is None or round(val_md * p["facteur"], 6) != round(p["valeur"], 6):
                alt, alt_comp, alt_raw = extraire_valeur_debut(brut, point_milliers=True)
                if alt is not None and round(alt * p["facteur"], 6) == round(p["valeur"], 6):
                    val_md, comp_md, brut_tol = alt, alt_comp, alt_raw
                else:
                    erreurs.append(
                        f"ligne {n} : désaccord avec le Markdown ({p['tableau']} r{r} c{c}) : "
                        f"{brut!r} × {p['facteur']:g} != {p['valeur']:g}"
                    )
                    continue
        else:
            erreurs.append(f"ligne {n} : bloc {p['tableau']} introuvable dans le Markdown")
            continue

        tags = resoudre_tags(p["tags"], vocs)
        if "sous-action" in tags and "action" in tags and str(tags["sous-action"])[:7] != str(tags["action"]):
            erreurs.append(
                f"ligne {n} : sous-action:{tags['sous-action']} incohérente avec action:{tags['action']}"
            )
            continue
        if "action" in tags and "programme" in tags and str(tags["action"])[:4] != str(tags["programme"]):
            erreurs.append(
                f"ligne {n} : action:{tags['action']} incohérente avec programme:{tags['programme']}"
            )
            continue
        if comp_md != tags.get("comparateur"):
            erreurs.append(
                f"ligne {n} : comparateur en désaccord avec le Markdown ({p['tableau']} r{r} c{c}) : "
                f"{brut!r} implique {comp_md or 'aucun'}, tag={tags.get('comparateur') or 'aucun'}"
            )
            continue
        if "maquette" in tags and ("etape" not in tags or tags["maquette"] == tags.get("exercice")):
            erreurs.append(f"ligne {n} : une maquette va avec une etape, et n'est pas celle de l'exercice")

        invalide = False
        for k in sorted(tags):
            vk = vocs.get(k) or {}
            for autre in vk.get("exclusif-avec") or ():
                if autre in tags:
                    erreurs.append(f"ligne {n} : {k} et {autre} sont exclusifs")
                    invalide = True
                    break
            if invalide:
                break
            for req_k, req_v in (vk.get("avec") or {}).items():
                if req_k not in tags or (req_v is not None and tags.get(req_k) != req_v):
                    attendu = f"{req_k}:{req_v}" if req_v is not None else req_k
                    erreurs.append(f"ligne {n} : {k} va toujours avec {attendu}")
                    invalide = True
                    break
            if invalide:
                break
        if invalide:
            continue
        if ("edition" in tags) != ("publication" in tags):
            erreurs.append(f"ligne {n} : edition et publication vont toujours ensemble")
            continue
        if "etape" not in tags and "edition" not in tags and tags.get("statut") in ("prevision", "objectif"):
            erreurs.append(f"ligne {n} : une prévision ou un objectif sans etape a une edition et une publication")
            continue
        if "unite" not in tags:
            erreurs.append(f"ligne {n} : tout point a une unite")
            continue
        if "grandeur" not in tags and "indicateur" not in tags:
            erreurs.append(f"ligne {n} : un point porte soit grandeur, soit indicateur (pas les deux ni aucun)")
            continue
        calc = tags.get("calcul")
        if calc:
            imp_u = ((vocs.get("calcul", {}).get("valeurs") or {}).get(calc) or {}).get("implique", {}).get("unite")
            if imp_u and tags.get("unite") != imp_u:
                erreurs.append(f"ligne {n} : calcul:{calc} impose unite:{imp_u} (reçu {tags.get('unite')})")
                continue
        if calc == "part" and (tags.get("grandeur") or "").startswith(("part-", "taux-")):
            erreurs.append(
                f"ligne {n} : calcul:part ne se combine pas avec une grandeur déjà exprimée en part ou taux ({tags['grandeur']})"
            )
            continue
        hors = _rattachement(tags, vocs)
        sens = {a: b for a, b in tags.items() if a not in hors}
        ratt = {a: tags[a] for a in sorted(hors)}
        out.append(
            {
                "id": empreinte(sens),
                "sens": sens,
                "rattachement": ratt,
                "valeur": round(p["valeur"], 6),
                "tolerance": tolerance(brut_tol, p["facteur"]),
                "doc": doc_id,
                "tableau": p["tableau"],
                "rangee": r,
                "colonne": c,
                "brut": brut,
            }
        )
    return out, erreurs


def verifier(fichiers=None):
    """{chemin: [erreurs]} des fichiers de `points/`.

    Vérifie le rangement de tous les fichiers sous `points/`, puis la forme et l'accord avec le Markdown pour
    `fichiers` (tous si None).
    """
    racine_pts = RACINE / "points"
    if not racine_pts.exists():
        return {}
    erreurs = {}
    valides = []
    for f in sorted(racine_pts.rglob("*")):
        if not f.is_file() or f.name == ".gitkeep":
            continue
        rel = f.relative_to(racine_pts)
        md = RACINE / "documents" / rel.with_suffix(".md")
        if f.suffix != ".tsv" or not md.exists():
            erreurs[f"points/{rel}"] = [
                "un fichier de points répond à un document (même chemin, en .tsv)"
            ]
        else:
            valides.append((f.resolve(), rel, md))
    cibles = (
        valides
        if fichiers is None
        else [v for v in valides if v[0] in {pathlib.Path(x).resolve() for x in fichiers}]
    )
    if not cibles:
        return erreurs
    vocs = charger_vocabulaires(RACINE)
    for f, rel, md in cibles:
        try:
            tsv_texte = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            erreurs[f"points/{rel}"] = ["le fichier n'est pas en UTF-8"]
            continue
        try:
            md_texte = md.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            erreurs[f"points/{rel}"] = ["le document Markdown n'est pas en UTF-8"]
            continue
        _, es = compiler(rel.stem, tsv_texte, md_texte, vocs)
        if es:
            erreurs[f"points/{rel}"] = es
    return erreurs
