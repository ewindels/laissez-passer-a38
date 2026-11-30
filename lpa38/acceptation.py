"""Statut `accepte` : un document dont les avertissements restent sous des seuils, et sont signalés.

Un contrôle en avertissement n'empêche pas de publier un document si son défaut est rare : moins
de 0,1 % du texte manquant, moins de 1 % des fiches mal lues, etc. (`SEUILS`). Le défaut n'est pas
oublié pour autant : `lpa38 accepter <doc-id>` écrit, pour chaque contrôle accepté, un signalement
de nature `controle-accepte` qui recopie son détail. La revue de série (skill `revue-serie`) les
reprend tous ensemble, pour en faire des règles du parseur là où ils reviennent.

Le statut se calcule à la construction :
- `controle` : tous les contrôles sont `ok` (ou `non-lance`) ;
- `accepte` : chaque contrôle en avertissement est sous son seuil, et un signalement
  `controle-accepte` porte exactement son détail actuel ;
- `brut` sinon. Un détail qui a changé (régression, ou défaut en partie réglé) demande de relancer
  `lpa38 accepter`, pour que le signalement dise ce qui reste.

Les contrôles qui gardent la surcouche (`corrections`, `attentes`, `signalements`) et l'`empreinte`
ne s'acceptent jamais : un avertissement y veut dire qu'un fichier du dépôt est à mettre à jour.
"""

import datetime
import json
import os

from . import signalements

NATURE = "controle-accepte"

# contrôle : part maximale de défauts (défauts / base), strictement en dessous
SEUILS = {
    "couverture-texte": 0.001,      # caractères du PDF manquants / caractères du PDF
    "couverture-finale": 0.001,     # caractères manquants ou en trop après recollements / caractères du PDF
    "pagination": 0.01,             # pages sans bloc non reconnues / pages
    "ordre-lecture": 0.01,          # avertissements de lecture / fiches
    "totaux-tableaux": 0.01,        # tableaux dont un total ne retombe pas / tableaux
    "continuite-serie": 0.01,       # codes sans zéro de tête et numéros de longueur inhabituelle / fiches
                                    # (une édition qui lit bien moins de fiches que ses voisines : jamais)
    "coherence-chiffrages": 0.01,   # écarts non reconnus / fiches
    "rapprochement-editions": 0.01,  # fiches absentes citées et champs isolés non reconnus / fiches comparées
}


def ouverts(checks):
    return [c for c in checks if c["resultat"] not in ("ok", "non-lance")]


def statut(checks, mesures, sigs):
    """(statut, contrôle `acceptation` ou None). Ajoute `mesure` aux contrôles en avertissement."""
    open_ = ouverts(checks)
    if not open_:
        return "controle", None
    acceptes = {s["controle"]: s for s in sigs if s.get("nature") == NATURE and s.get("controle")}
    problemes, ok = [], []
    for c in open_:
        nom, seuil, m = c["nom"], SEUILS.get(c["nom"]), mesures.get(c["nom"])
        if seuil is None or m is None:
            problemes.append(f"{nom} : jamais accepté")
            continue
        d, base = m
        c["mesure"] = {"defauts": d, "base": base, "seuil": seuil}
        if not base or d / base >= seuil:
            problemes.append(f"{nom} : {d}/{base}, au-dessus du seuil de {seuil:.1%}")
        elif nom not in acceptes:
            problemes.append(f"{nom} : sous le seuil, pas encore signalé (lpa38 accepter)")
        elif acceptes[nom].get("detail") != c["detail"]:
            problemes.append(f"{nom} : le détail a changé depuis le signalement (lpa38 accepter)")
        else:
            ok.append(f"{nom} ({d}/{base})")
    check = {"nom": "acceptation", "resultat": "ok" if not problemes else "avertissement",
             "detail": "; ".join(([f"accepté sous les seuils : {', '.join(ok)}"] if ok else []) + problemes)}
    return ("accepte" if not problemes else "brut"), check


def accepter(root, entry, out_dir):
    """Met les signalements `controle-accepte` d'un document au niveau de sa dernière construction.

    Retire ceux des contrôles revenus à `ok` ou dont le détail a changé, ajoute ceux des contrôles
    en avertissement sous leur seuil. Rend la liste des contrôles au-dessus du seuil (à régler)."""
    meta = json.load(open(os.path.join(out_dir, "document.json")))
    checks = meta["verification"]["controles"]
    items = signalements.load(entry["id"], root)
    keep = [s for s in items if s.get("nature") != NATURE]
    old = {s["controle"]: s for s in items if s.get("nature") == NATURE and s.get("controle")}
    nxt = max([s["id"] for s in items] or [0]) + 1
    trop, ajoutes, gardes = [], [], []
    for c in ouverts(checks):
        m = c.get("mesure")
        if c["nom"] not in SEUILS or not m:
            continue
        if not m["base"] or m["defauts"] / m["base"] >= m["seuil"]:
            trop.append(f"{c['nom']} ({m['defauts']}/{m['base']})")
            continue
        prev = old.get(c["nom"])
        if prev and prev.get("detail") == c["detail"]:
            keep.append(prev)
            gardes.append(c["nom"])
            continue
        keep.append({"id": nxt, "controle": c["nom"], "nature": NATURE, "etiquette": f"controle-{c['nom']}",
                     "constat": f"Contrôle « {c['nom']} » en avertissement, accepté sous le seuil "
                                f"({m['defauts']}/{m['base']}, seuil {m['seuil']:.1%}). À trier lors de la "
                                f"revue de série : règle du parseur, correction, écart de la source.",
                     "detail": c["detail"], "auteur": "lpa38 accepter",
                     "date": datetime.date.today().isoformat()})
        ajoutes.append(c["nom"])
        nxt += 1
    retires = sorted(set(old) - set(ajoutes) - set(gardes))
    signalements._write(entry["id"], root, sorted(keep, key=lambda s: s["id"]))
    print(f"{entry['id']} : acceptation — ajoutés {ajoutes or 'aucun'}, gardés {gardes or 'aucun'}, "
          f"retirés {retires or 'aucun'}" + (f" ; au-dessus du seuil : {trop}" if trop else ""))
    return trop
