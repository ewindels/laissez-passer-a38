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
