"""Gabarits de mise en page : mesures et passes actives par famille de documents.

Remplace `profil.py`. Un gabarit regroupe :
- les mesures que le parseur ne sait pas encore déduire du document ;
- les passes désactivées (`desactivees`), si une famille de mise en page ne suit pas une passe
  du gabarit `defaut`.

Un parseur de collection peut désigner un gabarit (`GABARIT = "…"`) et/ou surcharger des mesures
(`PROFIL = {...}`), et une entrée du catalogue peut faire de même (`"gabarit"`, `"profil"`).
L'entrée du catalogue l'emporte. `build` choisit le gabarit (`choisir`) avant la première page ;
le parseur lit `actif()`.
"""

import dataclasses


@dataclasses.dataclass(frozen=True)
class Gabarit:
    header_margin: float = 55.0          # points depuis le haut : en-tête de page
    footer_margin: float = 40.0          # points depuis le bas : pied de page
    running_header_limit: float = 100.0  # limite basse d'un en-tête courant sur plusieurs lignes
    body_line_min_width: float = 350.0   # largeur minimale d'une ligne de texte courant (taille du corps)
    text_colors: tuple = (0, 0x231F20, 0x1D1D1B)  # couleurs du texte ordinaire ; les autres comptent comme couleur
    toc_number_x: float = 0.75           # un numéro de page de sommaire commence au-delà de cette fraction de la largeur
    rule_min_width: float = 150.0        # longueur minimale d'un filet horizontal de tableau
    column_gap: float = 10.0             # largeur minimale d'un blanc entre deux colonnes de texte
    desactivees: frozenset = frozenset() # noms de passes désactivées pour ce gabarit

    def active(self, nom):
        return nom not in self.desactivees


GABARITS = {
    "defaut": Gabarit(),
}

_ACTIF = GABARITS["defaut"]


def actif():
    return _ACTIF


def nom_gabarit(entry, parser=None):
    return entry.get("gabarit") or getattr(parser, "GABARIT", None) or "defaut"


def choisir(nom="defaut", *overrides):
    """Choisit le gabarit nommé, modifié par chaque dictionnaire de `overrides` dans l'ordre
    (collection, puis catalogue). Renvoie les valeurs surchargées, pour `document.json`.
    Un nom de gabarit ou une clé inconnue est une erreur."""
    global _ACTIF
    if nom not in GABARITS:
        raise KeyError(f"gabarit inconnu : {nom} (connus : {', '.join(GABARITS)})")
    base = GABARITS[nom]
    changes = {}
    for o in overrides:
        changes.update(o or {})
    kwargs = dict(changes)
    if "text_colors" in kwargs:
        kwargs["text_colors"] = tuple(kwargs["text_colors"])
    if "desactivees" in kwargs:
        kwargs["desactivees"] = base.desactivees | frozenset(kwargs["desactivees"])
    _ACTIF = dataclasses.replace(base, **kwargs)
    return changes
