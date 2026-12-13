"""Traccia cumulativa di tre stadi, inclusa la partenza."""
import re
from collections import Counter
from itertools import islice
from dataclasses import dataclass
from functools import lru_cache

from ..core.combinations import cardinalita, normalizza_filtri, stadio_classico
from ..core.constants import J_OPTS, P_OPTS
from ..core.permutations import MSC, compute_stage, mat_to_perm27
from .classi_gamma import ElementoGamma, elementi_gamma
from .procedure import ProceduraGioco
from .tabellone import PassoFlusso, flussi_procedura


@dataclass(frozen=True)
class Prefisso:
    fase: int
    elemento: ElementoGamma
    mazzo: tuple[int, ...]
    sigla: str
    impilamento: str
    rovescia: bool
    passi: tuple[PassoFlusso, ...] = ()
    fattori: tuple[str, ...] = ()
    dopo_j: tuple[int, ...] = ()
    dopo_msc: tuple[int, ...] = ()


@lru_cache(maxsize=1)
def _per_permutazione():
    return {e.perm: e for e in elementi_gamma()}


def percorso(procedura: ProceduraGioco) -> tuple[Prefisso, ...]:
    """Un nodo per istante, anche quando due cumulativi coincidono."""
    flussi = flussi_procedura(procedura)
    gamma = _per_permutazione()
    identita = tuple(range(27))
    nodi = [Prefisso(0, gamma[identita], identita, "", "", False)]
    for k in range(3):
        passi = tuple(f.passi[k] for f in flussi)
        passo = passi[0]
        perm = tuple(p.posizione_dopo for p in passi)
        mazzo = [0] * 27
        for carta, posizione in enumerate(perm):
            mazzo[posizione] = carta
        nodi.append(Prefisso(k+1, gamma[perm], tuple(mazzo), passo.mescolamento,
                             passo.impilamento, bool(passo.rovesciamento), passi))
    return tuple(nodi)


def csv_prefissi(nodi, confronto=()):
    if nodi[1].fattori:
        colonne = ("percorso", "stadio", "p0", "p1", "p2", "j0", "j1", "j2",
                   "mescolamento", "indice_gamma", "r", "tavola_h", "carta",
                   "dopo_j", "dopo_msc", "posizione", "posizioni_diverse")
        righe = []
        for nome, serie in (("modello", nodi), ("gioco", confronto)):
            for p in serie:
                k = p.fase
                d = differenze(nodi[k], confronto[k]) if confronto else ""
                for c, n in enumerate(p.elemento.perm):
                    righe.append((nome, k, *(p.fattori or ("",)*6), p.sigla,
                                  p.elemento.indice, p.elemento.r, p.elemento.tavola, c,
                                  p.dopo_j[c] if p.dopo_j else "",
                                  p.dopo_msc[c] if p.dopo_msc else "", n, d))
        return colonne, righe
    colonne = ("stadio", "mescolamento", "rovescia_prima", "impilamento",
               "indice_gamma", "r", "tavola_h", "carta", "posizione")
    righe = [(p.fase, p.sigla, int(p.rovescia), p.impilamento, p.elemento.indice,
              p.elemento.r, p.elemento.tavola, c, n)
             for p in nodi for c, n in enumerate(p.elemento.perm)]
    return colonne, righe


def differenze(a, b):
    return sum(x != y for x, y in zip(a.mazzo, b.mazzo))


def _applica(perm, posti):
    return tuple(perm[i] for i in posti)


def percorso_generale(params):
    """Segui la carta iniziale attraverso J, MSC e P, in ordine temporale."""
    gamma = _per_permutazione()
    posti = tuple(range(27))
    nodi = [Prefisso(0, gamma[posti], posti, "", "", False)]
    if len(params) != 3:
        raise ValueError("params")
    msc = mat_to_perm27(MSC)
    for k, s in enumerate(params, 1):
        if len(s) != 6 or any(v not in P_OPTS for v in s[:3]) or any(v not in J_OPTS for v in s[3:]):
            raise ValueError("P/J")
        p, j, _ = compute_stage(*s)
        dopo_j = _applica(mat_to_perm27(j), posti)
        dopo_msc = _applica(msc, dopo_j)
        posti = _applica(mat_to_perm27(p), dopo_msc)
        mazzo = tuple(sorted(range(27), key=posti.__getitem__))
        nodi.append(Prefisso(k, gamma[posti], mazzo, "", "", False,
                             fattori=tuple(s), dopo_j=dopo_j, dopo_msc=dopo_msc))
    return tuple(nodi)


def stadi_espliciti(testo):
    """Riconosci solo la forma estesa di R_label, senza dedurre fattori da T."""
    from ..core.algebra import _prep_explorer_expr
    testo = "".join(_prep_explorer_expr(testo).split())
    p = "(" + "|".join(P_OPTS) + ")"
    j = "(" + "|".join(J_OPTS) + ")"
    schema = r"\[\(" + "x".join([p]*3) + r"\)oMSCo\(" + "x".join([j]*3) + r"\)\]"
    m = re.fullmatch("o".join([schema]*3), testo)
    if m:
        v = m.groups()
        return tuple(v[i:i+3][::-1] + v[i+3:i+6][::-1] for i in (12, 6, 0))


def combinazione(filtri, numero):
    """Accesso diretto, base 1 come gli export. Ultimo stadio più veloce."""
    ff = normalizza_filtri(filtri)
    if not 1 <= numero <= cardinalita(ff):
        raise ValueError(numero)
    resto = numero - 1
    risultato = []
    for f in reversed(ff):
        resto, indice = divmod(resto, f.cardinalita())
        risultato.append(next(islice(f.combinazioni(), indice, None)))
    return tuple(reversed(risultato))


@lru_cache(maxsize=1728)
def _stadio(s):
    return tuple(mat_to_perm27(compute_stage(*s)[2]))


def riepilogo_filtri(filtri):
    """Molteplicità esatte. A ogni profondità restano al massimo 216 effetti."""
    prefissi = {tuple(range(27)): 1}
    primi = {tuple(range(27)): 0}
    for f in normalizza_filtri(filtri):
        stadi, indici = Counter(), {}
        for i, s in enumerate(f.combinazioni()):
            effetto = _stadio(s)
            stadi[effetto] += 1
            indici.setdefault(effetto, i)
        base = f.cardinalita()
        esempi = {}
        nuovi = Counter()
        for prima, n in prefissi.items():
            for dopo, m in stadi.items():
                t = _applica(dopo, prima)
                nuovi[t] += n*m
                # I dizionari conservano il primo incontro in ordine di export.
                esempi.setdefault(t, primi[prima]*base + indici[dopo])
        primi = esempi
        prefissi = nuovi
    gamma = _per_permutazione()
    return {gamma[t].tavola: (n, primi[t]+1) for t, n in prefissi.items()}


def quanti_classici(filtri):
    """Intersezione con il preset, anche per selezioni miste o con J libero."""
    n = 1
    for f in normalizza_filtri(filtri):
        n *= sum(stadio_classico(s) for s in f.combinazioni())
    return n
