"""
Tab "🎩 Simulatore"

Simula il trucco delle 27 carte esattamente come si esegue col mazzo vero:

  1. l'utente sceglie la posizione della carta del pubblico e la posizione
     finale desiderata;
  2. il sistema calcola ISTANTANEAMENTE (forma chiusa, nessuna ricerca) i
     tre mescolamenti: al passo i la carta sta in una colonna nota c_i e
     serve un mescolamento M con M(c_i) = cifra ternaria del bersaglio;
  3. le istruzioni distinguono sempre MESCOLAMENTO (sigla funzionale,
     riga del tabellone) e IMPILAMENTO (gesto fisico, inversa);
  4. la visualizzazione mostra le 7 fotografie fisiche del mazzo
     (iniziale, colonne/raccolta per ciascuna fase);
  5. la pratica interattiva mostra la carta e chiede i gesti del mago: dove va
     il suo mazzetto e in quale ordine si raccoglie, contando gli errori.

Convenzione: posizione 0 = carta al DORSO del mazzo tenuto a faccia in giù.
"""
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from types import MappingProxyType

from ..core import gioco_reale as gr
from .i18n import tr
from . import guidance
from .scorrimento import area_di
from .stile import CARTA_SCELTA, RISULTATO, SEGNO_CARTA, TESTO, TESTO_TENUE
from .tooltip import attach
from .spettatore_tab import SpettatoreFrame
from .pratica_reale import PraticaRealeMixin

# ─── Costanti ─────────────────────────────────────────────────────────────────

_SIGLA_DESC = {
    code: f"simulator.shuffle_desc.{code}" for code in gr.SIGLE
}


def _column_name(index):
    return tr(("simulator.column.left", "simulator.column.center",
               "simulator.column.right")[index])


def _gesto(imp):
    """Descrizione del gesto fisico per la sigla di impilamento data."""
    names = {"S": _column_name(0), "C": _column_name(1),
             "D": _column_name(2)}
    return tr("simulator.gesture", first=names[imp[0]],
              second=names[imp[1]], third=names[imp[2]])


#: Dove va un mazzetto nel mazzo raccolto, dal dorso al fondo.
_POSTI = ("simulator.place.back", "simulator.place.middle",
          "simulator.place.bottom")

_C_NORMAL  = "#D6EDD6"
_C_TARGET  = CARTA_SCELTA
_C_HIDDEN  = "#F0F0F0"


def _cella(valore, carta):
    """Testo e sfondo di una carta: quella scelta ha anche un segno."""
    scelta = valore == carta
    return dict(text=f"{SEGNO_CARTA if scelta else ''}C{valore:02d}",
                bg=_C_TARGET if scelta else _C_NORMAL, fg=TESTO)


@dataclass(frozen=True)
class SessionePratica:
    """Gli input congelati di una sessione, insieme al piano che ne discende.

    B04: prima la sessione ricalcolava carta e bersaglio leggendo i campi della
    finestra, che l'utente puo' modificare in qualsiasi momento. Bastava
    cambiare il numero della carta e premere «ricomincia» per riusare il piano
    di 0->13 con la carta 1, che quel piano porta in 12; e il riepilogo finale
    giudicava la pratica su un bersaglio diverso da quello con cui era stata
    calcolata.

    Da qui in avanti carta, bersaglio e piano sono un blocco unico, deciso nel
    momento in cui si preme «trova la sequenza». **I campi della finestra non
    agiscono retroattivamente**: la sessione in corso continua con i propri
    input, e i nuovi valori entrano in gioco alla sequenza successiva. E' il
    comportamento gia' suggerito dalla UI, dove «ricomincia» ripete la stessa
    pratica e non ne crea una diversa.
    """

    carta: int
    bersaglio: int
    piano: MappingProxyType           # sola lettura: il piano non si modifica

    @classmethod
    def calcola(cls, carta, bersaglio):
        """Risolve il trucco e congela il risultato insieme ai suoi input."""
        return cls(carta=int(carta), bersaglio=int(bersaglio),
                   piano=MappingProxyType(dict(gr.risolvi_trucco(int(carta),
                                                                 int(bersaglio)))))

    @classmethod
    def da_disposizione(cls, numero, carta):
        """Piano fissato da una riga della Tavola (I3, D-I3-7).

        Il piano e' la disposizione #numero, non una soluzione di
        `risolvi_trucco`: la carta e' libera, il bersaglio e' T[carta]. Il
        piano ha le stesse chiavi di quello del trucco, piu'
        `disposizione_fissata`.
        """
        carta = int(carta)
        if not 0 <= carta <= 26:
            raise ValueError("carta fuori da 0..26")
        riga = gr.riga_tavola(int(numero))
        _, fasi = gr.esegui_partita(riga["mescolamenti"])
        colonne = tuple(next(g for g in range(3) if carta in f["cols"][g])
                        for f in fasi if f["tipo"] == "colonne")
        piano = {"mescolamenti": tuple(riga["mescolamenti"]),
                 "impilamenti": tuple(riga["impilamenti"]),
                 "colonne": colonne, "numero": riga["numero"],
                 "T": list(riga["T"]), "disposizione_fissata": True}
        return cls(carta=carta, bersaglio=riga["T"][carta],
                   piano=MappingProxyType(piano))


class SimulatorFrame(PraticaRealeMixin, ttk.Frame):

    #: Valutazione: due risposte per ciascuna delle tre fasi.
    RISPOSTE_VALUTAZIONE = 6
    _p_scelti = ()               # impilamenti scelti finora, giusti o sbagliati
    _p_vista_id = None           # scorrimento richiesto e non ancora eseguito

    def __init__(self, parent, on_new_T=None, on_mostra_nella_tavola=None, **kw):
        super().__init__(parent, **kw)
        self._on_new_T = on_new_T    # callback(list[int]) per app/gobbo
        self._on_mostra_nella_tavola = on_mostra_nella_tavola   # I2d
        self._disposizione_fissa = None     # I3e: piano fissato dalla Tavola
        self._sessione = None        # SessionePratica congelata (B04)
        self._phases = []

        # stato pratica
        self._pstate   = "idle"      # idle | col_q | order_q | done
        self._pstep    = 0
        self._p_errors = 0
        self._p_err_log = []
        self._p_deck   = None        # mazzo fisico corrente (lista 27)
        self._p_cols   = None        # colonne correnti (dopo distribuzione)
        self._p_card   = 0

        self._build_ui()
        guidance.install(self, "simulator")
        guidance.fields(self, {"_target_spin": ("simulator", "simulator.final_position"),
                              "_phase_scale": ("simulator", "simulator.photo"),
                              "_p_recupero_cb": "ux4.recovery.choice"})
        for button in self._p_risposte_btn:
            attach(button, tr("ux4.column.practice"))
        self._notebook.bind("<<NotebookTabChanged>>", self._su_scheda, add="+")
        self.bind("<Destroy>", self._p_annulla_vista, add="+")

    # ─── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        hdr = ttk.Frame(self, padding=(10, 8, 10, 4))
        hdr.grid(row=0, column=0, sticky="ew")
        ttk.Label(hdr,
                  text=f"🎩  {tr('simulator.title')}",
                  font=("Segoe UI", 13, "bold"),
                  foreground="#1a3a5c").pack(side="left")
        # I2d: dalla sequenza calcolata alla riga della Tavola (solo andata)
        self._btn_tavola = ttk.Button(hdr, text=tr("nav.show_in_table"),
                                      state="disabled",
                                      command=self._mostra_nella_tavola)
        self._btn_tavola.pack(side="right")
        # I3e: piano fissato da una riga della Tavola (carta libera, bersaglio T[carta])
        self._fissa_btn_togli = ttk.Button(hdr, text=tr("simulator.fixed.clear"),
                                           command=self.togli_disposizione_fissa)
        self._fissa_lbl = ttk.Label(hdr, text="", foreground="#8a4b00")

        ctrl = ttk.LabelFrame(
            self, text=f" {tr('simulator.settings')} ", padding=(10, 6))
        ctrl.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 6))
        ctrl.columnconfigure(7, weight=1)

        ttk.Label(ctrl, text=tr("simulator.chosen_card"),
                  font=("Segoe UI", 10)).grid(row=0, column=0, sticky="w")
        self._card_var = tk.IntVar(value=0)
        ttk.Spinbox(ctrl, from_=0, to=26, textvariable=self._card_var,
                    width=4).grid(row=0, column=1, padx=6)

        ttk.Label(ctrl, text=tr("simulator.final_position"),
                  font=("Segoe UI", 10)).grid(row=0, column=2, padx=(20, 4), sticky="w")
        self._target_var = tk.IntVar(value=13)
        self._target_spin = ttk.Spinbox(ctrl, from_=0, to=26,
                                        textvariable=self._target_var, width=4)
        self._target_spin.grid(row=0, column=3, padx=6)

        self._go_btn = ttk.Button(
            ctrl, text=f"▶  {tr('simulator.calculate_sequence')}",
                                  command=self._find_sequence)
        self._go_btn.grid(row=0, column=4, padx=12)

        self._status_lbl = ttk.Label(ctrl, text="",
                                     font=("Segoe UI", 9, "italic"),
                                     foreground="#555")
        self._status_lbl.grid(row=1, column=0, columnspan=8, sticky="w",
                              pady=(4, 0))
        self._posizioni_lbl = ttk.Label(ctrl, text=tr("ux3.positions"),
                                        wraplength=1050)
        self._posizioni_lbl.grid(row=2, column=0, columnspan=8, sticky="w",
                                 pady=(2, 0))

        nb = ttk.Notebook(self)
        nb.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 8))
        self._istr_tab     = ttk.Frame(nb)
        self._deck_tab     = ttk.Frame(nb)
        self._practice_tab = ttk.Frame(nb)
        nb.add(self._istr_tab,
               text=f"  📋 {tr('simulator.tab.instructions')}  ")
        nb.add(self._deck_tab, text=f"  🃏 {tr('simulator.tab.deck')}  ")
        nb.add(self._practice_tab,
               text=f"  🎯 {tr('simulator.tab.practice')}  ")
        # I4: vista distinta, a carta ignota (non una modalita' della Pratica)
        self._spettatore = SpettatoreFrame(nb)
        nb.add(self._spettatore, text=f"  👁 {tr('spectator.tab')}  ")
        self._notebook = nb

        self._build_istr_tab()
        self._build_deck_tab()
        self._build_practice_tab()

    def _build_istr_tab(self):
        fr = self._istr_tab
        fr.columnconfigure(0, weight=1)
        fr.rowconfigure(0, weight=1)
        txt = tk.Text(fr, font=("Segoe UI", 10), wrap="word",
                      padx=14, pady=10, state="disabled",
                      background="#FDFDF6", relief="flat")
        vsb = ttk.Scrollbar(fr, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=vsb.set)
        txt.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        for tag, cfg in {
            "title":  dict(font=("Segoe UI", 13, "bold"), foreground="#1a3a5c"),
            "step":   dict(font=("Segoe UI", 11, "bold"), foreground="#7b4000"),
            "action": dict(font=("Segoe UI", 10)),
            "pile":   dict(font=("Segoe UI", 11, "bold"), foreground="#006400"),
            "mesc":   dict(font=("Segoe UI", 10, "bold"), foreground="#00427e"),
            "note":   dict(font=("Segoe UI", 9, "italic"), foreground="#666"),
            "result": dict(font=("Segoe UI", 11, "bold"), foreground=RISULTATO),
        }.items():
            txt.tag_configure(tag, **cfg)
        self._istr_txt = txt
        self._write_placeholder_istr()

    def _build_deck_tab(self):
        fr = self._deck_tab
        fr.columnconfigure(0, weight=1)
        fr.rowconfigure(2, weight=1)

        bar = ttk.Frame(fr, padding=(10, 8))
        bar.grid(row=0, column=0, sticky="ew")
        ttk.Label(bar, text=tr("simulator.photo"),
                  font=("Segoe UI", 10, "bold")
                  ).pack(side="left")
        self._phase_var = tk.IntVar(value=0)
        self._phase_scale = ttk.Scale(bar, from_=0, to=6, orient="horizontal",
                                      variable=self._phase_var, length=280,
                                      command=self._on_phase_change)
        self._phase_scale.pack(side="left", padx=10)
        self._phase_lbl = ttk.Label(bar, text="—",
                                    font=("Segoe UI", 10, "bold"),
                                    foreground="#1a3a5c")
        self._phase_lbl.pack(side="left", padx=6)

        grid_fr = ttk.Frame(fr, padding=(10, 4))
        grid_fr.grid(row=1, column=0)
        self._deck_labels = []
        self._deck_col_hdrs = []
        for col in range(3):
            col_f = ttk.Frame(grid_fr)
            col_f.grid(row=0, column=col, padx=16)
            h = ttk.Label(col_f, text="", font=("Segoe UI", 9, "bold"),
                          foreground="#1a3a5c")
            h.grid(row=0, column=0, pady=(0, 3))
            self._deck_col_hdrs.append(h)
            labels = []
            for row in range(9):
                lbl = tk.Label(col_f, text="---",
                               font=("Courier New", 9, "bold"),
                               width=4, relief="solid", borderwidth=1,
                               bg=_C_HIDDEN, padx=2, pady=2)
                lbl.grid(row=row + 1, column=0, padx=1, pady=1)
                labels.append(lbl)
            self._deck_labels.append(labels)

        self._deck_log = tk.Text(fr, height=4, font=("Segoe UI", 9),
                                 state="disabled", wrap="word",
                                 background="#F8F8F8", relief="flat",
                                 padx=8, pady=4)
        self._deck_log.grid(row=2, column=0, sticky="nsew", padx=10, pady=(4, 8))

    def _build_practice_tab(self):
        fr = self._practice_tab
        fr.columnconfigure(0, weight=1)
        fr.columnconfigure(1, weight=1)
        fr.rowconfigure(2, weight=1)

        phdr = ttk.Frame(fr, padding=(10, 6, 10, 4))
        phdr.grid(row=0, column=0, columnspan=2, sticky="ew")
        phdr.columnconfigure(1, weight=1)
        self._pstep_lbl = ttk.Label(
            phdr, text=tr("simulator.practice.first_calculate"),
            font=("Segoe UI", 11, "bold"), foreground="#1a3a5c")
        self._pstep_lbl.grid(row=0, column=0, sticky="w")

        err_row = ttk.Frame(phdr)
        err_row.grid(row=0, column=2, sticky="e")
        ttk.Label(err_row, text=tr("simulator.practice.errors"),
                  font=("Segoe UI", 10, "bold")).pack(side="left")
        self._p_err_count_lbl = ttk.Label(
            err_row, text="—", width=3,
            font=("Segoe UI", 12, "bold"), foreground="#cc0000")
        self._p_err_count_lbl.pack(side="left", padx=(4, 12))
        self._p_reset_btn = ttk.Button(
            err_row, text=f"↺  {tr('simulator.practice.restart')}",
            command=self._practice_reset, state="disabled")
        self._p_reset_btn.pack(side="left")

        deck_fr = ttk.LabelFrame(
            fr, text=f" {tr('simulator.practice.table_columns')} ",
            padding=(6, 4))
        self._p_deck_fr = deck_fr
        deck_fr.grid(row=1, column=0, padx=10, pady=4, sticky="nw")
        self._p_deck_col_labels = []
        for col in range(3):
            col_f = ttk.Frame(deck_fr)
            col_f.grid(row=0, column=col, padx=14)
            nome = tr("simulator.deck.column_header",
                      column=_column_name(col), code="SCD"[col])
            ttk.Label(col_f, text=nome, font=("Segoe UI", 9, "bold"),
                      foreground="#1a3a5c").grid(row=0, column=0, pady=(0, 3))
            col_labels = []
            for row in range(9):
                lbl = tk.Label(col_f, text="---",
                               font=("Courier New", 9, "bold"),
                               width=4, relief="solid", borderwidth=1,
                               bg=_C_HIDDEN, padx=2, pady=2)
                lbl.grid(row=row + 1, column=0, padx=1, pady=1)
                col_labels.append(lbl)
            self._p_deck_col_labels.append(col_labels)

        self._p_action_fr = ttk.LabelFrame(
            fr, text=f" {tr('simulator.practice.action_required')} ",
                                           padding=(12, 8))
        self._p_action_fr.grid(row=1, column=1, padx=10, pady=4, sticky="new")
        self._p_action_fr.columnconfigure(0, weight=1)

        self._p_question_lbl = ttk.Label(
            self._p_action_fr, text="",
            font=("Segoe UI", 10), wraplength=420, justify="left")
        self._p_question_lbl.grid(row=0, column=0, sticky="w", pady=(0, 8))

        self._p_col_btn_frame = ttk.Frame(self._p_action_fr)
        self._p_col_btn_frame.grid(row=1, column=0, sticky="w")
        # Tre risposte: i posti del mazzetto in Valutazione, le colonne in
        # Conseguenze reali. Il testo lo scrive `_p_set_state`.
        self._p_risposte_btn = []
        for i in range(3):
            pulsante = ttk.Button(self._p_col_btn_frame, text=_column_name(i),
                                  command=lambda c=i: self._practice_answer(c))
            pulsante.grid(row=0, column=i, padx=6)
            self._p_risposte_btn.append(pulsante)

        self._p_col_feedback = ttk.Label(self._p_action_fr, text="",
                                         font=("Segoe UI", 10))
        self._p_col_feedback.configure(wraplength=420)
        self._p_col_feedback.grid(row=2, column=0, sticky="w", pady=(6, 0))

        self._p_order_frame = ttk.Frame(self._p_action_fr)
        self._p_order_frame.grid(row=3, column=0, sticky="w", pady=(10, 0))
        ttk.Label(self._p_order_frame,
                  text=tr("simulator.practice.stacking"),
                  font=("Segoe UI", 10)).grid(row=0, column=0, sticky="w")
        self._p_order_var = tk.StringVar(value="")     # nessuna scelta iniziale
        order_cb = ttk.Combobox(
            self._p_order_frame, textvariable=self._p_order_var,
            values=list(gr.SIGLE), width=8, state="readonly")
        order_cb.grid(row=0, column=1, padx=8)
        self._p_order_desc_lbl = ttk.Label(
            self._p_order_frame, text=tr("simulator.practice.choose_stacking"),
            font=("Segoe UI", 9, "italic"), foreground=TESTO_TENUE)
        self._p_order_desc_lbl.configure(wraplength=260)
        self._p_order_desc_lbl.grid(row=1, column=0, columnspan=2, sticky="w", padx=4)
        ttk.Label(self._p_action_fr, text=tr("ux3.stacking"), wraplength=420).grid(
            row=6, column=0, sticky="w", pady=3)
        self._p_order_cb = order_cb

        self._p_confirm_btn = ttk.Button(
            self._p_action_fr,
            text=f"✔  {tr('simulator.practice.confirm_stacking')}",
            command=self._practice_confirm_order)
        self._p_confirm_btn.grid(row=5, column=0, sticky="w", pady=(10, 0))
        self._p_order_var.trace_add("write", self._p_on_order_select)
        self._p_latest_feedback = ttk.Label(self._p_action_fr, text="", wraplength=420,
                                             foreground="#1a3a5c")
        self._p_latest_feedback.grid(row=7, column=0, sticky="w", pady=3)

        log_fr = ttk.Frame(fr)
        log_fr.grid(row=2, column=1, sticky="nsew", padx=10, pady=(4, 8))
        log_fr.columnconfigure(0, weight=1)
        log_fr.rowconfigure(0, weight=1)
        self._p_log = tk.Text(log_fr, font=("Segoe UI", 9), state="disabled",
                              wrap="word", height=5, width=36, background="#F8F8F8",
                              relief="flat", padx=8, pady=4)
        vsb = ttk.Scrollbar(log_fr, orient="vertical",
                            command=self._p_log.yview)
        self._p_log.configure(yscrollcommand=vsb.set)
        self._p_log.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        for tag, cfg in {
            "ok":    dict(foreground="#006400", font=("Segoe UI", 9, "bold")),
            "err":   dict(foreground="#cc0000", font=("Segoe UI", 9, "bold")),
            "info":  dict(foreground="#444444"),
            "title": dict(foreground="#1a3a5c", font=("Segoe UI", 10, "bold")),
            "sum":   dict(foreground="#006400", font=("Segoe UI", 10, "bold")),
        }.items():
            self._p_log.tag_configure(tag, **cfg)

        self._costruisci_pratica_reale(fr, phdr)      # I3: modalità opt-in
        self._p_set_state("idle")

    # ─── Calcolo della sequenza (forma chiusa, istantaneo) ────────────────────

    def _find_sequence(self):
        """Unico punto in cui i campi della finestra vengono letti (B04).

        Da qui in poi tutto — istruzioni, fotografie del mazzo, pratica,
        riepilogo — lavora sulla sessione congelata.
        """
        try:
            carta = self._card_var.get()
            fissa = getattr(self, "_disposizione_fissa", None)
            if fissa is None:
                sessione = SessionePratica.calcola(carta, self._target_var.get())
            else:           # I3e: piano fisso, bersaglio derivato (non letto)
                sessione = SessionePratica.da_disposizione(fissa, carta)
                self._target_var.set(sessione.bersaglio)
        except (ValueError, tk.TclError):
            # campo vuoto, testo non numerico o fuori da 0..26
            self._status_lbl.configure(
                text=f"✗  {tr('simulator.validation.positions')}")
            return
        self._sessione = sessione
        plan = sessione.piano
        self._status_lbl.configure(
            text="✓  " + tr("simulator.status.sequence",
                            shuffles=" ".join(plan["mescolamenti"]),
                            number=plan["numero"]))
        self._btn_tavola.configure(text=tr("nav.simulator_show",
                                           number=plan["numero"]))
        self._btn_tavola.state(["!disabled"] if self._on_mostra_nella_tavola
                               else ["disabled"])
        self._build_istruzioni(sessione)
        self._build_deck_phases(sessione)
        self._init_practice(sessione)
        if self._on_new_T is not None:
            self._on_new_T(list(plan["T"]))

    # ─── I3e: disposizione fissata dalla Tavola ───────────────────────────────

    def imposta_disposizione_fissa(self, numero):
        """Da qui in avanti il piano e' la riga #numero (finche' non la si toglie)."""
        self._disposizione_fissa = int(numero)
        self._fissa_lbl.configure(text=tr("simulator.fixed.active",
                                          number=self._disposizione_fissa))
        self._fissa_btn_togli.pack(side="right", padx=(0, 6))
        self._fissa_lbl.pack(side="right", padx=8)
        self._target_spin.state(["disabled"])

    def togli_disposizione_fissa(self):
        self._disposizione_fissa = None
        self._fissa_lbl.pack_forget()
        self._fissa_btn_togli.pack_forget()
        self._target_spin.state(["!disabled"])

    def _mostra_nella_tavola(self):
        if self._sessione is not None and self._on_mostra_nella_tavola:
            self._on_mostra_nella_tavola(self._sessione.piano["numero"])

    # ─── Tab Istruzioni ────────────────────────────────────────────────────────

    def _build_istruzioni(self, sessione):
        """Istruzioni della sessione: carta e bersaglio sono i suoi, non quelli
        che i campi mostrano adesso (B04)."""
        card   = sessione.carta
        target = sessione.bersaglio
        plan   = sessione.piano
        txt = self._istr_txt
        txt.configure(state="normal")
        txt.delete("1.0", "end")
        ins = lambda t, tag="action": txt.insert("end", t, tag)

        ins(f"✨  {tr('simulator.instructions.title')}\n\n", "title")
        ins(tr("simulator.instructions.positions", card=card, target=target)
            + "\n", "action")
        ins(tr("simulator.instructions.arrangement", number=plan["numero"],
               shuffles=" ".join(plan["mescolamenti"]),
               stackings=" ".join(plan["impilamenti"])) + "\n\n", "mesc")
        ins("─" * 70 + "\n\n", "note")

        ins(tr("simulator.instructions.preparation_title") + "\n", "step")
        ins(tr("simulator.instructions.preparation", card=card) + "\n\n",
            "action")

        for i, (mesc, imp, col) in enumerate(zip(plan["mescolamenti"],
                                                 plan["impilamenti"],
                                                 plan["colonne"]), start=1):
            nome_col = _column_name(col)
            ins("\n" + tr("simulator.instructions.phase_title", phase=i)
                + "\n", "step")
            ins(tr("simulator.instructions.deal") + "\n", "action")
            ins(tr("simulator.instructions.chosen_column",
                   column=nome_col) + "\n", "note")
            ins(tr("simulator.instructions.perform_shuffle", shuffle=mesc,
                   description=tr(_SIGLA_DESC[mesc])) + "\n", "action")
            ins(tr("simulator.instructions.gesture",
                   gesture=_gesto(imp)) + "\n", "pile")
            if mesc != imp:
                ins(tr("simulator.instructions.seldon_warning",
                       stacking=imp, shuffle=mesc) + "\n", "note")
            ins(tr("simulator.instructions.pick_up") + "\n", "action")

        ins("\n" + "─" * 70 + "\n\n", "note")
        ins(tr("simulator.instructions.result_title") + "\n", "step")
        ins(tr("simulator.instructions.result", target=target,
               number=target + 1) + "\n\n", "result")
        ins(tr("simulator.instructions.board_note", t0=plan["T"][0],
               t13=plan["T"][13], t26=plan["T"][26]) + "\n", "note")
        txt.configure(state="disabled")

    # ─── Tab Mazzo: 7 fotografie fisiche ──────────────────────────────────────

    def _build_deck_phases(self, sessione):
        card = sessione.carta
        plan = sessione.piano
        _, fasi = gr.esegui_partita(plan["mescolamenti"])
        phases = []
        for f in fasi:
            if f["tipo"] == "iniziale":
                phases.append(("deck", f["deck"],
                               tr("simulator.phase.initial_deck")))
            elif f["tipo"] == "colonne":
                phases.append(("cols", f["cols"], tr(
                    "simulator.phase.columns", phase=f["fase"])))
            else:
                key = ("simulator.phase.after_shuffle_reversed"
                       if f.get("rovesciato")
                       else "simulator.phase.after_shuffle")
                phases.append(("deck", f["deck"], tr(
                    key, phase=f["fase"], shuffle=f["sigla"],
                    stacking=f["impilamento"])))
        self._phases = phases
        self._target_card = card
        self._phase_scale.configure(to=len(phases) - 1)
        self._phase_var.set(0)
        self._render_phase(0)

    def _on_phase_change(self, val):
        try:
            self._render_phase(int(float(val)))
        except (ValueError, tk.TclError):
            pass

    def _render_phase(self, idx):
        if not self._phases or idx >= len(self._phases):
            return
        kind, data, label = self._phases[idx]
        card = self._target_card
        self._phase_lbl.configure(text=label)

        pos_txt = ""
        if kind == "deck":
            hdrs = tuple(tr("simulator.deck.position_header", start=start,
                            end=start + 8) for start in (0, 9, 18))
            for col in range(3):
                self._deck_col_hdrs[col].configure(text=hdrs[col])
                for row in range(9):
                    val = data[col * 9 + row]
                    self._deck_labels[col][row].configure(
                        **_cella(val, card))
            p = data.index(card)
            pos_txt = tr("simulator.deck.card_position", card=card,
                         position=p, reading_column=p // 9 + 1)
        else:
            hdrs = tuple(tr("simulator.deck.column_header",
                            column=_column_name(col), code="SCD"[col])
                         for col in range(3))
            for col in range(3):
                self._deck_col_hdrs[col].configure(text=hdrs[col])
                for row in range(9):
                    val = data[col][row]
                    self._deck_labels[col][row].configure(**_cella(val, card))
            for g in range(3):
                if card in data[g]:
                    pos_txt = tr(
                        "simulator.deck.card_column", card=card,
                        column=_column_name(g), number=data[g].index(card) + 1)
        log = self._deck_log
        log.configure(state="normal")
        log.delete("1.0", "end")
        log.insert("end", f"{label}\n{pos_txt}\n")
        log.configure(state="disabled")

    # ─── Pratica interattiva ──────────────────────────────────────────────────

    def _su_scheda(self, _evento=None):
        """Nella Pratica lo spazio va all'esercizio (UX-04)."""
        pratica = self._notebook.select() == str(self._practice_tab)
        (self._posizioni_lbl.grid_remove if pratica
         else self._posizioni_lbl.grid)()
        if pratica:
            self._p_chiedi_vista()

    def _p_chiedi_vista(self):
        """Porta l'esercizio a video quando la disposizione è aggiornata."""
        if (self._p_vista_id is None and self._pstate != "idle"
                and area_di(self) is not None):
            self._p_vista_id = self.after_idle(self._p_porta_in_vista)

    def _p_annulla_vista(self, evento):
        if evento.widget is self and self._p_vista_id is not None:
            self.after_cancel(self._p_vista_id)
            self._p_vista_id = None

    def _p_porta_in_vista(self):
        """A 1280×720 domanda, risposte e colonne restano insieme a video."""
        self._p_vista_id = None
        if self._pstate != "idle" and self._p_action_fr.winfo_ismapped():
            area_di(self).porta_in_vista(self._p_action_fr, self._p_deck_fr)

    def _p_on_order_select(self, *_):
        """Descrive l'impilamento scelto; senza scelta non si conferma."""
        scelta = self._p_order_var.get()
        valida = scelta in gr.SIGLE
        self._p_order_desc_lbl.configure(
            text=_gesto(scelta) if valida
            else tr("simulator.practice.choose_stacking"))
        self._p_confirm_btn.state(["!disabled" if valida else "disabled"])

    def _p_risposta_attesa(self):
        """La prima risposta esatta della fase, nella modalità corrente."""
        colonna = self._p_colonna_carta()
        if self._modo_reale():
            return colonna
        return self._sessione.piano["impilamenti"][self._pstep - 1].index(
            "SCD"[colonna])

    def _p_colonna_carta(self):
        return next(g for g in range(3) if self._p_card in self._p_cols[g])

    def _p_domanda_iniziale(self):
        """Prima domanda della fase: testo e nomi delle tre risposte."""
        if self._modo_reale():
            return (tr("practice.real.question_column", phase=self._pstep,
                       card=self._p_card),
                    [_column_name(i) for i in range(3)])
        return (tr("simulator.practice.question_place", phase=self._pstep,
                   card=self._p_card, target=self._sessione.bersaglio,
                   column=_column_name(self._p_colonna_carta()),
                   shuffle=self._sessione.piano["mescolamenti"][self._pstep - 1]),
                [tr(chiave) for chiave in _POSTI])

    def _p_set_state(self, state):
        self._pstate = state
        self._p_order_var.set("")          # nessuna risposta gia' selezionata
        self._p_chiedi_vista()
        (self._p_col_btn_frame.grid if state == "col_q"
         else self._p_col_btn_frame.grid_remove)()
        (self._p_col_feedback.grid if state in ("order_q", "done")
         else self._p_col_feedback.grid_remove)()
        if state == "order_q":
            self._p_order_frame.grid()
            self._p_confirm_btn.grid()
        else:
            self._p_order_frame.grid_remove()
            self._p_confirm_btn.grid_remove()
        fisico = getattr(self, "_p_fisico_fr", None)
        if fisico is not None:
            (fisico.grid if state == "order_q" and self._modo_reale()
             else fisico.grid_remove)()

        if state == "idle":
            self._p_question_lbl.configure(
                text=tr("simulator.practice.first_calculate"))
        elif state == "col_q":
            domanda, risposte = self._p_domanda_iniziale()
            self._p_question_lbl.configure(text=domanda)
            for pulsante, nome in zip(self._p_risposte_btn, risposte):
                pulsante.configure(text=f"  {nome}  ")
        elif state == "order_q":
            if getattr(self, "_p_stato", None) is not None and self._modo_reale():
                self._p_question_lbl.configure(
                    text=self._reale_domanda_impilamento())
                return
            mesc = self._sessione.piano["mescolamenti"][self._pstep - 1]
            self._p_question_lbl.configure(text=tr(
                "simulator.practice.question_stacking", phase=self._pstep,
                shuffle=mesc))
        elif state == "done":
            self._p_question_lbl.configure(text=self._p_esito_breve())

    def _init_practice(self, sessione):
        self._sessione  = sessione
        plan            = sessione.piano
        card            = sessione.carta
        self._p_card    = card
        self._p_errors  = 0
        self._p_err_log = []
        self._p_scelti  = []
        self._pstep     = 1
        self._p_latest_feedback.configure(text="")
        self._p_piano_lbl.configure(text=tr("ux3.plan.initial", initial=" ".join(plan["mescolamenti"])))
        self._status_lbl.configure(text="✓  " + tr("simulator.status.sequence",
            shuffles=" ".join(plan["mescolamenti"]), number=plan["numero"]))
        self._p_deck    = list(range(27))
        self._p_cols    = gr.distribuisci(self._p_deck)

        self._p_err_count_lbl.configure(text="0")
        self._p_reset_btn.configure(state="normal")
        self._pstep_lbl.configure(text=tr(
            "simulator.practice.step_target", phase=1, card=card))

        self._p_log.configure(state="normal")
        self._p_log.delete("1.0", "end")
        self._p_log.insert(
            "end", f"━━━ {tr('simulator.practice.new_session')} ━━━\n", "title")
        self._p_log.insert(
            "end",
            tr("simulator.practice.session_data", card=card,
               target=sessione.bersaglio,
               shuffles=" ".join(plan["mescolamenti"])) + "\n\n", "info")
        self._p_log.configure(state="disabled")

        self._p_stato = None
        if self._modo_reale():                        # I3: conseguenze reali
            self._reale_init(sessione)
        self._p_set_state("col_q")
        self._p_render_cols()

    def _practice_reset(self):
        """Ricomincia LA STESSA pratica: stessa carta, stesso bersaglio, stesso
        piano. Prima rileggeva la carta dal campo, e il piano finiva applicato a
        una carta per cui non era stato calcolato (B04)."""
        if self._sessione is not None:
            self._init_practice(self._sessione)

    def reset(self):
        """Riporta il simulatore allo stato iniziale (per «Reset tutto»)."""
        self.togli_disposizione_fissa()
        self._spettatore.reset()
        self._sessione = None
        self._pstate = "idle"
        self._pstep = self._p_errors = 0
        self._p_err_log = []
        self._p_deck = self._p_cols = None
        self._p_modo_var.set("valutazione")
        self._p_modo_attivo = "valutazione"
        self._p_piano_lbl.configure(text="")
        self._p_fisico_var.set("nessuno")
        self._p_stato = self._p_prevista = self._p_esito = None
        self._p_opzioni_recupero = ()
        self._p_col_indicata = None
        self._p_recupero_var.set("")
        self._p_recupero_cb.configure(state="disabled", values=())
        self._p_recupero_btn.configure(state="disabled")
        self._p_recupero_lbl.configure(text="")
        self._p_reale_fr.grid_remove()
        self._p_recovery_fr.grid_remove()
        self._p_latest_feedback.configure(text="")
        self._scrivi_confronto("")
        self._card_var.set(0)
        self._target_var.set(13)
        self._status_lbl.configure(text="")
        for w in ("_istr_txt", "_deck_log", "_p_log"):
            box = getattr(self, w, None)
            if box is not None:
                box.configure(state="normal")
                box.delete("1.0", "end")
                box.configure(state="disabled")
        self._write_placeholder_istr()
        self._phases = []
        try:
            self._phase_var.set(0)
            self._phase_lbl.configure(text="—")
        except tk.TclError:
            pass
        self._p_set_state("idle")
        self._p_reset_btn.configure(state="disabled")
        self._p_err_count_lbl.configure(text="0")
        self._p_col_feedback.configure(text="")
        for colonna in self._p_deck_col_labels:
            for lbl in colonna:
                lbl.configure(text="", bg=_C_NORMAL)

    def _p_render_cols(self):
        """Le tre colonne sul tavolo, con la carta scelta sempre visibile.

        Decisione dell'autore: la Pratica chiede i gesti del mago, non di
        ritrovare una carta coperta che si ricava per esclusione.
        """
        if self._p_cols is None:
            return
        for g in range(3):
            for row in range(9):
                self._p_deck_col_labels[g][row].configure(
                    **_cella(self._p_cols[g][row], self._p_card))

    def _practice_answer(self, indice):
        """Prima risposta della fase: la domanda dipende dalla modalità."""
        if self._pstate != "col_q":
            return
        if self._modo_reale():                        # I3: conseguenze reali
            self._reale_choose_col(indice)
            return
        # Valutazione: dove va, nel mazzo raccolto, il mazzetto della carta.
        atteso = self._p_risposta_attesa()
        nome = _column_name(self._p_colonna_carta())
        posti = tuple(tr(chiave) for chiave in _POSTI)
        if indice == atteso:
            fb, fg = ("✓ " + tr("simulator.practice.correct_place",
                                column=nome, place=posti[atteso]), "#006400")
            self._p_log_append(
                tr("simulator.practice.place_ok_log", phase=self._pstep,
                   column=nome, place=posti[atteso]) + "\n", "ok")
        else:
            # Il posto giusto si legge nel riepilogo: detto adesso, aiuterebbe
            # a rispondere alla domanda sull'impilamento.
            fb, fg = ("✗ " + tr("simulator.practice.wrong_place", column=nome,
                                chosen=posti[indice]), "#cc0000")
            self._p_errors += 1
            self._p_err_log.append(tr(
                "simulator.practice.place_error_detail", phase=self._pstep,
                column=nome, chosen=posti[indice], correct=posti[atteso]))
            self._p_log_append(
                tr("simulator.practice.place_error_log", phase=self._pstep,
                   column=nome, chosen=posti[indice]) + "\n", "err")
            self._p_err_count_lbl.configure(text=str(self._p_errors))
        self._p_set_state("order_q")
        self._p_col_feedback.configure(text=fb, foreground=fg)
        self._p_col_feedback.grid()

    def _practice_confirm_order(self):
        if self._pstate != "order_q":
            return
        chosen = self._p_order_var.get()
        if chosen not in gr.SIGLE:                    # serve una scelta vera
            return
        if self._modo_reale():                        # I3: conseguenze reali
            self._reale_confirm()
            return
        mesc    = self._sessione.piano["mescolamenti"][self._pstep - 1]
        correct = self._sessione.piano["impilamenti"][self._pstep - 1]

        if chosen == correct:
            self._p_log_append(
                tr("simulator.practice.stacking_ok_log", phase=self._pstep,
                   chosen=chosen, gesture=_gesto(chosen)) + "\n", "ok")
        else:
            self._p_errors += 1
            is_seldon = chosen == mesc and mesc != correct
            detail_key = ("simulator.practice.stacking_error_seldon_detail"
                          if is_seldon
                          else "simulator.practice.stacking_error_detail")
            log_key = ("simulator.practice.stacking_error_seldon_log"
                       if is_seldon
                       else "simulator.practice.stacking_error_log")
            self._p_err_log.append(tr(
                detail_key, phase=self._pstep, chosen=chosen, correct=correct))
            self._p_log_append(tr(
                log_key, phase=self._pstep, chosen=chosen,
                correct=correct) + "\n", "err")
            self._p_err_count_lbl.configure(text=str(self._p_errors))

        # applica SEMPRE il mescolamento corretto al mazzo fisico; ciò che si è
        # scelto serve al riepilogo, per dire che cosa sarebbe successo
        self._p_scelti.append(chosen)
        self._p_deck = gr.raccogli(self._p_cols, mesc)

        if self._pstep < 3:
            self._pstep += 1
            self._p_cols = gr.distribuisci(self._p_deck)
            self._pstep_lbl.configure(text=tr(
                "simulator.practice.step_target", phase=self._pstep,
                card=self._p_card))
            self._p_set_state("col_q")
            self._p_render_cols()
        else:
            self._p_cols = gr.distribuisci(self._p_deck)  # per il rendering
            self._pstep_lbl.configure(
                text=self._p_titolo_finale(self.RISPOSTE_VALUTAZIONE))
            self._p_set_state("done")
            self._p_render_cols()
            self._show_practice_summary()

    # ── esito della prova: le risposte e il risultato del gioco sono distinti ──

    def _p_punteggio(self, massimo):
        return max(0, round(100 * (massimo - self._p_errors) / massimo))

    def _p_titolo_finale(self, massimo):
        if not self._p_errors:
            return f"✅  {tr('simulator.practice.completed')}"
        return "⚠  " + tr("simulator.practice.completed_errors",
                          count=self._p_errors, maximum=massimo)

    def _p_esito_breve(self):
        """Punteggio e posizione finale, sempre visibili accanto al tavolo."""
        if self._modo_reale():
            return self._reale_esito_breve()
        righe = [tr("simulator.practice.completed_log",
                    score=self._p_punteggio(self.RISPOSTE_VALUTAZIONE)),
                 tr("simulator.summary.final_success",
                    position=self._p_deck.index(self._sessione.carta))]
        ipotetico = self._p_testo_scelte()
        return "\n".join(righe + ([ipotetico] if ipotetico else []))

    def _p_testo_scelte(self):
        """Dove avrebbero portato gli impilamenti scelti, se almeno uno è errato."""
        if tuple(self._p_scelti) == tuple(
                self._sessione.piano["impilamenti"])[:len(self._p_scelti)]:
            return ""
        mazzo = list(range(27))
        for impilamento in self._p_scelti:
            mazzo = gr.raccogli(gr.distribuisci(mazzo),
                                gr.IMPILAMENTO_DI[impilamento])
        posizione = mazzo.index(self._sessione.carta)
        bersaglio = self._sessione.bersaglio
        return tr("simulator.summary.your_stackings.same"
                  if posizione == bersaglio
                  else "simulator.summary.your_stackings.other",
                  position=posizione, target=bersaglio)

    def _p_righe_prova(self, massimo, chiave_esatte):
        """«La tua prova»: risposte, errori, punteggio ed esito."""
        punteggio = self._p_punteggio(massimo)
        voto = tr("simulator.summary.grade." + (
            "perfect" if self._p_errors == 0 else
            "very_good" if punteggio >= 66 else
            "fair" if punteggio >= 50 else "review"))
        errori = ("simulator.summary.errors.one" if self._p_errors == 1
                  else "simulator.summary.errors.many")
        superata = not self._p_errors
        return [
            (f"  {tr('simulator.summary.section.trial')}\n", "title"),
            (f"  {tr(chiave_esatte, count=massimo - self._p_errors, maximum=massimo)}\n", "info"),
            (f"  {tr(errori, count=self._p_errors, maximum=massimo)}\n", "info"),
            (f"  {tr('simulator.summary.score', score=punteggio, grade=voto)}\n",
             "sum" if superata else "info"),
            (f"  {tr('simulator.summary.verdict.passed' if superata else 'simulator.summary.verdict.errors')}\n\n",
             "ok" if superata else "err")]

    def _show_practice_summary(self):
        # Il giudizio usa il bersaglio della sessione: cambiare il campo a
        # pratica iniziata non puo' far risultare sbagliata una pratica
        # corretta, ne' viceversa (B04).
        card      = self._sessione.carta
        final_pos = self._p_deck.index(card)

        lines = [
            ("═" * 50 + "\n", "title"),
            (f"  {tr('simulator.summary.title')}\n", "title"),
            ("═" * 50 + "\n\n", "title"),
            (f"  {tr('simulator.summary.target_card', card=card, target=self._sessione.bersaglio)}\n\n", "info"),
            *self._p_righe_prova(self.RISPOSTE_VALUTAZIONE,
                                 "simulator.summary.correct_answers"),
            # Il gioco riesce perché il programma esegue i gesti corretti: è un
            # fatto matematico, non un giudizio sulla prova.
            (f"  {tr('simulator.summary.section.outcome')}\n", "title"),
            (f"  {tr('simulator.summary.final_success', position=final_pos)}\n", "info"),
        ]
        ipotetico = self._p_testo_scelte()
        if ipotetico:
            lines.append((f"  {ipotetico}\n", "info"))
        lines.append(("\n", "info"))
        if self._p_err_log:
            lines.append((f"  {tr('simulator.summary.error_details')}\n", "err"))
            lines += [(f"    • {e}\n", "info") for e in self._p_err_log]
        else:
            lines.append((f"  {tr('simulator.summary.no_errors')}\n", "ok"))
        lines.append(("\n" + "═" * 50 + "\n", "title"))

        self._p_log.configure(state="normal")
        for text, tag in lines:
            self._p_log.insert("end", text, tag)
        self._p_log.see("end")
        self._p_log.configure(state="disabled")

    def _p_log_append(self, text, tag="info"):
        self._p_latest_feedback.configure(text=text.strip())
        self._p_log.configure(state="normal")
        self._p_log.insert("end", text, tag)
        self._p_log.see("end")
        self._p_log.configure(state="disabled")

    # ─── Helper ───────────────────────────────────────────────────────────────

    def _write_placeholder_istr(self):
        txt = self._istr_txt
        txt.configure(state="normal")
        txt.insert("end", tr("simulator.instructions.placeholder"), "note")
        txt.configure(state="disabled")

    # compatibilità col vecchio nome usato in reset()
    _decomp = None
