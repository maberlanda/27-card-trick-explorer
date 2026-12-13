"""Quattro istanti del mazzo, con selezione per carta e per stadio."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from xml.etree import ElementTree as xml

from ..core.combinations import count_combinations_ex, stadio_classico
from ..core.gioco_reale import SIGLE, indirizzo_ternario
from ..core.parallel import atomic_write
from ..services import archivio
from ..services.classi_gamma import CLASSI
from ..services.prefissi import (combinazione, csv_prefissi, differenze, percorso,
                                 percorso_generale, quanti_classici, riepilogo_filtri)
from ..services.procedure import ProceduraGioco, parametri_gioco_reale
from .errori import per_file, per_utente
from .i18n import format_integer, tr
from .tooltip import attach


def titolo(k):
    return tr("prefix.step", k=k) if k else tr("prefix.start")


def stato(k):
    return tr(("prefix.initial", "prefix.inter", "prefix.inter", "prefix.end")[k])


def gesto(p):
    if not p.fase:
        return "—"
    if p.fattori:
        return "J → MSC → P"
    return ("J → " if p.rovescia else "") + p.sigla


def scena(nodi, fase, carta, larghezza, altezza):
    """Geometria comune a schermo ed SVG. Le celle sono ordinate per posto."""
    w, h = larghezza / 4, altezza
    compatta = h < 226
    passo = min((w-52)/9, (h-(114 if compatta else 145))/3, 54)
    corpo = min(19, int(passo*.65))
    for p in nodi:
        k = p.fase
        x = w*(k+.5)
        tag = (f"fase{k}",)
        attivo = fase == k
        colore = "#155984" if attivo else "#8296a8"
        yield "rect", (x-w/2+17, 7, x+w/2-17, h-7), (
            "#eef6fd" if attivo else "#f8fafc", colore, 3 if attivo else 1), tag
        if k:
            yield "text", (k*w, h/2), ("→", 22, "#155984", True), tag
        e = p.elemento
        for y, testo, dim in (
            (20 if compatta else 25, titolo(k), 16), (37 if compatta else 47, stato(k), 14),
            (54 if compatta else 69, f"Γ[{e.indice}] · {CLASSI[e.r]}", 15),
            (71 if compatta else 90, f"h = #{e.tavola}    {gesto(p)}", 14),
            (h-18 if compatta else h-25, f"{tr('prefix.pos')} {e.perm[carta]} · {indirizzo_ternario(e.perm[carta])}₃", 15),
        ):
            yield "text", (x, y), (testo, dim, "#173852", y <= 25 or y > h-30), tag
        for n, c in enumerate(p.mazzo):
            cx = x + (n%9-4)*passo
            cy = h/2 + (25 if compatta else 30) + (n//9-1)*passo
            r = passo/2-1
            scelta = c == carta
            cella = tag + (f"carta{c}",)
            yield "rect", (cx-r, cy-r, cx+r, cy+r), (
                "#096956" if scelta else "#ffffff", "#064f40" if scelta else "#c5d5df",
                2 if scelta else 1), cella
            yield "text", (cx, cy), (str(c), corpo, "#ffffff" if scelta else "#173852", scelta), cella


def fattori(p):
    if not p.fattori:
        return titolo(0)
    return "P₂₁₀ " + " ".join(v[:3] for v in p.fattori[2::-1]) + "   J₂₁₀ " + " ".join(
        v[0] for v in p.fattori[:2:-1])


def diagramma(nodi, gioco, fase, carta, w, h):
    if not gioco:
        yield from scena(nodi, fase, carta, w, h)
        return
    # Due mazzi allineati per posto. Un solo asse del tempo e la stessa carta.
    dx = w / 4
    passo = min((dx-32)/9, (h-94)/6, 48)
    for k, (a, b) in enumerate(zip(nodi, gioco)):
        x = (k+.5)*dx
        tag = (f"fase{k}",)
        yield "rect", (x-dx/2+6, 2, x+dx/2-6, h-2), (
            "#eef6fd" if k == fase else "#f8fafc", "#155984", 3 if k == fase else 1), tag
        d = differenze(a, b)
        yield "text", (x, 14), (titolo(k) + f" · Δ {d}/27", 15,
                                "#934600" if d else "#096956", True), tag
        for r, p in enumerate((a, b)):
            y = 26 + r*(h-30)/2
            nome = tr("prefix.modelshort") if not r else tr("prefix.game") + " " + gesto(p)
            yield "text", (x, y+10), (
                f"{nome} · Γ[{p.elemento.indice}] · {tr('prefix.pos')} {p.elemento.perm[carta]}",
                13, "#173852", True), tag
            for n, c in enumerate(p.mazzo):
                cx, cy = x+(n%9-4)*passo, y+25+(n//9+.5)*passo
                l = passo/2-.6
                cella = tag + (f"carta{c}", f"serie{r}")
                fondo = "#ffdfad" if a.mazzo[n] != b.mazzo[n] else "#ffffff"
                yield "rect", (cx-l, cy-l, cx+l, cy+l), (
                    "#096956" if c == carta else fondo, "#c5d5df", 1), cella
                yield "text", (cx, cy), (str(c), min(18, int(.69*passo)),
                                         "#ffffff" if c == carta else "#173852", c == carta), cella


def svg_prefissi(nodi, fase, carta, confronto=()):
    h = 620 if confronto else 340
    extra = 40 if nodi[1].fattori else 0
    svg = xml.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=f"0 0 1520 {h+extra}")
    xml.SubElement(svg, "title").text = tr("prefix.tab")
    xml.SubElement(svg, "desc").text = tr("prefix.help") + " " + tr("prefix.modes")
    if extra:
        for p in nodi:
            xml.SubElement(svg, "text", x=str(380*p.fase+190), y=str(h+21),
                           **{"text-anchor": "middle", "font-size": "16"}).text = (
                fattori(p) if p.fase else tr("prefix.comparehint") if confronto else tr("prefix.model"))
    for tipo, punti, opzioni, tag in diagramma(nodi, confronto, fase, carta, 1520, h):
        x, y = punti[:2]
        if tipo == "rect":
            fondo, bordo, spessore = opzioni
            xml.SubElement(svg, tipo, x=str(x), y=str(y), width=str(punti[2]-x),
                           height=str(punti[3]-y), fill=fondo, stroke=bordo,
                           **{"stroke-width": str(spessore)})
        else:
            testo, dim, colore, grassetto = opzioni
            xml.SubElement(svg, tipo, x=str(x), y=str(y), fill=colore,
                           **{"text-anchor": "middle", "dominant-baseline": "central",
                              "font-size": str(dim), "font-family": "sans-serif",
                              "font-weight": "bold" if grassetto else "normal"}).text = testo
    return xml.tostring(svg, encoding="utf-8", xml_declaration=True)


class SchedaPrefissi(ttk.Frame):
    def __init__(self, parent, apri_gamma=None, app=None):
        super().__init__(parent, padding=4)
        self.apri_gamma = apri_gamma
        self.app = app
        self.originale = None
        self.fuori = False
        self.fonte = ""
        self.segui_calcolo = True
        self.confronto = ()
        self.numero_t = None
        self.fase = 0
        self.nodi = ()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        strumenti = ttk.Frame(self)
        strumenti.grid(row=0, sticky="ew")
        self.modo = ttk.Combobox(strumenti, width=18, state="readonly",
                                 values=(tr("prefix.game"), tr("prefix.model"), tr("prefix.compare")))
        self.modo.pack(side="left")
        self.modo.bind("<<ComboboxSelected>>", self._cambia)
        barra = self.fisico = ttk.Frame(strumenti)
        self.generale = ttk.Frame(strumenti)
        self.ultimo = ttk.Button(self.generale, text=tr("prefix.last"), command=self._ultimo)
        self.ultimo.pack(side="left", padx=3)
        attach(self.ultimo, tr("prefix.recover"))
        if app:
            ttk.Button(self.generale, text=tr("prefix.send"), command=self._invia).pack(side="left")
            ttk.Button(strumenti, text=tr("prefix.filters"),
                       command=lambda: riepilogo(self, app, self)).pack(side="right")
        self.origine = ttk.Label(self.generale, foreground="#155984")
        self.origine.pack(side="left", padx=5)
        self.info = ttk.Label(self.generale)
        self.info.pack(side="left", padx=3)
        self.sigle, self.rovesci = [], []
        for k in range(3):
            ttk.Label(barra, text=str(k+1)).pack(side="left", padx=(6, 2))
            cb = ttk.Combobox(barra, values=SIGLE, width=5, state="readonly")
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", self._modifica)
            self.sigle.append(cb)
            var = tk.IntVar(self)
            self.rovesci.append(var)
            ttk.Checkbutton(barra, text=tr("prefix.reverse"), variable=var,
                            command=self._modifica).pack(side="left", padx=3)
        ttk.Button(barra, text=tr("prefix.reset"), command=self.reset).pack(side="right")
        self.carica = ttk.Button(barra, text=tr("prefix.load"), state="disabled",
                                 command=self._usa_t)
        self.carica.pack(side="right", padx=4)
        attach(self.carica, tr("prefix.loadtip"))
        comandi = ttk.Frame(self)
        comandi.grid(row=1, sticky="ew", pady=4)
        self.indietro = ttk.Button(comandi, text="← " + tr("prefix.before"),
                                   command=lambda: self.scegli(self.fase-1))
        self.indietro.pack(side="left")
        self.contatore = ttk.Label(comandi)
        self.contatore.pack(side="left", padx=5)
        self.avanti = ttk.Button(comandi, text=tr("prefix.after") + " →",
                                 command=lambda: self.scegli(self.fase+1))
        self.avanti.pack(side="left")
        ttk.Label(comandi, text=tr("prefix.card")).pack(side="left", padx=(12, 4))
        self.carta = ttk.Combobox(comandi, values=tuple(range(27)), width=4, state="readonly")
        self.carta.pack(side="left")
        self.carta.bind("<<ComboboxSelected>>", lambda e: self.scegli(self.fase))
        if apri_gamma:
            ttk.Button(comandi, text=tr("prefix.open"), command=self._apri).pack(side="left", padx=6)
            ttk.Button(comandi, text=tr("graph.expand"), command=self.espandi).pack(side="right")
        for formato in ("svg", "csv"):
            ttk.Button(comandi, text=formato.upper(), width=6,
                       command=lambda f=formato: self.esporta(f)).pack(side="right", padx=2)
        self.schede = ttk.Notebook(self)
        self.schede.grid(row=2, sticky="nsew")
        self.schede.enable_traversal()
        grafico = ttk.Frame(self.schede)
        self.schede.add(grafico, text=tr("graph.diagram"))
        grafico.columnconfigure(0, weight=1)
        grafico.rowconfigure(0, weight=1)
        self.tela = tk.Canvas(grafico, width=480, height=160, background="white", takefocus=True)
        self._barre(grafico, self.tela)
        self.tela.bind("<Configure>", self._disegna)
        self.tela.bind("<Button-1>", self._clic)
        for tasto, delta in (("Left", -1), ("Right", 1)):
            self.tela.bind(f"<{tasto}>", lambda e, d=delta: self.scegli(self.fase+d))
        self.tela.bind("<Home>", lambda e: self.scegli(0))
        self.tela.bind("<End>", lambda e: self.scegli(3))
        self.tela.bind("<Motion>", self._sorvola)
        self.tela.bind("<Leave>", lambda e: self.indizio.configure(text=self._indizio()))
        tab = ttk.Frame(self.schede)
        self.schede.add(tab, text=tr("graph.text"))
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)
        self.tabella = ttk.Treeview(tab, columns=("c", "0", "1", "2", "3"),
                                   show="headings", selectmode="browse", height=6)
        for col in self.tabella["columns"]:
            self.tabella.heading(col, text=tr("prefix.card") if col == "c" else titolo(int(col)))
            self.tabella.column(col, width=130, anchor="center")
        self._barre(tab, self.tabella)
        self.tabella.bind("<<TreeviewSelect>>", self._riga)
        self.tabella.bind("<ButtonRelease-1>", self._colonna)
        aiuto = ttk.Frame(self.schede)
        self.schede.add(aiuto, text=tr("prefix.helptab"))
        lettura = tk.Text(aiuto, wrap="word", height=6, width=1, font=("Segoe UI", 11), padx=10, pady=6)
        scorrimento = ttk.Scrollbar(aiuto, command=lettura.yview)
        scorrimento.pack(side="right", fill="y")
        lettura.configure(yscrollcommand=scorrimento.set)
        lettura.pack(fill="both", expand=True)
        lettura.insert("end", tr("prefix.help") + "\n\n" + tr("prefix.lesson") + "\n\n" + tr("prefix.modes"))
        lettura.configure(state="disabled")
        def leggi(evento):
            self.schede.select(aiuto)
            lettura.focus_set()
            return "break"

        self.tela.bind("<F1>", leggi)
        self.tabella.bind("<F1>", leggi)
        self.dettaglio = ttk.Label(self, wraplength=875, foreground="#173852")
        self.dettaglio.grid(row=3, sticky="w", pady=3)
        self.indizio = ttk.Label(self, text=tr("prefix.hint"), wraplength=960)
        self.indizio.grid(row=4, sticky="w")
        self.reset()
        self.imposta_t(None)

    @staticmethod
    def _barre(parent, widget):
        widget.grid(row=0, column=0, sticky="nsew")
        for asse, row, col, orient in (("x", 1, 0, "horizontal"), ("y", 0, 1, "vertical")):
            barra = ttk.Scrollbar(parent, orient=orient, command=getattr(widget, asse+"view"))
            barra.grid(row=row, column=col, sticky="nsew")
            widget.configure(**{asse+"scrollcommand": barra.set})

    def reset(self):
        self.carta.current(1)
        esempio = ProceduraGioco.da_identificatore(0, 0)
        self.params = parametri_gioco_reale(esempio)
        self.fonte = tr("prefix.reset")
        self.imposta(esempio)
        self.segui_calcolo = True

    def imposta_t(self, numero, presente=False):
        self.numero_t = numero
        self.originale = None
        self.carica.configure(state="disabled" if numero is None else "normal")
        self.ultimo.configure(state="disabled", text=tr(
            "prefix.outside" if presente and numero is None else "prefix.unknown"))
        self.fuori = presente and numero is None
        if self.modo.current() and self.segui_calcolo:
            self.origine.configure(text=tr("prefix.previous"))
        self.indizio.configure(text=self._indizio())

    def imposta_originale(self, params, fonte, perm):
        if params and percorso_generale(params)[-1].elemento.perm == tuple(perm):
            self.originale = (tuple(map(tuple, params)), fonte)
            self.ultimo.configure(state="normal", text=tr("prefix.last") + " · " + fonte)
            if self.segui_calcolo and self.modo.current():
                self.modello(*self.originale, self.modo.current() == 2, self.fase, segui=True)

    def _ultimo(self):
        self.modello(*self.originale, confronto=self.modo.current() == 2, segui=True)

    def _invia(self):
        self.app._calcola_stadi(self.params)
        if self is not self.app._cycles_frame._prefissi:
            self.imposta_t(self.nodi[-1].elemento.tavola)
            self.imposta_originale(self.params, tr("tab.preview"), self.nodi[-1].elemento.perm)
        self.indizio.configure(text=tr("prefix.sent"))

    def _cambia(self, evento=None):
        if self.modo.current():
            if self.segui_calcolo and self.originale:
                self.params, self.fonte = self.originale
            self.modello(self.params, self.fonte, self.modo.current() == 2, self.fase,
                         segui=self.segui_calcolo)
        else:
            self.imposta(self.procedura, self.fase)

    def modello(self, params, fonte, confronto=False, fase=0, segui=False):
        self.segui_calcolo = segui
        self.params = tuple(map(tuple, params))
        self.fonte = fonte
        self.modo.current(2 if confronto else 1)
        self.fisico.pack_forget()
        self.generale.pack(side="left", fill="x", expand=True)
        precedente = segui and not self.originale and fonte != tr("prefix.reset")
        self.origine.configure(text=tr("prefix.previous") if precedente else fonte)
        self.nodi = percorso_generale(self.params)
        self.confronto = ()
        if confronto:
            equivalente = ProceduraGioco.da_identificatore(self.nodi[-1].elemento.tavola, 0)
            self.confronto = percorso(equivalente)
        self._aggiorna(fase)

    def imposta(self, procedura, fase=0):
        self.modo.current(0)
        self.generale.pack_forget()
        self.fisico.pack(side="left", fill="x", expand=True)
        for k, sigla in enumerate(procedura.mescolamenti):
            self.sigle[k].set(sigla)
            self.rovesci[k].set(procedura.rovesciamenti[k])
        self.procedura = procedura
        self.nodi = percorso(procedura)
        self.confronto = ()
        self._aggiorna(fase)

    def _aggiorna(self, fase):
        for k in range(4):
            self.tabella.heading(str(k), text=titolo(k) + (" · M / G" if self.confronto else ""))
        for c in range(27):
            valori = [c] + [n.elemento.perm[c] for n in self.nodi]
            if self.confronto:
                valori = [c] + [f"{a.elemento.perm[c]} {'=' if a.elemento.perm[c] == b.elemento.perm[c] else '≠'} {b.elemento.perm[c]}"
                                for a, b in zip(self.nodi, self.confronto)]
            if self.tabella.exists(str(c)):
                self.tabella.item(str(c), values=valori)
            else:
                self.tabella.insert("", "end", iid=str(c), values=valori)
        self.scegli(fase)

    def _usa_t(self):
        self.imposta(ProceduraGioco.da_identificatore(self.numero_t, 0))
        self._segui_gioco()

    def _segui_gioco(self):
        self.params = parametri_gioco_reale(self.procedura)
        self.fonte = tr("prefix.game")
        self.segui_calcolo = False

    def _modifica(self, evento=None):
        self.imposta(ProceduraGioco(tuple(c.get() for c in self.sigle),
                                    tuple(v.get() for v in self.rovesci)), self.fase)
        self._segui_gioco()

    def _indizio(self):
        if self.fuori:
            return tr("prefix.impossible")
        if self.confronto:
            return tr("prefix.legend")
        if self.modo.current() == 1:
            return tr("prefix.order")
        if self.numero_t is not None:
            return tr("prefix.loadtip")
        return tr("prefix.hint")

    def scegli(self, k):
        self.fase = max(0, min(3, k))
        k, c = self.fase, self.carta.current()
        self.indietro.configure(state="disabled" if k == 0 else "normal")
        self.avanti.configure(state="disabled" if k == 3 else "normal")
        self.contatore.configure(text=tr("prefix.state", k=k))
        if self.tabella.selection() != (str(c),):
            self.tabella.selection_set(str(c))
            self.tabella.focus(str(c))
            self.tabella.see(str(c))
        p = self.nodi[k]
        self.info.configure(text=fattori(p))
        if p.fattori:
            testo = tr("prefix.trace", c=c, a=self.nodi[k-1].elemento.perm[c],
                       j=p.dopo_j[c], m=p.dopo_msc[c], n=p.elemento.perm[c])
            if self.confronto:
                q = self.confronto[k]
                testo += "   " + tr("prefix.other", code=q.sigla, n=q.elemento.perm[c],
                                    d=differenze(p, q))
        elif k:
            passo = p.passi[c]
            n = passo.posizione_dopo
            partenza = str(passo.posizione_prima)
            if p.rovescia:
                partenza += f" → J → {passo.posizione_distribuita}"
            testo = tr("prefix.move", c=c, a=partenza, b=n, col=passo.lettera_colonna,
                       block=passo.destinazione_blocco, offset=passo.altezza, digits=indirizzo_ternario(n))
            testo += "  " + tr("prefix.stack", code=p.impilamento)
        else:
            testo = tr("prefix.first", c=c)
        if self.modo.current() and not all(map(stadio_classico, self.params)):
            testo += "  " + tr("prefix.nonstandard")
        self.dettaglio.configure(text=testo)
        self.indizio.configure(text=self._indizio())
        self._disegna()
        if self.tela.winfo_ismapped():
            self.tela.xview_moveto(max(0, (k+.5)/4 - self.tela.winfo_width()/1960))
        return "break"

    def _disegna(self, evento=None):
        tela = self.tela
        w, h = max(980, tela.winfo_width()-4), max(190 if self.confronto else 171, tela.winfo_height()-4)
        tela.delete("all")
        tela.configure(scrollregion=(0, 0, w, h))
        for tipo, punti, stile, tag in diagramma(self.nodi, self.confronto, self.fase, self.carta.current(), w, h):
            if tipo == "rect":
                fondo, bordo, spessore = stile
                tela.create_rectangle(*punti, fill=fondo, outline=bordo, width=spessore, tags=tag)
            else:
                testo, dim, colore, bold = stile
                tela.create_text(*punti, text=testo, font=("Segoe UI", -dim, "bold" if bold else "normal"),
                                 fill=colore, tags=tag)

    def _clic(self, evento):
        self.tela.focus_set()
        tags = self.tela.gettags("current")
        if tags and tags[0].startswith("fase"):
            if len(tags) > 1 and tags[1].startswith("carta"):
                self.carta.current(int(tags[1][5:]))
            self.scegli(int(tags[0][4:]))

    def _sorvola(self, evento):
        tags = self.tela.gettags("current")
        testo = self._indizio()
        if len(tags) > 1 and tags[1].startswith("carta"):
            k, c = int(tags[0][4:]), int(tags[1][5:])
            serie = self.confronto if "serie1" in tags else self.nodi
            testo = titolo(k) + " · " + tr("prefix.label", c=c, n=serie[k].elemento.perm[c])
            if self.confronto:
                testo += " · " + tr("prefix.game" if "serie1" in tags else "prefix.model")
        self.indizio.configure(text=testo)

    def _riga(self, evento):
        scelta = self.tabella.selection()
        if scelta and int(scelta[0]) != self.carta.current():
            self.carta.current(int(scelta[0]))
            self.scegli(self.fase)

    def _colonna(self, evento):
        if self.tabella.identify_region(evento.x, evento.y) == "cell":
            indice = int(self.tabella.identify_column(evento.x)[1:])-2
            if indice >= 0:
                self.scegli(indice)

    def _apri(self):
        self.apri_gamma(self.nodi[self.fase].elemento.indice)

    def espandi(self):
        finestra = tk.Toplevel(self)
        finestra.title(tr("prefix.tab"))
        finestra.geometry(f"{int(.94*self.winfo_screenwidth())}x{int(.86*self.winfo_screenheight())}+12+12")
        copia = SchedaPrefissi(finestra, app=self.app)

        def trasferisci(src, dst):
            dst.carta.current(src.carta.current())
            dst.imposta(src.procedura, src.fase)
            dst.params, dst.fonte = src.params, src.fonte
            dst.segui_calcolo = src.segui_calcolo
            dst.modo.current(src.modo.current())
            dst._cambia()
            dst.schede.select(src.schede.index("current"))

        copia.imposta_t(self.numero_t, self.fuori)
        copia.originale = self.originale
        copia.ultimo.configure(text=self.ultimo["text"], state=self.ultimo["state"])
        trasferisci(self, copia)

        def chiudi(evento=None):
            trasferisci(copia, self)
            finestra.destroy()
            return "break"

        def schermo(evento=None):
            finestra.attributes("-fullscreen", not finestra.attributes("-fullscreen"))
            return "break"

        barra = ttk.Frame(finestra)
        barra.pack(side="bottom", fill="x")
        ttk.Button(barra, text=tr("button.close"), command=chiudi).pack(side="right")
        ttk.Button(barra, text=tr("graph.fullscreen"), command=schermo).pack(side="right")
        copia.pack(fill="both", expand=True)
        finestra.protocol("WM_DELETE_WINDOW", chiudi)
        finestra.bind("<Escape>", chiudi)
        finestra.bind("<F11>", schermo)
        finestra.grab_set()
        copia.tela.focus_set()
        return copia

    def esporta(self, formato):
        nome = filedialog.asksaveasfilename(parent=self, defaultextension="."+formato,
                                            initialfile="prefissi."+formato,
                                            filetypes=[(formato.upper(), "*."+formato)])
        if not nome:
            return
        try:
            if formato == "csv":
                archivio.scrivi_csv(nome, "prefissi", *csv_prefissi(self.nodi, self.confronto))
            else:
                with atomic_write(nome) as f:
                    f.write(svg_prefissi(self.nodi, self.fase, self.carta.current(), self.confronto))
        except archivio.RipristinoFallito as errore:
            messagebox.showerror(tr("prefix.tab"), tr("csv.rollback", path=nome,
                                                      backup=errore.copia or "—"), parent=self)
        except OSError as errore:
            messagebox.showerror(*per_file(errore, nome), parent=self)


def riepilogo(parent, app, vista=None):
    """Una fotografia dei filtri, senza materializzare il prodotto cartesiano."""
    filtri = app._get_filters()
    try:
        totale = count_combinations_ex(filtri)
        dati = riepilogo_filtri(filtri)
        classici = quanti_classici(filtri)
    except ValueError as errore:
        messagebox.showerror(*per_utente(errore), parent=parent)
        return
    finestra = tk.Toplevel(parent)
    finestra.title(tr("prefix.filters"))
    precedente = parent.grab_current()
    finestra.transient(parent.winfo_toplevel())
    corpo = ttk.Frame(finestra, padding=12)
    corpo.pack(fill="both", expand=True)
    ttk.Label(corpo, text=tr("prefix.total", n=format_integer(totale), t=len(dati)),
              font=("Segoe UI", 12, "bold")).pack(anchor="w")
    ttk.Label(corpo, text=tr("prefix.split", a=format_integer(classici),
                              b=format_integer(totale-classici)), foreground="#155984").pack(anchor="w")
    ttk.Label(corpo, text=tr("prefix.scope"), wraplength=670).pack(anchor="w", pady=6)
    zona = ttk.Frame(corpo)
    zona.pack(fill="both", expand=True)
    zona.columnconfigure(0, weight=1)
    zona.rowconfigure(0, weight=1)
    tab = ttk.Treeview(zona, columns=("T", "n", "i"), show="headings", height=10, selectmode="browse")
    SchedaPrefissi._barre(zona, tab)
    for col, nome in zip(tab["columns"], ("T ∈ H", tr("prefix.mult"), tr("prefix.example"))):
        tab.heading(col, text=nome)
        tab.column(col, width=220, anchor="center")
    righe = [(t, *dati[t]) for t in sorted(dati)]
    for t, n, i in righe:
        tab.insert("", "end", iid=str(t), values=(f"#{t}", format_integer(n), i))
    barra = ttk.Frame(corpo)
    barra.pack(fill="x", pady=6)
    ttk.Label(barra, text=tr("prefix.index")).pack(side="left")
    indice = tk.StringVar(finestra, "1")
    campo = ttk.Entry(barra, width=14, textvariable=indice)
    campo.pack(side="left", padx=4)

    def scegli(evento):
        if tab.selection():
            indice.set(str(dati[int(tab.selection()[0])][1]))

    def chiudi(evento=None):
        finestra.destroy()
        if precedente:
            precedente.grab_set()
        return "break"

    def apri(evento=None):
        try:
            numero = int(indice.get())
            stadi = combinazione(filtri, numero)
        except ValueError:
            messagebox.showwarning(tr("prefix.filters"), tr("prefix.range", n=totale), parent=finestra)
            return
        chiudi()
        destinazione = vista or app._cycles_frame._prefissi
        if not vista:
            app._seleziona_scheda("cicli")
            destinazione.master.select(destinazione)
        destinazione.modello(stadi, tr("prefix.sample", n=numero), destinazione.modo.current() == 2)

    def salva():
        nome = filedialog.asksaveasfilename(parent=finestra, defaultextension=".csv",
                                            initialfile="frequenze.csv", filetypes=[("CSV", "*.csv")])
        if nome:
            try:
                archivio.scrivi_csv(nome, "frequenze", ("tavola_h", "molteplicita", "prima_combinazione"), righe)
            except archivio.RipristinoFallito as errore:
                messagebox.showerror(tr("prefix.filters"), tr("csv.rollback", path=nome,
                                     backup=errore.copia or "—"), parent=finestra)
            except OSError as errore:
                messagebox.showerror(*per_file(errore, nome), parent=finestra)

    tab.bind("<<TreeviewSelect>>", scegli)
    campo.bind("<Return>", apri)
    ttk.Button(barra, text=tr("prefix.view"), command=apri).pack(side="left")
    ttk.Button(barra, text="CSV", command=salva).pack(side="right")
    ttk.Button(barra, text=tr("button.close"), command=chiudi).pack(side="right", padx=4)
    finestra.protocol("WM_DELETE_WINDOW", chiudi)
    finestra.bind("<Escape>", chiudi)
    finestra.grab_set()
    campo.focus_set()
    return finestra
