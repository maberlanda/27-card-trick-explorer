"""Adattamento dell'analisi delle fibre al grafo della trasformazione corrente."""

from math import cos, radians, sin
import tkinter as tk
from tkinter import font as tkfont, ttk

from ..riferimenti import riferimento
from ..core.gioco_reale import digits3, indirizzo_ternario
from ..services.grafi import Arco, GrafoOrientato, Parte, Vertice
from ..services.riconoscimento import COSTANTI_C, analizza_fibre, posizioni_fibra
from .i18n import get_language, tr
from .matrici_fibre import MatriciFibre
from .vista_grafo import VistaGrafoConTabella, finestra_grafo
from .tooltip import attach


def _lista(elementi):
    return ", ".join(map(str, elementi))


def _dati_fibra(analisi, fibra):
    i, t = fibra.livello, fibra.cifra
    diretto = analisi.diretta.livelli[i]
    inverso = analisi.inversa.livelli[i]
    fattore = analisi.separabilita.livelli[i].fattore
    return dict(
        level=i, digit=t, free=_lista(j for j in range(3) if j != i),
        members=_lista(fibra.elementi), total=fibra.somma, image=_lista(fibra.immagine),
        target=tr("fibres.split") if fibra.arrivo is None else _nome(*fibra.arrivo),
        sigma=diretto.somme[t], lam=inverso.somme[t], constant=COSTANTI_C[i],
        forward=diretto.candidati[t], backward=inverso.candidati[t],
        factor=tr("fibres.no_factor") if fattore is None else f"({_lista(fattore)})",
    )


def _nome(i, t):
    return f"F({i},{t})"


def _schema(i, t):
    return "".join(str(t) if j == i else "·" for j in (2, 1, 0))


def formula(i, t):
    cifre = ["a", "b"]
    cifre.insert(2-i, t)
    x, y, z = cifre
    return f"{_nome(i, t)}   [{_schema(i, t)}]     n = 9 × {x} + 3 × {y} + {z}"


class CalcoloFibra(ttk.Frame):
    """Costruisce la fibra anche prima di aver caricato una trasformazione."""

    def __init__(self, vista):
        super().__init__(vista._schede, padding=6)
        self.vista = vista
        self.columnconfigure(1, weight=1)
        self.livello = tk.IntVar(self, 0)
        self.valore = tk.IntVar(self, 1)
        self.coppia = (0, 0)
        scelte = ttk.Frame(self)
        scelte.grid(row=0, column=0, padx=8)
        for r, (nome, var) in enumerate((("i", self.livello), ("t", self.valore))):
            ttk.Label(scelte, text=nome + " =").grid(row=r, column=0)
            for k in range(3):
                ttk.Radiobutton(scelte, text=str(k), variable=var, value=k,
                                command=self._scegli).grid(row=r, column=k+1, padx=3)
        griglia = ttk.Frame(self)
        griglia.grid(row=1, column=0, rowspan=2, padx=8)
        self.celle = {}
        for a in range(3):
            ttk.Label(griglia, text=f"a = {a}").grid(row=a+1, column=0)
            ttk.Label(griglia, text=f"b = {a}").grid(row=0, column=a+1)
            for b in range(3):
                btn = ttk.Button(griglia, width=5, command=lambda x=a, y=b: self._calcola(x, y))
                btn.grid(row=a+1, column=b+1, padx=2, pady=1)
                self.celle[a, b] = btn
        self.regola = ttk.Label(self, font=("Segoe UI", 13, "bold"), foreground="#155984")
        self.regola.grid(row=0, column=1, sticky="w")
        self.aiuto = ttk.Label(self, text=tr("try.free"), wraplength=560)
        self.aiuto.grid(row=1, column=1, sticky="w")
        self.conto = ttk.Label(self, font=("Segoe UI", 12, "bold"), foreground="#096956")
        self.conto.grid(row=2, column=1, sticky="w")
        self.mostra(0, 1)

    def _scegli(self):
        i, t = self.livello.get(), self.valore.get()
        if self.vista._analisi is None:
            self.mostra(i, t)
        else:
            self.vista._seleziona(self.vista._indici_vertici[_nome(i, t)])

    def mostra(self, i, t):
        self.livello.set(i)
        self.valore.set(t)
        self.regola.configure(text=formula(i, t))
        self.posizioni = dict(zip(self.celle, posizioni_fibra(i, t)))
        for coppia, btn in self.celle.items():
            btn.configure(text=str(self.posizioni[coppia]))
        self._calcola(*self.coppia)

    def _calcola(self, a, b):
        self.coppia = (a, b)
        n = self.posizioni[a, b]
        x, y, z = digits3(n)
        for coppia, btn in self.celle.items():
            btn.configure(default="active" if coppia == self.coppia else "normal")
        self.conto.configure(text=f"a = {a},  b = {b}     →     {indirizzo_ternario(n)}₃\n"
                                  f"9 × {x} + 3 × {y} + {z} = {n}")


def lettura_fibra(fibra):
    i, t = fibra.livello, fibra.cifra
    dati = dict(name=f"{_nome(i, t)} [{_schema(i, t)}]", i="₀₁₂"[i], t=t)
    if fibra.arrivo is None:
        return tr("read.split", **dati)
    j, u = fibra.arrivo
    return tr("read.same" if i == j else "read.shift", **dati, j=j, u=u, target=_nome(j, u))


def esito(analisi):
    if analisi.separabilita.separabile:
        return tr("read.separable")
    livello = next(l for l in analisi.separabilita.livelli if not l.passa)
    c = livello.conflitto
    return tr("read.conflict", i="₀₁₂"[c.livello], t=c.cifra, a=c.x1, b=c.x2,
              x=c.immagine1, y=c.immagine2, u=c.cifra_immagine1, v=c.cifra_immagine2)


def _indirizzo(n):
    return f"{n} ({indirizzo_ternario(n)})"


class TabelloneFibre(ttk.Frame):
    """Selettore per cifra e confronto delle 27 posizioni prima e dopo T."""

    def __init__(self, vista):
        super().__init__(vista._schede, padding=4)
        self.vista = vista
        self._scelta = tk.StringVar(self)
        self._celle = {}
        self._coppia = None
        self.rowconfigure(1, weight=1)
        self._font = tkfont.Font(root=self, family="Segoe UI", size=-15, weight="bold")
        self._messaggio = ttk.Label(self, wraplength=850, foreground="#173852")
        self._messaggio.grid(row=0, column=0, columnspan=3, sticky="w")
        scelta = ttk.Frame(self)
        scelta.grid(row=1, column=0, padx=4)
        self._bottoni = {}
        for i in (2, 1, 0):
            ttk.Label(scelta, text=f"n{'₀₁₂'[i]} × {3**i}").grid(row=2-i, column=0, padx=3)
            for t in range(3):
                nome = _nome(i, t)
                b = ttk.Radiobutton(scelta, text=str(t), variable=self._scelta, value=nome,
                                    command=lambda k=nome: vista._seleziona(vista._indici_vertici[k]))
                b.grid(row=2-i, column=1+t, padx=2, pady=3)
                self._bottoni[nome] = b
                attach(b, lambda k=nome: vista._interpreta(vista._indici_vertici[k])
                       if vista._analisi else "")
        for lato in range(2):
            self.columnconfigure(lato+1, weight=1)
            griglia = ttk.Frame(self)
            griglia.grid(row=1, column=lato+1, padx=4)
            ttk.Label(griglia, text=tr("read.after" if lato else "read.before")).grid(
                row=0, column=0, columnspan=9)
            for n in range(27):
                cella = tk.Label(griglia, text=str(n), width=3, font=self._font,
                                 relief="flat", borderwidth=1)
                cella.grid(row=1+n//9, column=n % 9, padx=(4 if n % 3 == 0 else 1, 1), pady=1)
                self._celle[lato, n] = cella
                cella.bind("<Enter>", lambda e, l=lato, k=n: self._segui(l, k))
                cella.bind("<Leave>", lambda e: self._ripristina())
        self._nota = ttk.Label(self, foreground="#173852", wraplength=850)
        self.rowconfigure(2, minsize=2*tkfont.nametofont("TkDefaultFont", root=self).metrics("linespace")+6)
        self._nota.grid(row=2, column=0, columnspan=3, sticky="w", pady=2)
        self.bind("<Configure>", self._larghezza)

    def _larghezza(self, evento):
        for etichetta in (self._nota, self._messaggio):
            etichetta.configure(wraplength=max(400, evento.width-16))
        dimensione = max(14, min(34, (evento.width-325)//36, (evento.height-102)//5))
        if self._font.cget("size") != -dimensione:
            self._font.configure(size=-dimensione)

    def mostra(self, fibra):
        self._coppia = None
        self._scelta.set(_nome(fibra.livello, fibra.cifra) if fibra else "")
        for b in self._bottoni.values():
            b.configure(state="normal" if fibra else "disabled")
        self._messaggio.configure(text=lettura_fibra(fibra)
                                  if fibra else tr("graph.empty"))
        self._base = {}
        for (lato, n), cella in self._celle.items():
            attiva = fibra and n in (fibra.immagine if lato else fibra.elementi)
            stile = dict(bg=("#096956" if lato else "#155984") if attiva else "#eaf0f6",
                         fg="white" if attiva else "#3c5066", relief="solid" if attiva else "flat")
            self._base[lato, n] = stile
            cella.configure(**stile)
        self._testo = esito(self.vista._analisi) if fibra else ""
        if fibra:
            p = self.vista._analisi.separabilita.permutazione
            self._testo += "\n" + "    ".join(f"{n}→{p[n]}" for n in fibra.elementi)
        self._nota.configure(text=self._testo)

    def _ripristina(self):
        if self._coppia:
            for lato, n in enumerate(self._coppia):
                self._celle[lato, n].configure(**self._base[lato, n])
            self._coppia = None
            self._nota.configure(text=self._testo)

    def _segui(self, lato, n):
        if self.vista._analisi is None:
            return
        self._ripristina()
        perm = self.vista._analisi.separabilita.permutazione
        x = perm.index(n) if lato else n
        self._coppia = (x, perm[x])
        for lato, k in enumerate(self._coppia):
            self._celle[lato, k].configure(bg="#ffe098", fg="#452808", relief="solid")
        self._nota.configure(text=tr("read.pair", x=_indirizzo(x), y=_indirizzo(perm[x])))


def prepara_fibre(analisi):
    """Dispone le tre famiglie in settori, con un arco per ogni arrivo esatto."""
    vertici = []
    archi = []
    coordinate = {}
    famiglie = [[], [], []]
    for fibra in analisi.fibre:
        i, t = fibra.livello, fibra.cifra
        nome = _nome(i, t)
        famiglie[i].append(nome)
        angolo = radians(-130 + (3 * i + t) * 40)
        coordinate[nome] = (275 * cos(angolo), 185 * sin(angolo))
        if fibra.arrivo is not None:
            archi.append(Arco(nome, _nome(*fibra.arrivo)))
        dettaglio = tr("fibres.detail", **_dati_fibra(analisi, fibra))
        vertici.append(Vertice(nome, nome, dettaglio))
    parti = tuple(Parte(tr("fibres.level", level=i), tuple(membri))
                  for i, membri in enumerate(famiglie))
    return GrafoOrientato(tuple(vertici), tuple(archi), parti), coordinate


def didascalia_fibre():
    return tr("fibres.scope", theorem=riferimento("ricostruzione_fibre", get_language()))


class VistaFibre(VistaGrafoConTabella):
    _guida = "read.fibres"
    _CHIAVE_INTESTAZIONI = "fibres.table_headers"
    _COLONNE = ("fibre", "target", "sigma", "lam", "forward", "backward",
                "factor", "level", "digit", "free", "members", "total", "image", "constant")

    def __init__(self, parent):
        self._analisi = None
        font_vertice = tkfont.nametofont("TkDefaultFont", root=parent).copy()
        font_vertice.configure(size=-20, weight="bold")
        super().__init__(parent, righe_dettaglio=10, font_vertice=font_vertice, raggio=38)
        self.tabellone = TabelloneFibre(self)
        self._schede.insert(1, self.tabellone, text=tr("read.board"))
        self.calcolo = CalcoloFibra(self)
        self._schede.insert(2, self.calcolo, text=tr("try.formula"))
        self.matrici = MatriciFibre(self)
        self._schede.insert(3, self.matrici, text=tr("inc.tab"))
        self.matrici.aggiorna()
        self._schede.bind("<<NotebookTabChanged>>", self._spazio_tabellone, add="+")
        self.bind("<Configure>", self._spazio_tabellone, add="+")
        self.tabellone.mostra(None)

    def dettaglio_disponibile(self):
        return self._schede.select() != str(self.matrici)

    def _spazio_tabellone(self, evento):
        if not self.dettaglio_disponibile():
            self._dettaglio.master.grid_remove()
            return
        if evento.widget == self._schede:
            self._dettaglio.master.grid()
        # Se manca spazio, il dettaglio può scorrere mentre le due griglie restano intere.
        attivo = self._schede.select() in (str(self.tabellone), str(self.calcolo))
        righe = 10
        if attivo:
            passo = tkfont.nametofont("TkDefaultFont", root=self).metrics("linespace")
            righe = max(3, min(10, (self.winfo_height()-265)//passo))
        if int(self._dettaglio["height"]) != righe:
            self._dettaglio.configure(height=righe)

    def _interpreta(self, indice):
        return lettura_fibra(self._analisi.fibre[indice])

    def _spiega_arco(self, i):
        return self._interpreta(self._indici_vertici[self._grafo.archi[i].origine])

    def _seleziona_equivalente(self, vertice):
        super()._seleziona_equivalente(vertice)
        fibra = self._analisi.fibre[self._indice]
        self.tabellone.mostra(fibra)
        self.calcolo.mostra(fibra.livello, fibra.cifra)
        self.matrici.seleziona(vertice.id)

    def _spiega_selezione(self, lettura):
        fibra = self._analisi.fibre[self._indice]
        i, t = fibra.livello, fibra.cifra
        p = self._analisi.separabilita.permutazione
        testo = self._spiegazione
        testo.configure(state="normal", tabs=("2.4c", "4.8c", "7.2c"))
        testo.delete("1.0", "end")
        testo.tag_configure("titolo", font=("Segoe UI", 11, "bold"), foreground="#173852")
        for nome, colore in (("prima", "#155984"), ("dopo", "#096956")):
            testo.tag_configure(nome, background=colore, foreground="white")
        testo.insert("end", tr("read.ternary") + "\n\n" + tr("read.definition") + "\n\n")
        testo.insert("end", tr("read.pattern", name=_nome(i, t), pattern=_schema(i, t),
                               weight=3**i) + "\n", "titolo")
        testo.insert("end", formula(i, t) + "\n", "titolo")
        testo.insert("end", tr("read.columns") + "\n", "titolo")
        for n in fibra.elementi:
            for x, livello, stile in ((n, i, "prima"),
                                      (p[n], fibra.arrivo[0] if fibra.arrivo else None, "dopo")):
                testo.insert("end", f"{x}\t")
                for j, cifra in enumerate(indirizzo_ternario(x)):
                    testo.insert("end", cifra, stile if 2-j == livello else ())
                testo.insert("end", "\t" if stile == "prima" else "\n")
        testo.insert("end", lettura + "\n" + esito(self._analisi) + "\n\n", "titolo")
        testo.insert("end", tr("read.experiment"))
        testo.configure(state="disabled")
        testo.yview_moveto(0)

    def mostra_analisi(self, analisi):
        self._analisi = analisi
        self.mostra(*(prepara_fibre(analisi) if analisi is not None else (GrafoOrientato(), {})))
        if analisi is None:
            self.tabellone.mostra(None)
            self.calcolo.mostra(0, 1)
            self.matrici.aggiorna()

    def _righe_tabella(self):
        if self._analisi is not None:
            for fibra, vertice in zip(self._analisi.fibre, self._grafo.vertici):
                dati = _dati_fibra(self._analisi, fibra)
                dati["fibre"] = vertice.etichetta
                yield vertice.id, dati


def apri_fibre(parent, perm, verso):
    def costruisci(finestra):
        vista = VistaFibre(finestra)
        vista.pack(fill="both", expand=True)
        vista.mostra_analisi(analizza_fibre(perm))
        vista._schede.select(vista.tabellone)
        return vista

    return finestra_grafo(parent, f"{tr('read.board')} · {verso}", costruisci, lambda vista: None)
