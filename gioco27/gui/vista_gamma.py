"""Γ in tre pannelli. La stessa casella in ogni pannello indica lo stesso h."""

import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk
from xml.etree import ElementTree as xml

from ..core.parallel import atomic_write
from ..services import archivio
from ..services.classi_gamma import CLASSI, csv_gamma, elementi_gamma, indice_gamma
from ..services.grafi import Arco, GrafoOrientato, Parte, Vertice
from .errori import per_file
from .i18n import tr
from .vista_grafo import VistaGrafoConTabella, finestra_grafo


_COLORI = ("#155984", "#106556", "#754687")
_FONDI = ("#e5f2fb", "#e2f5ee", "#f4eafa")
_PASSO = 514
_CENTRO = 260


def _titolo(r):
    return f"{CLASSI[r]}   ·   r = {r}   ·   216   ·   {tr('gamma.partial' if r else 'gamma.full')}"


def prepara_gamma():
    vertici, archi, punti, righe = [], [], {}, {}
    parti = tuple(Parte(_titolo(r), tuple(str(r*216+n) for n in range(216))) for r in range(3))
    for e in elementi_gamma():
        chiave = str(e.indice)
        dati = dict(index=e.indice, coset=CLASSI[e.r], power=e.r, factor=e.tavola,
                    factors=" · ".join(e.sigle), form=e.normale, order=e.ordine,
                    kind=tr("gamma.partial" if e.r else "gamma.full"),
                    target=e.successivo, perm=" ".join(map(str, e.perm)))
        righe[chiave] = dati
        vertici.append(Vertice(chiave, f"Γ[{e.indice}]   ·   {e.normale}", tr("gamma.detail", **dati)))
        archi.append(Arco(chiave, str(e.successivo)))
        y, x = divmod(e.tavola, 12)
        punti[chiave] = (e.r*_PASSO + x*40, y*40)
    return GrafoOrientato(tuple(vertici), tuple(archi), parti), punti, righe


class VistaGamma(VistaGrafoConTabella):
    _guida = "read.gamma"

    def _interpreta(self, indice):
        e = elementi_gamma()[indice]
        return tr("read.coset", i=indice, form=e.normale, n=e.tavola, r=e.r, dst=e.successivo)

    _CHIAVE_INTESTAZIONI = "gamma.columns"
    _COLONNE = ("index", "coset", "factor", "power", "form", "kind", "order", "target", "factors", "perm")

    def __init__(self, parent, selezione):
        self._righe = {}
        self._selezione = selezione
        carattere = font.nametofont("TkDefaultFont", root=parent).copy()
        carattere.configure(size=-15, weight="bold")
        super().__init__(parent, righe_dettaglio=6, font_vertice=carattere, raggio=17)
        self._legenda.configure(text=tr("gamma.legend"), wraplength=950)
        self._canvas.bind("<MouseWheel>", self._rotella)
        for tasto, delta in (("Up", -12), ("Down", 12), ("Left", -1), ("Right", 1)):
            self._canvas.bind(f"<{tasto}>", lambda evt, d=delta: self._sposta(d))
        self._canvas.bind("<Return>", lambda evt: self.avanza())
        self._canvas.bind("<Map>", self._rivela)
        modello, punti, self._righe = prepara_gamma()
        self.mostra(modello, punti)

    def _rivela(self, _evento):
        self._mostra_selezione(self._contorni[self._indice])

    def _rotella(self, evento):
        self._canvas.yview_scroll(-1 if evento.delta > 0 else 1, "units")
        return "break"

    def _righe_tabella(self):
        return self._righe.items()

    def _disegna_archi(self, coordinate):
        # Le 216 terne sono espresse per allineamento, senza linee sopra le celle.
        if not coordinate:
            return
        for r in range(3):
            x = _CENTRO + r*_PASSO
            self._canvas.create_rectangle(x-244, 0, x+244, 744, fill=_FONDI[r], outline="")
            self._canvas.create_text(x, 11, text=_titolo(r), fill=_COLORI[r],
                                     font=self._font, tags=("blocco",))

    def _disegna_vertice(self, indice, vertice, x, y):
        e = elementi_gamma()[indice]
        tag = f"vertice_{indice}"
        self._contorni.append(self._canvas.create_rectangle(
            x-18, y-16, x+18, y+16, fill="white", outline=_FONDI[e.r], tags=(tag,)))
        self._canvas.create_text(x, y, text=str(e.tavola), fill=_COLORI[e.r],
                                 font=self._font, tags=(tag, "etichetta"))

    def _evidenzia(self, n, attivo):
        for r in range(3):
            self._canvas.itemconfigure(self._contorni[r*216+n], width=2 if attivo else 1,
                                       outline=_COLORI[r] if attivo else _FONDI[r],
                                       fill="#ffefbc" if attivo else "white")

    def _seleziona(self, indice):
        if not 0 <= indice < len(self._contorni):
            return "break"
        prima = self._indice
        super()._seleziona(indice)
        if prima is not None:
            self._evidenzia(elementi_gamma()[prima].tavola, False)
        e = elementi_gamma()[indice]
        self._evidenzia(e.tavola, True)
        self._canvas.itemconfigure(self._contorni[indice], width=4, outline="#111827")
        self._selezione(e)
        return "break"

    def avanza(self):
        return self._seleziona(elementi_gamma()[self._indice].successivo)

    def esporta_svg(self, titolo):
        svg = xml.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 -72 1550 830",
                          width="1550", height="830", role="img",
                          attrib={"font-family": "sans-serif", "aria-labelledby": "titolo desc"})
        xml.SubElement(svg, "title", id="titolo").text = titolo
        xml.SubElement(svg, "desc", id="desc").text = self.selezionato.dettaglio
        xml.SubElement(svg, "rect", x="0", y="-72", width="1550", height="830", fill="white")
        xml.SubElement(svg, "text", x="18", y="-46", fill="#18344c").text = tr("gamma.legend")
        xml.SubElement(svg, "text", x="18", y="-18").text = self.selezionato.etichetta
        for r in range(3):
            x = _CENTRO + r*_PASSO
            xml.SubElement(svg, "rect", x=str(x-244), width="488", height="744", fill=_FONDI[r])
            xml.SubElement(svg, "text", x=str(x), y="16", fill=_COLORI[r],
                           attrib={"text-anchor": "middle"}).text = _titolo(r)
        for e in elementi_gamma():
            x, y = self._coordinate[str(e.indice)]
            nodo = xml.SubElement(svg, "g", transform=f"translate({x} {y})",
                                  attrib={"data-index": str(e.indice), "data-next": str(e.successivo)})
            vertice = self._grafo.vertici[e.indice]
            xml.SubElement(nodo, "title").text = vertice.etichetta + "\n" + vertice.dettaglio
            c = self._contorni[e.indice]
            xml.SubElement(nodo, "rect", x="-18", y="-16", width="36", height="32",
                           fill=self._canvas.itemcget(c, "fill"), stroke=self._canvas.itemcget(c, "outline"),
                           attrib={"stroke-width": self._canvas.itemcget(c, "width")})
            xml.SubElement(nodo, "text", dy=".35em", fill=_COLORI[e.r],
                           attrib={"text-anchor": "middle", "font-size": "15"}).text = str(e.tavola)
        return xml.tostring(svg, encoding="utf-8", xml_declaration=True)


class SchedaGamma(ttk.Frame):
    def __init__(self, parent, apri_h=None):
        super().__init__(parent)
        self._apri_h = apri_h
        self._t = None
        self.vista = None
        self.bind("<Map>", self._apri)

    def imposta_t(self, perm):
        self._t = perm
        if self.vista is not None:
            self._aggiorna_t()

    def _aggiorna_t(self):
        self.indice_t = indice_gamma(self._t)
        self.vai_t.configure(state="normal" if self.indice_t is not None else "disabled")

    def _apri(self, _evento=None):
        if self.vista is not None:
            return
        barra = ttk.Frame(self, padding=4)
        barra.pack(fill="x")
        self.classe = ttk.Combobox(barra, values=CLASSI, state="readonly", width=12)
        self.classe.pack(side="left")
        self.classe.bind("<<ComboboxSelected>>", self._classe)
        ttk.Label(barra, text=" h = #").pack(side="left")
        self.numero = tk.StringVar(self)
        self.campo = ttk.Entry(barra, width=5, textvariable=self.numero)
        self.campo.pack(side="left")
        self.campo.bind("<Return>", self.cerca)
        ttk.Button(barra, text=tr("h.search"), command=self.cerca).pack(side="left", padx=3)
        ttk.Button(barra, text="T ∘ MSC →", command=lambda: self.vista.avanza()).pack(side="left")
        self.vai_t = ttk.Button(barra, text=tr("h.current"),
                                command=lambda: self.vista._seleziona(self.indice_t))
        self.vai_t.pack(side="left", padx=3)
        if self._apri_h:
            ttk.Button(barra, text=tr("gamma.open"), command=self.apri_h).pack(side="left")
            ttk.Button(barra, text=tr("graph.expand"), command=self.espandi).pack(side="right")
        for formato, testo in (("svg", "positions.export"), ("csv", "session.export_csv")):
            ttk.Button(barra, text=tr(testo), command=lambda f=formato: self.esporta(f)).pack(
                side="right", padx=3)
        self._aggiorna_t()
        self.vista = VistaGamma(self, self._aggiorna)
        self.vista.pack(fill="both", expand=True)
        self.vista._seleziona(self.indice_t or 0)

    def _aggiorna(self, e):
        self.numero.set(str(e.tavola))
        self.classe.current(e.r)

    def _classe(self, _evento):
        self.vista._seleziona(self.classe.current()*216 + elementi_gamma()[self.vista._indice].tavola)

    def cerca(self, _evento=None):
        testo = self.numero.get().strip().removeprefix("#")
        if not (testo.isdecimal() and len(testo) <= 3 and int(testo) < 216):
            messagebox.showwarning(tr("gamma.tab"), tr("h.invalid"), parent=self)
            self.campo.selection_range(0, "end")
        else:
            self.vista._seleziona(self.classe.current()*216 + int(testo))
        return "break"

    def apri_h(self):
        self._apri_h(elementi_gamma()[self.vista._indice].tavola)

    def espandi(self):
        def costruisci(parent):
            copia = SchedaGamma(parent)
            copia.pack(fill="both", expand=True)
            copia.imposta_t(self._t)
            copia._apri()
            copia.vista._seleziona(self.vista._indice)
            copia.vista._schede.select(self.vista._schede.index("current"))
            return copia.vista

        return finestra_grafo(self, tr("gamma.tab"), costruisci,
                              lambda copia: self.vista._seleziona(copia._indice))

    def esporta(self, formato):
        percorso = filedialog.asksaveasfilename(
            parent=self, defaultextension=f".{formato}", initialfile=f"Gamma.{formato}",
            filetypes=[(formato.upper(), f"*.{formato}")])
        if not percorso:
            return
        try:
            if formato == "csv":
                archivio.scrivi_csv(percorso, "classi_gamma", *csv_gamma())
            else:
                with atomic_write(percorso) as f:
                    f.write(self.vista.esporta_svg(tr("gamma.tab")))
        except archivio.RipristinoFallito as errore:
            messagebox.showerror(tr("gamma.tab"), tr("csv.rollback", path=percorso,
                                                     backup=errore.copia or "—"), parent=self)
        except OSError as errore:
            messagebox.showerror(*per_file(errore, percorso), parent=self)
