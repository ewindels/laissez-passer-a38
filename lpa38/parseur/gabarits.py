"""Mesures de mise en page du parseur, surchargeables par collection ou document.

Un parseur de collection peut surcharger des mesures (`PROFIL = {...}`), et une entrée du catalogue
peut faire de même (`"profil"`). L'entrée du catalogue l'emporte. `build` choisit le profil (`choisir`)
avant la première page ; le parseur lit `actif()`.
"""

import dataclasses


@dataclasses.dataclass(frozen=True)
class Gabarit:
    header_margin: float = 55.0          # points depuis le haut : en-tête de page
    footer_margin: float = 40.0          # points depuis le bas : pied de page
    running_header_limit: float = 100.0  # limite basse d'un en-tête courant sur plusieurs lignes
    running_header_gap: float = 4.0      # interligne maximal entre deux lignes d'un même en-tête courant
    body_line_min_width: float = 350.0   # largeur minimale d'une ligne de texte courant (taille du corps)
    text_colors: tuple = (0, 0x231F20, 0x1D1D1B)  # couleurs du texte ordinaire ; les autres comptent comme couleur
    toc_number_x: float = 0.75           # un numéro de page de sommaire commence au-delà de cette fraction de la largeur
    rule_min_width: float = 150.0        # longueur minimale d'un filet horizontal de tableau
    column_gap: float = 10.0             # largeur minimale d'un blanc entre deux colonnes de texte


_DEFAUT = Gabarit()
_ACTIF = _DEFAUT


def actif():
    return _ACTIF


def choisir(*overrides):
    """Applique chaque dictionnaire de `overrides` dans l'ordre (collection, puis catalogue) au profil
    par défaut. Renvoie les valeurs surchargées, pour `document.json`. Une clé inconnue est une erreur."""
    global _ACTIF
    changes = {}
    for o in overrides:
        changes.update(o or {})
    kwargs = dict(changes)
    if "text_colors" in kwargs:
        kwargs["text_colors"] = tuple(kwargs["text_colors"])
    _ACTIF = dataclasses.replace(_DEFAUT, **kwargs)
    return changes
