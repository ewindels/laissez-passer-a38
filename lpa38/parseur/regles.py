"""Compteur des règles du parseur : combien de fois chacune a agi pendant une construction.

Chaque règle qui modifie la lecture par défaut (recoller, refaire une grille, rattacher une unité…)
appelle `compte(nom)` là où elle agit. Les comptes vont dans `controles.json` (`regles`), et
`lpa38 regles` les montre pour tout le corpus. Une règle qui n'agit qu'une ou deux fois, dans un
seul document, est sans doute une correction déguisée : voir `docs/format.md`, section 11.
"""

import collections

_COUNTS = collections.Counter()


def compte(nom, n=1):
    if n:
        _COUNTS[nom] += n


def releve():
    """Les comptes depuis le dernier relevé, triés par nom ; remet le compteur à zéro."""
    out = dict(sorted(_COUNTS.items()))
    _COUNTS.clear()
    return out
