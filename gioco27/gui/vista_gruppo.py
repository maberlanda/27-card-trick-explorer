"""Vista del Cayley di H. Numeri di Tavola anche nei file esportati."""

import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk
from xml.etree import ElementTree as xml

from ..core import gioco_reale as gr
from ..core.parallel import atomic_write
from ..services import archivio
from ..services.grafi import Arco, GrafoOrientato, Vertice
from ..services.gruppo_h import cayley_h, nome_generatore
from .errori import per_file
from .i18n import tr
from .vista_grafo import VistaGrafoConTabella, _tracciato_arco, finestra_grafo


_SCELTE = (None, "DCS", "CSD", "SDC")
_RAGGIO = 22
_BASE = "#dee6ef"
_VICINO = "#08776d"
_PERCORSO = "#a74908"
_TESTO = "#18344c"


def _dati(h, n):
    r = gr.riga_tavola(n)
    percorso = h.percorsi[n]
    return dict(number=f"#{n}", factors=" · ".join(r["mescolamenti"]),
                order=r["periodo"], distance=len(percorso) - 1,
                path=" → ".join(f"#{v}" for v in percorso),
                steps=" → ".join(map(nome_generatore, h.parola(n))) or "—",
                neighbors="   ".join(f"{nome_generatore(g)} → #{v}"
                                     for g, v in zip(h.generatori, h.vicini[n])),
                perm=" ".join(map(str, r["T"])))


_BLOCCHI = tuple((42 + (k % 3)*414, 42 + (k // 3)*366) for k in range(6))


def prepara_gruppo(h, compatto=True):
    """Sei tavole M0 × M1 a M2 fisso, oppure una colonna per distanza."""
    livelli = h.grafo.distribuzione
    usati = [0] * len(livelli)
    coordinate, righe, vertici = {}, {}, []
    for n in h.grafo.vertici:
        dati = _dati(h, n)
        d = dati["distance"]
        chiave = str(n)
        if compatto:
            x, y = _BLOCCHI[n // 36]
            coordinate[chiave] = (x + (n % 6)*65, y + ((n // 6) % 6)*54)
        else:
            coordinate[chiave] = (d * 106, (usati[d] - (livelli[d] - 1) / 2) * 55)
        usati[d] += 1
        righe[chiave] = dati
        vertici.append(Vertice(chiave, str(n), tr("h.detail", **dati)))
    # Una sola linea per coppia, senza freccia. Il servizio fornisce i due versi.
    archi = tuple(Arco(str(a), str(b)) for a, b in h.grafo.archi)
    return GrafoOrientato(tuple(vertici), archi), coordinate, righe


class VistaGruppo(VistaGrafoConTabella):
    _guida = "read.group"

    def _interpreta(self, indice):
        percorso = self.h.percorsi[indice]
        if not indice:
            return tr("read.identity", degree=len(self.h.generatori))
        return tr("read.vertex", n=indice, steps=len(percorso)-1, src=percorso[-2],
                  generator=nome_generatore(self.h.passo(percorso[-2], indice)))

    def _spiega_arco(self, a, b):
        return tr("read.edge", a=a, b=b, generator=nome_generatore(self.h.passo(a, b)))

    _CHIAVE_INTESTAZIONI = "h.columns"
    _COLONNE = ("number", "factors", "distance", "order", "path", "steps", "neighbors", "perm")

    def __init__(self, parent, selezione):
        self._righe = {}
        self.compatto = True
        self.tutti = False
        self._selezione = selezione
        carattere = font.nametofont("TkDefaultFont", root=parent).copy()
        carattere.configure(size=-16, weight="bold")
        super().__init__(parent, righe_dettaglio=6, font_vertice=carattere, raggio=_RAGGIO)
        self._canvas.bind("<Map>", self._centra)
        self._canvas.bind("<MouseWheel>", self._rotella)
        for i in range(9):
            self._canvas.bind(str(i + 1), lambda e, k=i: self.passo(k))

    def _rotella(self, evento):
        self._canvas.yview_scroll(-1 if evento.delta > 0 else 1, "units")
        return "break"

    def _centra(self, _evento=None):
        if self._indice is not None:
            self._mostra_selezione(self._contorni[self._indice])

    def carica(self, h, n):
        scala = self._scala
        self.h = h
        modello, punti, self._righe = prepara_gruppo(h, self.compatto)
        self.mostra(modello, punti)
        self._legenda.configure(text=tr("h.legend", edges=len(h.grafo.archi),
                                       diameter=h.grafo.diametro, degree=len(h.generatori)))
        self._seleziona(n)
        if scala != 1:
            self.zoom(scala)
        self._canvas.event_generate("<<GrafoAggiornato>>")

    def _righe_tabella(self):
        return self._righe.items()

    def _disegna_archi(self, coordinate):
        self._linee = {}
        self._attivi = set()
        self._marcati = set()
        if self.compatto and coordinate:
            for k, (x, y) in enumerate(_BLOCCHI):
                self._canvas.create_text(x+162, y-32, text=f"M2 · {gr.SIGLE[k]}",
                                         fill=_TESTO, tags=("blocco",))
        for arco in self._grafo.archi:
            a, b = int(arco.origine), int(arco.destinazione)
            punti = _tracciato_arco(arco, coordinate, False, _RAGGIO)
            if self.compatto:
                # Passaggio nei corridoi fra righe/colonne, senza coprire altri numeri.
                x, y = coordinate[str(a)]
                u, v = coordinate[str(b)]
                if y == v and abs(u-x) > 65:
                    dy = 27 if a % 2 == 0 else -27
                    punti = (x, y, x, y+dy, u, v+dy, u, v)
                elif x == u and abs(v-y) > 54:
                    dx = 32 if (a//6) % 2 == 0 else -32
                    punti = (x, y, x+dx, y, u+dx, v, u, v)
                elif x != u and y != v:
                    punti = (x, y, x, y+27, u-32, y+27, u-32, v, u, v)
            linea = self._canvas.create_line(*punti, fill=_BASE, tags=("arco", f"passo_{a}_{b}"),
                                             state="normal" if self.tutti else "hidden")
            self._linee[a, b] = self._linee[b, a] = linea

    def mostra_tutti(self, attivo):
        self.tutti = attivo
        self._canvas.itemconfigure("arco", state="normal" if attivo else "hidden")
        for linea in self._attivi:
            self._canvas.itemconfigure(linea, state="normal")

    def passo(self, k):
        if k < len(self.h.generatori):
            self._seleziona(self.h.vicini[self._indice][k])
        return "break"

    def _seleziona(self, indice):
        if not 0 <= indice < len(self._contorni):
            return "break"
        canvas = self._canvas
        for linea in self._attivi:
            canvas.itemconfigure(linea, fill=_BASE, width=1, dash="",
                                 state="normal" if self.tutti else "hidden")
        for v in self._marcati:
            canvas.itemconfigure(self._contorni[v], outline=_TESTO, fill="white", width=1)
        super()._seleziona(indice)
        percorso = self.h.percorsi[indice]
        vicini = self.h.vicini[indice]
        self._marcati = set(percorso).union(vicini)
        self._attivi.clear()
        for v in vicini:
            linea = self._linee[indice, v]
            canvas.itemconfigure(linea, fill=_VICINO, width=2, dash=(6, 3), state="normal")
            canvas.tag_raise(linea)
            self._attivi.add(linea)
            canvas.itemconfigure(self._contorni[v], outline=_VICINO, width=2)
        for a, b in zip(percorso, percorso[1:]):
            linea = self._linee[a, b]
            canvas.itemconfigure(linea, fill=_PERCORSO, width=4, dash="", state="normal")
            canvas.tag_raise(linea)
            self._attivi.add(linea)
            canvas.itemconfigure(self._contorni[a], outline=_PERCORSO, width=3, fill="#fff1df")
        canvas.tag_lower("arco")
        canvas.itemconfigure(self._contorni[0], width=4)
        self._selezione(indice, vicini)
        return "break"

    def esporta_svg(self, titolo):
        """Stessa geometria e stessa selezione del diagramma."""
        c = self._canvas
        w, h = self._dimensioni
        svg = xml.Element("svg", xmlns="http://www.w3.org/2000/svg", width=str(w),
                          height=str(h + 60), viewBox=f"0 -60 {w} {h+60}",
                          role="img", attrib={"aria-labelledby": "titolo desc"})
        xml.SubElement(svg, "title", id="titolo").text = titolo
        xml.SubElement(svg, "desc", id="desc").text = self.selezionato.dettaglio
        xml.SubElement(svg, "rect", x="0", y="-60", width=str(w), height=str(h+60), fill="white")
        svg.set("font-family", "sans-serif")
        xml.SubElement(svg, "text", x="12", y="-35", fill=_TESTO).text = titolo
        xml.SubElement(svg, "text", x="12", y="-10", fill=_PERCORSO).text = self._righe[str(self._indice)]["path"]
        if self.compatto:
            for k, (x, y) in enumerate(_BLOCCHI):
                xml.SubElement(svg, "text", x=str(x+162), y=str(y-27),
                               attrib={"text-anchor": "middle"}).text = f"M2 · {gr.SIGLE[k]}"
        else:
            for d in range(len(self.h.grafo.distribuzione)):
                xml.SubElement(svg, "text", x=str(42 + 106*d), y="14",
                               attrib={"text-anchor": "middle"}).text = f"d={d}"
        coppie = {linea: (a, b) for (a, b), linea in self._linee.items() if a < b}
        for linea in c.find_withtag("arco"):
            a, b = coppie[linea]
            g = self.h.passo(a, b)
            punti = " ".join(f"{p/self._scala:.3f}" for p in c.coords(linea))
            tratto = xml.SubElement(svg, "polyline", points=punti,
                                    stroke=c.itemcget(linea, "fill"), fill="none",
                                    attrib={"stroke-width": c.itemcget(linea, "width"),
                                            "data-generator": str(g)})
            if c.itemcget(linea, "dash"):
                tratto.set("stroke-dasharray", "6 3")
            xml.SubElement(tratto, "title").text = f"#{a} ↔ #{b} · {nome_generatore(g)}"
        for n, contorno in enumerate(self._contorni):
            x, y = self._coordinate[str(n)]
            nodo = xml.SubElement(svg, "g", transform=f"translate({x} {y})")
            xml.SubElement(nodo, "title").text = self._grafo.vertici[n].dettaglio
            xml.SubElement(nodo, "circle", r=str(_RAGGIO), fill=c.itemcget(contorno, "fill"),
                           stroke=c.itemcget(contorno, "outline"),
                           attrib={"stroke-width": c.itemcget(contorno, "width")})
            xml.SubElement(nodo, "text", dy=".35em", fill=_TESTO,
                           attrib={"text-anchor": "middle", "font-weight": "bold"}).text = str(n)
        return xml.tostring(svg, encoding="utf-8", xml_declaration=True)


class SchedaGruppo(ttk.Frame):
    """Caricamento al primo accesso, indipendente dalla T corrente."""

    def __init__(self, parent, apri_tavola, *, espansa=False):
        super().__init__(parent)
        self._numero_t = None
        self._apri_tavola = apri_tavola
        self._espansa = espansa
        self.vista = None
        self.bind("<Map>", self._apri)

    def _apri(self, _evento=None):
        if self.vista is not None:
            return
        barra = ttk.Frame(self, padding=(4, 3))
        barra.pack(fill="x")
        ttk.Label(barra, text=tr("h.generators")).pack(side="left")
        self.scelta = ttk.Combobox(barra, state="readonly", width=19,
                                   values=tr("h.choices").split("|"))
        self.scelta.current(0)
        self.scelta.pack(side="left", padx=4)
        self.scelta.bind("<<ComboboxSelected>>", self._cambia)
        self.numero = tk.StringVar(self)
        self.campo = ttk.Entry(barra, textvariable=self.numero, width=5)
        self.campo.pack(side="left", padx=(8, 2))
        self.campo.bind("<Return>", self.cerca)
        ttk.Button(barra, text=tr("h.search"), command=self.cerca).pack(side="left")
        self._t = ttk.Button(barra, text=tr("h.current"), command=lambda: self.vista._seleziona(self._numero_t))
        self._t.pack(side="left", padx=4)
        if self._apri_tavola:
            ttk.Button(barra, text=tr("h.table"),
                       command=lambda: self._apri_tavola(self.vista._indice)).pack(side="left")
        for formato, testo in (("svg", "positions.export"), ("csv", "session.export_csv")):
            ttk.Button(barra, text=tr(testo), command=lambda f=formato: self.esporta(f)).pack(
                side="right", padx=2)
        if not self._espansa:
            ttk.Button(barra, text=tr("graph.expand"), command=self.espandi).pack(side="right")
        self._passi = ttk.Frame(self)
        self._passi.pack(fill="x")
        self.pulsanti = []
        for k in range(9):
            pulsante = ttk.Button(self._passi, width=12, command=lambda i=k: self.vista.passo(i))
            self.pulsanti.append(pulsante)
        self.vista = VistaGruppo(self, self._aggiorna)
        opzioni = ttk.Frame(self.vista._legenda.master)
        self.vista._legenda.grid_remove()
        opzioni.grid(row=0, column=0, sticky="w")
        self.distanze = tk.BooleanVar(self)
        self.archi = tk.BooleanVar(self)
        ttk.Checkbutton(opzioni, text=tr("h.layers"), variable=self.distanze,
                        command=self._cambia).pack(side="left", padx=4)
        ttk.Checkbutton(opzioni, text=tr("h.all"), variable=self.archi,
                        command=lambda: self.vista.mostra_tutti(self.archi.get())).pack(side="left")
        self.vista._legenda = ttk.Label(opzioni)
        self.vista._legenda.pack(side="left", padx=8)
        self.imposta_t(self._numero_t)
        self.vista.pack(fill="both", expand=True)
        self._cambia()

    def espandi(self):
        def costruisci(parent):
            copia = SchedaGruppo(parent, None, espansa=True)
            copia.pack(fill="both", expand=True)
            copia.imposta_t(self._numero_t)
            copia._apri()
            copia.archi.set(self.archi.get())
            copia.distanze.set(self.distanze.get())
            if self.scelta.current() or self.archi.get() or self.distanze.get():
                copia.scelta.current(self.scelta.current())
                copia._cambia()
            copia.vista._seleziona(self.vista._indice)
            copia.vista._schede.select(self.vista._schede.index("current"))
            return copia.vista

        def chiudi(vista):
            scelta = vista.master.scelta.current()
            self.archi.set(vista.tutti)
            self.vista.mostra_tutti(vista.tutti)
            if self.scelta.current() != scelta or self.vista.compatto != vista.compatto:
                self.distanze.set(not vista.compatto)
                self.scelta.current(scelta)
                self._cambia()
            self.vista._seleziona(vista._indice)

        return finestra_grafo(self, tr("h.tab"), costruisci, chiudi)

    def imposta_t(self, numero):
        self._numero_t = numero
        if self.vista is not None:
            self._t.configure(state="disabled" if numero is None else "normal")

    def _cambia(self, _evento=None):
        indice = self.vista._indice
        self.vista.compatto = not self.distanze.get()
        self.vista.tutti = self.archi.get()
        h = cayley_h(_SCELTE[self.scelta.current()])
        for k, pulsante in enumerate(self.pulsanti):
            if k < len(h.generatori):
                pulsante.pack(side="left", expand=True, fill="x", padx=1)
            else:
                pulsante.pack_forget()
        self.vista.carica(h, (self._numero_t or 0) if indice is None else indice)

    def _aggiorna(self, n, vicini):
        self.numero.set(str(n))
        for k, (g, v) in enumerate(zip(self.vista.h.generatori, vicini)):
            self.pulsanti[k].configure(text=f"{nome_generatore(g)} → {v}")

    def cerca(self, _evento=None):
        testo = self.numero.get().strip().removeprefix("#")
        if not (testo.isdecimal() and len(testo) <= 3 and int(testo) < 216):
            messagebox.showwarning(tr("h.tab"), tr("h.invalid"), parent=self)
            self.campo.selection_range(0, "end")
        else:
            self.vista._seleziona(int(testo))
        return "break"

    def esporta(self, formato):
        percorso = filedialog.asksaveasfilename(
            parent=self, defaultextension=f".{formato}", initialfile=f"Cayley-H.{formato}",
            filetypes=[(formato.upper(), f"*.{formato}")])
        if not percorso:
            return
        try:
            if formato == "csv":
                archivio.scrivi_csv(percorso, "cayley_h", *self.vista.h.csv())
            else:
                titolo = f"{tr('h.tab')} · Cayley · {self.scelta.get()} · #{self.vista._indice}"
                with atomic_write(percorso) as f:
                    f.write(self.vista.esporta_svg(titolo))
        except archivio.RipristinoFallito as errore:
            messagebox.showerror(tr("h.tab"), tr("csv.rollback", path=percorso,
                                                 backup=errore.copia or "—"), parent=self)
        except OSError as errore:
            messagebox.showerror(*per_file(errore, percorso), parent=self)
