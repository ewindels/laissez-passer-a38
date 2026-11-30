"""Le profil de mise en page : les mesures que le parseur ne sait pas encore déduire du document.

Les valeurs par défaut viennent des documents déjà entrés. Quand un nouveau format ne s'y plie pas
(en-tête plus haut, filets plus courts, texte d'une autre couleur), on ne change ni la constante,
qui vaut pour tout le corpus, ni le code par une condition sur ce document : on donne la valeur au
profil, dans le parseur de collection (`PROFIL = {...}`) ou dans l'entrée du catalogue (`"profil": {...}`).
L'entrée du catalogue l'emporte. Les valeurs changées sont notées dans `document.json`
(`extraction.profil`).

`build` choisit le profil (`choisir`) avant de lire la première page ; le parseur lit `actif()`.
"""

import dataclasses


@dataclasses.dataclass(frozen=True)
class Profil:
    header_margin: float = 55.0          # points depuis le haut : en-tête de page
    footer_margin: float = 40.0          # points depuis le bas : pied de page
    running_header_limit: float = 100.0  # limite basse d'un en-tête courant sur plusieurs lignes
    body_line_min_width: float = 350.0   # largeur minimale d'une ligne de texte courant (taille du corps)
    text_colors: tuple = (0, 0x231F20, 0x1D1D1B)  # couleurs du texte ordinaire ; les autres comptent comme couleur
    toc_number_x: float = 0.75           # un numéro de page de sommaire commence au-delà de cette fraction de la largeur
    rule_min_width: float = 150.0        # longueur minimale d'un filet horizontal de tableau
    column_gap: float = 10.0             # largeur minimale d'un blanc entre deux colonnes de texte


_ACTIF = Profil()


def actif():
    return _ACTIF


def choisir(*overrides):
    """Le profil par défaut, modifié par chaque dictionnaire de `overrides`, dans l'ordre (collection,
    puis catalogue). Renvoie les valeurs changées, pour `document.json`. Une clé inconnue est une erreur."""
    global _ACTIF
    changes = {}
    for o in overrides:
        changes.update(o or {})
    if "text_colors" in changes:
        changes["text_colors"] = tuple(changes["text_colors"])
    _ACTIF = Profil(**changes)
    return changes
