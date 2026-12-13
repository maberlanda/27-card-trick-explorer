"""
Tab "🔄 Cicli e Ordine"

Mostra per la permutazione T corrente:
  - Ordine di T nel gruppo S_27 (mcm delle lunghezze dei cicli)
  - Decomposizione in cicli disgiunti (colorati)
  - Tabella: carta → posizione dopo k applicazioni di T (orbita)
  - Tipo di ciclo: quanti cicli di ogni lunghezza
"""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..core.analysis import cycle_decomposition, order_of, cycle_type, orbit_of
from ..core.dominio import valida_permutazione
from ..core.parallel import atomic_write
from ..services.grafi import GrafoOrientato
from ..services.riconoscimento import analizza_fibre
from .errori import per_file
from .i18n import tr
from .vista_fibre import VistaFibre, didascalia_fibre
from .vista_gruppo import SchedaGruppo
from .vista_gamma import SchedaGamma
from .vista_prefissi import SchedaPrefissi
from .vista_grafo import finestra_grafo
from .vista_posizioni import VistaPosizioni, prepara_posizioni

# Palette colori per i cicli (fino a 27 colori distinti)
_CYCLE_PALETTE = [
    "#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F",
    "#EDC948", "#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC",
    "#1F77B4", "#FF7F0E", "#2CA02C", "#D62728", "#9467BD",
    "#8C564B", "#E377C2", "#7F7F7F", "#BCBD22", "#17BECF",
    "#AEC7E8", "#FFBB78", "#98DF8A", "#FF9896", "#C5B0D5",
    "#C49C94", "#F7B6D2",
]


class CyclesFrame(ttk.Frame):
    """
    Frame da inserire come tab nell'App principale.
    Richiede che l'App chiami  set_permutation(perm_27)  ogni volta
    che la permutazione T cambia.
    """

    def __init__(self, parent, on_mostra_nella_tavola=None, app=None, **kw):
        super().__init__(parent, **kw)
        self._app = app
        self._perm = None
        self._on_mostra_nella_tavola = on_mostra_nella_tavola   # I2d
        self._numero_tavola = None
        self._build_ui()

    # ─── UI ──────────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # ── Intestazione ───────────────────────────────────────────────────
        hdr = ttk.Frame(self, padding=(10, 8, 10, 4))
        hdr.grid(row=0, column=0, sticky="ew")
        ttk.Label(hdr,
                  text=tr("cycles.title"),
                  font=("Segoe UI", 12, "bold"),
                  foreground="#1a3a5c").pack(side="left")
        self._hint = ttk.Label(hdr,
                               text=tr("cycles.hint"),
                               font=("Segoe UI", 9, "italic"),
                               foreground="#888")
        self._hint.pack(side="left", padx=10)
        # I2d: la T corrente, se e' una disposizione della Tavola, vi si apre
        self._btn_tavola = ttk.Button(hdr, text=tr("nav.show_in_table"),
                                      state="disabled",
                                      command=self._mostra_nella_tavola)
        self._btn_tavola.pack(side="right")
        self._motivo_tavola = ttk.Label(hdr, text="", foreground="#555")
        self._motivo_tavola.pack(side="right", padx=8)

        # ── Pannello riepilogo ─────────────────────────────────────────────
        info_fr = ttk.LabelFrame(self, text=f" {tr('cycles.summary')} ",
                                 padding=(10, 6))
        info_fr.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 6))
        for i in range(6):
            info_fr.columnconfigure(i, weight=1)

        lbl = lambda text, col, bold=False: ttk.Label(
            info_fr, text=text,
            font=("Segoe UI", 10, "bold" if bold else "normal"))

        lbl(tr("cycles.order"), 0, bold=True).grid(row=0, column=0, sticky="w")
        self._order_var = tk.StringVar(value="—")
        ttk.Label(info_fr, textvariable=self._order_var,
                  font=("Courier New", 12, "bold"),
                  foreground="#1a5c1a").grid(row=0, column=1, sticky="w", padx=(4, 20))

        lbl(tr("cycles.count"), 2, bold=True).grid(row=0, column=2, sticky="w")
        self._ncycles_var = tk.StringVar(value="—")
        ttk.Label(info_fr, textvariable=self._ncycles_var,
                  font=("Courier New", 12, "bold"),
                  foreground="#1a3a5c").grid(row=0, column=3, sticky="w", padx=(4, 20))

        lbl(tr("cycles.type"), 4, bold=True).grid(row=0, column=4, sticky="w")
        self._type_var = tk.StringVar(value="—")
        ttk.Label(info_fr, textvariable=self._type_var,
                  font=("Courier New", 10),
                  foreground="#555").grid(row=0, column=5, sticky="w", padx=4)

        # ── Cicli | Orbite | Posizioni | Fibre | Gruppo H | Classi di Γ | Prefissi ──
        nb = ttk.Notebook(self)
        nb.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 8))

        self._cycles_tab  = ttk.Frame(nb)
        self._orbits_tab  = ttk.Frame(nb)
        nb.add(self._cycles_tab,
               text=f"  {tr('cycles.tab.disjoint')}  ")
        nb.add(self._orbits_tab,
               text=f"  {tr('cycles.tab.orbits')}  ")

        self._build_cycles_tab()
        self._build_orbits_tab()
        nb.enable_traversal()
        self._vista_posizioni, self._btn_svg = self._build_graph_tab(
            nb, "positions", tr("positions.scope"), "T.svg", VistaPosizioni)
        self._vista_fibre, self._btn_fibre_svg = self._build_graph_tab(
            nb, "fibres", didascalia_fibre(), "fibre.svg", classe_vista=VistaFibre)
        self._gruppo = SchedaGruppo(nb, self._on_mostra_nella_tavola)
        nb.add(self._gruppo, text=f"  {tr('h.tab')}  ")
        self._gamma = SchedaGamma(nb, self._apri_fattore)
        nb.add(self._gamma, text=f"  {tr('gamma.tab')}  ")
        self._prefissi = SchedaPrefissi(nb, self._apri_gamma, self._app)
        nb.add(self._prefissi, text=tr("prefix.tab"))

        def mostra_riepilogo(evento):
            # Ordine, cicli e tipo riguardano la T condivisa, non la prova locale.
            if nb.select() == str(self._prefissi):
                hdr.grid_remove()
                info_fr.grid_remove()
                nb.configure(height=self._prefissi.winfo_reqheight())
            else:
                nb.configure(height=0)
                hdr.grid()
                info_fr.grid()
            # La finestra interna della tela può conservare la vecchia altezza
            # quando si nasconde il riepilogo senza ridimensionare l’app.
            area = getattr(self._app, "_aree_scorrevoli", {}).get("cicli")
            if area:
                nb.update_idletasks()
                area.ricalcola()

        nb.bind("<<NotebookTabChanged>>", mostra_riepilogo, add="+")

    def _apri_gamma(self, indice):
        self._gamma.master.select(self._gamma)
        self._gamma._apri()
        self._gamma.vista._seleziona(indice)

    def _apri_fattore(self, numero):
        self._gruppo.master.select(self._gruppo)
        self._gruppo._apri()
        self._gruppo.vista._seleziona(numero)

    def _build_graph_tab(self, nb, chiave, didascalia, nome_file, classe_vista):
        scheda = ttk.Frame(nb)
        nb.add(scheda, text=f"  {tr(f'{chiave}.tab')}  ")
        comandi = ttk.Frame(scheda, padding=(8, 4))
        comandi.pack(fill="x")
        vista = classe_vista(scheda)
        pulsante = ttk.Button(
            comandi, text=tr("positions.export"), state="disabled",
            command=lambda: self._esporta_grafo(vista, tr(f"{chiave}.svg_title"), nome_file))
        pulsante.pack(side="right", padx=(8, 0))

        def espandi():
            def costruisci(parent):
                copia = classe_vista(parent)
                copia.pack(fill="both", expand=True)
                if isinstance(vista, VistaFibre):
                    copia.mostra_analisi(vista._analisi)
                else:
                    copia.mostra(vista._grafo, vista._coordinate)
                copia._seleziona(vista._indice)
                if isinstance(vista, VistaFibre):
                    copia.matrici.copia_da(vista.matrici)
                copia._schede.select(vista._schede.index("current"))
                return copia

            return finestra_grafo(vista, tr(f"{chiave}.tab"), costruisci,
                                  lambda copia: vista._seleziona(copia._indice))

        vista.espandi = ttk.Button(comandi, text=tr("graph.expand"), command=espandi, state="disabled")
        vista.espandi.pack(side="right")
        ttk.Label(comandi, text=didascalia, wraplength=540).pack(side="left")
        vista.pack(fill="both", expand=True)
        return vista, pulsante

    def _esporta_grafo(self, vista, titolo, nome_file):
        if self._perm is None:
            return
        diagramma = vista.esporta_svg(titolo)
        percorso = filedialog.asksaveasfilename(
            parent=self, title=tr("positions.export"), defaultextension=".svg",
            filetypes=[("SVG", "*.svg")], initialfile=nome_file)
        if percorso:
            try:
                with atomic_write(percorso) as stream:
                    stream.write(diagramma)
            except OSError as errore:
                messagebox.showerror(*per_file(errore, percorso), parent=self)

    def _build_cycles_tab(self):
        fr = self._cycles_tab
        fr.columnconfigure(0, weight=1)
        fr.rowconfigure(1, weight=1)

        ttk.Label(fr,
                  text=tr("cycles.row_hint"),
                  font=("Segoe UI", 9, "italic"),
                  foreground="#666").grid(row=0, column=0, sticky="w", padx=8, pady=(6, 2))

        # Canvas scrollabile per i cicli
        cf = ttk.Frame(fr)
        cf.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        cf.columnconfigure(0, weight=1)
        cf.rowconfigure(0, weight=1)

        self._cycles_txt = tk.Text(
            cf, font=("Courier New", 10), state="disabled", height=12,
            wrap="none", background="#FAFBFC", relief="flat")
        vsb = ttk.Scrollbar(cf, orient="vertical",   command=self._cycles_txt.yview)
        hsb = ttk.Scrollbar(cf, orient="horizontal", command=self._cycles_txt.xview)
        self._cycles_txt.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self._cycles_txt.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self._cycles_placeholder()

    def _cycles_placeholder(self):
        """Stato vuoto: nessuna permutazione T caricata."""
        txt = self._cycles_txt
        txt.tag_configure("placeholder", foreground="#8a96a3",
                          font="GiocoHelpItalic")
        txt.configure(state="normal")
        txt.delete("1.0", "end")
        txt.insert(
            "end",
            tr("cycles.empty_state"),
            "placeholder")
        txt.configure(state="disabled")

    def _build_orbits_tab(self):
        fr = self._orbits_tab
        fr.columnconfigure(0, weight=1)
        fr.rowconfigure(1, weight=1)

        ctrl = ttk.Frame(fr, padding=(8, 4))
        ctrl.grid(row=0, column=0, sticky="ew")
        ttk.Label(ctrl, text=tr("cycles.card"),
                  font=("Segoe UI", 10)).pack(side="left")
        self._card_var = tk.IntVar(value=0)
        self._card_spin = ttk.Spinbox(ctrl, from_=0, to=26,
                                      textvariable=self._card_var,
                                      width=4, command=self._refresh_orbit)
        self._card_spin.pack(side="left", padx=4)
        self._card_spin.bind("<Return>", lambda e: self._refresh_orbit())
        ttk.Label(ctrl,
                  text=tr("cycles.orbit_hint"),
                  font=("Segoe UI", 9, "italic"),
                  foreground="#666").pack(side="left", padx=8)

        of = ttk.Frame(fr)
        of.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        of.columnconfigure(0, weight=1)
        of.rowconfigure(0, weight=1)

        self._orbits_txt = tk.Text(
            of, font=("Courier New", 10), state="disabled", height=12,
            wrap="none", background="#FAFBFC", relief="flat")
        vsb2 = ttk.Scrollbar(of, orient="vertical",   command=self._orbits_txt.yview)
        hsb2 = ttk.Scrollbar(of, orient="horizontal", command=self._orbits_txt.xview)
        self._orbits_txt.configure(yscrollcommand=vsb2.set, xscrollcommand=hsb2.set)
        self._orbits_txt.grid(row=0, column=0, sticky="nsew")
        vsb2.grid(row=0, column=1, sticky="ns")
        hsb2.grid(row=1, column=0, sticky="ew")

    # ─── API pubblica ─────────────────────────────────────────────────────────

    def set_permutation(self, perm):
        """Aggiorna la visualizzazione con una nuova permutazione T (list/array len 27)."""
        self._perm = list(valida_permutazione(perm, 27))
        cicli = cycle_decomposition(self._perm)
        self._hint.configure(text="")
        self._aggiorna_link_tavola()
        self._refresh_summary(cicli)
        self._refresh_cycles_text(cicli)
        self._refresh_orbit()
        self._vista_posizioni.mostra(*prepara_posizioni(self._perm, cicli))
        self._vista_fibre.mostra_analisi(analizza_fibre(self._perm))
        self._btn_svg.state(["!disabled"])
        self._btn_fibre_svg.state(["!disabled"])
        self._vista_posizioni.espandi.state(["!disabled"])
        self._vista_fibre.espandi.state(["!disabled"])

    def reset(self):
        """Riporta il tab allo stato iniziale (nessuna T caricata)."""
        self._perm = None
        for var in (self._order_var, self._ncycles_var, self._type_var):
            var.set("—")
        for w in (self._cycles_txt, self._orbits_txt):
            w.configure(state="normal")
            w.delete("1.0", "end")
            w.configure(state="disabled")
        self._cycles_placeholder()
        self._hint.configure(
            text=tr("cycles.reset_hint"))
        self._aggiorna_link_tavola()
        self._vista_posizioni.mostra(GrafoOrientato(), {})
        self._vista_fibre.mostra_analisi(None)
        self._prefissi.reset()
        self._btn_svg.state(["disabled"])
        self._btn_fibre_svg.state(["disabled"])
        self._vista_posizioni.espandi.state(["disabled"])
        self._vista_fibre.espandi.state(["disabled"])

    # ─── I2d: verso la Tavola ─────────────────────────────────────────────────

    def _aggiorna_link_tavola(self):
        """Abilitato solo se la T corrente e' una delle 216 righe della Tavola."""
        from ..services import tabellone as _tb
        numero = None
        if self._perm is not None:
            try:
                numero = _tb.numero_di(self._perm)
            except ValueError:
                numero = None
        self._numero_tavola = numero
        self._gruppo.imposta_t(numero)
        self._gamma.imposta_t(self._perm)
        self._prefissi.imposta_t(numero, self._perm is not None)
        if numero is None:
            self._btn_tavola.state(["disabled"])
            self._motivo_tavola.configure(
                text=tr("nav.not_in_table") if self._perm is not None else "")
        else:
            self._btn_tavola.state(["!disabled"])
            self._motivo_tavola.configure(text=tr("nav.in_table", number=numero))

    def _mostra_nella_tavola(self):
        if self._numero_tavola is not None and self._on_mostra_nella_tavola:
            self._on_mostra_nella_tavola(self._numero_tavola)

    # ─── Refresh ─────────────────────────────────────────────────────────────

    def _refresh_summary(self, cycs):
        ord_ = order_of(self._perm)
        ct = cycle_type(self._perm)
        type_str = "  ".join(f"{cnt}×({ln})" for ln, cnt in sorted(ct.items()))
        self._order_var.set(str(ord_))
        self._ncycles_var.set(str(len(cycs)))
        self._type_var.set(type_str)

    def _refresh_cycles_text(self, cycs):
        txt = self._cycles_txt

        # Assegna un colore per lunghezza di ciclo
        lengths = sorted({len(ciclo) for ciclo in cycs})
        col_for_len = {l: _CYCLE_PALETTE[i % len(_CYCLE_PALETTE)]
                       for i, l in enumerate(lengths)}

        txt.configure(state="normal")
        txt.delete("1.0", "end")

        # Configura tag
        for l, c in col_for_len.items():
            txt.tag_configure(f"cyc_{l}", foreground=c, font=("Courier New", 10, "bold"))
        txt.tag_configure("label", foreground="#555", font=("Courier New", 9))
        txt.tag_configure("fixed", foreground="#aaa", font=("Courier New", 10, "italic"))

        txt.insert("end",
                   f"  {'#':>3}  {tr('cycles.length'):>3}  "
                   f"{tr('cycles.cycle')}\n"
                   f"  {'─'*3}  {'─'*3}  {'─'*60}\n",
                   "label")

        for idx, cyc in enumerate(cycs, 1):
            l   = len(cyc)
            tag = f"cyc_{l}"
            cyc_str = " → ".join(f"C{c:02d}" for c in cyc)
            if l == 1:
                txt.insert(
                    "end",
                    f"  {idx:>3}  {l:>3}  ({cyc_str})  "
                    f"[{tr('cycles.fixed_point')}]\n",
                    "fixed")
            else:
                txt.insert("end", f"  {idx:>3}  {l:>3}  ({cyc_str} →)\n", tag)

        txt.configure(state="disabled")

    def _refresh_orbit(self):
        if self._perm is None:
            return
        txt  = self._orbits_txt
        perm = self._perm
        try:
            card = int(self._card_var.get())
        except (ValueError, tk.TclError):
            return
        card = max(0, min(26, card))

        orbit = orbit_of(perm, card)
        ord_  = len(orbit)

        txt.configure(state="normal")
        txt.delete("1.0", "end")
        txt.tag_configure("hdr",  font=("Segoe UI", 10, "bold"), foreground="#1a3a5c")
        txt.tag_configure("pos",  font=("Courier New", 10), foreground="#444")
        txt.tag_configure("card", font=("Courier New", 10, "bold"), foreground="#1a5c1a")
        txt.tag_configure("arr",  font=("Courier New", 10), foreground="#aaa")

        txt.insert(
            "end",
            tr("cycles.orbit_summary", card=card, length=ord_, order=ord_)
            + "\n\n",
            "hdr")

        # Tabella: applicazione k → posizione
        txt.insert(
            "end",
            tr("cycles.orbit_header", k_label="k",
               expression=f"T^k(C{card})", position=tr("cycles.position"))
            + "\n",
            "pos")
        txt.insert("end", f"  {'─'*40}\n", "pos")
        for k, pos in enumerate(orbit):
            txt.insert("end", f"  {k:>4}   ", "pos")
            txt.insert("end", f"C{pos:02d}", "card")
            txt.insert("end", f"         {tr('cycles.position')} {pos:02d}\n", "pos")
        # Chiusura ciclo
        txt.insert("end", f"  {ord_:>4}   ", "pos")
        txt.insert("end", f"C{card:02d}", "card")
        txt.insert(
            "end",
            f"         = C{card:02d}  ({tr('cycles.return')})\n",
            "arr")

        txt.configure(state="disabled")
