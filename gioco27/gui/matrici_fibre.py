"""Lettura guidata della trasformazione corrente o di un esempio locale."""

from tkinter import ttk

from ..core.gioco_reale import IMPILAMENTO_DI, indirizzo_ternario
from ..services.incidenza import CONFRONTI, ESEMPI, trasporti
from ..services.riconoscimento import COSTANTI_C, analizza_fibre, posizioni_fibra
from .i18n import tr


def _lista(valori):
    return ", ".join(map(str, valori))


class MatriciFibre(ttk.Frame):
    def __init__(self, vista):
        super().__init__(vista._schede)
        self.vista = vista
        self.rowconfigure(2, weight=1)
        barra = ttk.Frame(self, padding=4)
        barra.grid(row=0, column=0, sticky="w")
        self.fonte = ttk.Combobox(barra, state="readonly", width=22,
                                  values=tr("inc.sources").split("|"))
        self.fonte.current(0)
        self.fonte.pack(side="left")
        self.fonte.bind("<<ComboboxSelected>>", self._cambia)
        self.fibra = ttk.Combobox(barra, state="readonly", width=8,
                                  values=[f"F({i},{t})" for i in range(3) for t in range(3)])
        self.fibra.current(0)
        self.fibra.pack(side="left", padx=6)
        self.fibra.bind("<<ComboboxSelected>>", self._scegli)
        ttk.Button(barra, text=tr("inc.start"), command=self._inizia).pack(side="left", padx=8)
        percorso = ttk.Frame(self, padding=(4, 0, 4, 5))
        percorso.grid(row=1, column=0, sticky="w")
        self.indietro = ttk.Button(percorso, text=tr("inc.prev"), command=lambda: self._vai(-1))
        self.indietro.pack(side="left")
        self.passo = ttk.Combobox(percorso, state="readonly", width=32,
                                  values=tr("inc.steps").split("|"))
        self.passo.current(0)
        self.passo.pack(side="left", padx=6)
        self.avanti = ttk.Button(percorso, text=tr("inc.next"), command=lambda: self._vai(1))
        self.avanti.pack(side="left")
        self.passo.bind("<<ComboboxSelected>>", self.aggiorna)
        self.testo = vista._campo_testo(self, altezza=5)
        self.testo.configure(font=("Segoe UI", 11), spacing3=4, padx=12)
        self.testo.tag_configure("titolo", font=("Segoe UI", 12, "bold"), foreground="#175074")
        self.testo.tag_configure("dati", font=("Consolas", 12))
        self.testo.tag_configure("focus", background="#155984", foreground="white")
        self.testo.tag_configure("esito", font=("Segoe UI", 11, "bold"), foreground="#096956",
                                 spacing1=6)
        vista._area_scorribile(self, self.testo, riga=2)

    def _inizia(self):
        self.fonte.current(1)
        self.passo.current(0)
        self._cambia(None)

    def _vai(self, delta):
        self.passo.current(self.passo.current() + delta)
        self.aggiorna()

    def copia_da(self, altra):
        for campo in ("fonte", "fibra", "passo"):
            getattr(self, campo).current(getattr(altra, campo).current())
        self.aggiorna()

    def _cambia(self, evento):
        indice = self.fonte.current()
        if indice:
            self.fibra.current((3, 0, 1, 1)[indice-1])
        elif self.vista._indice is not None:
            self.fibra.set(self.vista.selezionato.id)
        self.aggiorna()

    def _scegli(self, evento):
        if not self.fonte.current() and self.vista._analisi is not None:
            self.vista._seleziona(self.vista._indici_vertici[self.fibra.get()])
        else:
            self.aggiorna()

    def seleziona(self, nome):
        if not self.fonte.current():
            self.fibra.set(nome)
            self.aggiorna()

    def _riga(self, testo, stile=""):
        self.testo.insert("end", testo + "\n", stile)

    def aggiorna(self, evento=None):
        fonte = self.fonte.current()
        passo = self.passo.current()
        analisi = analizza_fibre(ESEMPI[fonte-1]) if fonte else self.vista._analisi
        self.indietro.state(["!disabled" if passo and analisi else "disabled"])
        self.avanti.state(["!disabled" if passo < len(self.passo["values"]) - 1 and analisi else "disabled"])
        self.passo.configure(state="readonly" if analisi else "disabled")
        self.fibra.configure(state="readonly" if analisi else "disabled")
        if analisi is None:
            self.vista._scrivi(self.testo, tr("inc.empty"))
            return
        i, t = divmod(self.fibra.current(), 3)
        p = analisi.separabilita.permutazione
        livelli = trasporti(p)
        self.testo.configure(state="normal")
        self.testo.delete("1.0", "end")
        if passo == 0:
            self._segui(analisi, p, i, t)
        elif passo == 1:
            self._conta(livelli[i], i, t)
        elif passo == 2:
            self._incidenza(livelli[i], i, t)
        elif passo == 3:
            self._ricostruisci(analisi, livelli)
        elif passo == 4:
            if all(l.fattore for l in livelli):
                self._prodotto(analisi, livelli, i, t)
            else:
                self._riga(tr("inc.stop"), "titolo")
                self._riga(tr("inc.missing", levels=_lista(j for j, l in enumerate(livelli)
                                                           if not l.fattore)))
        elif passo == 5:
            self._somme(analisi, livelli[i], i, t)
        else:
            self._confronta(i, t)
        if fonte and passo != 6:
            self._riga(tr("inc.local"))
        self.testo.configure(state="disabled")
        self.testo.yview_moveto(0)

    def _segui(self, analisi, p, i, t):
        f = next(f for f in analisi.fibre if (f.livello, f.cifra) == (i, t))
        self._riga(tr("inc.follow", i=i, t=t), "titolo")
        x = 11 if 11 in f.elementi else f.elementi[0]
        self._riga(tr("inc.digit", i=i, t=t, where=tr("inc.where").split("|")[i]))
        self._riga(tr("inc.card", x=x, y=p[x], t=t, u=p[x] // 3**i % 3))
        ordine = (x,) + tuple(n for n in f.elementi if n != x)
        self._riga(tr("inc.headers"), "dati")
        for indice, n in enumerate(ordine):
            for lato, posto in enumerate((n, p[n])):
                self.testo.insert("end", f"{posto:3}   ", "dati")
                for k, cifra in enumerate(indirizzo_ternario(posto)):
                    self.testo.insert("end", cifra, ("dati", "focus") if k == 2-i else "dati")
                if lato == 0:
                    self.testo.insert("end", "    →  ", "dati")
            self._riga("")
            if indice == 0:
                self._riga(tr("inc.check"))
        if f.arrivo is None:
            self._riga(tr("inc.split"), "esito")
        else:
            j, u = f.arrivo
            self._riga(tr("inc.same" if i == j else "inc.shift", i=i, t=t, j=j, u=u), "esito")

    def _conta(self, livello, i, t):
        self._riga(tr("inc.count", i=i, t=t), "titolo")
        for u, riga in enumerate(livello.conteggi):
            self._riga(tr("inc.share", u=u, n=riga[t], fraction=livello.matrice[u][t]), "dati")
        self._riga(tr("inc.axes", i=i, t=t))
        self._riga(tr("inc.tables"), "dati")
        self._riga("       0    1    2        0    1    2", "dati")
        for u in range(3):
            self.testo.insert("end", f"{u}  ", "dati")
            for matrice in (livello.conteggi, livello.matrice):
                for j, v in enumerate(matrice[u]):
                    self.testo.insert("end", f"{str(v):>4} ", ("dati", "focus") if j == t else "dati")
                self.testo.insert("end", "    ", "dati")
            self._riga("")
        self._riga(tr("inc.norm"))

    def _somme(self, analisi, livello, i, t):
        self._riga(tr("inc.sums"), "titolo")
        somme = analisi.diretta.livelli[i]
        p = analisi.separabilita.permutazione
        self._riga(" + ".join(str(p[x]) for x in posizioni_fibra(i, t)) + f" = {somme.somme[t]}", "dati")
        self._riga(tr("inc.candidate", c=COSTANTI_C[i], d=3**(i+2)))
        for j in range(3):
            col = _lista(r[j] for r in livello.conteggi)
            self._riga(f"F({i},{j})   ({col})    Σ = {somme.somme[j]:3}    "
                       f"({somme.somme[j]} − {COSTANTI_C[i]}) / {3**(i+2)} = {somme.candidati[j]}", "dati")

    def _incidenza(self, livello, i, t):
        self._riga(tr("inc.build", i=i, t=t), "titolo")
        self._riga(tr("inc.explain", i=i, t=t))
        self._riga(tr("inc.dot", i=i, t=t))
        self._riga(f"T{'₀₁₂'[i]} = (Uᵀ P U) / 9", "esito")
        for u in range(3):
            comuni = [x for x in posizioni_fibra(i, u) if livello.immagini[x][t]]
            self._riga(f"F({i},{u}) ∩ T(F({i},{t})) = {{ {_lista(comuni)} }}   →   {len(comuni)}", "dati")
        self._riga(" x    x₂x₁x₀     U         P U", "dati")
        for x in range(27):
            a, b = livello.incidenza[x], livello.immagini[x]
            self.testo.insert("end", f"{x:2}     {indirizzo_ternario(x)}     ", "dati")
            for r in (a, b):
                self.testo.insert("end", " ".join(map(str, r)), ("dati", "focus") if r[t] else "dati")
                self.testo.insert("end", "     ", "dati")
            self._riga("")

    def _ricostruisci(self, analisi, livelli):
        self._riga(tr("inc.recover"), "titolo")
        self._riga(tr("inc.rule"))
        ordine = livelli[::-1]
        self._riga("".join(nome.center(20) for nome in ("T₂", "T₁", "T₀")), "dati")
        for u in range(3):
            for livello in ordine:
                self.testo.insert("end", "  [", "dati")
                for v in livello.matrice[u]:
                    stile = ("dati", "focus") if v == 1 else "dati"
                    self.testo.insert("end", f"{str(v):>4} ", stile)
                self.testo.insert("end", "] ", "dati")
            self._riga("")
        codici = ["".join("SCD"[u] for u in livello.fattore) if livello.fattore
                  else tr("inc.absent") for livello in ordine]
        self._riga("".join(codice.center(20) for codice in codici), "dati")
        if not all(l.fattore for l in livelli):
            self._riga(tr("inc.stop"), "titolo")
            return
        sigle = codici[::-1]
        self._riga(tr("inc.codes", n=analisi.separabilita.numero_tavola,
                      codes=_lista(sigle), piles=_lista(IMPILAMENTO_DI[s] for s in sigle)), "titolo")

    def _prodotto(self, analisi, livelli, i, t):
        self._riga("P = P₂ ⊗ P₁ ⊗ P₀", "titolo")
        self._riga(tr("inc.blocks"))
        self._riga("        P₀              B = P₁ ⊗ P₀          P = P₂ ⊗ B", "dati")
        for u in range(3):
            blocchi = []
            for livello, simbolo in zip(livelli, ("1", "P₀", "B")):
                blocchi.append("  ".join(f"{simbolo if v else '0':>2}" for v in livello.matrice[u]))
            self._riga("  [ " + " ]       [ ".join(blocchi) + " ]", "dati")
        p = analisi.separabilita.permutazione
        x = 11 if 11 in posizioni_fibra(i, t) else posizioni_fibra(i, t)[0]
        y = p[x]
        self._riga(tr("inc.entry", x=x, y=y, before=indirizzo_ternario(x),
                      after=indirizzo_ternario(y)))
        termini = [f"P{'₀₁₂'[j]}[{y // 3**j % 3},{x // 3**j % 3}]" for j in (2, 1, 0)]
        self._riga(f"P[{y},{x}] = " + " × ".join(termini) + " = 1 × 1 × 1 = 1", "dati")
        self._riga(tr("inc.path", i=i, t=t), "titolo")
        self._riga(tr("inc.intersections"))
        for x in posizioni_fibra(i, t):
            self._riga(f"{x:2}   {indirizzo_ternario(x)}   →   {indirizzo_ternario(p[x])}   {p[x]:2}", "dati")

    def _confronta(self, i, t):
        self._riga(tr("inc.pairs"), "titolo")
        self._riga(tr("inc.fixed"))
        for k, coppia in enumerate(CONFRONTI):
            self._riga(tr(f"inc.pair{k}"), "titolo")
            for p in coppia:
                n = trasporti(p)[i].conteggi
                s = sum(p[x] for x in posizioni_fibra(i, t))
                self._riga(f"({_lista(p[:5])})   F({i},{t})   ({_lista(r[t] for r in n)})   Σ = {s}", "dati")
        self._riga(tr("inc.compare"))
