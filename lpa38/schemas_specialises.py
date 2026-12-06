"""Moteurs spécialisés des schémas de famille :
- `lire_niveaux` : lecture hiérarchique par niveaux et titres budgétaires (`credits-par-action`) ;
- `assembler` : assemblage de rangées multilignes et colonnes empilées (`recettes-fiscales`) ;
- `contexte_tableaux` : lecture du contexte de blocs autour d'un tableau (`indicateurs-performance`).

Appelés depuis `schemas.py` ; aucun import sur `schemas.py`.
"""

import re
from collections import Counter

from .parseur.pipeline import compte
from .parseur.tableaux import deux_montants_lus
from .parseur.texte import norm_libelle as norm

ANNEE = re.compile(r"\b((?:19|20)\d{2})\b")
MONTANT = re.compile(r"\d{1,3}(?:\.\d{3})+|\d{1,3}(?:[  ]\d{3})+")
ROLES_HORS = ("groupe", "entete", "suite", "dont", "ecart")


def _propre(s):
    """Le libellé d'une rangée, espaces compactés, sans étoile d'appel en fin (« Total* »)."""
    return re.sub(r"\s*\*+\s*$", "", " ".join((s or "").split()))


def _colonne(forme, libelle):
    lib = norm(libelle)
    return next((c for c in forme["colonnes"] if re.search(c["motif"], lib)), None)


# --- Lecture par niveaux (`credits-par-action`) ----------------------------------------------------

def _lecture(forme, cols, doc, titres):
    """La première lecture de la forme qui convient au document, à l'en-tête et aux titres au-dessus."""
    contexte = norm(" ".join(titres[-3:]))
    for lec in forme["lectures"]:
        if lec.get("document") and lec["document"] != doc["sorte"]:
            continue
        if lec.get("colonne_0") and not re.search(lec["colonne_0"], cols[0]):
            continue
        if lec.get("titre") and not re.search(lec["titre"], contexte):
            continue
        if lec.get("contexte") and not re.search(lec["contexte"], cols[0] + " " + contexte):
            continue
        if lec.get("en_tete") and not any(lec["en_tete"] in c for c in cols[1:]):
            continue
        return lec
    return None


def resoudre_exercice(spec, annee, doc, col0):
    """L'exercice d'une colonne ou d'une ligne : `colonne_0:n` (le n-ième groupe de `colonne_0` dans
    l'en-tête des libellés), sinon l'année imprimée, sinon N ou N-1 (l'année du document) ; `imprime` : l'année
    imprimée seulement, ou rien."""
    e = spec.get("exercice")
    if e and e.startswith("colonne_0:"):
        return int(col0.group(int(e.split(":")[1]))) if col0 else None
    if annee is not None or e == "imprime":
        return annee
    return doc["annee"] - 1 if e == "N-1" and doc["annee"] else doc["annee"]


def _annees(cols, debut, n):
    """Les années imprimées dans les n colonnes d'un groupe qui commence à `debut` : celle de chaque colonne,
    sinon (en-tête fondu dans une cellule) la n-ième de celles que la première imprime."""
    premiere = ANNEE.findall(cols[debut])
    out = []
    for k in range(n):
        m = ANNEE.search(cols[debut + k]) if debut + k < len(cols) else None
        out.append(int(m.group(1)) if m and (k == 0 or len(premiere) < 2 or m.group(1) != premiere[0])
                   else int(premiere[k]) if k < len(premiere) else None)
    return out


def _colonnes_recap(forme, lec, cols, doc):
    """Les colonnes d'une récapitulation de mission : un groupe AE puis un groupe CP, lus par rang dans le
    groupe (`lec["colonnes"]`), les années prises dans l'en-tête du groupe AE."""
    ae = next((i for i, c in enumerate(cols) if "autorisations d'engagement" in c), None)
    cp = next((i for i, c in enumerate(cols) if "credits de paiement" in c), None)
    specs = lec["colonnes"]
    if ae is None or cp is None or cp < ae + len(specs) or cp + len(specs) > len(cols):
        return None
    annees = _annees(cols, ae, len(specs))
    col0 = re.search(lec["colonne_0"], cols[0]) if lec.get("colonne_0") else None
    out = {}
    for g, debut in (("ae", ae), ("cp", cp)):
        for k, spec in enumerate(specs):
            d = {"grandeur": g, "titre": forme["titre_budgetaire"]}
            d.update({x: spec[x] for x in ("phase", "reference") if x in spec})
            if spec.get("exercice") or not lec.get("lignes"):
                d["exercice"] = resoudre_exercice(spec, annees[k], doc, col0)
            out[debut + k] = d
    return out


def _colonnes_detail(schema, lec, t, cols, doc, titres):
    """Les colonnes de la présentation d'un programme par action et titre : le titre budgétaire par le
    libellé de la colonne (toutes ses lignes, sans AE ou CP), AE ou CP par l'en-tête du groupe ou par le titre
    au-dessus du tableau, l'exercice par ce titre ou par l'en-tête des libellés, sauf si les lignes de la
    rangée le disent. Une lecture sans colonnes (`"colonnes": []`) ne lit rien. Rend (colonnes, fondu) :
    `fondu` si une colonne n'est pas lue faute de savoir quel titre elle mesure (un en-tête qui nomme
    plusieurs titres ou imprime des montants, une cellule de deux montants, deux colonnes du même titre)."""
    specs = lec.get("colonnes", [{}])
    if not specs:
        return {}, False
    chemins = t.get("colonnes_chemins") or []
    dessus = norm(titres[-1]) if titres else ""
    m = ANNEE.search(dessus) or ANNEE.search(cols[0])
    spec = specs[0]
    exercice = None if any("exercice" in x for x in lec.get("lignes") or []) else \
        resoudre_exercice(spec, int(m.group(1)) if m else None, doc, None)
    grandeur_dessus = next((g for g, mot in schema["grandeurs"].items() if re.search(mot, dessus)), None)
    titres_b = schema["titres_budgetaires"]
    lues = [r for r, rg in zip(t.get("lignes") or [], t.get("rangees") or [])  # les rangées d'une entité ou d'un total
            if rg.get("code") or re.match(schema["rangees"]["total"], norm((rg.get("chemin") or [""])[-1]))]
    out, fondu = {}, False
    for j in range(1, len(cols)):
        chemin = [norm(x) for x in (chemins[j] if j < len(chemins) and chemins[j] else [cols[j]])]
        lib = " ".join(x for x in (re.sub(r"^(?:autorisations d'engagement|credits de paiement)\s*", "", c)
                                   for c in chemin) if x)
        titre = next((v for motif, v in titres_b.items() if re.search(motif, lib)), None)
        if titre is None:
            continue
        if any(MONTANT.search(c) for c in chemin) or \
                titre != "total" and any(deux_montants_lus(r[j], colles=True) for r in lues if j < len(r)) or \
                len({v for motif, v in titres_b.items() if re.search(motif.replace("^", r"(?:^|\s)"), lib)}) > 1:
            fondu = True  # « Titre 2 Autres titres Total » dans une cellule, des montants dans l'en-tête, ou deux
            continue      # colonnes fondues (« 0 3 088 167 542 » : la colonne vide a pris les montants de sa voisine)
        haut = " ".join(chemin)
        grandeur = "ae" if "autorisations d'engagement" in haut else "cp" if "credits de paiement" in haut \
            else grandeur_dessus
        if grandeur is None:
            continue
        d = {"grandeur": grandeur, "titre": titre}
        if exercice is not None:
            d["exercice"] = exercice
        d.update({x: spec[x] for x in ("phase", "reference") if x in spec})
        ref = next((v for motif, v in schema.get("references", {}).items() if re.search(motif, lib)), None)
        if ref:
            d["reference_vote"] = ref
        out[j] = d
    n = Counter((d["grandeur"], d["titre"], d.get("reference_vote")) for d in out.values())
    if any(v > 1 for v in n.values()):
        fondu = True
        out = {j: d for j, d in out.items() if n[(d["grandeur"], d["titre"], d.get("reference_vote"))] == 1}
    return out, fondu


def _niveau(schema, forme, code, libelle):
    """(niveau, groupes du code) d'une rangée : par son code, ou par son libellé pour un total."""
    for niv in forme["niveaux"]:
        if niv == "total":
            if re.search(forme["total"], norm(libelle)) if forme.get("total") \
                    else re.match(schema["rangees"]["total"], norm(libelle)):
                return "total", None
            continue
        m = re.match(schema["rangees"][niv], code or "")
        if m:
            return niv, m.groups()
    return None, None


def _intitule(libelle, code):
    """Le libellé sans son code en tête (« 06 – Surcoûts… » donne « Surcoûts… »)."""
    s = " ".join((libelle or "").split())
    if code and s.startswith(code):
        s = re.sub(r"^[\s:–—\-]+", "", s[len(code):])
    return s


def _sauf(lec, libelle, textes):
    """Vrai si une rangée sur une seule ligne est l'exception de `une_ligne` (« (ancien) », « -100 % »)."""
    sauf = (lec.get("une_ligne") or {}).get("sauf") or {}
    return bool((sauf.get("texte") and any(re.search(sauf["texte"], x) for x in textes))
                or (sauf.get("libelle") and re.search(sauf["libelle"], norm(libelle))))


def _ligne(lec, n, rangs, libelle, textes):
    """Ce que dit la ligne n (à partir de 1) d'une rangée imprimée sur `rangs` lignes : sa phase, sa
    référence, son exercice. Une rangée sur une seule ligne suit `une_ligne` (une action nouvelle n'a que le
    PLF ; une action supprimée, « -100 % » ou « (ancien) », que la LFI)."""
    lignes = lec.get("lignes")
    if not lignes:
        return {}
    if rangs == 1:
        u = lec.get("une_ligne") or {"ligne": 1}
        return lignes[(u["alors"] if _sauf(lec, libelle, textes) else u["ligne"]) - 1]
    return lignes[n - 1] if n <= len(lignes) else None


def lire_niveaux(schema, forme, b, doc, titres, contexte):
    """Lecture d'un tableau par niveaux hiérarchiques (`credits-par-action`), ou None."""
    t = b["tableau"]
    cols = [norm(c) for c in t.get("colonnes") or []]
    lec = _lecture(forme, cols, doc, titres)
    if lec is None:
        return None
    recap = forme.get("programme") != "en-tete-de-page"
    colonnes, fondu = (_colonnes_recap(forme, lec, cols, doc), False) if recap else \
        _colonnes_detail(schema, lec, t, cols, doc, titres)
    if not colonnes and not fondu:
        return None
    col0 = re.search(lec["colonne_0"], cols[0]) if lec.get("colonne_0") else None
    rg, valeurs = t.get("rangees") or [], t.get("valeurs") or []
    rangees, ecarts = [], [[0, "en-tete-fondu"]] if fondu else []
    prog = contexte.get("programme") if recap else contexte.get("programme_page")
    if prog is None and not recap:
        ecarts.append([0, "sans-programme"])
    i = 0
    while i < len(rg):
        n = 1  # la rangée : ses lignes suivantes, et les fins de libellé (`suite`) entre elles
        while i + n < len(rg) and (rg[i + n].get("ligne", 0) > 1 or rg[i + n].get("role") == "suite"):
            n += 1
        bloc, r = [k for k in range(i, i + n) if k == i or rg[k].get("role") != "suite"], rg[i]
        textes = [c for k in range(i, i + n) for c in t["lignes"][k]]
        i += n
        if r.get("role") in ROLES_HORS:
            continue
        chiffre = any(v is not None for k in bloc if k < len(valeurs) for v in valeurs[k])
        libelle = (r.get("chemin") or [""])[-1]
        niv, g = _niveau(schema, forme, (r.get("code") or "").lstrip("P"), libelle)
        if niv is None:
            if chiffre and not forme.get("partielle"):  # une forme partielle ne lit que certaines rangées
                ecarts.append([bloc[0], "rangee-sans-niveau"])
            continue
        # le total d'une récapitulation est celui de la mission ; celui d'une présentation, celui du programme
        d = {"niveau": ("mission" if recap else "programme") if niv == "total" else niv,
             "intitule": _intitule(libelle, r.get("code"))}
        if niv == "programme":
            prog = contexte["programme"] = "P" + g[0]
            d["programme"] = prog
        elif niv in ("action", "sous_action") or not recap:
            p = "P" + g[0] if niv == "action" and g[0] else prog
            if p is None:
                ecarts.append([bloc[0], "sans-programme"])
                continue
            d["programme"] = p
            if niv != "total":
                d["action"] = f"{p}-{g[-1]}" if niv == "action" else f"{p}-{g[0]}"
            if niv == "sous_action":
                d["sous_action"] = f"{p}-{g[0]}-{g[1]}"
        if any(len(MONTANT.findall(t["lignes"][k][j] or "")) >= 2 or not recap and deux_montants_lus(t["lignes"][k][j], colles=True)
               for k in bloc for j in colonnes if j < len(t["lignes"][k])) or \
                not recap and any(MONTANT.search(t["lignes"][k][0] or "") for k in bloc if t["lignes"][k]):
            # des rangées fondues en une, ou des montants dans le libellé (sortis de leur colonne) : rien n'est lu
            ecarts.append([bloc[0], "plusieurs-montants"])
            continue
        totaux = [s for m, s in (lec.get("totaux") or {}).items() if re.search(m, norm(libelle))] \
            if niv == "total" else []
        if totaux:  # un total qui dit sa phase par son libellé (« … prévus en LFI ») ; null : il n'est pas lu
            if totaux[0] and len(bloc) > 1:
                ecarts.append([bloc[0], "trop-de-lignes"])
            elif totaux[0]:
                rangees.append([bloc[0], dict(d, **totaux[0])])
            continue
        if lec.get("lignes") and chiffre:
            if len(bloc) == 1 and (lec.get("une_ligne") or {}).get("ecart") and not _sauf(lec, libelle, textes):
                ecarts.append([bloc[0], "une-ligne"])
            if len(bloc) > len(lec["lignes"]):
                ecarts.append([bloc[0], "trop-de-lignes"])
        for n_ligne, k in enumerate(bloc, 1):
            spec = _ligne(lec, n_ligne, len(bloc), libelle, textes)
            if spec is None:
                continue
            dk = dict(d, **{x: spec[x] for x in ("phase", "reference") if x in spec})
            if "exercice" in spec:
                dk["exercice"] = resoudre_exercice(spec, None, doc, col0)
            rangees.append([k, dk])
    # deux rangées d'une présentation aux mêmes dimensions (deux tableaux fondus, une légende de lignes perdue) :
    # aucune n'est lue. Une récapitulation peut redire un programme d'un tableau à l'autre : elle n'est pas visée.
    cle = lambda d: tuple(sorted((x, v) for x, v in d.items() if x != "intitule"))
    memes = Counter() if recap else Counter(cle(d) for _, d in rangees)
    doubles = [[k, "rangee-double"] for k, d in rangees if memes[cle(d)] > 1]
    if doubles:
        ecarts += doubles
        rangees = [[k, d] for k, d in rangees if [k, "rangee-double"] not in doubles]
    for _, e in ecarts:
        compte(f"schema-{schema['famille']}-{e}")
    return {"nom": schema["famille"], "forme": forme["nom"], "lecture": lec["nom"],
            "rangees": rangees, "colonnes": sorted(colonnes.items()), "ecarts": ecarts}


# --- Assemblage de rangées multilignes (`recettes-fiscales`) ---------------------------------------

def assembler(forme, t, mesures, empilees):
    """Les rangées d'une forme dont une rangée peut tenir sur plusieurs lignes (`"rangees": "assemblees"`),
    [[i, dims]…]. Son libellé : le texte des colonnes avant la première colonne lue. Une ligne sans montant dans
    les colonnes lues, dont le libellé ne commence pas une rangée (`nouvelle`, sur le texte imprimé), finit le
    libellé de la rangée du dessus. Une colonne empilée (`empilee`) imprime deux montants d'une rangée l'un sous
    l'autre (LFI, puis LFI+LFR)."""
    lignes = t.get("lignes") or []
    fin = min(mesures) if mesures else len(t.get("colonnes") or [])
    nouvelle = re.compile(forme.get("nouvelle") or r"(?!)")

    def texte(r):
        return " ".join(c.strip() for c in r[:fin] if c and c.strip())

    def cell(r, j):
        return (r[j] or "").strip() if j < len(r) else ""

    def montant(r, cols):
        return any(cell(r, j) for j in cols)

    rangs = []  # [libellé, [(ligne, dimensions propres à la ligne)…]]
    if not empilees:
        for k, r in enumerate(lignes):
            lab = texte(r)
            if lab and rangs and not montant(r, mesures) and not nouvelle.match(lab):
                rangs[-1][0] = (rangs[-1][0] + " " + lab).strip()
                continue
            rangs.append([lab, [(k, {})]])
    else:
        sc, autres = next(iter(empilees)), [j for j in mesures if j not in empilees]
        i = 0
        while i < len(lignes):
            r = lignes[i]
            lab = texte(r)
            if lab and cell(r, sc) and not montant(r, autres) and i + 1 < len(lignes):
                r1 = lignes[i + 1]
                if not texte(r1) and not cell(r1, sc) and montant(r1, autres):
                    rang, pas = [lab, [(i, {}), (i + 1, {})]], 2
                    if i + 2 < len(lignes):
                        r2 = lignes[i + 2]
                        lab2, v2 = texte(r2), cell(r2, sc)
                        if not montant(r2, autres) and (v2 or lab2 and not nouvelle.match(lab2)):
                            if v2:
                                rang[1].append((i + 2, empilees[sc]))
                            if lab2:
                                rang[0] = (rang[0] + " " + lab2).strip()
                            pas = 3
                    rangs.append(rang)
                    i += pas
                    continue
            rang, pas = [lab, [(i, {})]], 1
            while i + pas < len(lignes):
                rn = lignes[i + pas]
                labn = texte(rn)
                if montant(rn, autres) or nouvelle.match(labn):
                    break
                if cell(rn, sc) and len(rang[1]) == 1:
                    rang[1].append((i + pas, empilees[sc]))
                if labn:
                    rang[0] = (rang[0] + " " + labn).strip()
                pas += 1
            if lab or montant(r, mesures):
                rangs.append(rang)
            i += pas
    out, section, groupe = [], dict(forme.get("defaut") or {}), None
    for lab, lignes_rang in rangs:
        lab, d = _propre(lab), {}
        m = re.match(forme["code"], lab) if forme.get("code") else None
        if m:
            d["code"], lab = m.group(1), lab[m.end():].strip()
        if not lab and not m:
            continue
        intitule = lab
        for motif in forme.get("intitule") or ():
            intitule = re.sub(motif, "", intitule)
        cle = norm(lab)
        section = next((dict(section, **dims) for motif, dims in forme.get("sections") or () if re.search(motif, cle)),
                       section)
        d.update(section, **next((dims for motif, dims in forme.get("motifs") or () if re.search(motif, cle)), {}))
        d[forme["libelle"]], d["intitule"] = lab, intitule.strip()
        if forme.get("groupe") and groupe and m:
            d[forme["groupe"]] = groupe
        if forme.get("groupe") and not m and lab:
            groupe = lab
        out += [[k, dict(d, ligne=n, **propres)] for n, (k, propres) in enumerate(lignes_rang, 1)]
    return out


# --- Contexte de blocs autour des tableaux (`indicateurs-performance`) -----------------------------

TEXTES = ("titre", "paragraphe", "liste", "note", "sommaire")  # les blocs que vise la source `texte`
_RE = {}


def _re(motif):
    if motif not in _RE:
        _RE[motif] = re.compile(motif)
    return _RE[motif]


def _rendu(modele, m, texte, b):
    """Un modèle de dimension : « {1} » (un groupe du motif), « {texte} » (le texte du bloc), « {id} » (son
    identifiant), « P{1} »… ; espaces de bord retirés. Un modèle fait seulement de groupes absents vaut None."""
    if not isinstance(modele, str) or "{" not in modele:
        return modele
    vals = {k: b["id"] if k == "id" else texte if k == "texte" else m.group(int(k))
            for k in re.findall(r"\{(\w+)\}", modele)}
    if re.fullmatch(r"(?:\{\d+\})+", modele) and all(v is None for v in vals.values()):
        return None
    return re.sub(r"\{(\w+)\}", lambda x: vals[x.group(1)] or "", modele).strip()


def _source(schema, b):
    """(source, texte compacté) d'un bloc pour les règles de contexte : un tableau que le schéma a lu
    donne `en-tete`, l'en-tête de sa première colonne quand elle porte le libellé des rangées ; un autre tableau,
    `cadre`, tout son texte (un titre ou un objectif encadré) ; un bloc de texte, son type."""
    if b["type"] != "tableau":
        return b["type"], " ".join((b.get("texte") or "").split())
    t = b["tableau"]
    f = t.get("famille") or {}
    if f.get("nom") != schema["famille"]:
        parts = [c.strip() for c in t.get("colonnes") or [] if c.strip()]
        parts += [c.strip() for r in t.get("lignes") or [] for c in r if c.strip()]
        return "cadre", " ".join(" ".join(parts).split())
    forme = next(x for x in schema["formes"] if x["nom"] == f["forme"])
    c0 = (t.get("colonnes") or [""])[0] or ""
    return "en-tete", "" if "dimension" in (_colonne(forme, c0) or {}) else " ".join(c0.split())


def _regle(r, source, texte, vue, prec):
    """La correspondance de la règle `r` sur un bloc, ou None : sa source (`blocs`, `texte` pour tout bloc de
    texte, `sauf_blocs`), ce qu'elle exige du contexte (`si` ; `attente`, `courant` : vrai ou faux), la longueur
    du texte (`longueur`, strictement moins), le bloc précédent (`precedent`, un motif), son motif (`motif`, au
    début du texte, partout avec `cherche` ; aucun : tout bloc), ce qu'elle exclut
    (`sauf`, des motifs) et les groupes qui doivent être lus (`plein`)."""
    blocs = r.get("blocs")
    if blocs and source not in blocs and not ("texte" in blocs and source in TEXTES) or source in r.get("sauf_blocs", ()):
        return None
    for k, v in (r.get("si") or {}).items():
        if (vue.get(k) is not None) != v if isinstance(v, bool) else vue.get(k) != v:
            return None
    if "longueur" in r and len(texte) >= r["longueur"]:
        return None
    if "precedent" in r and not (prec is not None and _re(r["precedent"]).match(prec)):
        return None
    m = (_re(r["motif"]).search if r.get("cherche") else _re(r["motif"]).match)(texte) if "motif" in r else re.match("", texte)
    if m is None or any(_re(sauf).search(texte) for sauf in r.get("sauf", ())) \
            or any(m.group(n) is None for n in r.get("plein", ())):
        return None
    return m


def contexte_tableaux(schema, blocks):
    """Ce qui entoure chaque tableau que le schéma a lu, en dimensions nommées (`famille.contexte`), selon les
    règles du schéma (`contexte.regles`, dans l'ordre, sur chaque bloc hors `ignores`)."""
    spec = schema["contexte"]
    vus = [b for b in blocks if b["type"] not in spec.get("ignores", ())]
    ctx, attente, courant = {}, None, None
    ext = spec.get("extrait")

    def attendre(modeles, m, texte, b):
        d = {k: _rendu(v, m, texte, b) for k, v in modeles.items()}
        if ext and isinstance(d.get(ext["de"]), str):
            mm = _re(ext["motif"]).search(d[ext["de"]])
            d[ext["vers"]] = mm.group(1).lower() if mm else None
            if mm:
                v = d[ext["de"]]
                d[ext["de"]] = " ".join((v[:mm.start()] + " " + v[mm.end():]).split())
        return d

    def poser(d, k, v):
        if v is None:
            d.pop(k, None)
        else:
            d[k] = v

    for n, b in enumerate(vus):
        source, texte = _source(schema, b)
        prec = " ".join((vus[n - 1].get("texte") or "").split()) if n else None
        groupes, arret = set(), False
        for r in spec["regles"]:
            if r.get("groupe") in groupes:
                continue
            m = _regle(r, source, texte, {**ctx, **(attente or {}), "attente": attente, "courant": courant}, prec)
            if m is None:
                continue
            if r.get("groupe"):
                groupes.add(r["groupe"])
            for k in r.get("efface", ()):
                if k == "attente":
                    attente = None
                elif k == "courant":
                    courant = None
                else:
                    ctx.pop(k, None)
            for k, v in (r.get("pose") or {}).items():
                poser(ctx, k, _rendu(v, m, texte, b))
            if "suivant" in r and n + 1 < len(vus):
                sv, nb = r["suivant"], vus[n + 1]
                ntexte, nbrut = " ".join((nb.get("texte") or "").split()), nb.get("texte") or ""
                if nb["type"] in sv["blocs"] or "texte" in sv["blocs"] and nb["type"] in TEXTES:
                    x = nbrut if sv.get("brut") else ntexte
                    if not any(_re(sauf).match(x) for sauf in sv.get("sauf", ())):
                        mm = _re(sv["motif"]).match(ntexte) if "motif" in sv else re.match("", ntexte)
                        for k, v in ((sv.get("pose") if mm else sv.get("sinon")) or {}).items():
                            poser(ctx, k, _rendu(v, mm, ntexte, nb))
            if "coupe" in r and isinstance(ctx.get(r["coupe"]["champ"]), str):
                c = r["coupe"]
                mm = _re(c["motif"]).search(ctx[c["champ"]])
                if mm:
                    ctx[c["champ"]] = ctx[c["champ"]][:mm.start()].strip()
                    if "attend" in c:
                        attente = attendre(c["attend"], mm, texte, b)
            if "attend" in r:
                attente = attendre(r["attend"], m, texte, b)
            if "complete" in r and attente is not None:
                for k, v in r["complete"].items():
                    v = _rendu(v, m, texte, b)
                    attente[k] = v.lower() if r.get("minuscules") and isinstance(v, str) else v
            if "commente" in r and courant is not None:
                for k, v in r["commente"].items():
                    courant["contexte"].setdefault(k, _rendu(v, m, texte, b))
            if r.get("arret"):
                arret = True
                break
        if arret or source != "en-tete":
            continue
        f = b["tableau"]["famille"]
        if attente is not None:
            f["contexte"] = {**{k: ctx[k] for k in spec.get("garde", ()) if ctx.get(k) is not None},
                             **{k: v for k, v in attente.items() if v is not None}}
            courant, attente = f, None
        else:
            f["contexte"] = {spec["suite"]: True} if courant is not None else {}
