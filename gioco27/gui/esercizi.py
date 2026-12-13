"""Piccoli esperimenti indipendenti dai dati di lavoro dell'utente."""
import tkinter as tk
from tkinter import ttk

from .i18n import tr
from .scorrimento import AreaScorrevole


PROVE = {
    "s15": ("count",),
    "s16": ("compose", "matrix"),
    "i5": ("cut",),
    "i6": ("local", "classes"),
    "s22": ("classes", "local"),
    "s23": ("local", "classes"),
    "s21": ("hist",),
    "s20": ("prefix",),
}

# Valori mostrati, seguiti dalla risposta attesa. Conserva gli zeri ternari.
RISPOSTE = {
    "count": (("2", "3", "5"), "2"),
    "compose": (("000", "100", "101"), "101"),
    "matrix": (("1", "9", "0"), "9"),
    "cut": (("1", "2", "3"), "2"),
    "local": (("0", "1", "2"), "1"),
    "classes": (("3", "4", "9"), "3"),
    "hist": (("3", "7", "12"), "12"),
    "prefix": (("1", "3", "9"), "3"),
}


class Esercizio(tk.Toplevel):
    def __init__(self, parent, sezione):
        super().__init__(parent)
        self.transient(parent.winfo_toplevel())
        self.title(tr("try.open"))
        self.geometry(f"{min(720, self.winfo_screenwidth()-60)}x"
                      f"{min(460, self.winfo_screenheight()-110)}")
        self.prove = PROVE[sezione]
        self.indice = 0
        self.precedente = self.grab_current()
        self.protocol("WM_DELETE_WINDOW", self._chiudi)
        self.bind("<Escape>", self._chiudi)
        barra = ttk.Frame(self, padding=8)
        barra.pack(side="bottom", fill="x")
        ttk.Button(barra, text=tr("button.close"), command=self._chiudi).pack(side="right")
        if len(self.prove) > 1:
            ttk.Button(barra, text=tr("try.next"), command=self._altra).pack(side="left")
        area = AreaScorrevole(self)
        area.pack(expand=True, fill="both")
        self.area = area
        corpo = area.contenuto
        self.titolo = ttk.Label(corpo, font=("Segoe UI", 14, "bold"), foreground="#173852")
        self.titolo.pack(anchor="w", padx=16, pady=10)
        self.domanda = ttk.Label(corpo, wraplength=620, font=("Segoe UI", 11))
        self.domanda.pack(anchor="w", padx=16)
        scelte = ttk.Frame(corpo)
        scelte.pack(anchor="w", padx=12, pady=12)
        self.pulsanti = []
        for i in range(3):
            b = ttk.Button(scelte, command=lambda j=i: self._rispondi(j))
            b.pack(side="left", padx=4)
            self.pulsanti.append(b)
        ttk.Button(scelte, text=tr("try.check"), command=self._soluzione).pack(side="left", padx=12)
        self.esito = ttk.Label(corpo, wraplength=620, font=("Segoe UI", 11))
        self.esito.pack(anchor="w", padx=16)
        self._mostra()
        self.grab_set()

    def _chiudi(self, evento=None):
        self.destroy()
        if self.precedente and self.precedente.winfo_exists():
            self.precedente.grab_set()
        return "break"

    def _altra(self):
        self.indice = (self.indice + 1) % len(self.prove)
        self._mostra()

    def _mostra(self):
        self.prova = self.prove[self.indice]
        titolo, domanda = tr(f"try.{self.prova}.q").split("\n", 1)
        self.titolo.configure(text=titolo)
        self.domanda.configure(text=domanda)
        self.esito.configure(text="")
        for pulsante, valore in zip(self.pulsanti, RISPOSTE[self.prova][0]):
            pulsante.configure(text=valore)
        self.area.tela.yview_moveto(0)
        self.pulsanti[0].focus_set()

    def _rispondi(self, indice):
        scelte, attesa = RISPOSTE[self.prova]
        valore = scelte[indice]
        if valore == attesa:
            self._soluzione(f"{valore}   {tr('try.yes')}\n")
        else:
            suggerimento = tr(f"try.{self.prova}.hint")
            self.esito.configure(text=f"{valore}   {tr('try.no')}\n{suggerimento}", foreground="#8b390a")

    def _soluzione(self, prefisso=""):
        self.esito.configure(text=prefisso + tr(f"try.{self.prova}.a"), foreground="#075944")
