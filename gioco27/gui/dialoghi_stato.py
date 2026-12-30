"""Scelte esplicite su reset, abbandono e dimensione dell'esperimento (UX-1, EXP-01)."""
import tkinter as tk
from tkinter import ttk

from .common import prepara_dialogo
from .i18n import format_integer, tr


def _scegli(parent, titolo, testo, scelte):
    dlg = tk.Toplevel(parent)
    dlg.title(titolo)
    dlg.resizable(False, False)
    dlg.transient(parent)
    risultato = None

    def termina(valore=None):
        nonlocal risultato
        risultato = valore
        dlg.destroy()

    ttk.Label(dlg, text=testo, wraplength=520, justify="left",
              padding=16).pack(fill="x")
    riga = ttk.Frame(dlg, padding=(16, 0, 16, 16))
    riga.pack(fill="x")
    for valore, chiave in scelte:
        bottone = ttk.Button(riga, text=tr(chiave),
                             command=lambda v=valore: termina(v))
        bottone.pack(side="left", padx=4)
    dlg.protocol("WM_DELETE_WINDOW", termina)
    dlg.bind("<Escape>", lambda e: termina())
    dlg.grab_set()
    prepara_dialogo(dlg, bottone)  # Annulla è sempre l'ultima scelta.
    parent.wait_window(dlg)
    return risultato


def conferma_reset(parent):
    return _scegli(parent, tr("workspace.reset.title"), tr("workspace.reset.confirm"),
                   ((True, "workspace.reset.action"), (None, "button.cancel"))) is True


def conferma_copia(parent, errore, numeri):
    """La sessione non sta nel limite: annullare o farne una copia senza cronologia?"""
    return _scegli(parent, tr("session.oversize.title"), tr(
        "session.oversize.text", byte=format_integer(errore.dati["byte"]),
        massimo=format_integer(errore.dati["massimo"]),
        **{k: format_integer(v) for k, v in numeri.items()}),
        ((True, "session.oversize.copy"), (None, "button.cancel"))) is True


def conferma_recupero(parent, nome, dati):
    """Aprire comunque un documento oltre il limite ordinario?"""
    return _scegli(parent, tr("session.recover.title"), tr(
        "session.recover.text", nome=nome, byte=format_integer(dati["byte"]),
        massimo=format_integer(dati["massimo"])),
        ((True, "session.recover.action"), (None, "button.cancel"))) is True


def conferma_abbandono(parent):
    return _scegli(parent, tr("session.confirm.title"), tr("session.confirm.abandon"),
                   (("save", "button.save"), ("discard", "session.discard"),
                    (None, "button.cancel")))
