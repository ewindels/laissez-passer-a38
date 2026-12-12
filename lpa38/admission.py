"""Statut interne d'un document : `admis` ou `brut`, calculé à la construction.

Seuls les défauts globaux (texte manquant important, structure cassée, proportion importante de tableaux
en écart ou surcouche périmée) bloquent un document en `brut` dans l'atelier. Un défaut localisé sous le
seuil n'empêche pas la publication (`admis`) : il est signalé localement sur le tableau ou la page
concerné(e) dans `texte/<bloc-id>.md` et repris en lot par `lpa38 resume` / `revue-collection`.

- `admis` : tous les contrôles bloquants sont `ok` (ou `non-lance`) ou sous leur seuil (publiable) ;
- `brut` : au moins un contrôle bloquant dépasse son seuil ou est non admettable (bloqué en atelier).

Les contrôles qui gardent la surcouche (`corrections`, `signalements`) ne s'admettent jamais : un
avertissement y veut dire qu'un fichier du dépôt est à mettre à jour.
"""

# contrôle : part maximale de défauts (défauts / base), strictement en dessous
SEUILS = {
    "couverture-texte": 0.02,       # caractères du PDF manquants / caractères du PDF
    "couverture-finale": 0.02,      # caractères manquants ou en trop après recollements / caractères du PDF
    "pagination": 0.01,             # pages sans bloc non reconnues / pages
    "ordre-lecture": 0.01,          # avertissements de lecture / fiches
    "totaux-tableaux": 0.10,        # tableaux dont un total ne retombe pas / tableaux
    "continuite-collection": 0.01,  # codes sans zéro de tête et numéros de longueur inhabituelle / fiches
                                    # (une édition qui lit bien moins de fiches que ses voisines : jamais)
    "intertitres-numerotes": 0.10,  # intertitres « n.n » lus comme paragraphes / blocs numérotés « n.n »
    "en-tete-tableaux": 0.10,       # tableaux dont l'en-tête est une rangée de données / tableaux
    "coherence-chiffrages": 0.01,   # écarts non reconnus / fiches
    "coherence-sommaire": 0.01,     # articles du sommaire sans enregistrement, et l'inverse, non reconnus / articles
    "couverture-indicateurs": 0.10, # tableaux d'indicateurs non rattachés à un indicateur, non reconnus / tableaux d'indicateurs
    "rapprochement-editions": 0.01, # fiches absentes citées et champs isolés non reconnus / fiches comparées
}

# nombre minimal absolu de défauts pour qu'un contrôle localisable bloque un document entier
# (évite de bloquer un document de 10–40 tableaux sur 1 ou 2 cas isolés, signalés localement).
MIN_ABSOLU = {
    "totaux-tableaux": 3,
    "en-tete-tableaux": 3,
    "intertitres-numerotes": 3,
    "couverture-indicateurs": 3,
}

# contrôles de forme mesurés mais pas encore bloquants : leur avertissement se lit dans `lpa38 resume`, avec
# sa mesure, sans effet sur le statut. Pour les rendre bloquants : leur donner un seuil dans `SEUILS` et les
# retirer d'ici.
NON_BLOQUANTS = {"frontieres", "forme-titres", "gabarit", "coherence-credits"}


def au_dessus(nom, m):
    """Le contrôle `nom` en avertissement, de mesure (défauts, base) ou None, empêche-t-il l'admission ?"""
    if nom in NON_BLOQUANTS:
        return False
    seuil = SEUILS.get(nom)
    if seuil is None or m is None:
        return True
    d, base = m
    if not base:
        return True
    return d >= MIN_ABSOLU.get(nom, 1) and d / base >= seuil


def statut(checks, mesures):
    """(statut, contrôle `admission` ou None). Ajoute `mesure` aux contrôles en avertissement."""
    open_ = []
    for c in checks:
        if c["resultat"] in ("ok", "non-lance"):
            continue
        if c["nom"] not in NON_BLOQUANTS:
            open_.append(c)
        elif c["nom"] in mesures:
            c["mesure"] = {"defauts": mesures[c["nom"]][0], "base": mesures[c["nom"]][1], "seuil": None}
    if not open_:
        return "admis", None
    problemes, ok = [], []
    for c in open_:
        nom, seuil, m = c["nom"], SEUILS.get(c["nom"]), mesures.get(c["nom"])
        if seuil is None or m is None:
            problemes.append(f"{nom} : jamais admis")
            continue
        d, base = m
        c["mesure"] = {"defauts": d, "base": base, "seuil": seuil}
        if au_dessus(nom, m):
            min_a = MIN_ABSOLU.get(nom, 1)
            prec = f" et ≥ {min_a}" if min_a > 1 else ""
            problemes.append(f"{nom} : {d}/{base}, au-dessus du seuil de {seuil:.1%}{prec}")
        else:
            ok.append(f"{nom} ({d}/{base})")
    check = {"nom": "admission", "resultat": "ok" if not problemes else "avertissement",
             "detail": "; ".join(([f"admis sous les seuils : {', '.join(ok)}"] if ok else []) + problemes)}
    return ("admis" if not problemes else "brut"), check
