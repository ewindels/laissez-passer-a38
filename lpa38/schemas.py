"""Les schémas de famille : ranger les tableaux d'une famille en dimensions nommées et stables.

Un schéma est un fichier déclaratif, `referentiels/schemas/<famille>.json`, relu comme les correspondances.
`build` l'applique aux tableaux de chaque document des parseurs qu'il nomme (`parseurs`), après la structure
(`structure.py`) : il reconnaît la forme de chaque tableau (par le titre au-dessus, ou par ses colonnes), puis
nomme ses rangées et ses colonnes. Les formes à lecture complexe (niveaux hiérarchiques, rangées assemblées,
contexte de blocs) vivent en Python dans leur collection (`LECTEURS_SCHEMAS`).

Un schéma qui couvre plusieurs thèmes de même structure (`montants`) liste ses `lecteurs` : chacun lit les
tableaux de ses `collections`, dans un `domaine` ; `du_parseur` ne rend, pour une collection, que le schéma réduit
aux lecteurs qui la visent. Les `champs` d'un schéma sont des composants du catalogue
(`referentiels/composants.json`) : un nom seul y prend son type et son sens.

Le tableau reçoit `famille` : {"nom", "forme", "rangees": [[i, dims]…], "colonnes": [[j, dims]…],
"ecarts": [[i, ecart]…]} ; un parseur de collection peut y ajouter ce qu'il sait du document (`mission`,
`contexte`, `lecture`). Une cellule (i, j) dont la rangée et la colonne sont nommées appartient à la famille :
ses dimensions sont celles de sa colonne, complétées par celles de sa rangée (`index`, `dimensions`).
"""

import json
import os
import re

from . import structure
from .parseur.texte import norm_libelle as norm

ANNEE = re.compile(r"\b((?:19|20)\d{2})\b")
APPEL = re.compile(r"\s*(?:\*+|\(\d{1,2}\))$")
REPERTOIRE = os.path.join("referentiels", "schemas")
COMPOSANTS = os.path.join("referentiels", "composants.json")
_CACHE = {}


def charger(nom, root):
    """Le schéma `nom`, lu une fois ; ses `champs` donnés par un nom seul prennent type et sens au catalogue."""
    p = os.path.join(root, REPERTOIRE, f"{nom}.json")
    if p not in _CACHE:
        with open(p) as f:
            s = json.load(f)
        if any(isinstance(c, str) for c in s.get("champs", ())):
            with open(os.path.join(root, COMPOSANTS)) as f:
                comp = json.load(f)["composants"]
            alias = {a: n for n, c in comp.items() for a in c.get("alias", ())}
            s["champs"] = [[c, comp[alias.get(c, c)]["type"], comp[alias.get(c, c)]["sens"]]
                           if isinstance(c, str) else c for c in s["champs"]]
        _CACHE[p] = s
    return _CACHE[p]


def du_parseur(parseur, root, collection=None):
    """Les schémas qui s'appliquent aux documents du parseur `parseur` ou de la collection `collection`, par nom ;
    un schéma à `lecteurs` est réduit à ceux qui visent `collection`."""
    d = os.path.join(root, REPERTOIRE)
    noms = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json")) if (parseur or collection) and os.path.isdir(d) else []
    out = []
    for s in (charger(n, root) for n in noms):
        if parseur and parseur in s.get("parseurs", ()):
            out.append(s)
        elif collection and (collection in s.get("collections", ())
                             or any(collection in lc["collections"] for lc in s.get("lecteurs", ()))):
            if "lecteurs" in s:
                s = {**s, "lecteurs": [lc for lc in s["lecteurs"] if collection in lc["collections"]]}
            out.append(s)
    return out


def libelle(s):
    """Le libellé d'une rangée, sans marque d'appel de note en fin (« Total* », « Outre-mer (1) »)."""
    return re.sub(r"\s*(\*+|\(\d\))\s*$", "", (s or "").strip())


def index(famille):
    """Les rangées et les colonnes nommées de `famille`, par rang : ce que lit `dimensions`."""
    return dict(famille["rangees"]), dict(famille["colonnes"])


_EXACTES = [None, {}]  # l'index des valeurs exactes du dernier tableur lu par `cellule`


def cellule(t, i, j):
    """Ce que vaut la cellule (i, j) du tableau `t` : (valeur, état, texte imprimé). La valeur est celle de
    `valeurs` (`structure.table_values`) ; un nombre suivi d'un appel de note (« 84,8* ») vaut ce nombre, comme un
    libellé se lit sans le sien (`libelle`) ; un nombre d'un tableur vaut sa valeur enregistrée (`exactes`), dans l'unité de son
    affichage. Sans nombre, l'état est celui des observations (`nc`, `nd`,
    `neant` : `structure.ETATS`), sinon `autre` ; pour un nombre, None ; pour une cellule vide, `vide`."""
    r = t["lignes"][i]
    texte = (r[j] if j < len(r) else "").strip()
    if not texte:
        return None, "vide", ""
    vals = t.get("valeurs") or []
    v = vals[i][j] if i < len(vals) and j < len(vals[i]) else None
    if v is not None and t.get("exactes"):  # un tableur : la valeur enregistrée, plus précise que l'affichage
        if _EXACTES[0] is not t["exactes"]:
            _EXACTES[:] = [t["exactes"], {(a, b): x for a, b, x in t["exactes"]}]
        v = _EXACTES[1].get((i, j), v)
    if v is None and APPEL.search(texte):
        v = structure.value(APPEL.sub("", texte), structure.milliers_points(t))
        v = int(v) if v is not None and v.is_integer() and "," not in texte else v
    if v is not None:
        return v, None, texte
    return None, structure.ETATS.get(texte.lower(), "autre"), texte


def dimensions(idx, i, j):
    """Les dimensions de la cellule (i, j) d'un tableau dont `idx` est l'index de la famille (`index`), ou
    None si elle n'est pas dans la famille. Une colonne qui fixe la référence d'un total (« y.c. FdC et
    AdP ») ne la fixe que pour la phase votée."""
    rang, col = idx[0].get(i), idx[1].get(j)
    if rang is None or col is None:
        return None
    out = {**col, **rang}
    vote = out.pop("reference_vote", None)
    if vote and out.get("phase") == "vote":
        out["reference"] = vote
    return out if out.get("grandeur") else None


def resoudre_exercice(spec, annee, doc, col0=None):
    """L'exercice d'une colonne ou d'une ligne : `colonne_0:n` (le n-ième groupe de `colonne_0` dans
    l'en-tête des libellés), sinon l'année imprimée, sinon N ou N-k (`N-1`, `N-3` : k ans avant l'année du document) ; `imprime` : l'année
    imprimée seulement, ou rien."""
    e = spec.get("exercice")
    if e and e.startswith("colonne_0:"):
        return int(col0.group(int(e.split(":")[1]))) if col0 else None
    if annee is not None or e == "imprime":
        return annee
    recul = re.fullmatch(r"N-(\d)", e or "")
    return doc["annee"] - int(recul.group(1)) if recul and doc["annee"] else doc["annee"]


def _motifs(v):
    return [v] if isinstance(v, str) else list(v or ())


def reconnaitre_forme(schema, t, titres):
    """La forme du tableau `t`, sous les titres `titres` (le plus récent en dernier), ou None. `titre` : des
    motifs que doit tous imprimer le titre juste au-dessus ; `section` : un motif que doit imprimer l'un des
    trois derniers titres (la partie du document où est le tableau) ; `nom` : un ou plusieurs motifs que doit
    imprimer le nom ou la légende du tableau ; `sauf` : un ou plusieurs motifs qui écartent la forme (dans le
    nom, la légende ou l'en-tête) ; `libelles` : un motif que doit imprimer l'en-tête entier, ses libellés de
    colonnes dans l'ordre joints par « | » ; `unite` : un motif que doit imprimer l'unité du tableau ; `rangee` :
    un motif que doit imprimer l'une de ses rangées, dans l'une de ses trois premières cellules."""
    cols = [norm(c) for c in t.get("colonnes") or []]
    if not cols:
        return None
    nom_tab = norm((t.get("nom") or "") + " " + (t.get("legende") or ""))
    tout_tab = nom_tab + " " + " ".join(cols)
    for f in schema["formes"]:
        r = f["reconnaitre"]
        if "titre" in r and not (titres and all(re.search(m, norm(titres[-1])) for m in r["titre"])):
            continue
        if "section" in r and not re.search(r["section"], norm(" ".join(titres[-3:]))):
            continue
        if "nom" in r and not all(re.search(m, nom_tab) for m in _motifs(r["nom"])):
            continue
        if "sauf" in r and any(re.search(m, tout_tab) for m in _motifs(r["sauf"])):
            continue
        if "colonne_0" in r and not (re.search(r["colonne_0"], cols[0]) and "programme" not in cols[0]):
            continue
        if "libelles" in r and not re.search(r["libelles"], "|".join(cols)):
            continue
        if "unite" in r and not re.search(r["unite"], norm(t.get("unite"))):
            continue
        if "rangee" in r and not any(re.search(r["rangee"], norm(c)) for ligne in t.get("lignes") or []
                                     for c in ligne[:3]):
            continue
        if not all(any(re.search(m, c) for c in cols[1:]) for m in _motifs(r.get("colonnes"))):
            continue
        return f
    return None


def colonne(forme, libelle):
    """La colonne de `forme` (lue par libellé) que nomme `libelle` : le premier de ses `colonnes` dont le
    `motif` le reconnaît, ou None."""
    lib = norm(libelle)
    return next((c for c in forme["colonnes"] if re.search(c["motif"], lib)), None)


def lire_colonnes(forme, t, doc):
    """Nomme les colonnes de mesure et de texte d'un tableau `t` selon `forme`. Rend `(colonnes, textes, debut)` :
    `colonnes` ({j: dims}), `textes` ({j: spécification de la colonne de texte}), `debut` (0 si la première colonne
    est une dimension de texte, 1 sinon). `exercice_repete` : les dimensions des colonnes dont l'année est imprimée
    de nouveau plus à droite (une rupture de série : l'ancienne méthode, puis la nouvelle)."""
    bruts = ([" ".join(ch) for ch in t["colonnes_chemins"]]
             if forme.get("colonnes_chemins") and t.get("colonnes_chemins") else t.get("colonnes") or [])
    cols = [norm(c) for c in bruts]
    lus = forme.get("lus") or {}
    debut = 0 if cols and "dimension" in (colonne(forme, cols[0]) or {}) else 1
    unite = " ".join(bruts[0].split()) if forme.get("unite_colonne_0") and cols and \
        re.search(forme["unite_colonne_0"], cols[0]) else None
    colonnes, textes = {}, {}
    for j in range(debut, len(cols)):
        spec = colonne(forme, cols[j])
        if spec is None:
            continue
        if "dimension" in spec:
            textes[j] = spec
            continue
        if "grandeur" not in spec:
            continue
        d = {k: v for k, v in spec.items() if k not in ("motif", "exercice", "selon_exercice")}
        reste, brut = cols[j], " ".join(bruts[j].split())
        for nom, motif in lus.items():
            m = re.search(motif, brut, re.I)
            if m:
                d[nom] = " ".join(m.group(1).split())
            reste = re.sub(motif, "", reste, flags=re.I)
        if "exercice" in spec:
            annees = ANNEE.findall(reste)
            if spec["exercice"] == "requis" and len(set(annees)) != 1:
                continue  # aucune année, ou plusieurs (des en-têtes fondus) : on ne sait ce qu'elle mesure
            d["exercice"] = resoudre_exercice(spec, int(annees[0]) if annees else None, doc)
            if spec.get("selon_exercice") and doc["annee"] and d["exercice"]:
                ecart = d["exercice"] - doc["annee"]
                d.update(spec["selon_exercice"].get(f"N{ecart:+d}" if ecart else "N", {}))
        if unite:
            d["unite"] = unite
        colonnes[j] = d
    if forme.get("exercice_repete"):
        for j, d in colonnes.items():
            if any(k > j and x.get("exercice") == d.get("exercice") for k, x in colonnes.items()):
                d.update(forme["exercice_repete"])
    return colonnes, textes, debut


def _valeur(schema, texte, points=False):
    """Vrai si le texte d'une cellule dit une valeur : un nombre (suivi ou non d'un appel de note), ou un état
    que la famille déclare (`etats` : « sans objet », « ns ») ou que disent les observations (`structure.ETATS`)."""
    s = " ".join((texte or "").split())
    return structure.value(APPEL.sub("", s), points) is not None or norm(s) in (schema.get("etats") or {}) \
        or s.lower() in structure.ETATS


def _suites(schema, forme, t, rangees, mesures):
    """Les rangées d'une forme lue ligne par ligne (`"rangees": "toutes"`) dont une rangée peut redire l'en-tête ou
    tenir sur plusieurs lignes, selon la colonne de texte `suite` (l'unité des indicateurs)."""
    lignes, dim, points = t.get("lignes") or [], forme["suite"], structure.milliers_points(t)

    def cell(i, j):
        return " ".join((lignes[i][j] if j < len(lignes[i]) else "").split())

    out, rang = [], []
    for i, d in rangees:
        if forme.get("en_tete_repete") == dim and d.get(dim) \
                and "dimension" in (colonne(forme, d[dim]) or {}) and colonne(forme, d[dim])["dimension"] == dim:
            entetes = [cell(i, j) for j in mesures if cell(i, j)]
            if entetes and all(colonne(forme, c) is not None and not _valeur(schema, c, points) for c in entetes):
                continue
        if " ".join(d.get(dim, "").split()):
            out.append([i, d])
            rang = [i]
            continue
        if not any(cell(i, j) for j in mesures):
            continue
        if rang and all(not cell(i, j) or not _valeur(schema, " ".join(x for x in (cell(k, j) for k in rang) if x), points)
                        for j in mesures):
            rang.append(i)
            out.append([i, dict(d, ligne=len(rang))])
            continue
        out.append([i, d])
        rang = [i]
    return out


def _cellule_libelle(r, mode):
    """Le texte brut de la cellule de libellé d'une rangée `r`, selon `colonne_libelle` (0 par défaut,
    un rang entier, ou `"premiere_non_vide"` parmi les trois premières cellules)."""
    if not r:
        return ""
    if mode == "premiere_non_vide":
        return next((" ".join((c or "").split()) for c in r[:3] if (c or "").strip()), "")
    j = mode if isinstance(mode, int) else 0
    return r[j] if j < len(r) else ""


def _annees_provisoires(blocks, idx, motif="provisoire"):
    """Années marquées comme provisoires dans la note immédiatement adjacente au tableau `blocks[idx]`."""
    page = blocks[idx].get("page")
    out = set()
    for k in range(max(0, idx - 2), min(len(blocks), idx + 3)):
        if k == idx or blocks[k].get("page") != page:
            continue
        for m in re.finditer(r"note\s*:([^.!?]+)", blocks[k].get("texte") or "", flags=re.I):
            if re.search(motif, norm(m.group(1))):
                out.update(int(y) for y in ANNEE.findall(m.group(1)))
    return out


def _texte(spec, r, j):
    """La cellule (j) d'une colonne de texte : sous le nom de sa `dimension`, le texte imprimé, ou le code que
    lui donne le premier motif de `codes` qu'il imprime (`{"(\\d{3})$": "P\\1"}`) ; sous `brut`, le texte
    imprimé. Une colonne `exercice` (l'année de chaque rangée, dans un tableur) donne l'année en entier."""
    texte = (r[j] if j < len(r) else "").strip()
    if spec["dimension"] == "exercice":
        return {"exercice": int(m.group(1)) if (m := ANNEE.search(texte)) else None}
    out = {spec["dimension"]: texte}
    for motif, code in (spec.get("codes") or {}).items():
        if m := re.search(motif, norm(texte)):
            out[spec["dimension"]] = m.expand(code)
            break
    if spec.get("brut"):
        out[spec["brut"]] = texte
    return out


def lire_libelles(schema, forme, t, doc):
    """Lecture générique d'une forme par libellé : une rangée par libellé non vide de la première colonne
    (toutes les lignes non vides avec `"rangees": "toutes"` et `_suites`, ou les libellés reconnus par
    `"rangees": "motifs"`), ses colonnes de texte (`dimension`) en dimensions de la rangée, et ses colonnes
    de mesure reconnues par `lire_colonnes`."""
    colonnes, textes, debut = lire_colonnes(forme, t, doc)
    if forme.get("min_colonnes") and len(colonnes) < forme["min_colonnes"]:
        return None
    col_lib, ignorer = forme.get("colonne_libelle", 0), forme.get("ignorer_rangees")
    rangees = []
    for i, r in enumerate(t.get("lignes") or []):
        brut = "" if not debut else _cellule_libelle(r, col_lib)
        lab = brut.strip() if forme.get("libelle_brut") else libelle(brut)
        if ignorer and lab and re.search(ignorer, norm(lab)):
            continue
        if forme.get("rangees") == "motifs":
            dims = next((d for motif, d in forme["motifs"] if re.search(motif, norm(lab))), None)
            if dims is not None:
                rangees.append([i, {forme["libelle"]: lab, **dims}])
            continue
        if lab or forme.get("rangees") == "toutes" and any(c.strip() for c in r):
            rangees.append([i, {**({forme["libelle"]: lab} if debut else {}),
                                **{k: v for j, spec in textes.items() for k, v in _texte(spec, r, j).items()}}])
    if forme.get("suite"):
        rangees = _suites(schema, forme, t, rangees, sorted(colonnes))
    if forme.get("rangees") == "motifs" and not rangees:
        return None
    return {"nom": schema["famille"], "forme": forme["nom"], "rangees": rangees,
            "colonnes": [[j, d] for j, d in sorted(colonnes.items())], "ecarts": []}


def appliquer(schema, blocks, doc_id, parseur=None, lecteurs=None):
    """Applique le schéma aux tableaux du document : `famille` sur chaque tableau qu'il lit. Si `parseur`
    (ou `lecteurs`) déclare un lecteur dédié dans `LECTEURS_SCHEMAS` pour `schema["famille"]`, lui délègue
    la lecture. Rend les blocs nommés, dans l'ordre du document."""
    lect = getattr(parseur, "LECTEURS_SCHEMAS", None) or lecteurs or {}
    lecteur = lect.get(schema["famille"])
    if lecteur is not None:
        return lecteur(schema, blocks, doc_id)
    annee = ANNEE.search(doc_id)
    doc = {"annee": int(annee.group(1)) if annee else None}
    titres, lus = [], []
    for idx, b in enumerate(blocks):
        if b["type"] == "titre":
            titres.append(" ".join(b.get("texte", "").split()))
            continue
        if b["type"] != "tableau":
            continue
        forme = reconnaitre_forme(schema, b["tableau"], titres)
        if forme is None:
            continue
        f = lire_libelles(schema, forme, b["tableau"], doc)
        if f is None:
            continue
        if np := forme.get("note_provisoire"):
            provisoires = _annees_provisoires(blocks, idx, np if isinstance(np, str) else "provisoire")
            for _, dims in f["colonnes"]:
                if dims.get("exercice") in provisoires:
                    dims["reference"] = "provisoire"
        b["tableau"]["famille"] = f
        lus.append(b)
    return lus


def legende(blocks, b):
    """L'identifiant du bloc qui sert de légende au tableau `b` : un titre, ou un paragraphe court (200
    caractères au plus), imprimé juste au-dessus (moins de 40 points), sur la même page ; sinon None."""
    i = next(n for n, x in enumerate(blocks) if x is b)
    p = next((x for x in reversed(blocks[:i]) if x["type"] not in ("entete-page", "pied-page", "note")), None)
    if p is None or p.get("page") != b.get("page") or p["type"] not in ("titre", "paragraphe") or not p.get("bbox"):
        return None
    if not 0 <= b["bbox"][1] - p["bbox"][3] < 40 or (p["type"] == "paragraphe" and len(p.get("texte", "")) > 200):
        return None
    return p["id"]


NOM_ELEMENT = 150   # caractères gardés de chaque titre du chemin
NOM_LEGENDE = 80    # longueur maximale d'un paragraphe de légende repris dans le nom
_FOLIO = re.compile(r"^\d+\s|\s\d+$")   # « 72 CONSEIL DES PRÉLÈVEMENTS… » : un pied de page, pas une légende
_SOMMAIRE = re.compile(r"^(sommaire|table des matières)$", re.I)   # ne coiffe pas ce qui le suit


def nom_element(texte):
    """Un élément du nom d'un tableau : le texte d'un titre, coupé à `NOM_ELEMENT` caractères."""
    texte = " ".join(texte.split())
    return texte if len(texte) <= NOM_ELEMENT else texte[:NOM_ELEMENT - 1].rstrip() + "…"


def noms(blocks):
    """Le nom de chaque tableau, {id du bloc: nom} : le chemin des titres au-dessus de lui (le dernier titre
    de chaque niveau, un titre fermant ceux de niveau égal ou inférieur), puis sa légende si c'est un
    paragraphe court qui n'est ni une phrase, ni un folio, ni une précision entre parenthèses ; un titre
    « Sommaire » ou « Table des matières » n'entre pas dans le chemin. Un nom est calculé, jamais imprimé : il sert à
    trouver un tableau (recherche, sommaire), pas à le lire."""
    par_id = {b["id"]: b for b in blocks}
    pile, out = {}, {}
    for b in blocks:
        if b["type"] == "titre":
            n = b.get("niveau") or 9
            pile = {k: v for k, v in pile.items() if k < n}
            texte = " ".join(b.get("texte", "").split())
            if not _SOMMAIRE.match(texte):
                pile[n] = nom_element(texte)
            continue
        if b["type"] != "tableau":
            continue
        chemin = [pile[k] for k in sorted(pile)]
        lg = par_id.get(b["tableau"].get("bloc_legende"))
        if lg is not None and lg["type"] == "paragraphe":
            texte = " ".join(lg.get("texte", "").split())
            if len(texte) <= NOM_LEGENDE and not texte.endswith((".", ":", ";")) and not _FOLIO.search(texte) \
                    and not (texte.startswith("(") and texte.endswith(")")) \
                    and (not chemin or texte.casefold() != chemin[-1].casefold()):
                chemin.append(texte)
        if chemin:
            out[b["id"]] = " › ".join(chemin)
    return out


def appliquer_corpus(entries, cat, root, collections=None):
    """Réapplique les schémas de famille sur les `tableaux.jsonl` déjà construits (sans relire les PDF),
    met à jour les `.parquet` des collections touchées et estampille le cache. Rend `(lus, modifies, cols)`."""
    import time
    from . import cache, collection, sortie

    t0 = time.time()
    cibles = [e for e in entries if not collections or e.get("collection") in collections]
    lus, modifies, cols_touchees, traites = 0, 0, set(), []
    for entry in cibles:
        out = os.path.join(root, "corpus", entry["collection"], entry["id"])
        p_blocs, p_tabs = os.path.join(out, "blocs.jsonl"), os.path.join(out, sortie.TABLES)
        if not (os.path.isfile(p_blocs) and os.path.isfile(p_tabs)):
            continue
        lus += 1
        with open(p_blocs) as f:
            blocks = [json.loads(l) for l in f if l.strip()]
        tables_orig = sortie.load_tables(out)
        avant = {tid: t.get("famille") for tid, t in tables_orig.items()}
        ordre_ids = list(tables_orig)
        for b in blocks:
            if b.get("type") == "tableau" and b["id"] in tables_orig:
                b["tableau"] = {k: v for k, v in tables_orig[b["id"]].items() if k not in ("doc", "famille")}
        parser = collection.get(entry.get("parseur"))
        for sch in du_parseur(entry.get("parseur"), root, entry.get("collection")):
            appliquer(sch, blocks, entry["id"], parseur=parser, lecteurs=collection.LECTEURS_SCHEMAS)
        if hasattr(parser, "enrichir_tableaux"):
            parser.enrichir_tableaux(blocks, entry)
        par_id = {b["id"]: b["tableau"] for b in blocks if b.get("type") == "tableau" and "tableau" in b}
        apres = {tid: par_id[tid].get("famille") for tid in ordre_ids if tid in par_id}
        if apres != avant:
            sortie.write_tables(out, entry["id"], [par_id[tid] for tid in ordre_ids if tid in par_id])
            modifies += 1
            cols_touchees.add(entry["collection"])
        traites.append(entry["id"])
    for col in sorted(cols_touchees):
        sortie.write_package(root, col, [e for e in cat.values() if e.get("collection") == col])
    if traites:
        cache.estampiller(traites, cat, root)
    print(f"schemas : {lus} document(s) lus, {modifies} modifié(s), {len(cols_touchees)} collection(s) en Parquet ({time.time() - t0:.1f}s)")
    return lus, modifies, sorted(cols_touchees)
