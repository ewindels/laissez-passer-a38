"""Migration mécanique sans perte des documents Markdown v1 vers le format v2 (docs/format.md).

    python3 -m outils.migrer_v2                 # migre tous les documents sous documents/
    python3 -m outils.migrer_v2 --sec           # simulation sans écrire
    python3 -m outils.migrer_v2 chemin1.md …    # migre les fichiers nommés

Ne touche jamais aux grilles de tableaux ni aux cas ambigus (≥ 2 paragraphes avant la grille, notes sans
préfixe reconnu, sauts de niveau `#`, doublons de notes) : ceux-ci restent signalés dans `etat/`.
"""

import argparse
import multiprocessing
import pathlib
import re
import sys

from outils import format as fmt

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOCUMENTS = RACINE / "documents"

_TAB_OUVRE = re.compile(r"^<!-- tableau((?: [a-z_]+=(?:\"[^\"]*\"|\S+))*) -->$")
_ATTR = re.compile(r' ([a-z_]+)=(?:"([^"]*)"|(\S+))')
_PIED_PAGE = re.compile(r"^<!-- pied-page: .* -->$")
_TITRE_MD = re.compile(r"^(#{1,6}) (.+)$")
_CHAMPS_OUVRE = re.compile(r"^<!-- champs\b")
_CHAMP_V1 = re.compile(r"^- \*\*(.+?)\*\*(?: :(?: (.*))?| (.*))?$")
_CHAMP_REGION = re.compile(r"^- \*\*(Titre|Unité|Champ|Lecture|Note|Source)\*\* :(?: (.*))?$")

# Préfixes explicites de pied de tableau (haute confiance uniquement)
_RUBRIQUES_PIED = (
    ("Source", re.compile(r"^Sources?\s*[:>]\s*(.+)$", re.I)),
    ("Champ", re.compile(r"^Champs?\s*[:>]\s*(.+)$", re.I)),
    ("Lecture", re.compile(r"^(?:Lecture|Note de lecture)\s*[:>]\s*(.+)$", re.I)),
    ("Note", re.compile(r"^(?:Notes?|Remarques?|Avertissement|N\.?B\.?)\s*[:>]\s*(.+)$", re.I)),
)
_RENVOI_NOTE = re.compile(r"^(?:\(\*+\)|\*+|\(\d+\)|\d+\))\s+\S")
_DECOUPE_CHEVRON = re.compile(
    r"(?=(?:^|\s)(?:Sources?|Champs?|Lecture|Note de lecture|Notes?)\s*>\s*)", re.I
)


def _norm_espace(s):
    return " ".join(s.split())


def _desechapper_debut_para(lignes_para):
    return " ".join(
        (l[1:] if l.startswith("\\") else l).strip() for l in lignes_para if l.strip()
    )


def _classer_pied(texte):
    """Tente de classer un paragraphe de pied de tableau en une ou plusieurs paires `(cle, valeur)`.
    Rend `None` si le paragraphe est ambigu (ne jamais deviner)."""
    t = _norm_espace(texte)
    if not t:
        return None
    # Cas DREES multi-rubriques collées : « Notes > ... Lecture > ... Champ > ... Source > ... »
    if ">" in t and len(_DECOUPE_CHEVRON.findall(t)) >= 2:
        morceaux = [m.strip() for m in _DECOUPE_CHEVRON.split(t) if m.strip()]
        res = []
        for m in morceaux:
            r = _classer_pied_simple(m)
            if r is None:
                return None
            res.append(r)
        return res
    r = _classer_pied_simple(t)
    return [r] if r is not None else None


def _classer_pied_simple(t):
    for cle, pat in _RUBRIQUES_PIED:
        if m := pat.match(t):
            val = m.group(1).strip()
            if val:
                return (cle, val)
            return None
    if _RENVOI_NOTE.match(t):
        return ("Note", t)
    return None


def _attrs_tableau_sans_obsoletes(attrs_str):
    """Retire `unite=` et `titre=` de la balise `<!-- tableau ... -->` et renvoie `(nouvelle_balise, titre, unite)`."""
    attrs = {}
    ordre = []
    for a in _ATTR.finditer(attrs_str):
        k = a.group(1)
        v = (a.group(2) if a.group(2) is not None else a.group(3)).replace("&quot;", '"')
        attrs[k] = v
        ordre.append(k)
    titre = attrs.pop("titre", None)
    unite = attrs.pop("unite", None)
    morceaux = []
    for k in ordre:
        if k not in attrs:
            continue
        v = attrs[k]
        morceaux.append(
            f' {k}="{v.replace(chr(34), "&quot;")}"'
            if re.search(r'[\s"]', v) or not v
            else f" {k}={v}"
        )
    return f"<!-- tableau{''.join(morceaux)} -->", titre, unite


def _migrer_champs_ligne(ligne):
    m = _CHAMP_V1.match(ligne)
    if not m:
        return ligne
    libelle = m.group(1).strip()
    if m.group(2) is not None:
        val = m.group(2).strip()
    elif m.group(3) is not None:
        val = m.group(3).strip()
    else:
        val = ""
    if libelle.endswith(":"):
        libelle = libelle[:-1].rstrip()
    return f"- **{libelle}** : {val}" if val else f"- **{libelle}** :"


def _separer_contenu_tableau(contenu):
    """Découpe le contenu interne d'un `<!-- tableau -->` en `(avant_items, grille, apres_items)`.
    Chaque item est `('champ', cle, val)` ou `('para', texte_brut_lignes)`."""
    avant, grille, apres = [], [], []
    etat = 0
    para = []

    def vider():
        if para:
            (avant if etat == 0 else apres).append(("para", list(para)))
            para.clear()

    for l in contenu:
        if l.startswith("|"):
            vider()
            etat = 1
            grille.append(l)
            continue
        if etat == 1:
            etat = 2
        if not l.strip():
            vider()
            continue
        if not para and (mc := _CHAMP_REGION.match(l)):
            (avant if etat == 0 else apres).append(("champ", mc.group(1), (mc.group(2) or "").strip()))
            continue
        para.append(l)
    vider()
    return avant, grille, apres


def _reconstruire_tableau(balise, avant_champs, avant_libres, grille, apres_champs, apres_libres):
    out = [balise]
    if avant_champs or avant_libres:
        for cle, val in avant_champs:
            out.append(f"- **{cle}** : {val}")
        for p in avant_libres:
            if avant_champs or p is not avant_libres[0]:
                out.append("")
            out.extend(p)
        out.append("")
    out.extend(grille)
    if apres_champs or apres_libres:
        out.append("")
        for cle, val in apres_champs:
            out.append(f"- **{cle}** : {val}")
        for idx, p in enumerate(apres_libres):
            if apres_champs or idx > 0:
                out.append("")
            out.extend(p)
    out.append("<!-- /tableau -->")
    return out


def migrer_texte(texte):
    """Migre un document Markdown v1 vers v2 de manière purement mécanique et sans perte.
    Rend `(nouveau_texte, stats)`."""
    lignes = texte.split("\n")
    # Préserver intact l'en-tête YAML
    if not lignes or lignes[0] != "---":
        return texte, {}
    fin_entete = next((k for k in range(1, len(lignes)) if lignes[k] == "---"), None)
    if fin_entete is None:
        return texte, {}

    out = list(lignes[: fin_entete + 1])
    stats = {
        "pied_page_supprimes": 0,
        "attributs_migres": 0,
        "titres_migres": 0,
        "titres_dedupliques": 0,
        "pieds_internes_migres": 0,
        "pieds_rapatries": 0,
        "champs_alignes": 0,
    }
    i = fin_entete + 1
    n_lignes = len(lignes)

    while i < n_lignes:
        l = lignes[i]

        # 1. Supprimer <!-- pied-page: ... -->
        if _PIED_PAGE.match(l):
            stats["pied_page_supprimes"] += 1
            i += 1
            # Éviter d'empiler des lignes vides consécutives
            while i < n_lignes and not lignes[i].strip() and out and not out[-1].strip():
                i += 1
            continue

        # 2. Aligner <!-- champs id=... -->
        if _CHAMPS_OUVRE.match(l):
            fin = next((k for k in range(i + 1, n_lignes) if lignes[k] == "<!-- /champs -->"), None)
            if fin is not None:
                out.append(l)
                for k in range(i + 1, fin):
                    nl = _migrer_champs_ligne(lignes[k])
                    if nl != lignes[k]:
                        stats["champs_alignes"] += 1
                    out.append(nl)
                out.append("<!-- /champs -->")
                i = fin + 1
                continue

        # 3. Migrer <!-- tableau ... --> ... <!-- /tableau --> (+ pieds orphelins juste après)
        if m := _TAB_OUVRE.match(l):
            fin = next((k for k in range(i + 1, n_lignes) if lignes[k] == "<!-- /tableau -->"), None)
            if fin is not None:
                nouvelle_balise, attr_titre, attr_unite = _attrs_tableau_sans_obsoletes(m.group(1))
                contenu = lignes[i + 1 : fin]
                avant_items, grille, apres_items = _separer_contenu_tableau(contenu)

                avant_champs = []
                avant_libres = []
                vus_avant = set()
                for item in avant_items:
                    if item[0] == "champ":
                        avant_champs.append((item[1], item[2]))
                        vus_avant.add(item[1])
                    else:
                        avant_libres.append(item[1])

                # Attribut titre= -> champ Titre
                if attr_titre and "Titre" not in vus_avant:
                    avant_champs.insert(0, ("Titre", _norm_espace(attr_titre)))
                    vus_avant.add("Titre")
                    stats["attributs_migres"] += 1
                # Paragraphe unique avant la grille -> champ Titre (uniquement si non ambigu)
                elif len(avant_libres) == 1 and "Titre" not in vus_avant:
                    val_titre = _desechapper_debut_para(avant_libres[0])
                    if val_titre:
                        avant_champs.insert(0, ("Titre", val_titre))
                        vus_avant.add("Titre")
                        avant_libres = []
                        stats["titres_migres"] += 1

                # Attribut unite= -> champ Unité
                if attr_unite and "Unité" not in vus_avant:
                    avant_champs.append(("Unité", _norm_espace(attr_unite)))
                    vus_avant.add("Unité")
                    stats["attributs_migres"] += 1

                # Dédupliquer un `# Titre` immédiatement au-dessus s'il est strictement identique au Titre du tableau
                titre_tab = next((v for c, v in avant_champs if c == "Titre"), None)
                if titre_tab:
                    j = len(out) - 1
                    while j >= fin_entete + 1 and not out[j].strip():
                        j -= 1
                    if j >= fin_entete + 1 and (mh := _TITRE_MD.match(out[j])):
                        if _norm_espace(mh.group(2)) == _norm_espace(titre_tab):
                            del out[j]
                            while j < len(out) and not out[j].strip() and j > fin_entete + 1 and not out[j - 1].strip():
                                del out[j]
                            stats["titres_dedupliques"] += 1

                # Pieds internes
                apres_champs = []
                apres_libres = []
                vus_apres = set()
                for item in apres_items:
                    if item[0] == "champ":
                        apres_champs.append((item[1], item[2]))
                        if item[1] != "Note":
                            vus_apres.add(item[1])
                    else:
                        texte_p = _desechapper_debut_para(item[1])
                        classe = _classer_pied(texte_p)
                        if classe and all(c == "Note" or c not in vus_apres for c, _ in classe):
                            for c, v in classe:
                                apres_champs.append((c, v))
                                if c != "Note":
                                    vus_apres.add(c)
                            stats["pieds_internes_migres"] += 1
                        else:
                            apres_libres.append(item[1])

                # Rapatrier les pieds explicites flottant immédiatement après <!-- /tableau -->
                next_i = fin + 1
                while True:
                    k = next_i
                    while k < n_lignes and not lignes[k].strip():
                        k += 1
                    if k >= n_lignes:
                        break
                    premiere = lignes[k]
                    if premiere.startswith(("<!--", "#", "|", "- ", "[^")):
                        break
                    # Lire le paragraphe complet jusqu'à ligne vide ou bloc spécial
                    k_fin = k + 1
                    while (
                        k_fin < n_lignes
                        and lignes[k_fin].strip()
                        and not lignes[k_fin].startswith(("<!--", "#", "|", "- ", "[^"))
                    ):
                        k_fin += 1
                    texte_ext = _desechapper_debut_para(lignes[k:k_fin])
                    # N'absorber que les rubriques explicites (Source/Champ/Lecture/Note), pas les renvois ambigus
                    classe = _classer_pied(texte_ext)
                    if (
                        classe
                        and any(c in ("Source", "Champ", "Lecture") or _RUBRIQUES_PIED[3][1].match(_norm_espace(texte_ext)) for c, _ in classe)
                        and all(c == "Note" or c not in vus_apres for c, _ in classe)
                    ):
                        for c, v in classe:
                            apres_champs.append((c, v))
                            if c != "Note":
                                vus_apres.add(c)
                        stats["pieds_rapatries"] += 1
                        next_i = k_fin
                    else:
                        break

                out.extend(
                    _reconstruire_tableau(
                        nouvelle_balise,
                        avant_champs,
                        avant_libres,
                        grille,
                        apres_champs,
                        apres_libres,
                    )
                )
                i = next_i
                continue

        out.append(l)
        i += 1

    nouveau = "\n".join(out)
    return nouveau, stats


def _migrer_fichier(args):
    chemin, sec = args
    p = pathlib.Path(chemin)
    avant = p.read_text(encoding="utf-8")
    apres, stats = migrer_texte(avant)
    if apres == avant:
        return str(p), False, stats, None
    try:
        fmt.lire(apres)
    except fmt.ErreurFormat as e:
        return str(p), False, stats, str(e)
    if not sec:
        p.write_text(apres, encoding="utf-8")
    return str(p), True, stats, None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("fichiers", nargs="*", help="fichiers à migrer (tous sous documents/ si omis)")
    ap.add_argument("--sec", action="store_true", help="simulation sans écrire")
    a = ap.parse_args(argv)
    chemins = [pathlib.Path(f) for f in a.fichiers] if a.fichiers else sorted(DOCUMENTS.rglob("*.md"))
    taches = [(str(c), a.sec) for c in chemins]
    if len(taches) >= 32:
        with multiprocessing.Pool(4) as pool:
            resultats = list(pool.imap(_migrer_fichier, taches, 16))
    else:
        resultats = [_migrer_fichier(t) for t in taches]

    modifies = 0
    erreurs = []
    totaux = {}
    for ch, mod, stats, err in resultats:
        if err:
            erreurs.append((ch, err))
        if mod:
            modifies += 1
            for k, v in stats.items():
                totaux[k] = totaux.get(k, 0) + v

    mode = " (simulation)" if a.sec else ""
    print(f"{modifies}/{len(chemins)} document(s) migré(s){mode}, {len(erreurs)} erreur(s)")
    for k, v in sorted(totaux.items()):
        if v:
            print(f"  {k}: {v}")
    for ch, err in erreurs[:20]:
        print(f"ERREUR {ch}: {err}", file=sys.stderr)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
