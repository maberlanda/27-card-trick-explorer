"""Le parole per gli esiti di un esperimento, comuni alla finestra e alla CLI.

I servizi restituiscono codici stabili, una categoria e dei dati; qui
diventano una frase nella lingua attiva. Finestra e riga di comando usano le
stesse funzioni, cosi' lo stesso documento riceve la stessa spiegazione.
Niente Tk.
"""

from __future__ import annotations

from .core.log import percorso_log
from .i18n import format_integer, tr
from .services import esperimento as E

__all__ = ["spiega_errore", "spiega_rapporto", "significato", "conteggio"]

#: I codici con una frase propria; per gli altri parla la categoria.
_CON_FRASE = frozenset((
    "troppo_grande", "oltre_limite_recupero", "espressione_troppo_lunga",
    "annotazione_troppo_grande", "sequenza_troppo_lunga", "cronologia_troppo_lunga",
    "cronologia_interrotta", "stato_incoerente", "testo_non_codificabile",
    "json_invalido", "file_non_leggibile", "copia_su_originale"))


def spiega_rapporto(r: E.RapportoVerifica) -> str:
    """Perche' un documento e' stato rifiutato («» se e' verificato)."""
    if r.verificato:
        return ""
    if r.stato is E.Stato.INTERNAL_ERROR:
        return tr("diag.interno", percorso=percorso_log())
    if r.stato is E.Stato.CORRUPT and r.codice in _CON_FRASE:
        return tr(f"diag.{r.codice}", **{
            k: format_integer(v) for k, v in r.dati.items()
            if k in ("byte", "lunghezza", "massimo")})
    return tr(f"diag.categoria.{r.categoria}")


def spiega_errore(e: E.EsperimentoNonValido) -> str:
    """Lo stesso, per un'operazione rifiutata mentre si lavora."""
    return spiega_rapporto(E.rapporto_di(e))


def significato(r: E.RapportoVerifica) -> str:
    """La frase breve accanto allo stato."""
    chiave = f"session.state.{r.stato.value.lower()}"
    if r.stato is E.Stato.CORRUPT and r.categoria in ("limite", "coerenza", "file"):
        chiave += f".{r.categoria}"
    return tr(chiave)


def conteggio(r: E.RapportoVerifica, elencate: int | None = None) -> str:
    """Quante discrepanze ci sono, e quante se ne elencano se non tutte."""
    if r.stato not in (E.Stato.MISMATCH, E.Stato.INCOMPATIBLE_CONVENTION):
        return ""
    totale = len(r.diagnosi)
    if elencate is None or elencate >= totale:
        return tr("diag.discrepanze", totale=format_integer(totale))
    return tr("diag.discrepanze.parziali", totale=format_integer(totale),
              elencate=format_integer(elencate),
              altre=format_integer(totale - elencate))
