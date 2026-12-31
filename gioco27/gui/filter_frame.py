"""FilterFrame: selettore combinazioni P/J per ogni stadio."""
import tkinter as tk
from tkinter import ttk

from ..core.constants import P_OPTS, J_OPTS, ANY
from .tooltip import attach as _tip
from .i18n import tr
from . import context_help
from .stile import SFONDO_J, SFONDO_P

# Descrizioni in parole semplici delle 6 permutazioni P (su S=sinistra,
# C=centro, D=destra) e delle 2 orientazioni J.
_PERM3_DESC = {
    "SCD_U": "filter.option.SCD_U",
    "SDC_U": "filter.option.SDC_U",
    "CSD_U": "filter.option.CSD_U",
    "CDS_U": "filter.option.CDS_U",
    "DSC_U": "filter.option.DSC_U",
    "DCS_U": "filter.option.DCS_U",
}
_J_DESC = {
    "I_3": "filter.option.I_3",
    "R_U": "filter.option.R_U",
}
# Significato di ciascun livello di Kronecker.
_LEVEL_DESC = {
    "P0": "filter.level.P0",
    "P1": "filter.level.P1",
    "P2": "filter.level.P2",
    "J0": "filter.level.J0",
    "J1": "filter.level.J1",
    "J2": "filter.level.J2",
}

class FilterFrame(ttk.LabelFrame):
    """
    Pannello filtro per uno stadio con due sezioni affiancate:

    ┌─ Stadio N ────────────────────────────────────────────────────────────────┐
    │ ┌── Permutazioni P ──────────────────────────────┐ ┌── Permutazioni J ──┐ │
    │ │  Fissa      Seleziona uno o più valori          │ │ ☑ J UNIFORMI      │ │
    │ │  P0 [ANY▼]  ☑SCD ☑SDC ☑CSD ☑CDS ☑DSC ☑DCS    │ │   (J0 = J1 = J2)  │ │
    │ │  P1 [ANY▼]  ☑SCD ☑SDC ☑CSD ☑CDS ☑DSC ☑DCS    │ │ ─────────────────  │ │
    │ │  P2 [ANY▼]  ☑SCD ☑SDC ☑CSD ☑CDS ☑DSC ☑DCS    │ │  J0 [ANY▼] ☑I ☑R  │ │
    │ └───────────────────────────────────────────────┘ │  J1 [ANY▼] ☑I ☑R  │ │
    │                                                    │  J2 [ANY▼] ☑I ☑R  │ │
    │                                                    └───────────────────┘ │
    └────────────────────────────────────────────────────────────────────────────┘
    """

    #: Larghezza di partenza per i testi che vanno a capo. Serve solo a non
    #: far chiedere al pannello la larghezza dell'intera frase prima che
    #: `_adatta_testi` conosca lo spazio reale: dopo il primo `<Configure>`
    #: il valore viene sostituito da quello disponibile (H2).
    LARGHEZZA_INIZIALE = 760

    #: Oltre questa larghezza il testo non si allunga: una riga larga due
    #: metri non si legge, e soprattutto il pannello chiederebbe quella
    #: larghezza, trascinandosi dietro una barra di scorrimento orizzontale
    #: che non serve a nessuno. Il verso che conta è l'altro: restringersi.
    LARGHEZZA_MASSIMA = 1100

    def __init__(self, parent, stage_num, on_change=None, **kw):
        super().__init__(parent,
                         text=f"  {tr('tab.stage', number=stage_num)}  ",
                         padding=10, **kw)
        self.stage_num = stage_num
        self._on_change = on_change   # callback per aggiornamento live
        self._vars = {}               # nome → (StringVar_dropdown, [(opt, BoolVar)])
        self._j_row_widgets = []      # widget J1 e J2 da disabilitare
        self._caselle = {}            # nome → [Checkbutton] (per i test e M01)
        self._combo = {}
        self._inclusi = {}            # nome → (etichetta «n di m inclusi», sfondo)
        # M01: guardia contro la ricorsione quando il pannello riaccende da se'
        # l'ultima casella tolta.
        self._riallineando = False

        # ── Pannello esplicativo (cosa sono questi controlli) ──────────────
        intro = tk.Frame(self, bg="#EFF5FB",
                         highlightbackground="#BcD3EA",
                         highlightthickness=1)
        intro.pack(side="top", fill="x", pady=(0, 8))
        context_help.banner(intro, "A04", getattr(self.winfo_toplevel(), "_open_guide", None)).pack(fill="x")
        self._intro_lbl = tk.Label(
            intro,
            text=tr("filter.intro"),
            font="GiocoHelp", fg="#243b53", bg="#EFF5FB",
            justify="left", anchor="w", wraplength=self.LARGHEZZA_INIZIALE,
        )
        self._intro_lbl.pack(fill="x", padx=10, pady=6)
        # H2/M01: la regola del livello mai vuoto era solo in un tooltip, cioè
        # solo per chi usa il mouse e solo se ci passa sopra. Qui è testo
        # persistente, sempre leggibile, in ogni lingua.
        self._nota_lbl = tk.Label(
            intro, text=f"•  {tr('filter.never_empty.note')}",
            font="GiocoHelp", fg="#1F4E79", bg="#EFF5FB",
            justify="left", anchor="w", wraplength=self.LARGHEZZA_INIZIALE)
        self._nota_lbl.pack(fill="x", padx=10, pady=(0, 6))
        # H2: il testo va a capo sulla larghezza disponibile, non su un
        # numero fisso: a scala 200% o in inglese un wraplength da 1100 px
        # taglierebbe la riga o lascerebbe metà pannello vuoto.
        intro.bind("<Configure>", self._adatta_testi)

        # ── Due sezioni affiancate ─────────────────────────────────────────
        p_frame = ttk.LabelFrame(self,
                                  text=f"  📐  {tr('filter.section.p')}  ",
                                  padding=(10, 6),
                                  style="PSection.TLabelframe")
        p_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))

        j_frame = ttk.LabelFrame(self,
                                  text=f"  🔀  {tr('filter.section.j')}  ",
                                  padding=(10, 6),
                                  style="JSection.TLabelframe")
        j_frame.pack(side="left", fill="y", padx=(10, 0))

        # ── Intestazione colonne P ─────────────────────────────────────────
        hdr = ("Segoe UI", 9, "bold")
        ttk.Label(p_frame, text=tr("filter.fixed"), font=hdr,
                  background=SFONDO_P,
                  width=13, anchor="center").grid(row=0, column=1, padx=6)
        ttk.Label(p_frame, text=tr("filter.or_select"),
                  background=SFONDO_P,
                  font=hdr).grid(row=0, column=2, columnspan=7,
                  padx=4, sticky="w")

        # ── Righe P ────────────────────────────────────────────────────────
        for row, name in enumerate(["P0", "P1", "P2"], 1):
            self._add_field_row(p_frame, row, name, P_OPTS,
                                lbl_fg="#1a5276",
                                chk_style="P.TCheckbutton",
                                is_j_secondary=False)

        # ── Flag J uniformi (in cima alla sezione J) ───────────────────────
        self._j_uniform_var = tk.BooleanVar(value=False)
        if on_change:
            self._j_uniform_var.trace_add("write",
                lambda *_: on_change())

        j_unif_frame = tk.Frame(j_frame, bg="#FFF3E0",
                                highlightbackground="#E65100",
                                highlightthickness=1)
        j_unif_frame.grid(row=0, column=0, columnspan=6,
                           sticky="ew", pady=(0, 8), padx=2)

        self._j_uniform_chk = ttk.Checkbutton(
            j_unif_frame,
            text=f"  ⚡  {tr('filter.uniform_j')}",
            variable=self._j_uniform_var,
            command=self._on_j_uniform_toggle,
            style="JUniform.TCheckbutton",
        )
        self._j_uniform_chk.pack(fill="x", padx=6, pady=5)
        _tip(self._j_uniform_chk, tr("ux4.uniform.reason"))

        ttk.Label(j_unif_frame,
                  text=f"     {tr('filter.uniform_j_note')}",
                  font=("Segoe UI", 9, "italic"),
                  foreground="#BF360C",
                  background="#FFF3E0").pack(anchor="w", padx=6, pady=(0, 4))

        ttk.Separator(j_frame, orient="horizontal").grid(
            row=1, column=0, columnspan=6, sticky="ew", pady=(0, 6))

        # ── Intestazione colonne J ─────────────────────────────────────────
        ttk.Label(j_frame, text=tr("filter.fixed"), font=hdr,
                  background=SFONDO_J,
                  width=10, anchor="center").grid(row=2, column=1, padx=6)
        ttk.Label(j_frame, text=tr("filter.values"),
                  background=SFONDO_J,
                  font=hdr).grid(row=2, column=2, columnspan=3,
                  padx=4, sticky="w")

        # ── Righe J ────────────────────────────────────────────────────────
        for row, name in enumerate(["J0", "J1", "J2"], 3):
            ws = self._add_field_row(j_frame, row, name, J_OPTS,
                                     lbl_fg="#7b4000",
                                     chk_style="J.TCheckbutton",
                                     is_j_secondary=(name in ("J1", "J2")))
            if name in ("J1", "J2"):
                self._j_row_widgets.extend(ws)

    # ─────────────────────────────────────────────────────────────────────────

    def _add_field_row(self, parent, row, name, opts,
                       lbl_fg, chk_style, is_j_secondary):
        """
        Aggiunge una riga label + combo + checkbox.
        Ritorna lista dei widget (per abilitazione/disabilitazione J1/J2).
        """
        widgets = []
        sfondo = SFONDO_P if name.startswith("P") else SFONDO_J

        lbl = ttk.Label(parent, text=name,
                        font=("Consolas", 11, "bold"), background=sfondo,
                        foreground=lbl_fg, width=4, anchor="e")
        lbl.grid(row=row, column=0, sticky="e", padx=(4, 2), pady=5)
        widgets.append(lbl)
        if name in _LEVEL_DESC:
            # M01: la regola del livello mai vuoto si legge dove si legge il
            # significato del livello, senza aggiungere widget al pannello.
            _tip(lbl, tr(_LEVEL_DESC[name]) + "\n\n"
                 + tr("filter.never_empty", option=opts[0]))

        dvar = tk.StringVar(value=ANY)
        if self._on_change:
            dvar.trace_add("write", lambda *_: self._on_change())
        combo = ttk.Combobox(parent, textvariable=dvar,
                             values=[ANY] + opts, width=11,
                             state="readonly",
                             font=("Consolas", 10))
        combo.grid(row=row, column=1, padx=(2, 10), pady=5)
        widgets.append(combo)
        _tip(combo, tr("filter.combo.tooltip", name=name))

        bvars = []
        caselle = []
        for k, opt in enumerate(opts):
            bv = tk.BooleanVar(value=True)
            # M01: la traccia c'e' sempre, anche senza `on_change`, perche' non
            # serve solo a notificare: e' dove il pannello si riallinea.
            bv.trace_add("write",
                         lambda *_, n=name: self._dopo_cambio_casella(n))
            chk = ttk.Checkbutton(parent, text=opt,
                                  variable=bv,
                                  style=chk_style)
            chk.grid(row=row, column=2 + k, padx=4, pady=5, sticky="w")
            bvars.append((opt, bv))
            caselle.append(chk)
            widgets.append(chk)
            _desc = _PERM3_DESC.get(opt) or _J_DESC.get(opt)
            if _desc:
                _tip(chk, tr("filter.option.tooltip", option=opt,
                             description=tr(_desc)))

        self._vars[name] = (dvar, bvars)
        self._caselle[name] = caselle
        self._combo[name] = combo
        # Lo stato detto a parole: non dipende dal segno nella casella.
        inclusi = ttk.Label(parent, font=("Segoe UI", 9), background=sfondo,
                            foreground=lbl_fg)
        inclusi.grid(row=row, column=2 + len(opts), padx=(8, 4), sticky="w")
        self._inclusi[name] = inclusi
        self._scrivi_inclusi(name)
        dvar.trace_add("write", lambda *_: self._aggiorna_disponibilita())
        return widgets

    def _scrivi_inclusi(self, name):
        """«n di m inclusi», tenendo conto del valore fisso e di J uniformi."""
        fisso, caselle = self._vars[name]
        uniformi = getattr(self, "_j_uniform_var", None)
        if name in ("J1", "J2") and uniformi is not None and uniformi.get():
            testo = tr("filter.included.uniform")
        elif fisso.get() != ANY:
            testo = tr("filter.included.fixed", value=fisso.get())
        else:
            testo = tr("filter.included", count=sum(bv.get() for _, bv in caselle),
                       total=len(caselle))
        self._inclusi[name].configure(text=testo)

    def _aggiorna_disponibilita(self):
        uniform = self._j_uniform_var.get()
        for name, (fixed, _) in self._vars.items():
            locked = uniform and name in ("J1", "J2")
            self._combo[name].configure(state="disabled" if locked else "readonly")
            for checkbox in self._caselle[name]:
                checkbox.state(["disabled" if locked or fixed.get() != ANY else "!disabled"])
                option = checkbox.cget("text")
                desc = _PERM3_DESC.get(option) or _J_DESC.get(option)
                checkbox._tooltip.set_text(tr("ux4.uniform.reason") if locked else
                    tr("ux4.fixed.reason") if fixed.get() != ANY else
                    tr("filter.option.tooltip", option=option, description=tr(desc)))
            _tip(self._combo[name], tr("ux4.uniform.reason") if locked else
                 tr("filter.combo.tooltip", name=name))
            self._scrivi_inclusi(name)
        fixed_names = [name for name, (fixed, _) in self._vars.items() if fixed.get() != ANY]
        self._nota_lbl.configure(text=tr("filter.never_empty.note") +
                                 ("\n" + tr("ux4.fixed.reason") if fixed_names else ""))

    # ─────────────────────────────────────────────────────────────────────────

    def _adatta_testi(self, evento=None):
        """Manda a capo i testi del pannello sulla larghezza che c'è davvero."""
        larghezza = (evento.width if evento is not None
                     else self.winfo_width()) - 24
        larghezza = min(larghezza, self.LARGHEZZA_MASSIMA)
        if larghezza < 120:
            return
        for etichetta in (self._intro_lbl, self._nota_lbl):
            if etichetta.cget("wraplength") != larghezza:
                etichetta.configure(wraplength=larghezza)

    # ─────────────────────────────────────────────────────────────────────────

    def _dopo_cambio_casella(self, name):
        """M01 — un livello non resta mai senza valori, e si vede.

        `get_filter` ha sempre sostituito la prima opzione quando nessuna
        casella era accesa: il filtro prodotto era quello dell'identita'
        (`SCD_U` per P, `I_3` per J) mentre il pannello mostrava sei caselle
        spente. Il risultato era corretto e inspiegabile.

        La semantica non cambia — il filtro prodotto resta esattamente lo
        stesso — ma la sostituzione smette di essere invisibile: togliendo
        l'ultimo valore, la prima opzione si riaccende sotto gli occhi di chi
        guarda. Il fallback difensivo in `get_filter` resta al suo posto per
        chi costruisce un pannello a mano.
        """
        _, caselle = self._vars[name]
        if not self._riallineando and not any(bv.get() for _, bv in caselle):
            self._riallineando = True
            try:
                caselle[0][1].set(True)
            finally:
                self._riallineando = False
        if self._riallineando:
            return                    # la notifica la manda la chiamata esterna
        self._scrivi_inclusi(name)
        if self._on_change:
            self._on_change()

    # ─────────────────────────────────────────────────────────────────────────

    def _on_j_uniform_toggle(self):
        """Abilita/disabilita i controlli J1 e J2 in base al flag."""
        state = "disabled" if self._j_uniform_var.get() else "normal"
        for w in self._j_row_widgets:
            try:
                w.configure(state=state)
            except tk.TclError:
                pass
        self._aggiorna_disponibilita()
        if self._on_change:
            self._on_change()

    # ─────────────────────────────────────────────────────────────────────────

    def get_filter(self):
        """
        Ritorna un dict con chiavi:
            p0, p1, p2  → valore fisso, ANY, o lista
            j0, j1, j2  → valore fisso, ANY, o lista
            j_uniform   → bool

        Quando j_uniform=True, i valori j2 e j3 nel dict vengono
        ignorati dal generatore, che usa solo j1 come valore comune.
        """
        result = {}
        for name, (dvar, bvars) in self._vars.items():
            dval = dvar.get()
            if dval != ANY:
                result[name.lower()] = dval
            else:
                selected = [opt for opt, bv in bvars if bv.get()]
                opts = P_OPTS if name.startswith("P") else J_OPTS
                if len(selected) == len(opts):
                    result[name.lower()] = ANY
                elif len(selected) == 1:
                    result[name.lower()] = selected[0]
                elif len(selected) == 0:
                    # M01: dal pannello questo caso non arriva piu' — togliendo
                    # l'ultimo valore la prima opzione si riaccende, e si vede.
                    # La riga resta perche' il filtro deve restare definito
                    # anche per chi costruisce un pannello a mano: la semantica
                    # e' quella di sempre, l'identita'.
                    result[name.lower()] = opts[0]   # fallback
                else:
                    result[name.lower()] = selected
        result['j_uniform'] = self._j_uniform_var.get()
        return result

    def reset(self):
        """Azzera tutti i controlli incluso il flag J uniformi."""
        for name, (dvar, bvars) in self._vars.items():
            dvar.set(ANY)
            for _, bv in bvars:
                bv.set(True)
        self._j_uniform_var.set(False)
        self._on_j_uniform_toggle()

    def set_preset_gioco_reale(self):
        """
        Preset Gioco Reale:
          P2 = libero  (6 scelte — la raccolta fisica agisce al livello
                        dei blocchi: è il fattore piu' significativo)
          P1 = SCD_U   (identità)
          P2 = SCD_U   (identità)
          J  = uniformi (J0 = J1 = J2, 2 scelte: rovesciamento del mazzo)
        → 1 × 1 × 6 × 2 = 12 combinazioni per stadio → 12³ = 1728 totali

        Nota: liberare P0 o P1 al posto di P2 genera lo stesso INSIEME di
        216 tabelloni (la distribuzione MSC fa ruotare i livelli), ma la
        corrispondenza fra singola scelta di raccolta e tabellone è
        quella del gioco fisico solo con P2 (verificata contro la tavola
        delle disposizioni semplici del libro: vedi core/gioco_reale.py).
        """
        # Reset completo
        for name, (dvar, bvars) in self._vars.items():
            dvar.set(ANY)
            for _, bv in bvars:
                bv.set(True)
        # Fissa P0 e P1 (la raccolta reale è P2)
        self._vars['P0'][0].set('SCD_U')
        self._vars['P1'][0].set('SCD_U')
        # Attiva J uniformi
        self._j_uniform_var.set(True)
        self._on_j_uniform_toggle()

    def set_j_uniform(self, val: bool):
        """Imposta il flag J uniformi e aggiorna i widget."""
        self._j_uniform_var.set(val)
        self._on_j_uniform_toggle()


# ─────────────────────────────────────────────────────────────────────────────
# GUI — APPLICAZIONE PRINCIPALE
# ─────────────────────────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────────────────────────
# RICERCA ALGEBRICA DI TUTTE LE DECOMPOSIZIONI  T⁻¹ = A2∘MSC∘A1∘MSC∘A0∘MSC
# ─────────────────────────────────────────────────────────────────────────────
