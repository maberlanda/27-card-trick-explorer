"""Sessione di lavoro J: stato scientifico, annotazioni, presentazione, cronologia.

Lo **stato scientifico** e' ``{strumento: input}`` per gli strumenti di
`esperimento.STRUMENTI` (Explorer, Simulatore/Pratica, Tavola,
Riconoscimento, Laboratorio, Successione L90). I risultati non stanno nella
sessione: li ricalcola `esperimento.crea_documento` quando si salva, e
`verifica_documento` quando si carica.

La **presentazione** (livello didattico, scheda, sotto-scheda) e' salvata ma
non entra ne' nel digest scientifico ne' nella cronologia.

Il caricamento e' transazionale: `carica` restituisce una NUOVA sessione
solo se il documento e' VERIFIED; altrimenti nessuna sessione e il rapporto.
Chi chiama sostituisce la sessione corrente in un solo passo.

Il salvataggio o riesce per intero o non cambia nulla, ne' sul disco ne' nella
sessione. Quando la sessione supera il limite di dimensione,
`salva_copia_senza_cronologia` scrive altrove lo stato corrente: la sessione
resta quella completa, con il suo percorso, e resta da salvare.
"""

from __future__ import annotations

import copy
import os
import uuid
from typing import Optional

from . import archivio, esperimento as E
from .cronologia import Cronologia, CronologiaNonValida, stato_vuoto

__all__ = ["SessioneLavoro"]


def _stesso_file(a, b) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:                                # almeno uno dei due non esiste
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


class SessioneLavoro:
    def __init__(self, *, seed=None):
        self.id = uuid.uuid4().hex
        self.creato = E.adesso()
        self.seed = seed
        self.presentazione = None
        self.percorso = None
        self.fonti = ()                            # provenienza dichiarata dal file aperto
        self.cronologia = Cronologia(stato_vuoto())
        self._bozza_annotazioni = None

    # ── lettura ─────────────────────────────────────────────────────────────
    @property
    def stato_scientifico(self) -> dict:
        return self.cronologia.stato["scientifico"]

    @property
    def annotazioni(self) -> dict:
        return self.cronologia.stato["annotazioni"]

    @property
    def modificata(self) -> bool:
        return self.cronologia.modificata or (
            self._bozza_annotazioni is not None
            and self._bozza_annotazioni != self.annotazioni)

    @property
    def annotazioni_visibili(self) -> dict:
        """Bozza dell'editor, conservata anche quando la finestra viene chiusa."""
        return copy.deepcopy(self._bozza_annotazioni or self.annotazioni)

    def imposta_bozza_annotazioni(self, titolo, nota):
        ann = {"titolo": str(titolo), "nota": str(nota)}
        self._bozza_annotazioni = None if ann == self.annotazioni else ann

    def sincronizza_annotazioni(self):
        ann = self.annotazioni_visibili
        return self.imposta_annotazioni(ann["titolo"], ann["nota"])

    def input_di(self, strumento) -> Optional[dict]:
        return copy.deepcopy(self.stato_scientifico.get(strumento))

    # ── modifiche ───────────────────────────────────────────────────────────
    def registra(self, strumento: str, inp: Optional[dict], tipo="modifica"):
        """Nuovo input di uno strumento (None = strumento azzerato).

        Un input che il documento non potrebbe contenere solleva
        `E.EsperimentoNonValido` e lascia la sessione com'era.
        """
        if strumento not in E.STRUMENTI:
            raise KeyError(strumento)
        stato = self.cronologia.stato
        if inp is None:
            stato["scientifico"].pop(strumento, None)
        else:
            inp = E._jsonabile(inp)
            E.valida_input(strumento, inp, self.seed)
            stato["scientifico"][strumento] = inp
        return self.cronologia.registra(tipo, strumento, stato)

    def imposta_annotazioni(self, titolo: str, nota: str):
        stato = self.cronologia.stato
        stato["annotazioni"] = {"titolo": str(titolo), "nota": str(nota)}
        E.controlla_codificabile({"annotazioni": stato["annotazioni"]})
        evento = self.cronologia.registra("annotazione", "sessione", stato)
        self._bozza_annotazioni = None
        return evento

    def imposta_presentazione(self, livello, scheda=None, sottoscheda=None):
        self.presentazione = {"livello": livello, "scheda": scheda, "sottoscheda": sottoscheda}

    def registra_export(self, formato, nome, digest, successo=True):
        return self.cronologia.registra_esterno(
            "esportato", "export", {"formato": formato, "nome": str(nome),
                                    "digest": digest, "successo": bool(successo)})

    # ── documento e file ────────────────────────────────────────────────────
    def _documento(self, ann, cronologia, fonti) -> dict:
        return E.crea_documento(
            self.stato_scientifico, seed=self.seed, titolo=ann["titolo"], nota=ann["nota"],
            presentazione=self.presentazione, cronologia=cronologia,
            fonti=self._provenienza(fonti), esperimento_id=self.id, creato=self.creato)

    def _provenienza(self, fonti) -> list:
        """Le fonti di oggi; dove oggi il file manca, l'impronta gia' registrata."""
        note = {(f["ruolo"], f["nome"]): f for f in self.fonti}
        nuove = {(f["ruolo"], f["nome"]): f for f in fonti}
        for chiave, f in note.items():
            if not nuove.get(chiave, {}).get("disponibile"):
                nuove[chiave] = f
        return list(nuove.values())

    def documento(self, fonti=()) -> dict:
        return self._documento(self.annotazioni, self.cronologia.a_dati(), fonti)

    def salva(self, percorso, fonti=()) -> str:
        prima = self.cronologia.istantanea(), self._bozza_annotazioni
        try:
            self.sincronizza_annotazioni()
            digest = archivio.salva_documento(self.documento(fonti), percorso)
        except BaseException:
            istantanea, self._bozza_annotazioni = prima
            self.cronologia.torna_a(istantanea)
            raise
        self.percorso = str(percorso)
        self.cronologia.segna_salvato()
        return digest

    def salva_copia_senza_cronologia(self, percorso, fonti=()) -> str:
        """Stato corrente, annotazioni, seme e provenienza in un ALTRO file.

        Non e' un salvataggio: percorso, cronologia e stato «modificata» della
        sessione non cambiano.
        """
        if self.percorso and _stesso_file(percorso, self.percorso):
            raise E.EsperimentoNonValido("copia_su_originale", "$")
        return archivio.salva_documento(
            self._documento(self.annotazioni_visibili, None, fonti), percorso)

    @classmethod
    def da_documento(cls, doc: dict) -> "SessioneLavoro":
        """Sessione da un documento GIA' verificato (VERIFIED)."""
        s = cls(seed=doc["seed"])
        s.id, s.creato = doc["id"], doc["creato"]
        s.presentazione = copy.deepcopy(doc["presentazione"])
        s.fonti = tuple(copy.deepcopy(doc["fonti"]))
        stato = {"scientifico": {v["strumento"]: copy.deepcopy(v["input"]) for v in doc["voci"]},
                 "annotazioni": copy.deepcopy(doc["annotazioni"])}
        if doc["cronologia"] is not None:
            s.cronologia = Cronologia.da_dati(doc["cronologia"], stato)
        else:
            s.cronologia = Cronologia(stato)
        s.cronologia.registra_esterno("caricato", "sessione",
                                      {"id": doc["id"], "digest": doc["digest"]["scientifico"]})
        s.cronologia.segna_salvato()
        return s

    @classmethod
    def carica(cls, percorso, recupero=False):
        """(nuova sessione | None, rapporto). Nessun effetto se non VERIFIED."""
        rapporto = archivio.carica_documento(percorso, recupero)
        if not rapporto.verificato:
            return None, rapporto
        try:
            s = cls.da_documento(rapporto.documento)
        except (E.EsperimentoNonValido, CronologiaNonValida) as e:
            return None, E.rapporto_di(e)
        except Exception:
            return None, E.errore_interno()
        s.percorso = str(percorso)
        return s, rapporto
