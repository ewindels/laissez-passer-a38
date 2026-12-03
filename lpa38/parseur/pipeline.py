"""Pipeline des passes du parseur : exécution ordonnée et comptage.

Remplace `regles.py`. Chaque passe (ou règle) qui modifie la lecture par défaut appelle
`compte(nom)` là où elle agit. Les comptes vont dans `controles.json` (`regles`), et
`lpa38 regles` les montre pour tout le corpus.

Une passe enregistrée dans une étape (`Passe(nom, etape, fn)`) est exécutée par `executer()`
si elle est active dans le gabarit courant (`gabarits.actif().active(nom)`).
"""

import collections
import dataclasses

from . import gabarits

_COUNTS = collections.Counter()


@dataclasses.dataclass(frozen=True)
class Passe:
    nom: str
    etape: str
    fn: object


def active(nom):
    """Vrai si la passe `nom` est active dans le gabarit courant."""
    return gabarits.actif().active(nom)


def executer(passes, ctx):
    """Exécute dans l'ordre les passes actives sur `ctx` (s'arrête si `ctx.stop` devient vrai)."""
    for p in passes:
        if getattr(ctx, "stop", False):
            break
        if active(p.nom):
            p.fn(ctx)


def compte(nom, n=1):
    if n:
        _COUNTS[nom] += n


def releve():
    """Les comptes depuis le dernier relevé, triés par nom ; remet le compteur à zéro."""
    out = dict(sorted(_COUNTS.items()))
    _COUNTS.clear()
    return out
