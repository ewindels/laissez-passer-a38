"""Lecteur Python du schéma `recettes-fiscales` (Voies et moyens tome I).

Assemble les rangées multilignes (libellé coupé, montants LFI et LFI+LFR empilés aux PLF 2021 et 2022)
et attribue code de ligne budgétaire, intitulé nettoyé, catégorie et groupe.
"""

import re

from .. import schemas
from ..parseur.texte import norm_libelle as norm

_NOUVELLE = re.compile(r"^(?:1\d{3}\b|[A-F][.'’]?\s|\d+[a-z]*\s|Recettes\b)")
_CODE = re.compile(r"^(1\d{3})\b(?:\s*[–\-:]\s*|\s+)?")
_EMPILEE = re.compile(r"lfi.*lfr|lfr.*lfi")

_CONFIG_FORMES = {
    "synthese": {
        "defaut": {"categorie": "brut"},
        "intitule": (
            r"^(?:[A-F]['’]?\s*\.?\s+|\d+(?:bis|ter)?\s*\.?\s+|-\s*)",
            r"\s*\((?:[A-F]\d?[^)]*)\)\s*$",
        ),
        "sections": (
            (r"^a'\.?\s|^c\.?\s+recettes fiscales nettes", {"categorie": "net"}),
            (r"^a\.?\s+recettes fiscales", {"categorie": "brut"}),
            (r"^(?=.*remboursements et degrevements)(?:b\.?\s|a deduire)", {"categorie": "remboursements-degrevements"}),
            (r"^(?:d|b'?)\.?\s+recettes non fiscales", {"categorie": "non-fiscal"}),
            (r"^(?:e|c)\.?\s+prelevements", {"categorie": "prelevement"}),
            (r"^(?:f|d)\.?\s+fonds de concours|^recettes totales|^recettes nettes totales", {"categorie": "autre"}),
        ),
        "motifs": (
            (r"net des restitutions|nette des remboursements", {"categorie": "net"}),
        ),
    },
    "synthese-md": {
        "defaut": {"categorie": "net"},
        "motifs": (
            (r"non fiscales", {"categorie": "non-fiscal"}),
            (r"^recettes de l|^recettes totales", {"categorie": "autre"}),
        ),
    },
    "sous-tableau": {
        "motifs": (
            (r"^(?:r&d|remboursements)", {"categorie": "remboursements-degrevements"}),
            (r"\bbrute?\b", {"categorie": "brut"}),
            (r"\bnette?\b", {"categorie": "net"}),
        ),
    },
    "ligne": {
        "defaut": {"categorie": "brut"},
        "groupe": "groupe",
        "intitule": (
            r"(?i)\s+Remboursements\s+et\s+d[ée]gr[èe]vements\b.*$",
            r"(?i)\s+Remboursements\s+de\s+prime\b.*$",
        ),
    },
}


def _propre(s):
    """Le libellé d'une rangée, espaces compactés, sans étoile d'appel en fin (« Total* »)."""
    return re.sub(r"\s*\*+\s*$", "", " ".join((s or "").split()))


def assembler_rangees(forme_nom, libelle_champ, t, mesures, empilees):
    """Assemble les rangées d'un tableau `recettes-fiscales` pouvant tenir sur plusieurs lignes ou porter une
    colonne empilée (LFI puis LFI+LFR). Rend `[[i, dims]…]`."""
    cfg = _CONFIG_FORMES.get(forme_nom, {})
    lignes = t.get("lignes") or []
    fin = min(mesures) if mesures else len(t.get("colonnes") or [])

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
            if lab and rangs and not montant(r, mesures) and not _NOUVELLE.match(lab):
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
                        if not montant(r2, autres) and (v2 or lab2 and not _NOUVELLE.match(lab2)):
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
                if montant(rn, autres) or _NOUVELLE.match(labn):
                    break
                if cell(rn, sc) and len(rang[1]) == 1:
                    rang[1].append((i + pas, empilees[sc]))
                if labn:
                    rang[0] = (rang[0] + " " + labn).strip()
                pas += 1
            if lab or montant(r, mesures):
                rangs.append(rang)
            i += pas

    out, section, groupe = [], dict(cfg.get("defaut") or {}), None
    for lab, lignes_rang in rangs:
        lab, d = _propre(lab), {}
        m = _CODE.match(lab)
        if m:
            d["code"], lab = m.group(1), lab[m.end():].strip()
        if not lab and not m:
            continue
        intitule = lab
        for motif in cfg.get("intitule") or ():
            intitule = re.sub(motif, "", intitule)
        cle = norm(lab)
        section = next((dict(section, **dims) for motif, dims in cfg.get("sections") or () if re.search(motif, cle)),
                       section)
        d.update(section, **next((dims for motif, dims in cfg.get("motifs") or () if re.search(motif, cle)), {}))
        d[libelle_champ], d["intitule"] = lab, intitule.strip()
        if cfg.get("groupe") and groupe and m:
            d[cfg["groupe"]] = groupe
        if cfg.get("groupe") and not m and lab:
            groupe = lab
        out += [[k, dict(d, ligne=n, **propres)] for n, (k, propres) in enumerate(lignes_rang, 1)]
    return out


def lire_recettes_fiscales(schema, forme, t, doc):
    """Lit un tableau `recettes-fiscales` : dédoublonne les colonnes (en-tête débordant), repère une colonne
    empilée LFI / LFI+LFR et assemble les rangées multilignes."""
    brut_cols, _, _ = schemas.lire_colonnes(forme, t, doc)
    cols_norm = [norm(c) for c in t.get("colonnes") or []]
    colonnes, empilees = {}, {}
    for j, d in sorted(brut_cols.items()):
        if d in colonnes.values():
            continue
        colonnes[j] = d
        if _EMPILEE.search(cols_norm[j]):
            empilees[j] = {"reference": "lfi-lfr"}
    rangees = assembler_rangees(forme["nom"], forme["libelle"], t, sorted(colonnes), empilees)
    return {"nom": schema["famille"], "forme": forme["nom"], "rangees": rangees,
            "colonnes": sorted(colonnes.items()), "ecarts": []}


def appliquer_recettes_fiscales(schema, blocks, doc_id):
    """Applique le schéma `recettes-fiscales` aux tableaux d'un Voies et moyens tome I."""
    annee = schemas.ANNEE.search(doc_id)
    doc = {"annee": int(annee.group(1)) if annee else None}
    titres, lus = [], []
    for b in blocks:
        if b["type"] == "titre":
            titres.append(" ".join(b.get("texte", "").split()))
            continue
        if b["type"] != "tableau":
            continue
        forme = schemas.reconnaitre_forme(schema, b["tableau"], titres)
        if forme is None:
            continue
        b["tableau"]["famille"] = lire_recettes_fiscales(schema, forme, b["tableau"], doc)
        lus.append(b)
    return lus
