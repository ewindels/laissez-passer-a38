"""Lecteur Python du schéma de famille `cpf` (Compte personnel de formation).

Reconnaît trois formes de tableaux sur les dépenses et les entrées en formation du CPF dans :
- `plf/jaune-formation-professionnelle` (budget / comptes de France compétences et entrées CPF) ;
- `caisse-des-depots/rapport-cpf` (dépenses annuelles CPF en Md€ et formations souscrites) ;
- `senat/divers` (`senat-2026-r887-regulation-cpf`, emplois CPF de France compétences) ;
- `cour-des-comptes/divers` (`cour-des-comptes-2023-formation-salaries`, budget et exécution CPF) ;
- `france-competences/divers` (`france-competences-2025-usage-fonds-2024`, fonds engagés et entrées CPF).

Pose `t["famille"]` au build (`schemas.appliquer`).
"""

import re
import unicodedata

_ANNEE = re.compile(r"\b(20\d{2})\b")
_ANNEE_COL = re.compile(r"^\s*(20\d{2})\s*(\*|\(p\)|\(e\))?\s*$", re.I)


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c))


def _lib(row, max_cols=3):
    return next((" ".join((c or "").split()) for c in row[:max_cols] if (c or "").strip()), "")


def _contexte_texte(blocks, idx, avant=4):
    """Texte des blocs non-tableaux qui précèdent immédiatement `blocks[idx]` sur la même page."""
    page = blocks[idx].get("page")
    parts = []
    for k in range(max(0, idx - avant), idx):
        bk = blocks[k]
        if bk.get("page") == page and bk.get("type") != "tableau":
            parts.append(bk.get("texte") or "")
    return " ".join(parts)


def _lire_budget_fc_multi(t, doc_id):
    """Tableaux multi-années du budget / comptes de France compétences (Jaunes 2024-2027, Sénat R887)."""
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    # Identifier la rangée CPF
    cpf_rows = []
    for i, row in enumerate(lignes):
        lib = _lib(row, 2)
        ln = _norm(lib)
        if not ln:
            continue
        if ("compte personnel de" in ln or ln == "cpf") and "contribution" not in ln and "cdd" not in ln and "transition" not in ln:
            cpf_rows.append((i, lib))
    if not cpf_rows:
        return None
    # Vérifier qu'il s'agit bien d'un tableau d'emplois France compétences (présence d'autres emplois ou TOTAL EMPLOIS / Dépenses totales)
    tout = _norm(" ".join(_lib(r, 2) for r in lignes))
    if not any(k in tout for k in ("total emplois", "depenses totales", "perequation", "conseil en evolution")):
        return None

    ref_row = lignes[cpf_rows[0][0]]
    col_dims = []
    vus_idx = set()
    for j, c in enumerate(cols):
        cn = _norm(c)
        if "evol" in cn or "%" in cn:
            continue
        m = _ANNEE.search(cn)
        if not m:
            continue
        yr = int(m.group(1))
        if "budget initial" in cn or "budget previsionnel" in cn:
            nature, ref = "prevision", "budget-initial"
        elif "budget rect" in cn or "br" in cn.split():
            nature, ref = "prevision", "budget-rectificatif"
        elif "(p)" in cn or "prevision" in cn:
            nature, ref = "prevision", "prevision"
        elif "*" in (c or ""):
            nature, ref = "realisation", "provisoire"
        else:
            nature, ref = "realisation", "comptes-clos"
        col_idx = j
        if col_idx < len(ref_row) and not (ref_row[col_idx] or "").strip():
            for off in (-1, -2, 1):
                cand = j + off
                if 0 <= cand < len(ref_row) and cand not in vus_idx and not (cols[cand] or "").strip() and (ref_row[cand] or "").strip():
                    col_idx = cand
                    break
        vus_idx.add(col_idx)
        col_dims.append([col_idx, {
            "grandeur": "depense",
            "exercice": yr,
            "nature": nature,
            "reference": ref,
            "unite": "M€",
        }])
    if len(col_dims) < 2:
        return None
    rangees = [[i, {"libelle": lib, "perimetre": "france-competences"}] for i, lib in cpf_rows]
    return {"forme": "budget-france-competences", "rangees": rangees, "colonnes": col_dims}


def _lire_budget_fc_mono(t, blocks, idx, doc_id):
    """Tableaux mono-année France compétences des Jaunes 2021-2023 (`Dispositif | Acteur | Montant en M€` ou `Charges`)."""
    if not doc_id.startswith("plf-202"):
        return None
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    if len(cols) < 3 or len(cols) > 4:
        return None
    c0, c1, c2 = _norm(cols[0]), _norm(cols[1]), _norm(cols[2])
    m_doc = _ANNEE.search(doc_id)
    if not m_doc:
        return None
    mil = int(m_doc.group(1))
    ctx = _norm(_contexte_texte(blocks, idx, avant=5))

    # Cas 1 : Dispositif | Acteur | Montant en M€ (Jaunes 2021, 2022, 2023)
    if "dispositif" in c0 and "acteur" in c1 and "montant" in c2 and "m€" in c2:
        # Ignorer les tableaux de budget prévisionnel 2023 en doublon avec p062-t325 (PLF 2024)
        if mil >= 2024:
            return None
        cpf_rows = []
        for i, row in enumerate(lignes):
            lib = _lib(row, 1)
            ln = _norm(lib)
            if "compte personnel de formation" not in ln:
                continue
            # Exclure le fonds d'amorçage 2020 (32 M€ en 2019), mais garder le montant 2020 (1 187 M€ au PLF 2022)
            if "amorcage" in ln and mil == 2021:
                continue
            cpf_rows.append((i, lib))
        if not cpf_rows:
            return None
        if "budget initial" in ctx or "repartition financiere" in ctx:
            yr = mil - 1
            nature, ref = "prevision", "budget-initial"
        elif "reparti" in ctx or "sur l'exercice" in ctx or "sur l’exercice" in ctx:
            yr = mil - 2
            # Au PLF 2023, p064-t452 (2 700 M€) est la répartition avant compte de résultat p065-t602 (2 635 M€)
            if mil == 2023:
                return None
            nature, ref = "realisation", "comptes-clos"
        else:
            return None
        return {
            "forme": "budget-france-competences",
            "rangees": [[i, {"libelle": lib, "perimetre": "france-competences"}] for i, lib in cpf_rows],
            "colonnes": [[2, {"grandeur": "depense", "exercice": yr, "nature": nature, "reference": ref, "unite": "M€"}]],
        }

    # Cas 2 : Compte de résultat `Charges (en M€) | '' | Produits (en M€) | ''` (PLF 2023, exercice 2021)
    if "charges" in c0 and "m€" in c0 and "produits" in c2:
        m_yr = _ANNEE.search(ctx)
        if not m_yr:
            return None
        yr = int(m_yr.group(1))
        cpf_rows = [
            (i, _lib(row, 1))
            for i, row in enumerate(lignes)
            if _norm(_lib(row, 1)).startswith("compte personnel de formation")
        ]
        if not cpf_rows:
            return None
        return {
            "forme": "budget-france-competences",
            "rangees": [[i, {"libelle": lib, "perimetre": "france-competences"}] for i, lib in cpf_rows],
            "colonnes": [[1, {"grandeur": "depense", "exercice": yr, "nature": "realisation", "reference": "comptes-clos", "unite": "M€"}]],
        }
    return None


def _lire_budget_fc_cdc_cour(t):
    """Tableau Cour des comptes 2023 (`En M€ | 2020 | 2021 | 2022` : budget initial vs exécutées)."""
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    if len(cols) < 4 or "m€" not in _norm(cols[0]):
        return None
    annees = [(j, int(m.group(1))) for j, c in enumerate(cols[1:], 1) if (m := _ANNEE_COL.match(c or ""))]
    if len(annees) < 3:
        return None
    rangees = []
    for i, row in enumerate(lignes):
        lib = _lib(row, 1)
        ln = _norm(lib)
        if "budget initial" in ln and "depenses" in ln:
            rangees.append([i, {"libelle": lib, "perimetre": "france-competences", "nature": "prevision", "reference": "budget-initial"}])
        elif "executees" in ln and "depenses" in ln:
            rangees.append([i, {"libelle": lib, "perimetre": "france-competences", "nature": "realisation", "reference": "comptes-clos"}])
    if len(rangees) < 2:
        return None
    colonnes = [[j, {"grandeur": "depense", "exercice": yr, "unite": "M€"}] for j, yr in annees]
    return {"forme": "budget-france-competences", "rangees": rangees, "colonnes": colonnes}


def _lire_depenses_cdc(t, blocks, idx):
    """Tableau CDC (`Réalisé 2020 | 2021 | ... | Prévision 2025 | ''` en Md€)."""
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    if len(cols) < 5 or not lignes:
        return None
    ctx = _norm(_contexte_texte(blocks, idx, avant=3) + " " + (t.get("nom") or ""))
    if "depenses annuelles cpf" not in ctx:
        return None
    col_dims = []
    mode = "realisation"
    val_row = lignes[0]
    hyp_row = lignes[1] if len(lignes) > 1 else []
    for j, c in enumerate(cols):
        cn = _norm(c)
        if "prevision" in cn:
            mode = "prevision"
        m = _ANNEE.search(cn)
        if m:
            yr = int(m.group(1))
            ref = "constate" if mode == "realisation" else "prevision"
            if j < len(hyp_row) and "basse" in _norm(hyp_row[j]):
                ref = "hypothese-basse"
            elif j < len(hyp_row) and "haute" in _norm(hyp_row[j]):
                ref = "hypothese-haute"
            col_dims.append([j, {"grandeur": "depense", "exercice": yr, "nature": mode, "reference": ref, "unite": "Md€"}])
        elif not cn and mode == "prevision" and col_dims and j < len(val_row) and (val_row[j] or "").strip():
            # Deuxième colonne de prévision (hypothèse haute) : la première devient hypothèse basse
            if col_dims[-1][1]["reference"] == "prevision":
                col_dims[-1][1]["reference"] = "hypothese-basse"
            yr = col_dims[-1][1]["exercice"]
            col_dims.append([j, {"grandeur": "depense", "exercice": yr, "nature": "prevision", "reference": "hypothese-haute", "unite": "Md€"}])
    if len(col_dims) < 4:
        return None
    return {
        "forme": "depenses-cdc",
        "rangees": [[0, {"libelle": "Dépenses annuelles CPF", "perimetre": "cdc"}]],
        "colonnes": col_dims,
    }


def _lire_entrees_cpf(t):
    """Tableaux d'entrées en formation / formations souscrites CPF (Jaunes 2024-2025, CDC 2023-2024, FC 2025)."""
    cols = t.get("colonnes") or []
    lignes = t.get("lignes") or []
    if not lignes or len(cols) < 4:
        return None

    # Cas 1 : Rapport France compétences usage des fonds (`Année 2023 | '' | Fonds engagés | Nombre d'entrées | ...`)
    if _norm(cols[0]).startswith("annee 20") and any("entrees" in _norm(c) for c in cols):
        m = _ANNEE.search(cols[0])
        if not m:
            return None
        yr = int(m.group(1))
        cpf_rows = [
            (i, " ".join((row[1] if len(row) > 1 and (row[1] or "").strip() else _lib(row, 2)).split()))
            for i, row in enumerate(lignes)
            if _norm(" ".join(row[:2])).find("compte personnel de formation") >= 0
        ]
        if not cpf_rows:
            return None
        col_dims = []
        for j, c in enumerate(cols):
            cn = _norm(c)
            if "entrees" in cn:
                col_dims.append([j, {"grandeur": "entrees", "exercice": yr, "nature": "realisation", "reference": "constate", "perimetre": "ensemble", "unite": "entrées"}])
        if not col_dims:
            return None
        return {
            "forme": "entrees-cpf",
            "rangees": [[i, {"libelle": lib}] for i, lib in cpf_rows],
            "colonnes": col_dims,
        }

    # Cas 2 : Tableau caractéristiques des bénéficiaires (`2023 | Ensemble | Demandeurs d'emploi | Salariés et autres / Actifs occupés`)
    ent_row = None
    for i, row in enumerate(lignes[:3]):
        ln = _norm(_lib(row, 1))
        if "nombre d'entrees en formation" in ln or "nombre d’entrees en formation" in ln or "nombre de formations souscrites" in ln:
            ent_row = (i, _lib(row, 1))
            break
    if ent_row is None:
        return None
    # Trouver l'année (dans cols[0] ou dans lignes[0][0])
    m = _ANNEE.search(cols[0] or "") or (_ANNEE.search(lignes[0][0] or "") if lignes[0] else None)
    if not m:
        return None
    yr = int(m.group(1))
    # Mapper les colonnes Ensemble / Demandeurs d'emploi / Salariés et autres (ou Actifs occupés)
    # Note : dans certains PDF (CDC 2023, Jaune 2024), la valeur est dans la colonne suivante si la colonne d'en-tête est vide sur la rangée.
    i_row, lib_row = ent_row
    row_vals = lignes[i_row]
    col_dims = []
    for j, c in enumerate(cols):
        cn = _norm(c)
        if cn.startswith("ensemble"):
            perim = "ensemble"
        elif "demandeurs" in cn:
            perim = "demandeurs-emploi"
        elif "salaries" in cn or "actifs occupes" in cn:
            perim = "actifs-occupes"
        else:
            continue
        # Trouver l'indice de colonne portant le nombre (j, ou j+1 si j est vide et j+1 est vide en en-tête)
        col_idx = j
        if col_idx < len(row_vals) and not (row_vals[col_idx] or "").strip():
            for off in (1, 2):
                if col_idx + off < len(row_vals) and not (cols[col_idx + off] or "").strip() and (row_vals[col_idx + off] or "").strip():
                    col_idx = col_idx + off
                    break
        col_dims.append([col_idx, {
            "grandeur": "entrees",
            "exercice": yr,
            "nature": "realisation",
            "reference": "constate",
            "perimetre": perim,
            "unite": "entrées",
        }])
    if len(col_dims) < 2:
        return None
    return {
        "forme": "entrees-cpf",
        "rangees": [[i_row, {"libelle": lib_row}]],
        "colonnes": col_dims,
    }


def lire_cpf(schema, blocks, doc_id):
    """Applique le schéma `cpf` aux tableaux de dépenses et d'entrées en formation du CPF."""
    lus = []
    for idx, b in enumerate(blocks):
        if b.get("type") != "tableau":
            continue
        t = b["tableau"]
        lu = (
            _lire_budget_fc_multi(t, doc_id)
            or _lire_budget_fc_mono(t, blocks, idx, doc_id)
            or _lire_budget_fc_cdc_cour(t)
            or _lire_depenses_cdc(t, blocks, idx)
            or _lire_entrees_cpf(t)
        )
        if lu is None:
            continue
        t["famille"] = {
            "nom": schema["famille"],
            "forme": lu["forme"],
            "rangees": lu["rangees"],
            "colonnes": lu["colonnes"],
            "ecarts": [],
        }
        lus.append(b)
    return lus
