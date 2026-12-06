"""Les schémas de famille : ranger les tableaux d'une famille en dimensions nommées et stables.

Un schéma est un fichier déclaré, `referentiels/schemas/<famille>.json`, relu comme les correspondances.
`build` l'applique aux tableaux de chaque document des parseurs qu'il nomme (`parseurs`), après la structure
(`structure.py`) : il reconnaît la forme de chaque tableau (par le titre au-dessus, ou par ses colonnes), puis
nomme ses rangées et ses colonnes. Une forme se lit de deux façons :
- par ses niveaux (`niveaux`) : il choisit la lecture qui convient à l'en-tête, puis nomme chaque rangée par
  son code (niveau, programme, action, sous-action ; la phase de chacune de ses lignes, ou d'un total par son
  libellé, `totaux`) et chaque colonne (grandeur, exercice, phase, titre budgétaire) ;
- par son libellé (`libelle`) : chaque rangée est l'entité que nomme sa première colonne, complétée par le
  texte des colonnes qui la décrivent (`dimension`), et chaque colonne est nommée par son libellé (`motif`) et
  par ce qu'il imprime (`lus`, `exercice`).
Il ne relit pas la grille : il lit `rangees` (`code`, `ligne`, `chemin`), `colonnes` et le texte des
cellules. Ce que le schéma attend et que la structure ne donne pas (une rangée chiffrée sans niveau, une
rangée sur une ligne là où il en faut deux, une action hors de tout programme) est un écart de structure :
publié dans `famille.ecarts`, compté dans `lpa38 regles` (`schema-<famille>-<ecart>`), jamais deviné.

Le tableau reçoit `famille` : {"nom", "forme", "lecture" (lu par niveaux), "rangees": [[i, dims]…],
"colonnes": [[j, dims]…], "ecarts": [[i, ecart]…]} ; un parseur de collection peut y ajouter ce qu'il
sait du document (`mission`). Une cellule (i, j) dont la rangée et la colonne sont
nommées appartient à la famille : ses dimensions sont celles de sa colonne, complétées par celles de sa
rangée (`index`, `dimensions`).
"""

import json
import os
import re

from . import structure
from .parseur.texte import norm_libelle as norm
from .schemas_specialises import ANNEE, assembler, contexte_tableaux, lire_niveaux, resoudre_exercice

PROG = re.compile(r"programme\s*(?:n\s*°?\s*)?(\d{3})\b", re.I)
REPERTOIRE = os.path.join("referentiels", "schemas")
_CACHE = {}


def charger(nom, root):
    """Le schéma `nom`, lu une fois."""
    p = os.path.join(root, REPERTOIRE, f"{nom}.json")
    if p not in _CACHE:
        with open(p) as f:
            _CACHE[p] = json.load(f)
    return _CACHE[p]


def du_parseur(parseur, root):
    """Les schémas qui s'appliquent aux documents du parseur de collection `parseur`, par nom."""
    d = os.path.join(root, REPERTOIRE)
    noms = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json")) if parseur and os.path.isdir(d) else []
    return [s for s in (charger(n, root) for n in noms) if parseur in s.get("parseurs", ())]


def libelle(s):
    """Le libellé d'une rangée, sans marque d'appel de note en fin (« Total* », « Outre-mer (1) »)."""
    return re.sub(r"\s*(\*+|\(\d\))\s*$", "", (s or "").strip())


def index(famille):
    """Les rangées et les colonnes nommées de `famille`, par rang : ce que lit `dimensions`."""
    return dict(famille["rangees"]), dict(famille["colonnes"])


APPEL = re.compile(r"\s*(?:\*+|\(\d\))$")


def cellule(t, i, j):
    """Ce que vaut la cellule (i, j) du tableau `t` : (valeur, état, texte imprimé). La valeur est celle de
    `valeurs` (`controles.table_values`) ; un nombre suivi d'un appel de note (« 84,8* ») vaut ce nombre, comme un
    libellé se lit sans le sien (`libelle`). Sans nombre, l'état est celui des observations (`nc`, `nd`,
    `neant` : `structure.ETATS`), sinon `autre` ; pour un nombre, None ; pour une cellule vide, `vide`."""
    r = t["lignes"][i]
    texte = (r[j] if j < len(r) else "").strip()
    if not texte:
        return None, "vide", ""
    vals = t.get("valeurs") or []
    v = vals[i][j] if i < len(vals) and j < len(vals[i]) else None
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


def _forme(schema, t, titres):
    """La forme du tableau `t`, sous les titres `titres` (le plus récent en dernier), ou None. `titre` : des
    motifs que doit tous imprimer le titre juste au-dessus ; `contexte` : un motif que doit imprimer l'un des
    trois derniers titres (la partie du document où est le tableau) ; `libelles` : un motif que doit imprimer
    l'en-tête entier, ses libellés de colonnes dans l'ordre joints par « | » (une colonne à son rang) ;
    `unite` : un motif que doit imprimer l'unité du tableau ; `rangee` : un motif que doit imprimer l'une de ses
    rangées, dans l'une de ses trois premières cellules (un code de ligne budgétaire)."""
    cols = [norm(c) for c in t.get("colonnes") or []]
    if not cols:
        return None
    for f in schema["formes"]:
        r = f["reconnaitre"]
        if "titre" in r and not (titres and all(re.search(m, norm(titres[-1])) for m in r["titre"])):
            continue
        if "contexte" in r and not re.search(r["contexte"], norm(" ".join(titres[-3:]))):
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
        motifs = [r["colonnes"]] if isinstance(r.get("colonnes"), str) else r.get("colonnes") or []
        if not all(any(re.search(m, c) for c in cols[1:]) for m in motifs):
            continue
        return f
    return None


def colonne(forme, libelle):
    """La colonne de `forme` (lue par libellé) que nomme `libelle` : le premier de ses `colonnes` dont le
    `motif` le reconnaît, ou None."""
    lib = norm(libelle)
    return next((c for c in forme["colonnes"] if re.search(c["motif"], lib)), None)


def _lire_libelles(schema, forme, t, doc):
    """La lecture d'une forme par libellé : une rangée par libellé non vide de la première colonne (par ligne
    non vide, `"rangees": "toutes"`, avec en-têtes redits et lignes de suite, `_suites` ; sur plusieurs lignes,
    `"rangees": "assemblees"`, `_assembler` ; seulement les libellés que reconnaît l'un des `motifs`, qui donne
    ses dimensions à la rangée, `"rangees": "motifs"` : un tableau sans aucune n'est pas de la forme), ses
    colonnes de texte (`dimension`) en dimensions de la rangée ; une colonne par libellé reconnu (`colonne`).
    La première colonne est le libellé de la rangée, sans sa marque d'appel de note (telle qu'imprimée,
    `libelle_brut`), sauf si elle est une colonne de texte (une colonne Unité en tête) : la rangée n'a alors
    pas de libellé. Une colonne reconnue sans grandeur ni dimension n'est pas lue (« Écarts… »). Une colonne de
    mesure prend les dimensions de sa spécification, celles que son libellé imprime (`lus` : nom → motif, son
    premier groupe lu dans le libellé tel qu'imprimé), l'exercice imprimé dans son libellé hors de ces mentions
    (`exercice` : sinon N, N-1, ou rien avec `imprime` ; avec `requis`, une seule année imprimée, sinon la
    colonne n'est pas lue), les dimensions que fixe son exercice par rapport à l'année du document
    (`selon_exercice` : « Prévision 2025 » au PLF 2026 est la prévision révisée), et l'unité imprimée en tête
    de la première colonne (`unite_colonne_0` : « En Md€ »). Dans une forme assemblée, une colonne qui redit les
    dimensions d'une colonne précédente n'est pas lue : un en-tête qui déborde sur la suivante."""
    cols = [norm(c) for c in t.get("colonnes") or []]
    lus = forme.get("lus") or {}
    debut = 0 if cols and "dimension" in (colonne(forme, cols[0]) or {}) else 1
    unite = " ".join(t["colonnes"][0].split()) if forme.get("unite_colonne_0") and cols and \
        re.search(forme["unite_colonne_0"], cols[0]) else None
    colonnes, textes, empilees = {}, {}, {}
    for j in range(debut, len(cols)):
        spec = colonne(forme, cols[j])
        if spec is None:
            continue
        if "dimension" in spec:
            textes[j] = spec["dimension"]
            continue
        if "grandeur" not in spec:
            continue
        d = {k: v for k, v in spec.items() if k not in ("motif", "exercice", "selon_exercice", "empilee")}
        reste, brut = cols[j], " ".join(t["colonnes"][j].split())
        for nom, motif in lus.items():
            m = re.search(motif, brut, re.I)
            if m:
                d[nom] = " ".join(m.group(1).split())
            reste = re.sub(motif, "", reste, flags=re.I)
        if "exercice" in spec:
            annees = ANNEE.findall(reste)
            if spec["exercice"] == "requis" and len(set(annees)) != 1:
                continue  # aucune année, ou plusieurs (des en-têtes fondus) : on ne sait ce qu'elle mesure
            d["exercice"] = resoudre_exercice(spec, int(annees[0]) if annees else None, doc, None)
            if spec.get("selon_exercice") and doc["annee"] and d["exercice"]:
                ecart = d["exercice"] - doc["annee"]
                d.update(spec["selon_exercice"].get(f"N{ecart:+d}" if ecart else "N", {}))
        if unite:
            d["unite"] = unite
        if forme.get("rangees") == "assemblees" and d in colonnes.values():
            continue
        colonnes[j] = d
        if "empilee" in spec:
            empilees[j] = spec["empilee"]
    if forme.get("rangees") == "assemblees":
        return {"nom": schema["famille"], "forme": forme["nom"], "rangees": assembler(forme, t, sorted(colonnes), empilees),
                "colonnes": sorted(colonnes.items()), "ecarts": []}
    rangees = []
    for i, r in enumerate(t.get("lignes") or []):
        lab = "" if not debut or not r else r[0].strip() if forme.get("libelle_brut") else libelle(r[0])
        if forme.get("rangees") == "motifs":
            dims = next((d for motif, d in forme["motifs"] if re.search(motif, norm(lab))), None)
            if dims is not None:
                rangees.append([i, {forme["libelle"]: lab, **dims}])
            continue
        if lab or forme.get("rangees") == "toutes" and any(c.strip() for c in r):
            rangees.append([i, {**({forme["libelle"]: lab} if debut else {}),
                                **{nom: (r[j] if j < len(r) else "").strip() for j, nom in textes.items()}}])
    if forme.get("suite"):
        rangees = _suites(schema, forme, t, rangees, sorted(colonnes))
    if forme.get("rangees") == "motifs" and not rangees:
        return None
    return {"nom": schema["famille"], "forme": forme["nom"], "rangees": rangees,
            "colonnes": sorted(colonnes.items()), "ecarts": []}


def _valeur(schema, texte, points=False):
    """Vrai si le texte d'une cellule dit une valeur : un nombre (suivi ou non d'un appel de note), ou un état
    que la famille déclare (`etats` : « sans objet », « ns ») ou que disent les observations (`structure.ETATS`)."""
    s = " ".join((texte or "").split())
    return structure.value(APPEL.sub("", s), points) is not None or norm(s) in (schema.get("etats") or {}) \
        or s.lower() in structure.ETATS


def _suites(schema, forme, t, rangees, mesures):
    """Les rangées d'une forme lue ligne par ligne (`"rangees": "toutes"`) dont une rangée peut redire l'en-tête ou
    tenir sur plusieurs lignes, selon la colonne de texte `suite` (l'unité des indicateurs). Une rangée qui redit
    l'en-tête (`en_tete_repete` : cette colonne imprime son propre libellé, et chaque cellule non vide des colonnes
    lues un libellé de colonne de la forme, `colonne`, qui n'est pas une valeur) n'est pas lue. Une ligne où cette
    colonne est vide n'est pas lue sans valeur ; avec des valeurs qui ne tombent que sous des cellules de la
    rangée du dessus vides ou sans valeur (`_valeur`, sur le texte de ses lignes jointes), elle la continue : elle
    garde ses dimensions et prend son rang dans la rangée (`ligne`, à partir de 2)."""
    lignes, dim, points = t.get("lignes") or [], forme["suite"], structure.milliers_points(t)

    def cell(i, j):
        return " ".join((lignes[i][j] if j < len(lignes[i]) else "").split())

    out, rang = [], []  # rang : les lignes de la rangée en cours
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


def lire(schema, forme, b, doc, titres, contexte):
    """La lecture du tableau du bloc `b` dans la forme `forme`, ou None si aucune lecture ne convient.
    `contexte` porte le programme en cours d'une récapitulation à la suivante (un tableau qui commence au
    milieu d'un programme continue le précédent) et celui de l'en-tête de page."""
    if forme.get("libelle"):
        return _lire_libelles(schema, forme, b["tableau"], doc)
    return lire_niveaux(schema, forme, b, doc, titres, contexte)


def appliquer(schema, blocks, doc_id):
    """Applique le schéma aux tableaux du document : `famille` sur chaque tableau qu'il lit. Rend ces
    blocs, dans l'ordre du document."""
    annee = ANNEE.search(doc_id)
    doc = {"sorte": "rap" if "-rap-" in doc_id else "pap", "annee": int(annee.group(1)) if annee else None}
    titres, contexte, lus, page_prog = [], {}, [], (None, None)
    for b in blocks:
        if b["type"] == "entete-page":
            m = PROG.search(b.get("texte", ""))
            page_prog = (b["page"], "P" + m.group(1) if m else None)
            continue
        if b["type"] == "titre":
            titres.append(" ".join(b.get("texte", "").split()))
            m = PROG.match(norm(titres[-1]))
            if m:
                contexte["programme_titre"] = "P" + m.group(1)
            continue
        if b["type"] != "tableau":
            continue
        forme = _forme(schema, b["tableau"], titres)
        if forme is None:
            continue
        contexte["programme_page"] = page_prog[1] if page_prog[0] == b["page"] and page_prog[1] \
            else contexte.get("programme_titre")
        f = lire(schema, forme, b, doc, titres, contexte)
        if f is None:
            continue
        b["tableau"]["famille"] = f
        lus.append(b)
    if schema.get("contexte"):
        contexte_tableaux(schema, blocks)
    return lus
