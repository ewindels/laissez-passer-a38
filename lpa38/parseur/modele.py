"""Structures intermédiaires du parseur (représentation entre l'extraction brute et les blocs)."""

import dataclasses


@dataclasses.dataclass
class Grille:
    """Un tableau PyMuPDF en cours de lecture et de réparation par les passes."""
    page: object
    table: object
    body_lines: list
    segments: object
    rows: list
    rect: object
    right: float = None
    stop: bool = False


class Cellule(str):
    """Le texte d'une cellule de tableau, tel qu'il sort, et les lignes du PDF qui le composent (`morceaux`,
    ou leurs fragments quand `split_line_by_cols` coupe une ligne).

    C'est une chaîne : ce qui lit le texte d'une cellule le lit sans changement, et la sortie ne garde que
    le texte. Les morceaux servent à vérifier l'extraction (`defauts_grille`) et à lire la structure
    (`structure.py`). `cadre` : (x0, y0, x1, y1) de la cellule quand on le connaît (cellule PyMuPDF ; pour la
    bande d'une grille refaite, y0 et y1 sont None) ; une cellule fusionnée couvre toutes ses colonnes, ou
    toutes ses rangées."""

    def __new__(cls, texte, morceaux=(), cadre=None):
        c = super().__new__(cls, texte)
        c.morceaux = tuple(morceaux)
        c.cadre = cadre
        return c


def morceaux(c):
    """Les morceaux d'une cellule ; aucun pour un texte qui n'en porte pas (cellule vide, texte corrigé)."""
    return getattr(c, "morceaux", ())


def joindre(cellules, texte):
    """Une cellule faite de plusieurs : `texte`, et les morceaux de toutes."""
    return Cellule(texte, [m for c in cellules for m in morceaux(c)])
