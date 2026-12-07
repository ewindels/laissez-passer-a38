"""Pipeline des passes du parseur : exécution ordonnée et comptage.

Chaque passe (ou règle) qui modifie la lecture par défaut appelle
`compte(nom)` là où elle agit. Les comptes vont dans `controles.json` (`regles`), et
`lpa38 regles` les montre pour tout le corpus.
"""

import collections
import dataclasses

_COUNTS = collections.Counter()


@dataclasses.dataclass(frozen=True)
class Passe:
    nom: str
    fn: object


def executer(passes, ctx):
    """Exécute dans l'ordre les passes sur `ctx` (s'arrête si `ctx.stop` devient vrai)."""
    for p in passes:
        if getattr(ctx, "stop", False):
            break
        p.fn(ctx)


def compte(nom, n=1):
    if n:
        _COUNTS[nom] += n


def instantane():
    """Les comptes en cours, sans remettre le compteur à zéro."""
    return collections.Counter(_COUNTS)


def releve():
    """Les comptes depuis le dernier relevé, triés par nom ; remet le compteur à zéro."""
    out = dict(sorted(_COUNTS.items()))
    _COUNTS.clear()
    return out
