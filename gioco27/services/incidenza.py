"""Matrici delle fibre. Le colonne di P indicano le origini."""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from ..core.constants import _MSC_PERM
from ..core.gioco_reale import T_da_tabellone, mescolamenti_da_numero
from .riconoscimento import permutazione


@dataclass(frozen=True)
class Trasporto:
    incidenza: tuple
    immagini: tuple
    conteggi: tuple
    matrice: tuple
    fattore: tuple | None


def _righe(matrice):
    return tuple(map(tuple, matrice.tolist()))


def trasporti(p):
    """Un risultato per livello 0, 1, 2. P e_x = e_{p(x)}."""
    p = permutazione(p)
    identita = np.eye(3, dtype=int)
    inversa = np.argsort(p)
    livelli = []
    for i in range(3):
        u = identita[np.arange(27) // (3 ** i) % 3]
        pu = u[inversa]  # P U sposta le righe senza materializzare P.
        n = u.T @ pu
        conteggi = _righe(n)
        matrice = tuple(tuple(Fraction(v, 9) for v in r) for r in conteggi)
        fattore = tuple(n.argmax(axis=0).tolist()) if (n.max(axis=0) == 9).all() else None
        livelli.append(Trasporto(_righe(u), _righe(pu), conteggi, matrice, fattore))
    return tuple(livelli)


def _prime_cinque(*valori):
    return valori + tuple(range(5, 27))


ESEMPI = (
    tuple(T_da_tabellone(mescolamenti_da_numero(91))),
    tuple(T_da_tabellone(mescolamenti_da_numero(175))),
    tuple(_MSC_PERM),
    _prime_cinque(0, 2, 1, 3, 4),
)

CONFRONTI = (
    (_prime_cinque(4, 1, 2, 3, 0), _prime_cinque(0, 3, 2, 1, 4)),
    (_prime_cinque(0, 1, 4, 3, 2), _prime_cinque(1, 0, 4, 2, 3)),
)
