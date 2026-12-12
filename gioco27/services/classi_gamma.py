"""Classi laterali di H in Γ, nell'ordine del Laboratorio."""

from dataclasses import dataclass
from functools import lru_cache

from ..core import gioco_reale as gr
from . import laboratorio as lab


CLASSI = ("H", "H ∘ MSC", "H ∘ MSC²")
POTENZE = ("MSC⁰", "MSC", "MSC²")


@dataclass(frozen=True)
class ElementoGamma:
    indice: int
    r: int
    tavola: int
    sigle: tuple[str, str, str]
    perm: tuple[int, ...]
    ordine: int

    @property
    def successivo(self):
        """T ∘ MSC, ossia composizione a destra, non aggiunta di uno stadio."""
        return (self.indice + 216) % 648

    @property
    def normale(self):
        return f"#{self.tavola} ∘ {POTENZE[self.r]}"


@lru_cache(maxsize=1)
def elementi_gamma():
    elementi = []
    for i, t in enumerate(lab.elementi(lab.Dominio.GAMMA)):
        r, n = divmod(i, 216)
        elementi.append(ElementoGamma(i, r, n, gr.mescolamenti_da_numero(n), t, lab.ordine(t)))
    return tuple(elementi)


def indice_gamma(t):
    if t is not None:
        e = lab.etichetta(t)
        if e.r is not None:
            return 216 * e.r + e.numero_tavola
    return None


def csv_gamma():
    colonne = ("indice_gamma", "classe", "r", "tavola_h", "M0", "M1", "M2",
               "completa", "ordine", "T_composta_MSC", "T")
    return colonne, [(e.indice, CLASSI[e.r], e.r, e.tavola, *e.sigle, int(e.r == 0),
                      e.ordine, e.successivo, " ".join(map(str, e.perm)))
                     for e in elementi_gamma()]
