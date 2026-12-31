"""Sessione, cronologia, undo/redo e successione L90 (compartimento J).

`SessioneMixin` collega le viste esistenti a `services.sessione.SessioneLavoro`:

* **cattura** — le viste chiamano un solo punto (`_sessione_nota`) dopo una
  modifica scientifica (Explorer calcolato, sequenza del Simulatore, modalita'
  della Pratica, «Usa come T corrente» della Tavola, analisi del
  Riconoscimento, verifica del Laboratorio). Focus, ridimensionamenti,
  livello e schede non passano di qui: non sono eventi;
* **applicazione** — undo, redo e caricamento riportano nelle viste lo stato
  scientifico, strumento per strumento, solo dove e' cambiato; durante
  l'applicazione la cattura e' sospesa, cosi' non nascono eventi fantasma.

Un documento oltre il limite di dimensione non si salva: si puo' crearne una
copia senza cronologia, che non sostituisce il salvataggio. Un file gia' oltre
il limite si apre dopo una conferma e non viene mai riscritto da solo.

`SessioneDialog` e' la finestra «Esperimento e cronologia»: stato
dell'esperimento, annotazioni, file, undo/redo, elenco degli eventi e la
successione di Procedure (L90) con replay. Solo widget testuali, nessun
Canvas. Undo non tocca mai i file esportati.
"""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..core import gioco_reale as gr
from ..core.log import get_logger
from ..diagnostica import conteggio, significato, spiega_errore, spiega_rapporto
from ..services import archivio, esperimento as E
from ..services import tabellone as tb
from ..services.procedure import ProceduraGioco
from ..services.sessione import SessioneLavoro
from ..services.successione import IDENTITA, Successione
from . import livelli as _livelli
from .i18n import format_integer, tr
from .help_banner import HelpBanner
from . import context_help
from . import guidance
from .dialoghi_stato import conferma_abbandono, conferma_copia, conferma_recupero
from .errori import per_file

_log = get_logger(__name__)
_RADICE = Path(__file__).resolve().parents[2]

#: Quante discrepanze elenca il riquadro dell'esito prima di dire quante altre ce ne sono.
MASSIMO_DISCREPANZE = 20


def fonti_disponibili():
    """Provenienza: hash dei PDF solo se sono presenti accanto al programma (DP12 aperta)."""
    return (E.fonte("LIBRO_MAIN.pdf", "libro", _RADICE / "LIBRO_MAIN.pdf"),
            E.fonte("Articolo.pdf", "articolo", _RADICE / "Articolo.pdf"))


def _procedura_di_riga(numero):
    return E.procedura_in_dati(ProceduraGioco(tuple(gr.mescolamenti_da_numero(numero))))


class SessioneMixin:
    """Da mescolare in App: richiede _simulator_frame, _tavola_frame, ecc."""

    # ── stato ────────────────────────────────────────────────────────────────
    def _sessione_init(self):
        self._sessione = SessioneLavoro()
        self._vista_salvata = (None, None)
        self._sessione_applicando = False
        self._sessione_dialog = None

    def _sessione_collega(self):
        """Dopo la costruzione delle schede: aggancia le viste alla sessione."""
        sim = getattr(self, "_simulator_frame", None)
        if sim is not None:
            sim.on_stato = lambda: self._sessione_nota("simulatore")
        ric = getattr(self, "_riconoscimento", None)
        if ric is not None:
            ric.on_stato = lambda pi: self._sessione_nota("riconoscimento", pi)
        lab = getattr(self, "_laboratorio", None)
        if lab is not None:
            lab.on_stato = lambda pid, dom: self._sessione_nota("laboratorio", (pid, dom))

    # ── cattura ──────────────────────────────────────────────────────────────
    def _sessione_leggi(self, strumento, dato=None):
        """L'input scientifico corrente di uno strumento (None se non c'e')."""
        if strumento == "explorer":
            testo = self._explorer_entry.get("1.0", "end-1c").strip()
            return {"testo": testo} if testo else None
        if strumento == "simulatore":
            sim = self._simulator_frame
            if getattr(sim, "_sessione", None) is None:
                return None
            ses = sim._sessione
            fissa = getattr(sim, "_disposizione_fissa", None)
            return {"carta": int(ses.carta), "bersaglio": int(ses.bersaglio),
                    "disposizione_fissata": fissa,
                    "modalita_pratica": sim._p_modo_var.get()}
        if strumento == "tavola":
            numero = tb.numero_di(tuple(dato))
            return None if numero is None else _procedura_di_riga(numero)
        if strumento == "riconoscimento":
            return {"T": [int(x) for x in dato]}
        if strumento == "laboratorio":
            return {"proprieta": dato[0], "dominio": dato[1]}
        if strumento == "successione":
            inp = E.successione_in_dati(dato, self._sessione.input_di("successione"))
            # Senza procedure resta qualcosa da ricordare solo se il mazzo non e' ordinato.
            return inp if dato.lunghezza or inp["mazzo_iniziale"] is not None else None
        raise KeyError(strumento)

    def _sessione_nota(self, strumento, dato=None):
        if getattr(self, "_sessione_applicando", False) or not hasattr(self, "_sessione"):
            return None
        self._sessione_acquisisci_bozza()
        try:
            inp = self._sessione_leggi(strumento, dato)
        except (tk.TclError, AttributeError, ValueError):
            return None
        try:
            evento = self._sessione.registra(strumento, inp)
        except E.EsperimentoNonValido as e:
            # Le viste non producono input rifiutabili: se accade va detto, non perso.
            _log.warning("%s: input non registrato (%s)", strumento, e)
            self.status_var.set(spiega_errore(e))
            return None
        self._sessione_aggiorna_dialog()
        return evento

    # ── applicazione ────────────────────────────────────────────────────────
    def _sessione_applica(self, prima, dopo):
        """Porta nelle viste gli strumenti il cui input e' cambiato."""
        self._sessione_applicando = True
        try:
            for strumento in E.STRUMENTI:
                vecchio = (prima or {}).get(strumento)
                nuovo = (dopo or {}).get(strumento)
                if vecchio != nuovo:
                    self._sessione_applica_strumento(strumento, nuovo)
                    if strumento == "tavola" and nuovo is not None:
                        self._sessione_pubblica_tavola(nuovo)
                    elif nuovo is None and self._T_source == strumento:
                        self._dimentica_T()
                        fonte = self._origine_da_cronologia(self._sessione, dopo)
                        if fonte:
                            self._sessione_applica_strumento(fonte, dopo[fonte])
                            if fonte == "tavola":
                                self._sessione_pubblica_tavola(dopo[fonte])
        finally:
            self._sessione_applicando = False
        self._sessione_aggiorna_dialog()

    def _sessione_pubblica_tavola(self, inp):
        p = E.procedura_da_dati(inp)
        self._pubblica_tavola(gr.T_da_partita(p.mescolamenti, p.rovesciamenti))

    def _sessione_applica_strumento(self, strumento, inp):
        if strumento == "explorer":
            if inp is None:
                self._explorer_clear()
            else:
                self._explorer_entry.delete("1.0", "end")
                self._explorer_entry.insert("1.0", inp["testo"])
                self._explorer_calc()
        elif strumento == "simulatore":
            sim = self._simulator_frame
            if inp is None:
                sim.togli_disposizione_fissa()
                sim.reset()
                return
            sim._card_var.set(inp["carta"])
            sim._target_var.set(inp["bersaglio"])
            sim._p_modo_var.set(inp["modalita_pratica"])
            if inp["disposizione_fissata"] is None:
                sim.togli_disposizione_fissa()
            else:
                sim.imposta_disposizione_fissa(inp["disposizione_fissata"])
            sim._find_sequence()
            sim._su_modo()
        elif strumento == "tavola":
            if inp is not None:
                p = E.procedura_da_dati(inp)
                self._tavola_frame.vai_alla_riga(p.numero_tavola)
        elif strumento == "riconoscimento":
            ric = self._riconoscimento
            if inp is None:
                ric.reset()
                return
            ric._modo_var.set("perm")
            ric._su_modo()
            ric._imposta(ric._campo1, " ".join(map(str, inp["T"])))
            ric.analizza()
        elif strumento == "laboratorio":
            if inp is None:
                self._laboratorio.reset()
            else:
                lab = self._laboratorio
                from ..services import laboratorio as _lab
                indice = [p.id for p in _lab.CATALOGO].index(inp["proprieta"])
                lab._elenco.selection_clear(0, "end")
                lab._elenco.selection_set(indice)
                lab._su_proprieta()
                lab._dominio_var.set(inp["dominio"])
                lab.verifica()
        elif strumento == "successione":
            pass                                   # vive nella finestra della sessione

    def _sessione_annulla(self):
        prima = self._sessione.stato_scientifico
        if self._sessione.cronologia.annulla() is not None:
            self._sessione_applica(prima, self._sessione.stato_scientifico)

    def _sessione_ripristina(self):
        prima = self._sessione.stato_scientifico
        if self._sessione.cronologia.ripristina() is not None:
            self._sessione_applica(prima, self._sessione.stato_scientifico)

    # ── file ─────────────────────────────────────────────────────────────────
    def _sessione_presentazione(self):
        scheda = next((k for k, w in self._schede.items() if str(w) == self._nb.select()), None)
        sotto = None
        if scheda == "explorer":
            sel = self._explorer_nb.select()
            sotto = next((k for k, w in self._sottoschede_explorer.items() if str(w) == sel), None)
        self._sessione.imposta_presentazione(_livelli.normalizza(self._livello), scheda, sotto)
        pres = self._sessione.presentazione
        origine = self._T_source
        fonti = {"explorer", "simulatore", "tavola"}.intersection(self._sessione.stato_scientifico)
        if origine == "anteprima" and self._prev_calculated_inputs:
            pres["stadi_anteprima"] = [list(r) for r in self._prev_calculated_inputs]
        elif origine not in fonti:
            origine = None
        # Mantieni il formato precedente quando la provenienza è univoca.
        if origine == "anteprima" or fonti != ({origine} if origine else set()):
            pres["origine_T"] = origine

    def _sessione_salva(self, percorso):
        # Le annotazioni le registra `salva`, che se fallisce non lascia tracce.
        self._sessione_acquisisci_bozza()
        self._sessione_presentazione()
        self._sessione.salva(percorso, fonti_disponibili())
        self._vista_salvata = self._vista_corrente()
        self._sessione_aggiorna_dialog()

    def _sessione_acquisisci_bozza(self):
        d = getattr(self, "_sessione_dialog", None)
        if d is not None and d.winfo_exists():
            d.acquisisci_bozza()

    def _sessione_sincronizza_annotazioni(self):
        self._sessione_acquisisci_bozza()
        return self._sessione.sincronizza_annotazioni()

    def _sessione_salva_file(self, percorso=None, *, scegli=False):
        """Unico flusso di salvataggio per pulsanti e guard di abbandono."""
        d = getattr(self, "_sessione_dialog", None)
        parent = d if d is not None and d.winfo_exists() else self
        if percorso is None and not scegli:
            percorso = self._sessione.percorso
        percorso = percorso or filedialog.asksaveasfilename(
            parent=parent, defaultextension=".json",
            filetypes=[(tr("session.filetype"), "*.json")])
        if not percorso:
            return None
        try:
            self._sessione_salva(percorso)
        except E.DocumentoTroppoGrande as e:
            self._sessione_offri_copia(e, parent)
            return None
        except (OSError, ValueError) as e:
            self._sessione_file_non_scritto(e, percorso, parent)
            return None
        if parent is d:
            d._scrivi(d._esito, [tr("session.saved", path=percorso)])
        return percorso

    def _sessione_file_non_scritto(self, errore, percorso, parent):
        messagebox.showerror(*per_file(errore, percorso), parent=parent)

    def _sessione_offri_copia(self, errore, parent):
        """La sessione completa non sta nel limite: resta aperta, da salvare.

        La copia e' una scelta di chi lavora e non conta come salvataggio, per
        questo chi chiama continua a ricevere «non salvato».
        """
        if not conferma_copia(parent, errore, self._sessione.cronologia.numeri):
            return None
        percorso = filedialog.asksaveasfilename(
            parent=parent, title=tr("session.oversize.copy"), defaultextension=".json",
            initialfile=f"{Path(self._sessione.percorso or 'gioco27').stem}"
                        f"{tr('session.oversize.suffix')}.json",
            filetypes=[(tr("session.filetype"), "*.json")])
        if not percorso:
            return None
        try:
            self._sessione_presentazione()
            self._sessione.salva_copia_senza_cronologia(percorso, fonti_disponibili())
        except (OSError, ValueError) as e:
            self._sessione_file_non_scritto(e, percorso, parent)
            return None
        messaggio = tr("session.oversize.done", path=percorso)
        d = getattr(self, "_sessione_dialog", None)
        if parent is d:
            d._scrivi(d._esito, [messaggio])
        else:
            messagebox.showinfo(tr("session.title"), messaggio, parent=parent)
        return percorso

    def _vista_corrente(self):
        return (self._T_source, self._prev_calculated_inputs if self._T_source == "anteprima" else None)

    def _sessione_modificata(self):
        return self._sessione.modificata or self._vista_corrente() != self._vista_salvata

    def _sessione_conferma_sostituzione(self):
        self._sessione_acquisisci_bozza()
        formula = getattr(self._shuffle_viewer, "_formula_caricata", None)
        testo = self._sessione.stato_scientifico.get("explorer", {}).get("testo")
        if ((formula and formula != testo) or
                (self._prev_calculated_inputs is not None and self._T_source != "anteprima")):
            if not messagebox.askokcancel(tr("session.title"), tr("session.unsaved_views"), parent=self):
                return False
        if not self._sessione_modificata():
            return True
        scelta = conferma_abbandono(self)
        if scelta == "discard":
            return True
        if scelta == "save":
            return self._sessione_salva_file() is not None
        return False

    @staticmethod
    def _origine_salvata(nuova, stato):
        pres = nuova.presentazione or {}
        if "origine_T" in pres:
            return pres["origine_T"]
        return SessioneMixin._origine_da_cronologia(nuova, stato)

    @staticmethod
    def _origine_da_cronologia(nuova, stato):
        pres = nuova.presentazione or {}
        # File precedenti alla 4.1.8: la cronologia è la migliore indicazione
        # disponibile, ma non registra due calcoli con lo stesso input.
        fonti = ("explorer", "simulatore", "tavola")
        for evento in reversed(nuova.cronologia.sintesi()["eventi"]):
            origine = evento["origine"]
            if origine in fonti and origine in stato:
                return origine
        scheda = pres.get("scheda")
        if scheda in fonti and scheda in stato:
            return scheda
        return next((k for k in fonti if k in stato), None)

    def _sessione_adotta(self, nuova):
        """Ripristina per ultima la vista che aveva pubblicato la T corrente."""
        stato = nuova.stato_scientifico
        origine = self._origine_salvata(nuova, stato)
        pres = nuova.presentazione
        self._sessione = nuova
        self._sessione_applicando = True
        try:
            self._dimentica_T()
            self._reset_anteprima()
            self._shuffle_viewer.clear_all()
            self._tavola_frame.reset()
            self._riconoscimento.reset()
            self._laboratorio.reset()
            for strumento in E.STRUMENTI:
                if strumento != origine and (strumento in stato or strumento in ("explorer", "simulatore")):
                    self._sessione_applica_strumento(strumento, stato.get(strumento))
            if origine == "anteprima":
                for riga, valori in zip(self._prev_vars, pres["stadi_anteprima"], strict=True):
                    for k, v in zip(("p0", "p1", "p2", "j0", "j1", "j2"), valori, strict=True):
                        riga[k].set(v)
                self._calcola_anteprima()
            elif origine is not None:
                self._sessione_applica_strumento(origine, stato[origine])
                if origine == "tavola":
                    self._sessione_pubblica_tavola(stato[origine])
            if self._T_source != origine or (origine is None and self._last_T_perm is not None):
                self._dimentica_T()
        finally:
            self._sessione_applicando = False
        self._vista_salvata = self._vista_corrente()
        if pres:
            self._imposta_livello(pres["livello"])
            if pres["scheda"] and self._scheda_disponibile(pres["scheda"]):
                self._seleziona_scheda(pres["scheda"])
                sotto = self._sottoschede_explorer.get(pres.get("sottoscheda"))
                if pres["scheda"] == "explorer" and sotto is not None:
                    try:
                        if self._explorer_nb.tab(sotto, "state") != "hidden":
                            self._explorer_nb.select(sotto)
                    except tk.TclError:
                        pass
        self._sessione_aggiorna_dialog()

    def _sessione_carica(self, percorso, recupero=False):
        nuova, rapporto = SessioneLavoro.carica(percorso, recupero)
        if nuova is not None:
            self._sessione_adotta(nuova)
        return rapporto

    def _sessione_nuova(self):
        self._sessione_adotta(SessioneLavoro())

    def _sessione_aggiorna_dialog(self):
        d = getattr(self, "_sessione_dialog", None)
        if d is not None and d.winfo_exists():
            d.aggiorna()

    def _open_sessione(self):
        d = getattr(self, "_sessione_dialog", None)
        if d is not None and d.winfo_exists():
            d.lift()
            d.focus_set()
            return d
        self._sessione_dialog = SessioneDialog(self)
        return self._sessione_dialog

    def _open_successione(self):
        dialog = self._open_sessione()
        dialog._schede.select(dialog._sequence_page)
        return dialog


def _mazzo_breve(v, n=9):
    return " ".join(str(x) for x in v[:n]) + " …"


class SessioneDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(tr("session.title"))
        self.geometry("980x600")
        self.minsize(760, 480)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._stato_lbl = ttk.Label(self, text="", font=("Segoe UI", 10, "bold"),
                                    foreground="#1F4E79", wraplength=940, justify="left")
        self._stato_lbl.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        nb = ttk.Notebook(self)
        nb.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._schede = nb
        self._costruisci_esperimento(nb)
        self._costruisci_cronologia(nb)
        self._costruisci_successione(nb)
        self.bind("<Control-z>", lambda e: self._da_tastiera(e, self.annulla))
        self.bind("<Control-y>", lambda e: self._da_tastiera(e, self.ripristina))
        self._passo = 0
        self._aggiornando_annotazioni = False
        self._sessione_mostrata = None
        self._annotazioni_mostrate = None
        self.aggiorna()
        self._titolo_var.trace_add("write", self._bozza_cambiata)
        self._nota.bind("<<Modified>>", self._nota_cambiata)
        self.protocol("WM_DELETE_WINDOW", self._chiudi)
        guidance.install(self, "session")
        guidance.fields(self, {"_titolo": "ux4.annotations.tip", "_nota": "ux4.annotations.tip"})
        for combo in self._sigle:
            from .tooltip import attach
            attach(combo, guidance.tip("session", "sequence.procedure"))
        for widget in self._sequence_page.winfo_children()[0].winfo_children():
            if isinstance(widget, ttk.Checkbutton):
                attach(widget, tr("ux4.epsilon"))

    def _chiudi(self):
        self.acquisisci_bozza()
        self.destroy()

    # ── esperimento ─────────────────────────────────────────────────────────
    def _costruisci_esperimento(self, nb):
        pagina = ttk.Frame(nb)
        HelpBanner(pagina, tr("session.help.short"),
                   long=context_help.text(("A12",)) + "\n\n" + tr("session.help.long"),
                   on_open_guide=self.app._open_guide, guide_section="s29").pack(fill="x")
        fr = ttk.Frame(pagina, padding=8)
        fr.pack(fill="both", expand=True)
        fr.columnconfigure(1, weight=1)
        ttk.Label(fr, text=tr("session.field.title")).grid(row=0, column=0, sticky="w")
        self._titolo_var = tk.StringVar()
        self._titolo = ttk.Entry(fr, textvariable=self._titolo_var)
        self._titolo.grid(row=0, column=1, sticky="ew", pady=2)
        ttk.Label(fr, text=tr("session.field.note")).grid(row=1, column=0, sticky="nw")
        self._nota = tk.Text(fr, height=5, wrap="word", font=("Segoe UI", 10), undo=True)
        self._nota.grid(row=1, column=1, sticky="nsew", pady=2)
        self._nota.bind("<Tab>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
        self._applica_ann = ttk.Button(fr, text=tr("session.apply_annotations"),
                                       command=self.applica_annotazioni)
        self._applica_ann.grid(row=2, column=1, sticky="w", pady=(2, 8))
        comandi = ttk.Frame(fr)
        comandi.grid(row=3, column=0, columnspan=2, sticky="w")
        self._pulsanti = {}
        for chiave, azione in (("new", self.nuova), ("open", self.apri), ("save", self.salva),
                               ("save_as", self.salva_come), ("verify", self.verifica),
                               ("undo", self.annulla), ("redo", self.ripristina)):
            b = ttk.Button(comandi, text=tr(f"session.button.{chiave}"), command=azione)
            b.pack(side="left", padx=(0, 6))
            self._pulsanti[chiave] = b
        self._esito = tk.Text(fr, height=8, wrap="word", font=("Consolas", 9), relief="flat",
                              background="#FAFCFF", state="disabled", takefocus=True)
        self._esito.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        fr.rowconfigure(4, weight=1)
        nb.add(pagina, text=f" {tr('session.tab.experiment')} ")

    def _scrivi(self, testo, righe):
        testo.configure(state="normal")
        testo.delete("1.0", "end")
        testo.insert("1.0", "\n".join(righe))
        testo.configure(state="disabled")

    def acquisisci_bozza(self):
        if self._sessione_mostrata is self.app._sessione and not self._aggiornando_annotazioni:
            self.app._sessione.imposta_bozza_annotazioni(
                self._titolo_var.get(), self._nota.get("1.0", "end-1c"))

    def _bozza_cambiata(self, *_):
        if not self._aggiornando_annotazioni:
            self.acquisisci_bozza()
            self._aggiorna_stato()

    def _nota_cambiata(self, _event=None):
        if self._nota.edit_modified():
            self._bozza_cambiata()
            self._nota.edit_modified(False)

    def _aggiorna_stato(self):
        s = self.app._sessione
        c = s.cronologia
        titolo = s.annotazioni["titolo"] or s.id[:8]
        self._stato_lbl.configure(text=tr(
            "session.status", title=titolo, path=s.percorso or "—", revision=c.revisione,
            saved=tr("session.state.dirty") if self.app._sessione_modificata() else tr("session.state.clean"),
            events=c.numero_eventi,
            undo=tr("session.yes") if c.puo_annullare() else tr("session.no"),
            redo=tr("session.yes") if c.puo_ripristinare() else tr("session.no")))
        self._pulsanti["undo"].state(["!disabled"] if c.puo_annullare() else ["disabled"])
        self._pulsanti["redo"].state(["!disabled"] if c.puo_ripristinare() else ["disabled"])

    def aggiorna(self):
        s = self.app._sessione
        visibili = {"titolo": self._titolo_var.get(),
                    "nota": self._nota.get("1.0", "end-1c")}
        if self._sessione_mostrata is s and visibili != self._annotazioni_mostrate:
            # Include anche modifiche Text il cui <<Modified>> è ancora in coda.
            self.acquisisci_bozza()
        self._aggiorna_stato()
        self._aggiornando_annotazioni = True
        try:
            ann = s.annotazioni_visibili
            if self._titolo_var.get() != ann["titolo"]:
                self._titolo_var.set(ann["titolo"])
            sostituita = self._nota.get("1.0", "end-1c") != ann["nota"]
            if sostituita:
                self._nota.delete("1.0", "end")
                self._nota.insert("1.0", ann["nota"])
            if sostituita or self._sessione_mostrata is not s:
                # Ctrl+Z nella nota torna indietro in cio' che si e' scritto, non
                # alla nota di uno stato o di un esperimento precedente.
                self._nota.edit_reset()
            self._nota.edit_modified(False)
            self._sessione_mostrata = s
            self._annotazioni_mostrate = ann
        finally:
            self._aggiornando_annotazioni = False
        self._aggiorna_cronologia()
        self._aggiorna_successione()

    def applica_annotazioni(self):
        try:
            self.app._sessione_sincronizza_annotazioni()
        except E.EsperimentoNonValido as e:
            self._scrivi(self._esito, [spiega_errore(e)])
            return
        self.aggiorna()

    def _da_tastiera(self, evento, azione):
        """Ctrl+Z e Ctrl+Y agiscono sull'esperimento, non mentre si scrive.

        In Titolo e Nota la scorciatoia appartiene al testo: la Nota annulla la
        battitura, il Titolo non ha annullamento e la ignora.
        """
        if evento.widget not in (self._titolo, self._nota):
            azione()

    def annulla(self):
        self.app._sessione_annulla()
        self.aggiorna()

    def ripristina(self):
        self.app._sessione_ripristina()
        self.aggiorna()

    def nuova(self):
        if self.app._sessione_conferma_sostituzione():
            self.app._sessione_nuova()
            self._passo = 0
            self.aggiorna()

    def apri(self, percorso=None):
        if not self.app._sessione_conferma_sostituzione():
            return None
        percorso = percorso or filedialog.askopenfilename(
            parent=self, filetypes=[(tr("session.filetype"), "*.json")])
        if not percorso:
            return None
        r = self.app._sessione_carica(percorso)
        if r.recuperabile and conferma_recupero(self, Path(percorso).name, r.dati):
            r = self.app._sessione_carica(percorso, recupero=True)
        self.mostra_rapporto(r)
        self._passo = 0
        self.aggiorna()
        return r

    def salva(self):
        return self.app._sessione_salva_file()

    def salva_come(self, percorso=None):
        return self.app._sessione_salva_file(percorso, scegli=True)

    def verifica(self):
        self.app._sessione_presentazione()
        try:
            dati = E.json_canonico(self.app._sessione.documento(fonti_disponibili()))
        except E.EsperimentoNonValido as e:
            return self.mostra_rapporto(E.rapporto_di(e))
        # Il lavoro aperto si verifica anche se e' troppo grande per salvarlo.
        r = E.verifica_testo(dati, recupero=True)
        massimo = E.LIMITI["byte"]
        self.mostra_rapporto(r, () if len(dati) <= massimo else (tr(
            "session.verify.oversize", byte=format_integer(len(dati)),
            massimo=format_integer(massimo)),))

    def mostra_rapporto(self, r, avvisi=()):
        righe = [tr("session.report", status=r.stato.value, meaning=significato(r),
                    code=r.codice)]
        righe += [x for x in (spiega_rapporto(r), conteggio(r, MASSIMO_DISCREPANZE)) if x]
        for d in r.diagnosi[:MASSIMO_DISCREPANZE]:
            righe.append(f"  {d.voce} · {d.campo}" + (
                "" if d.registrato is None and d.ricalcolato is None
                else f": {d.registrato!r} ≠ {d.ricalcolato!r}"))
        self._scrivi(self._esito, righe + list(avvisi))

    # ── cronologia ──────────────────────────────────────────────────────────
    def _costruisci_cronologia(self, nb):
        fr = ttk.Frame(nb, padding=8)
        fr.columnconfigure(0, weight=1)
        fr.rowconfigure(1, weight=1)
        ttk.Label(fr, text=tr("session.history.intro"), wraplength=900,
                  justify="left").grid(row=0, column=0, sticky="w", pady=(0, 4))
        self._eventi = tk.Listbox(fr, height=14, font=("Consolas", 9), exportselection=False)
        self._eventi.grid(row=1, column=0, sticky="nsew")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self._eventi.yview)
        self._eventi.configure(yscrollcommand=sb.set)
        sb.grid(row=1, column=1, sticky="ns")
        self._esporta_cr = ttk.Button(fr, text=tr("session.export_csv"),
                                      command=self.esporta_cronologia)
        self._esporta_cr.grid(row=2, column=0, sticky="w", pady=(6, 0))
        nb.add(fr, text=f" {tr('session.tab.history')} ")

    def _aggiorna_cronologia(self):
        c = self.app._sessione.cronologia.sintesi()
        self._eventi.delete(0, "end")
        for e in c["eventi"]:
            self._eventi.insert("end", tr("session.event", id=e["id"], kind=e["tipo"],
                                          origin=e["origine"], revision=e["revisione"]))
        for e in c["annullati"][::-1]:
            self._eventi.insert("end", "↷ " + tr("session.event", id=e["id"], kind=e["tipo"],
                                                 origin=e["origine"], revision=e["revisione"]))
        for e in c["esterni"]:
            self._eventi.insert("end", "⤓ " + tr("session.event.external", id=e["id"],
                                                 kind=e["tipo"], name=e["dati"].get("nome", "")))

    def _esporta(self, contenuto, intest, righe, percorso=None):
        percorso = percorso or filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not percorso:
            return None
        try:
            m = archivio.scrivi_csv(percorso, contenuto, intest, righe, fonti_disponibili())
        except OSError as e:
            self.app._sessione.registra_export("csv", Path(percorso).name, None, False)
            messaggio = (tr("csv.rollback", path=percorso, backup=e.copia or "—")
                         if isinstance(e, archivio.RipristinoFallito)
                         else tr("session.error.save", error=str(e)))
            self._scrivi(self._esito, [messaggio])
            return None
        self.app._sessione.registra_export("csv", Path(percorso).name, m["sha256"], True)
        self.aggiorna()
        return m

    def esporta_cronologia(self, percorso=None):
        c = self.app._sessione.cronologia
        return self._esporta("cronologia", *archivio.righe_cronologia(
            list(c.eventi) + list(c.esterni)), percorso)

    # ── successione L90 ─────────────────────────────────────────────────────
    def _costruisci_successione(self, nb):
        fr = ttk.Frame(nb, padding=8)
        fr.columnconfigure(0, weight=1)
        fr.rowconfigure(1, weight=1)
        riga = ttk.Frame(fr)
        riga.grid(row=0, column=0, sticky="w")
        ttk.Label(riga, text=tr("sequence.procedure")).pack(side="left", padx=(0, 4))
        self._sigle = []
        for i in range(3):
            cb = ttk.Combobox(riga, state="readonly", width=5, values=list(gr.SIGLE))
            cb.current(0)
            cb.pack(side="left", padx=1)
            self._sigle.append(cb)
        self._eps = []
        for i in range(3):
            v = tk.IntVar(value=0)
            ttk.Checkbutton(riga, text=f"ε{i + 1}", variable=v).pack(side="left", padx=1)
            self._eps.append(v)
        self._btn = {}
        for chiave, azione in (("add", self.aggiungi), ("remove", self.rimuovi),
                               ("up", lambda: self.sposta(-1)), ("down", lambda: self.sposta(1))):
            b = ttk.Button(riga, text=tr(f"sequence.button.{chiave}"), command=azione)
            b.pack(side="left", padx=(6, 0))
            self._btn[chiave] = b
        colonne = ("passo", "procedura", "riga", "cumulativo", "disposizione")
        self._albero = ttk.Treeview(fr, columns=colonne, show="headings", height=8,
                                    selectmode="browse")
        larghezze = (50, 240, 120, 150, 300)
        for c, w in zip(colonne, larghezze):
            self._albero.heading(c, text=tr(f"sequence.col.{c}"))
            self._albero.column(c, width=w, stretch=(c == "disposizione"))
        self._albero.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        self._albero.bind("<<TreeviewSelect>>", lambda e: self._stati_successione())
        sb = ttk.Scrollbar(fr, orient="vertical", command=self._albero.yview)
        self._albero.configure(yscrollcommand=sb.set)
        sb.grid(row=1, column=1, sticky="ns", pady=(6, 0))
        rep = ttk.Frame(fr)
        rep.grid(row=2, column=0, sticky="w", pady=(6, 0))
        for chiave, azione in (("back", lambda: self.replay(-1)),
                               ("forward", lambda: self.replay(1)),
                               ("return", self.ritorno_compresso),
                               ("export", self.esporta_successione)):
            b = ttk.Button(rep, text=tr(f"sequence.button.{chiave}"), command=azione)
            b.pack(side="left", padx=(0, 6))
            self._btn[chiave] = b
        self._tappa_lbl = ttk.Label(rep, text="")
        self._tappa_lbl.pack(side="left", padx=(8, 0))
        self._replay = tk.Text(fr, height=6, wrap="word", font=("Consolas", 9),
                               relief="flat", background="#FAFCFF", state="disabled",
                               takefocus=True)
        self._replay.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        nb.add(fr, text=f" {tr('session.tab.sequence')} ")
        self._sequence_page = fr
        context_help.banner(fr, "A12", self.app._open_guide).grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=4)

    def _stati_successione(self):
        length = self.successione().lunghezza
        selected = self._selezionato()
        enabled = {"remove": selected is not None,
                   "up": selected is not None and selected > 0,
                   "down": selected is not None and selected < length - 1,
                   "back": self._passo > 0, "forward": self._passo < length,
                   "return": length > 0, "export": length > 0}
        for key, active in enabled.items():
            self._btn[key].state(["!disabled" if active else "disabled"])

    def successione(self) -> Successione:
        inp = self.app._sessione.input_di("successione")
        return Successione() if inp is None else E.successione_da_dati(inp)

    def _registra(self, s):
        self.app._sessione_nota("successione", s)
        self.aggiorna()

    def aggiungi(self, procedura=None):
        if procedura is None:
            procedura = ProceduraGioco(tuple(cb.get() for cb in self._sigle),
                                       tuple(v.get() for v in self._eps))
        self._registra(self.successione().aggiungi(procedura))

    def _selezionato(self):
        sel = self._albero.selection()
        return int(sel[0]) if sel else None

    def rimuovi(self):
        i = self._selezionato()
        if i is not None:
            self._registra(self.successione().rimuovi(i))

    def sposta(self, verso):
        i, s = self._selezionato(), self.successione()
        if i is not None and 0 <= i + verso < s.lunghezza:
            self._registra(s.sposta(i, i + verso))
            self._albero.selection_set(str(i + verso))
            self._stati_successione()

    def _aggiorna_successione(self):
        s = self.successione()
        self._albero.delete(*self._albero.get_children())
        for p in s.passi():
            proc = " ".join(p.procedura.mescolamenti) + " · ε=" + \
                "".join(map(str, p.procedura.rovesciamenti))
            self._albero.insert("", "end", iid=str(p.indice - 1), values=(
                p.indice, proc, f"#{p.numero_tavola}", f"C{p.indice} = #{p.numero_cumulativo}",
                _mazzo_breve(p.disposizione)))
        self._passo = min(self._passo, s.lunghezza)
        self._mostra_tappa(s)

    def _mostra_tappa(self, s):
        v = s.disposizioni()[self._passo]
        self._tappa_lbl.configure(text=tr("sequence.stage", k=self._passo, n=s.lunghezza))
        righe = [tr("sequence.deck", k=self._passo), " ".join(map(str, v))]
        if s.mazzo_iniziale != IDENTITA:
            righe += [tr("sequence.custom_deck"), " ".join(map(str, s.mazzo_iniziale))]
        self._scrivi(self._replay, righe)
        self._stati_successione()

    def replay(self, verso):
        s = self.successione()
        self._passo = max(0, min(s.lunghezza, self._passo + verso))
        self._mostra_tappa(s)

    def ritorno_compresso(self):
        s = self.successione()
        r = s.ritorno_procedura()
        self._passo = 0
        self._mostra_tappa(s)
        self._scrivi(self._replay, [
            tr("sequence.return", n=s.lunghezza, stages=3 * s.lunghezza,
               codes=" ".join(r.mescolamenti), row=r.numero_tavola),
            tr("sequence.origin_vs_path"),
            " ".join(map(str, s.ritorno_compresso()))])
        return r

    def esporta_successione(self, percorso=None):
        return self._esporta("successione", *archivio.righe_successione(self.successione()),
                             percorso)
