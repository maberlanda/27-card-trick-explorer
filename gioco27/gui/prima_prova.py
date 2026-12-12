"""Esperimento introduttivo con le stesse regole dello Spettatore."""

import tkinter as tk
from tkinter import ttk

from ..core.gioco_reale import digits3
from ..services import spettatore
from .i18n import tr
from .scorrimento import AreaScorrevole


class PrimaProva(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title(tr("first.start"))
        self.transient(parent)
        self.geometry(f"{min(940, self.winfo_screenwidth()-60)}x"
                      f"{min(580, self.winfo_screenheight()-110)}")
        self.bind("<Escape>", lambda e: self.destroy())
        barra = ttk.Frame(self, padding=10)
        barra.pack(side="bottom", fill="x")
        self.indietro = ttk.Button(barra, text=tr("first.back"), command=self._indietro)
        self.indietro.pack(side="left")
        ttk.Button(barra, text=tr("first.reset"), command=self._inizia).pack(side="left", padx=8)
        ttk.Button(barra, text=tr("button.close"), command=self.destroy).pack(side="right")

        area = AreaScorrevole(self)
        area.pack(fill="both", expand=True)
        corpo = area.contenuto
        corpo.columnconfigure(1, weight=1)
        ttk.Label(corpo, text=tr("first.title"), font=("Segoe UI", 16, "bold"),
                  foreground="#173852").grid(row=0, columnspan=2, sticky="w", padx=18, pady=12)
        griglia = ttk.Frame(corpo)
        griglia.grid(row=1, column=0, sticky="n", padx=14)
        self.colonne = []
        for j, nome in enumerate(tr("first.columns").split("|")):
            pulsante = ttk.Button(griglia, text=nome, width=11, command=lambda k=j: self._rispondi(k))
            pulsante.grid(row=0, column=j, padx=3, pady=5, sticky="ew")
            self.colonne.append(pulsante)
        self.celle = []
        for n in range(27):
            cella = tk.Label(griglia, font=("Segoe UI", 13, "bold"), pady=4)
            cella.grid(row=1+n//3, column=n%3, padx=3, pady=2, sticky="ew")
            self.celle.append(cella)

        testo = ttk.Frame(corpo, padding=(6, 0, 14, 0))
        testo.grid(row=1, column=1, sticky="new")
        self.titolo = ttk.Label(testo, font=("Segoe UI", 14, "bold"), foreground="#155984")
        self.titolo.pack(anchor="w")
        self.conteggio = ttk.Label(testo, font=("Segoe UI", 12, "bold"), foreground="#096956")
        self.conteggio.pack(anchor="w", pady=(6, 12))
        self.spiegazione = ttk.Label(testo, wraplength=490, font=("Segoe UI", 11), justify="left")
        self.spiegazione.pack(anchor="w")
        self.avanti = ttk.Button(testo, command=self._raccogli)
        self._inizia()
        self.update_idletasks()
        self.grab_set()
        self.colonne[0].focus_set()

    def _inizia(self):
        self.storia = [spettatore.avvia_spettatore(13, range(27))]
        self._mostra()

    def _indietro(self):
        self.storia.pop()
        self._mostra()

    def _rispondi(self, j):
        self.storia.append(spettatore.rispondi(self.storia[-1], j))
        self._mostra()

    def _raccogli(self):
        self.storia.append(spettatore.esegui_raccolta(self.storia[-1]))
        self._mostra()

    def _mostra(self):
        s = self.storia[-1]
        possibili = spettatore.posizioni_iniziali_candidate(s)
        ordine = spettatore.ordine_corrente(s)
        for cella, numero in zip(self.celle, ordine):
            attiva = numero in possibili
            cella.configure(text=str(numero), bg="#155984" if attiva else "#e5ebef",
                            fg="white" if attiva else "#495964",
                            relief="solid" if attiva else "flat", borderwidth=1)
        attesa = s.in_attesa_della_raccolta
        for b in self.colonne:
            b.state(["disabled" if attesa or s.conclusa else "!disabled"])
            if s.conclusa:
                b.grid_remove()
            else:
                b.grid()
        self.indietro.state(["disabled" if len(self.storia) == 1 else "!disabled"])
        numeri = [27] + [len(spettatore.posizioni_iniziali_candidate(p))
                         for p in self.storia if p.in_attesa_della_raccolta]
        self.conteggio.configure(text=tr("first.remaining", counts=" → ".join(map(str, numeri))))
        self.avanti.pack_forget()
        if s.conclusa:
            carta = spettatore.carta_determinata(s)
            a, b, c = digits3(carta)
            titolo = tr("first.answer", card=carta)
            righe = [tr("first.why"), tr("first.math", card=carta, a=a, b=b, c=c), tr("first.retry")]
            self.indietro.focus_set()
        else:
            titolo = tr("first.round", n=s.fase+1)
            if not attesa:
                righe = [tr("first.again" if s.fase else "first.intro"), tr("first.ask")]
                self.colonne[0].focus_set()
            else:
                if s.fase == 0:
                    j = s.risposte[0]
                    nome = tr("first.columns").split("|")[j].lower()
                    esempio = sorted(possibili)[4]
                    righe = [tr("first.first", column=nome, digit=j, example=esempio, q=esempio//3),
                             tr("first.fiber", digit=j)]
                else:
                    righe = [tr("first.second" if s.fase == 1 else "first.third")]
                if s.fase < 2:
                    righe.append(tr("first.collect"))
                self.avanti.configure(text=tr("first.finish" if s.fase == 2 else "first.next"))
                self.avanti.pack(anchor="w", pady=12)
                self.avanti.focus_set()
        self.titolo.configure(text=titolo)
        self.spiegazione.configure(text="\n\n".join(righe))
