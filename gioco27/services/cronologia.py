"""Cronologia dell'applicazione e undo/redo (compartimento J).

Tre cronologie diverse, da non confondere:

A. cronologia **matematica** — la successione di Procedure del mazzo
   (`services.successione`, riga L90);
B. cronologia **dell'applicazione** — le modifiche dello stato di lavoro
   dell'utente, per undo/redo: questo modulo;
C. **lifecycle dei job** — revisioni e annullamento dei lavori asincroni
   (`services.lavoro`, `core.parallel`): nessun legame con questo modulo.

Lo stato di lavoro e' un dizionario JSON immutabile per convenzione
``{"scientifico": {strumento: input}, "annotazioni": {"titolo", "nota"}}``.
La presentazione (livello, scheda, focus, ridimensionamenti) non ci entra:
per costruzione non genera eventi.

Contratti:

* ``registra`` con uno stato uguale al corrente non crea eventi;
* dopo ``annulla`` una nuova modifica tronca il ramo di redo;
* ``annulla``/``ripristina`` sono deterministici e restituiscono lo stato
  da applicare;
* gli eventi **esterni** (export, caricamenti) si registrano ma non sono
  reversibili: undo non tocca mai file, email o lavori;
* «modificata» confronta il digest dello stato con quello dell'ultimo
  salvataggio, non un booleano: tornare con undo allo stato salvato torna
  «pulito».
"""

from __future__ import annotations

import copy
from typing import List, Optional

from .esperimento import (LIMITI, EsperimentoNonValido, controlla_catena, json_canonico,
                          sha256)

__all__ = ["Cronologia", "stato_vuoto", "CronologiaNonValida"]


class CronologiaNonValida(ValueError):
    def __init__(self, codice, **dati):
        super().__init__(codice)
        self.codice = codice
        self.dati = dati


def stato_vuoto() -> dict:
    return {"scientifico": {}, "annotazioni": {"titolo": "", "nota": ""}}


def _digest(stato) -> str:
    return sha256(json_canonico(stato))


class Cronologia:
    def __init__(self, stato_iniziale: Optional[dict] = None, *, revisione: int = 0):
        self._corrente = copy.deepcopy(stato_iniziale or stato_vuoto())
        self._eventi: List[dict] = []          # applicati (pila di undo)
        self._annullati: List[dict] = []       # ramo di redo
        self._esterni: List[dict] = []         # export, caricamenti: non reversibili
        self._revisione_base = revisione
        self._prossimo = 1
        self._salvato = _digest(self._corrente)

    # ── lettura ─────────────────────────────────────────────────────────────
    @property
    def stato(self) -> dict:
        return copy.deepcopy(self._corrente)

    @property
    def revisione(self) -> int:
        return self._eventi[-1]["revisione"] if self._eventi else self._revisione_base

    @property
    def numero_eventi(self) -> int:
        return len(self._eventi) + len(self._annullati) + len(self._esterni)

    @property
    def eventi(self):
        return tuple(copy.deepcopy(self._eventi))

    @property
    def esterni(self):
        return tuple(copy.deepcopy(self._esterni))

    def sintesi(self) -> dict:
        """Le tre pile senza gli stati: per elencarle non serve copiarli."""
        def voce(e):
            return {k: copy.deepcopy(e[k]) for k in ("id", "tipo", "origine", "revisione", "dati")}
        return {"eventi": [voce(e) for e in self._eventi],
                "annullati": [voce(e) for e in self._annullati],
                "esterni": [voce(e) for e in self._esterni]}

    def puo_annullare(self) -> bool:
        return bool(self._eventi)

    def puo_ripristinare(self) -> bool:
        return bool(self._annullati)

    @property
    def numeri(self) -> dict:
        """Quanti passi si possono annullare, ripristinare, e quanti sono esterni."""
        return {"annullabili": len(self._eventi), "ripristinabili": len(self._annullati),
                "esterni": len(self._esterni)}

    @property
    def modificata(self) -> bool:
        return _digest(self._corrente) != self._salvato

    def segna_salvato(self):
        self._salvato = _digest(self._corrente)

    # ── modifiche ───────────────────────────────────────────────────────────
    def registra(self, tipo: str, origine: str, nuovo_stato: dict) -> Optional[dict]:
        nuovo = copy.deepcopy(nuovo_stato)
        if _digest(nuovo) == _digest(self._corrente):
            return None
        cambia_scienza = nuovo["scientifico"] != self._corrente["scientifico"]
        evento = {"id": self._prossimo, "tipo": str(tipo), "origine": str(origine),
                  "revisione": self.revisione + (1 if cambia_scienza else 0),
                  "reversibile": True, "prima": self._corrente, "dopo": nuovo,
                  "dati": None}
        self._prossimo += 1
        self._eventi.append(evento)
        self._annullati.clear()
        self._corrente = copy.deepcopy(nuovo)
        self._limita()
        return copy.deepcopy(evento)

    def registra_esterno(self, tipo: str, origine: str, dati: dict) -> dict:
        evento = {"id": self._prossimo, "tipo": str(tipo), "origine": str(origine),
                  "revisione": self.revisione, "reversibile": False,
                  "prima": None, "dopo": None, "dati": copy.deepcopy(dati)}
        self._prossimo += 1
        self._esterni.append(evento)
        self._limita()
        return copy.deepcopy(evento)

    def annulla(self) -> Optional[dict]:
        if not self._eventi:
            return None
        evento = self._eventi.pop()
        self._annullati.append(evento)
        self._corrente = copy.deepcopy(evento["prima"])
        return self.stato

    def ripristina(self) -> Optional[dict]:
        if not self._annullati:
            return None
        evento = self._annullati.pop()
        self._eventi.append(evento)
        self._corrente = copy.deepcopy(evento["dopo"])
        return self.stato

    def _limita(self):
        while self.numero_eventi > LIMITI["eventi"]:
            (self._esterni if len(self._esterni) > len(self._eventi) else self._eventi).pop(0)

    # ── persistenza ─────────────────────────────────────────────────────────
    def istantanea(self) -> tuple:
        """Per tornare indietro se un salvataggio non riesce (gli eventi non cambiano)."""
        return (self._corrente, list(self._eventi), list(self._annullati), list(self._esterni),
                self._prossimo, self._salvato)

    def torna_a(self, istantanea: tuple) -> None:
        (self._corrente, self._eventi, self._annullati, self._esterni,
         self._prossimo, self._salvato) = istantanea

    def a_dati(self) -> dict:
        return {"eventi": copy.deepcopy(self._eventi),
                "annullati": copy.deepcopy(self._annullati),
                "esterni": copy.deepcopy(self._esterni),
                "revisione": self._revisione_base}

    @classmethod
    def da_dati(cls, dati: dict, stato_corrente: dict):
        """Ricostruisce la cronologia e controlla che sia coerente con lo stato."""
        try:
            controlla_catena(dati, stato_corrente)
        except EsperimentoNonValido as e:
            raise CronologiaNonValida(e.codice, percorso=e.percorso) from None
        c = cls(stato_corrente, revisione=dati["revisione"])
        c._eventi = copy.deepcopy(dati["eventi"])
        c._annullati = copy.deepcopy(dati["annullati"])
        c._esterni = copy.deepcopy(dati["esterni"])
        c._prossimo = max((e["id"] for e in c._eventi + c._annullati + c._esterni), default=0) + 1
        c._salvato = _digest(stato_corrente)
        return c
