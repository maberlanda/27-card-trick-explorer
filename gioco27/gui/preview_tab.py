"""
Tab "🔍 Anteprima" — calcolo di una singola combinazione al volo.

Mixin per App: fornisce _build_anteprima_tab() e i relativi callback.
Estratto da app.py (v2.8.0) senza modifiche funzionali.
"""
import tkinter as tk
from tkinter import ttk

from ..core.constants import P_OPTS, J_OPTS
from ..core.permutations import compute_T_full, kron_label
from .i18n import tr
from .stile import TESTO_TENUE


class PreviewTabMixin:
    """Metodi del tab Anteprima. Richiede gli attributi/metodi di App:
    _open_export_dialog(), _notify_T_changed()."""

    def _build_anteprima_tab(self, parent):
        """
        Tab per calcolare una singola combinazione al volo.
        Mostra i parametri di tutti e tre gli stadi e, dopo "Calcola",
        visualizza le etichette Stage, A_i, T simbolica e T permutazione.
        """
        outer = ttk.Frame(parent, padding=12)
        outer.rowconfigure(1, weight=1)
        outer.columnconfigure(0, weight=1)

        # ── Intestazione ──────────────────────────────────────────────────────
        hdr_frame = ttk.Frame(outer)
        hdr_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(hdr_frame,
                  text=f"🔍  {tr('preview.title')}",
                  font=("Segoe UI", 13, "bold"),
                  foreground="#1a5276").pack(side="left")
        ttk.Label(hdr_frame,
                  text=f"   {tr('preview.subtitle')}",
                  font=("Segoe UI", 10, "italic"),
                  foreground="#555").pack(side="left")

        # ── Griglia parametri (3 stadi × 6 colonne) ──────────────────────────
        param_frame = ttk.LabelFrame(outer,
                                      text=f"  {tr('preview.parameters')}  ",
                                      padding=(12, 8))
        param_frame.grid(row=1, column=0, sticky="nsew")
        outer.rowconfigure(1, weight=0)
        outer.rowconfigure(2, weight=1)

        self._prev_vars = []   # lista di 3 dict: nome → StringVar

        col_labels = [tr("preview.column.p0"), tr("preview.column.p1"),
                      tr("preview.column.p2"),
                      "J0", "J1", "J2"]
        col_opts   = [P_OPTS, P_OPTS, P_OPTS, J_OPTS, J_OPTS, J_OPTS]
        col_fg     = ["#1a5276","#1a5276","#1a5276",
                      "#7b4000","#7b4000","#7b4000"]

        for col, (lbl, fg) in enumerate(zip(col_labels, col_fg)):
            ttk.Label(param_frame, text=lbl,
                      font=("Segoe UI", 10, "bold"),
                      foreground=fg).grid(
                row=0, column=col+1, padx=8, pady=(0, 4))

        for s in range(3):
            ttk.Label(param_frame,
                      text=tr("tab.stage", number=s),
                      font=("Segoe UI", 11, "bold"),
                      foreground="#333").grid(
                row=s+1, column=0, sticky="e", padx=(4, 10), pady=6)

            stage_vars = {}
            for col, (opts, lbl) in enumerate(zip(col_opts, col_labels)):
                key = ["p0","p1","p2","j0","j1","j2"][col]
                var = tk.StringVar(value=opts[0])
                combo = ttk.Combobox(param_frame, textvariable=var,
                                     values=opts, width=10,
                                     state="readonly",
                                     font=("Consolas", 11))
                combo.grid(row=s+1, column=col+1, padx=8, pady=6)
                from .tooltip import attach
                attach(combo, tr("filter.level." + key.upper()) + "\n" + tr("ux4.preview.values"))
                stage_vars[key] = var
            self._prev_vars.append(stage_vars)

        # ── Bottone Calcola ───────────────────────────────────────────────────
        btn_frame = ttk.Frame(outer)
        btn_frame.grid(row=2, column=0, sticky="ew", pady=10)

        ttk.Button(btn_frame,
                   text=f"  ▶  {tr('button.calculate')}  ",
                   style="Action.TButton",
                   command=self._calcola_anteprima).pack(side="left")

        ttk.Button(btn_frame,
                   text=tr("ux4.preview.reset"),
                   style="Preset.TButton",
                   command=self._reset_anteprima).pack(side="left", padx=8)

        self._prev_export_btn = ttk.Button(
            btn_frame,
            text=f"📄  {tr('explorer.button.export')}",
            state="disabled",
            command=self._anteprima_export)
        self._prev_export_btn.pack(side="left", padx=8)
        self._prev_state = tk.StringVar(value=tr("ux2.result.absent"))
        ttk.Label(btn_frame, textvariable=self._prev_state, wraplength=480).pack(side="left")
        self._prev_calculated_inputs = None
        for stage in self._prev_vars:
            for var in stage.values():
                var.trace_add("write", self._prev_input_changed)

        # ── Area risultati ────────────────────────────────────────────────────
        res_frame = ttk.LabelFrame(outer,
                                    text=f"  {tr('preview.result')}  ",
                                    padding=(12, 10))
        res_frame.grid(row=3, column=0, sticky="nsew", pady=(0, 6))
        outer.rowconfigure(3, weight=1)
        res_frame.columnconfigure(0, weight=1)
        res_frame.rowconfigure(0, weight=1)

        self._prev_result = tk.Text(
            res_frame, wrap="word",
            font=("Consolas", 11),
            bg="#FAFCFF", fg="#1a1a2e",
            padx=12, pady=10,
            relief="flat", borderwidth=0,
            height=12,
            state="disabled")
        vsb = ttk.Scrollbar(res_frame, orient="vertical",
                            command=self._prev_result.yview)
        self._prev_result.configure(yscrollcommand=vsb.set)
        self._prev_result.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        # tag colori per il testo
        self._prev_result.tag_configure(
            "head", font=("Segoe UI", 11, "bold"), foreground="#1F4E79")
        self._prev_result.tag_configure(
            "formula", font=("Consolas", 11), foreground="#7B2D00",
            background="#FFF8F0")
        self._prev_result.tag_configure(
            "ok", font=("Segoe UI", 11, "bold"), foreground="#1a7a1a")
        self._prev_result.tag_configure(
            "perm", font=("Consolas", 10), foreground="#333")
        self._prev_result.tag_configure(
            "placeholder", font="GiocoHelpItalic", foreground=TESTO_TENUE)
        self._prev_show_placeholder()

        return outer

    def _prev_show_placeholder(self):
        """Stato vuoto del riquadro Risultato (prima del calcolo)."""
        txt = self._prev_result
        txt.configure(state="normal")
        txt.delete("1.0", "end")
        txt.insert(
            "end",
            tr("preview.placeholder"),
            "placeholder")
        txt.configure(state="disabled")

    def _reset_anteprima(self):
        self._prev_T_perm = None
        self._prev_calculated_inputs = None
        for s, stage_vars in enumerate(self._prev_vars):
            for key, var in stage_vars.items():
                opts = P_OPTS if key.startswith("p") else J_OPTS
                var.set(opts[0])
        self._prev_show_placeholder()
        self._prev_export_btn.configure(state="disabled", text=tr("explorer.button.export"))
        self._prev_state.set(tr("ux2.result.absent"))

    def _prev_inputs(self):
        return tuple(tuple(stage[k].get() for k in ("p0", "p1", "p2", "j0", "j1", "j2"))
                     for stage in self._prev_vars)

    def _prev_input_changed(self, *_args):
        if getattr(self, "_prev_T_perm", None) is None:
            return
        stale = self._prev_inputs() != self._prev_calculated_inputs
        self._prev_state.set(tr("ux2.result.stale" if stale else "ux2.result.current"))
        self._prev_export_btn.configure(text=tr("ux2.export.last"))

    def _anteprima_export(self):
        perm = getattr(self, "_prev_T_perm", None)
        if perm is None:
            return
        import numpy as np
        inv = list(np.argsort(perm))
        self._open_export_dialog(perm=perm, inv_perm=inv, title_label="T",
                                 origin=tr("tab.preview"))

    def _calcola_anteprima(self):
        params = []
        for stage_vars in self._prev_vars:
            # ordine posizionale: (P₀, P₁, P₂, J₀, J₁, J₂)
            p = (stage_vars['p0'].get(), stage_vars['p1'].get(),
                 stage_vars['p2'].get(), stage_vars['j0'].get(),
                 stage_vars['j1'].get(), stage_vars['j2'].get())
            params.append(p)

        ai_labels, T_label, T_perm, _ = compute_T_full(params)

        txt = self._prev_result
        txt.configure(state="normal")
        txt.delete("1.0", "end")

        def ins(tag, text):
            txt.insert("end", text, tag)

        for i, (p, ai_lbl) in enumerate(zip(params, ai_labels)):
            p1,p2,p3,j1,j2,j3 = p
            lp = kron_label(p3, p2, p1)
            lj = kron_label(j3, j2, j1)
            ins("head", f"{tr('tab.stage', number=i)}:  ")
            ins("formula", f"Stage{i} = {lp} ∘ MSC ∘ {lj}\n")
            ins("head", f"  →  A{i} = ")
            ins("formula", f"{ai_lbl}\n")

        ins("head", "\n")
        ins("ok", "T = A2 ∘ MSC ∘ A1 ∘ MSC ∘ A0 ∘ MSC\n")
        ins("head", f"{tr('preview.symbolic_t')}  ")
        ins("formula", f"{T_label}\n\n")
        ins("head", f"{tr('preview.permutation_t')}\n")
        # Stampa in 3 righe da 9 elementi (blocchi ternari)
        for block in range(3):
            chunk = T_perm[block*9:(block+1)*9]
            s = "  " + "  ".join(f"[{i+block*9:2}]→{v}" for i, v in enumerate(chunk))
            ins("perm", s + "\n")

        txt.configure(state="disabled")
        self._prev_T_perm = list(T_perm)
        self._prev_calculated_inputs = self._prev_inputs()
        self._prev_state.set(tr("ux2.result.current"))
        if hasattr(self, "_prev_export_btn"):
            self._prev_export_btn.configure(state="normal", text=tr("ux2.export.last"))
        self._T_origin = tr("tab.preview")
        self._T_source = "anteprima"
        self._notify_T_changed(list(T_perm))
        if not getattr(self, "_sessione_applicando", False) and hasattr(self, "_sessione_aggiorna_dialog"):
            self._sessione_aggiorna_dialog()
        vista = getattr(getattr(self, "_cycles_frame", None), "_prefissi", None)
        if vista:
            vista.imposta_originale(params, self._T_origin, T_perm)
