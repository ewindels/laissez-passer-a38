"""Statut d'un document : `conforme`, `admis` ou `brut`, calculé à la construction.

Un contrôle en avertissement n'empêche pas de publier un document si son défaut est rare : moins
de 0,1 % du texte manquant, moins de 1 % des fiches mal lues, etc. (`SEUILS`). Le détail du contrôle,
dans `document.json`, dit ce qui reste. La revue de collection (skill `revue-collection`) reprend
ensemble les contrôles admis de tous les documents, pour en faire des règles du parseur là où ils
reviennent.

- `conforme` : tous les contrôles sont `ok` (ou `non-lance`) ;
- `admis` : chaque contrôle en avertissement est sous son seuil (ou n'a qu'un défaut, pour les
  contrôles de mise en forme d'`ISOLE_ADMIS`) ;
- `brut` sinon.

Les contrôles qui gardent la surcouche (`corrections`, `signalements`) ne s'admettent jamais : un
avertissement y veut dire qu'un fichier du dépôt est à mettre à jour.
"""

# contrôle : part maximale de défauts (défauts / base), strictement en dessous
SEUILS = {
    "couverture-texte": 0.001,      # caractères du PDF manquants / caractères du PDF
    "couverture-finale": 0.001,     # caractères manquants ou en trop après recollements / caractères du PDF
    "pagination": 0.01,             # pages sans bloc non reconnues / pages
    "ordre-lecture": 0.01,          # avertissements de lecture / fiches
    "totaux-tableaux": 0.01,        # tableaux dont un total ne retombe pas / tableaux
    "continuite-collection": 0.01,  # codes sans zéro de tête et numéros de longueur inhabituelle / fiches
                                    # (une édition qui lit bien moins de fiches que ses voisines : jamais)
    "intertitres-numerotes": 0.01,  # intertitres « n.n » lus comme paragraphes / blocs numérotés « n.n »
    "en-tete-tableaux": 0.01,       # tableaux dont l'en-tête est une rangée de données / tableaux
    "coherence-chiffrages": 0.01,   # écarts non reconnus / fiches
    "coherence-sommaire": 0.01,     # articles du sommaire sans enregistrement, et l'inverse, non reconnus / articles
    "couverture-indicateurs": 0.01, # tableaux d'indicateurs non rattachés à un indicateur, non reconnus / tableaux d'indicateurs
    "rapprochement-editions": 0.01,  # fiches absentes citées et champs isolés non reconnus / fiches comparées
}

# contrôles de mise en forme où un défaut isolé est toujours admis : leur base peut être petite
# (26 intertitres numérotés, 30 tableaux), et un seul intertitre ou en-tête mal lu n'empêche pas de lire
# le document. Les contrôles du texte et des chiffres n'ont pas cette marge.
ISOLE_ADMIS = {"intertitres-numerotes", "en-tete-tableaux"}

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
    return not base or (d / base >= seuil and not (d == 1 and nom in ISOLE_ADMIS))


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
        return "conforme", None
    problemes, ok = [], []
    for c in open_:
        nom, seuil, m = c["nom"], SEUILS.get(c["nom"]), mesures.get(c["nom"])
        if seuil is None or m is None:
            problemes.append(f"{nom} : jamais admis")
            continue
        d, base = m
        c["mesure"] = {"defauts": d, "base": base, "seuil": seuil}
        if au_dessus(nom, m):
            problemes.append(f"{nom} : {d}/{base}, au-dessus du seuil de {seuil:.1%}")
        else:
            ok.append(f"{nom} ({d}/{base})")
    check = {"nom": "admission", "resultat": "ok" if not problemes else "avertissement",
             "detail": "; ".join(([f"admis sous les seuils : {', '.join(ok)}"] if ok else []) + problemes)}
    return ("admis" if not problemes else "brut"), check
