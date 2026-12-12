"""Cayley di H in ordine di Tavola. Ogni passo è una trasposizione a sinistra."""

from dataclasses import dataclass
from functools import lru_cache

from ..core import gioco_reale as gr
from . import laboratorio as lab


@dataclass(frozen=True)
class CayleyH:
    grafo: lab.Grafo
    generatori: tuple[int, ...]
    vicini: tuple[tuple[int, ...], ...]  # colonne in ordine di generatore
    percorsi: tuple[tuple[int, ...], ...]

    def passo(self, a, b):
        return self.generatori[self.vicini[a].index(b)]

    def parola(self, n):
        percorso = self.percorsi[n]
        return tuple(self.passo(a, b) for a, b in zip(percorso, percorso[1:]))

    def csv(self):
        intestazione = ("tavola", "M0", "M1", "M2", "ordine", "distanza", "cammino",
                        "generatori", "T", *(f"g_{g}" for g in self.generatori))
        righe = []
        for n, percorso in enumerate(self.percorsi):
            r = gr.riga_tavola(n)
            righe.append((n, *r["mescolamenti"], r["periodo"], len(percorso) - 1,
                          " ".join(map(str, percorso)), " ".join(map(str, self.parola(n))),
                          " ".join(map(str, r["T"])), *self.vicini[n]))
        return intestazione, righe


def nome_generatore(g):
    (livello, sigla), = [(i, s) for i, s in enumerate(gr.mescolamenti_da_numero(g))
                         if s != gr.SIGLE[0]]
    return f"M{livello}·{sigla}"


@lru_cache(maxsize=4)
def cayley_h(esclusa=None):
    """Tutte le trasposizioni o una coppia per livello. Ogni scelta genera H."""
    base = lab.grafo("cayley_h")
    tutti = base.adiacenza[base.radice]
    if esclusa is not None and esclusa not in {gr.mescolamenti_da_numero(g)[0] for g in tutti
                                               if g < 6}:
        raise ValueError(esclusa)
    generatori = tuple(g for g in tutti if esclusa not in gr.mescolamenti_da_numero(g))
    indice = lab._indice_h()
    elementi = lab._h()
    vicini = tuple(tuple(indice[lab._comp(elementi[g], x)] for g in generatori)
                   for x in elementi)
    grafo = base
    if esclusa is not None:
        archi = tuple((n, v) for n, riga in enumerate(vicini) for v in riga if n < v)
        grafo = lab.Grafo("cayley_h", lab.Dominio.H, False, base.vertici, archi, base.radice)
    # Stessa regola del Laboratorio: il minimo vicino che accorcia la distanza.
    percorsi = tuple(lab.cammino(grafo, grafo.radice, n) for n in grafo.vertici)
    return CayleyH(grafo, generatori, vicini, percorsi)
