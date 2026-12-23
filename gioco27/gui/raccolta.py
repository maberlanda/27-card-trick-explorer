"""Garbage collector ciclico solo sul thread Tk.

I widget Tk formano cicli di riferimenti, quindi vengono finalizzati dal
garbage collector ciclico. Python lo esegue nel thread che supera la soglia di
allocazioni: durante un calcolo e' quasi sempre il thread di lavoro, e li'
``tkinter.Variable.__del__`` (e quello di font e immagini) chiamerebbe Tcl
fuori dal thread dell'interfaccia, cosa che Tcl non consente.

`RaccoltaSulThreadTk` spegne la raccolta automatica finche' la finestra vive e
la esegue a intervalli dal ciclo degli eventi, con le soglie di Python.
I processi figli creati con ``fork`` riaccendono la raccolta: non hanno Tk.
"""
import gc
import os

INTERVALLO_MS = 250
#: ogni quante raccolte giovani se ne fa una completa
COMPLETA_OGNI = 20

_attive = 0


def _attiva():
    global _attive
    if _attive == 0:
        gc.disable()
    _attive += 1


def _disattiva():
    global _attive
    _attive = max(0, _attive - 1)
    if _attive == 0:
        gc.enable()


def _dopo_fork():
    global _attive
    if _attive:
        _attive = 0
        gc.enable()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_dopo_fork)


class RaccoltaSulThreadTk:
    """Vive quanto `radice`; alla sua distruzione ripristina Python com'era."""

    def __init__(self, radice):
        self._radice = radice
        self._giovani = 0
        self._chiusa = not gc.isenabled() and _attive == 0   # scelta altrui: non toccare
        if self._chiusa:
            return
        _attiva()
        try:
            radice.bind("<Destroy>", self._su_distruzione, add="+")
            self._timer = radice.after(INTERVALLO_MS, self._passo)
        except Exception:
            self._chiusa = True
            _disattiva()
            raise

    def _passo(self):
        if self._chiusa:
            return
        soglia = gc.get_threshold()[0]
        if soglia and gc.get_count()[0] > soglia:
            self._giovani += 1
            if self._giovani >= COMPLETA_OGNI:
                self._giovani = 0
                gc.collect()
            else:
                gc.collect(1)
        if not self._chiusa:
            self._timer = self._radice.after(INTERVALLO_MS, self._passo)

    def _su_distruzione(self, evento):
        if evento.widget is self._radice:
            self.chiudi()

    def chiudi(self):
        if self._chiusa:
            return
        self._chiusa = True
        try:
            self._radice.after_cancel(self._timer)
        except Exception:                 # interprete Tk gia' distrutto
            pass
        _disattiva()
