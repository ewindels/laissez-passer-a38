"""Lit et vérifie les vocabulaires des tags (`referentiels/vocabulaires/`, voir son README).

Un fichier `<cle>.yaml` par clé de tag. Le contrôle refuse un fichier mal formé, et un `implique` vers une clé ou
une valeur qui n'existe pas.
"""

import argparse
import pathlib
import re
import sys
import unicodedata

import yaml

RACINE = pathlib.Path(__file__).resolve().parent.parent
DOSSIER = "referentiels/vocabulaires"
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MOTIFS_GRANDEUR_BANNIS = re.compile(r"(^nombre-de-|-moyen$|-moyenne$|-moyen-|-moyenne-|-corrige-de-|-par-annee-de-revenus$)")
CHAMPS_CLE = {
    "cle", "sens", "absent", "frontieres", "valeurs", "ouvert", "forme",
    "regles", "rattachement-avec", "exclusif-avec", "avec",
}
CHAMPS_VALEUR = {"nom", "alias", "implique"}
CHAMPS_REGLE = {"motif", "implique", "pourquoi", "reciproque", "remplace-par"}


def lire(textes):
    """{cle: vocabulaire} et {fichier: [erreurs]}, depuis {nom de fichier: texte YAML}."""
    vocs, erreurs = {}, {}
    for nom, texte in sorted(textes.items()):
        try:
            v = yaml.safe_load(texte)
        except yaml.YAMLError as e:
            erreurs[nom] = [f"YAML illisible : {e}"]
            continue
        es = forme(nom, v)
        if es:
            erreurs[nom] = es
        else:
            vocs[v["cle"]] = v
    for nom, cle in ((f"{c}.yaml", c) for c in list(vocs)):
        es = impliques(vocs[cle], vocs)
        if es:
            erreurs.setdefault(nom, []).extend(es)
    return vocs, erreurs


def forme(nom, v):
    if not isinstance(v, dict):
        return ["un vocabulaire est un dictionnaire"]
    es = [f"champ inconnu : {k}" for k in v if k not in CHAMPS_CLE]
    if v.get("cle") != nom.removesuffix(".yaml") or not ID.fullmatch(str(v.get("cle"))):
        es.append("`cle` doit être le nom du fichier, en minuscules et tirets")
    if not isinstance(v.get("sens"), str) or not v["sens"].strip():
        es.append("`sens` dit ce que la clé veut dire")
    if v.get("cle") != "unite" and (not isinstance(v.get("absent"), str) or not v["absent"].strip()):
        es.append("`absent` dit ce que veut dire l'absence de la clé")
    if "frontieres" in v and (not isinstance(v["frontieres"], str) or not v["frontieres"].strip()):
        es.append("`frontieres` doit être une chaîne non vide")
    valeurs = v.get("valeurs")
    if v.get("ouvert"):
        if valeurs is not None:
            es.append("une clé `ouvert` ne liste pas ses valeurs")
        if not regex_valide(v.get("forme")):
            es.append(
                "une clé `ouvert` donne la `forme` de ses ids (expression régulière)"
            )
    elif not isinstance(valeurs, dict) or not valeurs:
        es.append("`valeurs` liste les valeurs de la clé (ou la clé est `ouvert`)")
    else:
        for vid, val in valeurs.items():
            if not ID.fullmatch(str(vid)):
                es.append(f"{vid} : un id est en minuscules, chiffres et tirets")
            if v.get("cle") == "grandeur" and MOTIFS_GRANDEUR_BANNIS.search(str(vid)):
                es.append(f"{vid} : motif banni dans grandeur (utiliser calcul ou serie)")
            if (
                not isinstance(val, dict)
                or not isinstance(val.get("nom"), str)
                or not val["nom"].strip()
            ):
                es.append(f"{vid} : `nom` est le nom canonique")
                continue
            es += [
                f"{vid} : champ inconnu : {k}" for k in val if k not in CHAMPS_VALEUR
            ]
            alias = val.get("alias")
            if alias is not None:
                if not isinstance(alias, list) or not all(isinstance(a, str) and a.strip() for a in alias):
                    es.append(f"{vid} : `alias` est une liste de libellés non vides")
    for r in v.get("regles", []) or []:
        if (
            not isinstance(r, dict)
            or not regex_valide(r.get("motif"))
            or not r.get("pourquoi")
            or not (r.get("implique") or r.get("remplace-par"))
        ):
            es.append("une règle a un `motif` valide, un `implique` ou un `remplace-par`, et un `pourquoi`")
        elif set(r) - CHAMPS_REGLE:
            es.append(f"règle {r['motif']} : champ inconnu : {', '.join(sorted(set(r) - CHAMPS_REGLE))}")
        elif "remplace-par" in r:
            es += remplacement(r["motif"], str(r["remplace-par"]), v)
    return es


def remplacement(motif, nouveau, v):
    """Un code remplacé l'est en une fois, par un code de la forme attendue qui n'est pas lui-même remplacé."""
    es = []
    if not v.get("ouvert") or not re.fullmatch(str(v.get("forme") or ""), nouveau):
        es.append(f"règle {motif} : `remplace-par` {nouveau} n'a pas la forme d'un code de la clé")
    if any("remplace-par" in x and regex_valide(x.get("motif")) and re.fullmatch(x["motif"], nouveau)
           for x in v["regles"] if isinstance(x, dict)):
        es.append(f"règle {motif} : {nouveau} est lui-même remplacé ; donne le dernier code")
    return es


def regex_valide(m):
    if not isinstance(m, str) or not m:
        return False
    try:
        re.compile(m)
    except re.error:
        return False
    return True


def impliques(v, vocs):
    """Ce qu'une valeur ou une règle implique vise une clé et une valeur qui existent."""
    sources = [
        (vid, val.get("implique")) for vid, val in (v.get("valeurs") or {}).items()
    ]
    sources += [
        (f"règle {r.get('motif')}", r.get("implique"))
        for r in v.get("regles", []) or []
    ]
    es = [
        f"rattachement-avec : aucune clé {c}" for c in v.get("rattachement-avec", []) or [] if c not in vocs
    ]
    es += [
        f"exclusif-avec : aucune clé {c}" for c in v.get("exclusif-avec", []) or [] if c not in vocs
    ]
    for cle, vid in (v.get("avec") or {}).items():
        cible = vocs.get(cle)
        if cible is None:
            es.append(f"avec : aucune clé {cle}")
        elif vid is not None and not cible.get("ouvert") and vid not in cible.get("valeurs", {}):
            es.append(f"avec : {cle} n'a pas la valeur {vid}")
    for qui, imp in sources:
        for cle, vid in (imp or {}).items():
            cible = vocs.get(cle)
            if cible is None:
                es.append(f"{qui} implique {cle}:{vid} ; aucune clé {cle}")
            elif not cible.get("ouvert") and vid not in cible.get("valeurs", {}):
                es.append(f"{qui} implique {cle}:{vid} ; {cle} n'a pas cette valeur")
    return es


def charger(racine=RACINE):
    """Charge tous les vocabulaires sous `referentiels/vocabulaires/`."""
    textes = {f.name: f.read_text(encoding="utf-8") for f in sorted((racine / DOSSIER).glob("*.yaml"))}
    vocs, _ = lire(textes)
    return vocs


def verifier():
    """{chemin: [erreurs]} des vocabulaires."""
    textes = {f.name: f.read_text(encoding="utf-8") for f in sorted((RACINE / DOSSIER).glob("*.yaml"))}
    _, erreurs = lire(textes)
    return {f"{DOSSIER}/{n}": es for n, es in erreurs.items()}


def _norm(texte):
    """Normalise en minuscules ASCII sans accents pour la recherche."""
    nfd = unicodedata.normalize("NFD", str(texte).lower())
    sans_accents = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", sans_accents).strip()


def formater_index(vocs):
    """Résumé compact d'une ligne par clé (pour consultation sans ouvrir 80 YAML)."""
    lignes = []
    for cle, v in sorted(vocs.items()):
        if v.get("ouvert"):
            taille = "ouvert"
        else:
            taille = f"{len(v.get('valeurs') or {})} vals"
        meta = [taille]
        if v.get("exclusif-avec"):
            meta.append("excl:" + ",".join(v["exclusif-avec"]))
        if v.get("avec"):
            avec_s = ",".join(f"{k}:{val}" if val is not None else k for k, val in v["avec"].items())
            meta.append("avec:" + avec_s)
        lignes.append(f"{cle:26} [{'; '.join(meta)}]  {v.get('sens', '')}")
    return "\n".join(lignes)


def formater_fiche_cle(vocs, cle, avec_valeurs=False):
    """Fiche structurée d'une clé (`sens`, `absent`, `frontieres`, invariants, valeurs)."""
    v = vocs.get(cle)
    if not v:
        return None
    lignes = [
        f"cle        : {cle}",
        f"type       : {'ouvert' if v.get('ouvert') else 'fermé'}",
        f"sens       : {v.get('sens', '')}",
    ]
    if v.get("absent"):
        lignes.append(f"absent     : {v['absent']}")
    if v.get("frontieres"):
        lignes.append(f"frontieres : {v['frontieres']}")
    if v.get("forme"):
        lignes.append(f"forme      : {v['forme']}")
    if v.get("exclusif-avec"):
        lignes.append(f"exclusif   : {', '.join(v['exclusif-avec'])}")
    if v.get("avec"):
        avec_s = ", ".join(f"{k}:{val}" if val is not None else k for k, val in v["avec"].items())
        lignes.append(f"avec       : {avec_s}")
    if v.get("rattachement-avec"):
        lignes.append(f"rattache   : {', '.join(v['rattachement-avec'])}")
    vals = v.get("valeurs") or {}
    if not v.get("ouvert"):
        lignes.append(f"valeurs    : {len(vals)}")
        if avec_valeurs or len(vals) <= 25:
            for vid, info in vals.items():
                alias = info.get("alias") or []
                alias_s = f"  [alias: {', '.join(alias)}]" if alias else ""
                lignes.append(f"  - {vid}: {info.get('nom', '')}{alias_s}")
        else:
            lignes.append("  (passer --valeurs pour tout lister, ou --chercher <terme> --cle " + cle + ")")
    return "\n".join(lignes)


def chercher(vocs, requete, cle_filtre=None, limite=15):
    """Cherche `requete` dans les clés, ids, noms et alias. Retourne une liste de résultats triés."""
    q = _norm(requete)
    if not q:
        return []
    q_toks = set(q.split())
    resultats = []

    for cle, v in sorted(vocs.items()):
        if cle_filtre and cle != cle_filtre:
            continue
        cle_n = _norm(cle)
        sens_n = _norm(v.get("sens", ""))
        if q == cle_n:
            resultats.append((100, cle, None, v.get("sens", ""), []))
        elif q in cle_n or q in sens_n:
            resultats.append((60, cle, None, v.get("sens", ""), []))

        for vid, info in (v.get("valeurs") or {}).items():
            vid_n = _norm(vid)
            nom = info.get("nom", "")
            nom_n = _norm(nom)
            alias = info.get("alias") or []
            alias_n = [_norm(a) for a in alias]

            score = 0
            if q == vid_n:
                score = 100
            elif q == nom_n or q in alias_n:
                score = 95
            elif vid_n.startswith(q) or nom_n.startswith(q):
                score = 80
            elif q in vid_n or q in nom_n or any(q in a for a in alias_n):
                score = 70
            else:
                champ_toks = set(vid_n.split()) | set(nom_n.split())
                for a in alias_n:
                    champ_toks |= set(a.split())
                if q_toks and q_toks <= champ_toks:
                    score = 55
                elif q_toks and len(q_toks & champ_toks) >= max(1, len(q_toks) - 1) and len(q_toks) > 1:
                    score = 35
            if score:
                resultats.append((score, cle, vid, nom, alias))

    resultats.sort(key=lambda r: (-r[0], r[1], r[2] or ""))
    return resultats[:limite]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Consulter le vocabulaire des tags sans ouvrir tous les YAML.")
    ap.add_argument("--index", action="store_true", help="lister toutes les clés en une ligne")
    ap.add_argument("--cle", help="afficher la fiche d'une clé (ou filtrer --chercher)")
    ap.add_argument("--valeurs", action="store_true", help="avec --cle, lister toutes les valeurs même si > 25")
    ap.add_argument("--chercher", help="chercher un terme dans les clés, ids, noms et alias")
    ap.add_argument("--limite", type=int, default=15, help="nombre maximal de résultats pour --chercher (défaut: 15)")
    args = ap.parse_args(argv)

    vocs = charger()
    if args.index:
        print(formater_index(vocs))
        return 0
    if args.chercher:
        res = chercher(vocs, args.chercher, cle_filtre=args.cle, limite=args.limite)
        if not res:
            print("Aucune correspondance.")
            return 0
        cles_vues = []
        for _, cle, vid, texte, alias in res:
            if cle not in cles_vues:
                cles_vues.append(cle)
            if vid is None:
                print(f"[clé] {cle} — {texte}")
            else:
                alias_s = f"  [alias: {', '.join(alias)}]" if alias else ""
                print(f"{cle}:{vid} — {texte}{alias_s}")
        frontieres = [(c, vocs[c]["frontieres"]) for c in cles_vues if vocs[c].get("frontieres")]
        if frontieres:
            print("\nFrontières des clés trouvées :")
            for c, f in frontieres:
                print(f"  {c}: {f}")
        return 0
    if args.cle:
        fiche = formater_fiche_cle(vocs, args.cle, avec_valeurs=args.valeurs)
        if fiche is None:
            print(f"Clé inconnue : {args.cle}", file=sys.stderr)
            return 1
        print(fiche)
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
