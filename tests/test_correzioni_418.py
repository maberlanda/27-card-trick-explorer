"""Regressioni corrette nella 4.1.8."""
import gc
import logging
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path

import pytest

from gioco27 import cli, i18n
from gioco27.core import cache, config, kronecker
from gioco27.gui import geometria

ROOT = Path(__file__).resolve().parents[1]
ESPRESSIONE_LUNGA = " o J o ".join(["(SCD_U x CSD_U x DCS_U)"] * 9)


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    cartella = tmp_path_factory.mktemp("profilo-418")
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "_CONFIG_DIR", cartella)
    mp.setattr(config, "_CONFIG_FILE", cartella / "config.json")
    mp.setattr(cache, "_CACHE_DIR", cartella / "cache")
    cfg = config.Config()
    cfg._data.update(ui_intro_done=True, livello="laboratorio", language="it")
    mp.setattr(config, "_instance", cfg)
    from gioco27.gui import app as modulo
    from conftest import radice_tk
    radice_tk().destroy()
    a = modulo.App()
    a.update()
    yield a
    if not a._closing:
        a.destroy()
    mp.undo()
    i18n.set_language("it")
    assert gc.isenabled()


def _calcola(app, testo):
    app._explorer_entry.delete("1.0", "end")
    app._explorer_entry.insert("1.0", testo)
    app._explorer_calc()
    app.update()


# ── errori imprevisti ────────────────────────────────────────────────────────

def test_errore_in_un_comando_va_nel_log_e_avvisa_una_volta(app, monkeypatch, caplog):
    from gioco27.gui import app as modulo
    avvisi = []
    monkeypatch.setattr(modulo.messagebox, "showerror", lambda *a, **k: avvisi.append(a))

    def rotto():
        raise ZeroDivisionError("prova")

    with caplog.at_level(logging.ERROR, logger="gioco27"):
        for _ in range(3):
            app.after(0, rotto)
        app.update()
    registrati = [r for r in caplog.records if r.exc_info and r.exc_info[0] is ZeroDivisionError]
    assert len(registrati) == 3
    assert len(avvisi) == 1 and "ZeroDivisionError" in avvisi[0][1]
    assert "gioco27.log" in avvisi[0][1]


def test_eccezioni_fuori_da_tk_vanno_nel_log(tmp_path):
    codice = ("import sys, threading\n"
              "from gioco27.core.log import registra_eccezioni_non_gestite as r\n"
              "r(); sys.stderr = None\n"
              "t = threading.Thread(target=lambda: 1/0); t.start(); t.join()\n"
              "raise LookupError('principale')\n")
    env = dict(os.environ, HOME=str(tmp_path), USERPROFILE=str(tmp_path),
               PYTHONDONTWRITEBYTECODE="1")
    assert subprocess.run([sys.executable, "-c", codice], cwd=ROOT, env=env).returncode == 1
    testo = (tmp_path / ".gioco27" / "gioco27.log").read_text(encoding="utf-8")
    assert "ZeroDivisionError" in testo and "LookupError" in testo


# ── esportazione per il libretto ─────────────────────────────────────────────

def test_export_explorer_con_espressione_lunga(app, tmp_path, monkeypatch):
    from gioco27.gui import export_contract, export_dialog
    _calcola(app, ESPRESSIONE_LUNGA)
    app._explorer_export()
    d = next(w for w in app.winfo_children() if isinstance(w, export_dialog.ExportDialog))
    monkeypatch.setattr(export_dialog.filedialog, "askdirectory", lambda **k: str(tmp_path))
    monkeypatch.setattr(export_contract, "_scegli", lambda *a: True)
    monkeypatch.setattr(export_contract.messagebox, "showinfo", lambda *a, **k: None)
    d._export_all()
    d.destroy()
    assert {p.name for p in tmp_path.iterdir()} == {
        "T_permutazione.tex", "T_cicli.tex", "T_frecce.svg", "T_analisi.txt"}
    for nome in ("T_permutazione.tex", "T_cicli.tex"):
        righe = (tmp_path / nome).read_text(encoding="utf-8").splitlines()
        assert righe[0].startswith("% ") and "⊗" in righe[0]
        assert not [r for r in righe if not r.startswith("%") and ("⊗" in r or "∘" in r)]
    assert "⊗" in (tmp_path / "T_analisi.txt").read_text(encoding="utf-8")


# ── garbage collector e thread Tk ────────────────────────────────────────────

def test_variabili_tk_mai_finalizzate_fuori_dal_thread_grafico(app, monkeypatch):
    import weakref
    assert not gc.isenabled()
    fuori = []
    originale = tk.Variable.__del__

    def spia(self):
        if threading.current_thread() is not threading.main_thread():
            fuori.append(self)
        originale(self)

    monkeypatch.setattr(tk.Variable, "__del__", spia)
    riferimenti = []
    for _ in range(100):
        finestra = tk.Toplevel(app)
        finestra.withdraw()
        finestra.ciclo = finestra
        finestra.variabile = tk.StringVar(finestra)
        riferimenti.extend((weakref.ref(finestra), weakref.ref(finestra.variabile)))
        finestra.destroy()
    del finestra
    t = threading.Thread(target=lambda: [[] for _ in range(200_000)])
    t.start()
    t.join()
    gc.collect()
    assert all(r() is None for r in riferimenti)
    assert not fuori


def test_raccolta_cicli_di_vita(monkeypatch):
    from gioco27.gui import raccolta
    from unittest.mock import Mock
    monkeypatch.setattr(raccolta, "_attive", 0)
    iniziale = gc.isenabled()
    try:
        gc.disable()
        raccolta.RaccoltaSulThreadTk(Mock()).chiudi()
        assert not gc.isenabled()
        gc.enable()
        for _ in range(10):
            a, b = [raccolta.RaccoltaSulThreadTk(Mock()) for _ in range(2)]
            a.chiudi()
            a.chiudi()
            assert not gc.isenabled()
            b.chiudi()
            assert gc.isenabled()
        radice = Mock()
        radice.after.side_effect = tk.TclError("timer")
        with pytest.raises(tk.TclError):
            raccolta.RaccoltaSulThreadTk(radice)
        assert gc.isenabled()
    finally:
        (gc.enable if iniziale else gc.disable)()


def test_la_raccolta_avviene_dal_ciclo_degli_eventi(app):
    raccolte = []
    gc.callbacks.append(lambda fase, info: raccolte.append(threading.current_thread()))
    try:
        zavorra = [[] for _ in range(100_000)]
        app.after_cancel(app._raccolta._timer)
        app._raccolta._passo()
        assert raccolte and set(raccolte) == {threading.main_thread()}
        del zavorra
    finally:
        gc.callbacks.pop()


# ── cache storica ────────────────────────────────────────────────────────────

def test_la_vecchia_cache_viene_rimossa_e_il_resto_no(tmp_path, monkeypatch):
    cartella = tmp_path / "cache"
    cartella.mkdir()
    monkeypatch.setattr(cache, "_CACHE_DIR", cartella)
    protetti = ("dec_appunti.json", "dec_a.pkl", "appunti.json",
                "dec_0123456789abcdef.json.bak", "dec_0123456789abcdef0.json")
    for nome in ("dec_3ccbcac0520b1253.json", "dec_0123456789abcdef.pkl", *protetti):
        (cartella / nome).write_text("x", encoding="utf-8")
    assert cache.rimuovi_cache_storica() == 2
    assert {p.name for p in cartella.iterdir()} == set(protetti)
    for nome in protetti:
        (cartella / nome).unlink()
    assert cache.rimuovi_cache_storica() == 0
    assert not cartella.exists()
    assert cache.rimuovi_cache_storica() == 0


def test_la_finestra_non_rivalida_le_decomposizioni(app, monkeypatch):
    from gioco27.gui import decomposition
    chiamate = []
    vera = kronecker.validate_decompositions
    monkeypatch.setattr(decomposition, "validate_decompositions", lambda *a: (
        chiamate.append(threading.current_thread()), vera(*a))[1])
    d = decomposition.DecompositionDialog(app, list(range(27)), list(range(27)))
    fine = threading.Event()
    app.after(20_000, fine.set)
    while not d._results and not fine.is_set():
        app.update()
    assert len(d._results) == 216 ** 2
    assert len(chiamate) == 1 and chiamate[0] is not threading.main_thread()
    d.destroy()


# ── finestra ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("testo,schermo,atteso", [
    ("1280x800", (0, 0, 1920, 1080), "1280x800"),
    ("1280x800+10+10", (0, 0, 1920, 1080), "1280x800+10+10"),
    ("1280x800+-8+-8", (0, 0, 1920, 1080), "1280x800+-8+-8"),
    ("1280x800+-1200+50", (-1920, 0, 3840, 1080), "1280x800+-1200+50"),
    ("1280x800+-1500+50", (0, 0, 1920, 1080), "1280x800"),      # monitor scollegato
    ("1280x800+2500+50", (0, 0, 1920, 1080), "1280x800"),
    ("1280x800+10+3000", (0, 0, 1920, 1080), "1280x800"),
    ("1280x800-8-8", (0, 0, 1920, 1080), "1280x800-8-8"),
    ("non valida", (0, 0, 1920, 1080), None),
])
def test_geometria_visibile(testo, schermo, atteso):
    assert geometria.geometria_visibile(testo, schermo) == atteso


def test_da_massimizzata_resta_la_geometria_normale():
    class Finestra:
        stato = "zoomed"

        def state(self):
            return self.stato

        def attributes(self, _nome):
            return 0

        def geometry(self):
            return "1920x1017+-8+-8"

    cfg, f = {"window_geometry": "1280x800+5+5"}, Finestra()
    geometria.ricorda(f, cfg)
    assert cfg == {"window_geometry": "1280x800+5+5", "window_zoomed": True}
    f.stato = "normal"
    geometria.ricorda(f, cfg)
    assert cfg == {"window_geometry": "1920x1017+-8+-8", "window_zoomed": False}


# ── sessioni ─────────────────────────────────────────────────────────────────

def test_sessione_riapre_la_sottoscheda_e_la_T(app, tmp_path):
    app._sessione_nuova()
    _calcola(app, "MSC o J")
    attesa = list(app._last_T_perm)
    app._seleziona_scheda("explorer")
    app._explorer_nb.select(app._sottoschede_explorer["matrice"])
    f = tmp_path / "s.json"
    app._sessione_salva(str(f))
    app._explorer_nb.select(app._sottoschede_explorer["numerico"])
    app._notify_T_changed(list(range(27)))
    # Stesso input dell'Explorer: la T va comunque ripristinata.
    assert app._sessione_carica(str(f)).verificato
    assert app._explorer_nb.select() == str(app._sottoschede_explorer["matrice"])
    assert app._last_T_perm == attesa


def test_nuova_sessione_senza_T_precedente(app):
    _calcola(app, "MSC")
    assert app._last_T_perm is not None
    app._sessione_nuova()
    assert app._last_T_perm is None and app._cycles_frame._perm is None


def test_reset_anteprima_presentazione(app):
    from gioco27.gui.presentation import PresentationWindow
    win = PresentationWindow(app)
    win.withdraw()
    app._presentation_win = win
    try:
        app._calcola_anteprima()
        assert win._steps
        app._sessione_nuova()
        assert not win._steps and app._prev_T_perm is None
        assert app._prev_export_btn.instate(["disabled"])
    finally:
        win.destroy()
        app._presentation_win = None


@pytest.mark.parametrize("origine", ["explorer", "simulatore", "tavola", "anteprima", "legacy"])
def test_origine_T_con_piu_strumenti(app, tmp_path, origine):
    app._sessione_nuova()
    sim = app._simulator_frame
    sim._card_var.set(3)
    sim._target_var.set(20)
    sim._find_sequence()
    _calcola(app, "MSC o J")
    if origine == "simulatore":
        sim._find_sequence()  # input invariato, cambia solo la T corrente
    elif origine == "tavola":
        from gioco27.core.gioco_reale import T_da_tabellone, mescolamenti_da_numero
        app._tavola_frame.vai_alla_riga(91)
        app._apri_nei_cicli(T_da_tabellone(mescolamenti_da_numero(91)))
    elif origine == "anteprima":
        app._prev_vars[0]["p0"].set("CSD_U")
        app._calcola_anteprima()
        app._prev_vars[0]["p0"].set("SDC_U")
    attesa = list(app._last_T_perm)
    fonte = app._T_source
    assert fonte == ("explorer" if origine == "legacy" else origine)
    path = tmp_path / "sessione.json"
    if origine == "legacy":
        app._sessione.imposta_presentazione("laboratorio", "cicli")
        app._sessione.salva(path)
    else:
        app._sessione_salva(path)
    eventi = app._sessione.cronologia.eventi
    esterni = app._sessione.cronologia.esterni
    app._sessione_nuova()
    assert app._sessione_carica(path).verificato
    assert app._T_source == fonte and app._last_T_perm == attesa
    assert list(app._cycles_frame._perm) == attesa
    assert app._sessione.cronologia.eventi == eventi
    assert app._sessione.cronologia.esterni[:-1] == esterni
    assert app._sessione.cronologia.esterni[-1]["tipo"] == "caricato"
    if origine == "anteprima":
        assert app._prev_vars[0]["p0"].get() == "CSD_U"


def test_annulla_ripristina_T(app):
    from gioco27.core.gioco_reale import T_da_tabellone, mescolamenti_da_numero
    app._sessione_nuova()
    _calcola(app, "MSC o J")
    prima = list(app._last_T_perm)
    app._tavola_frame.vai_alla_riga(91)
    seconda = T_da_tabellone(mescolamenti_da_numero(91))
    app._apri_nei_cicli(seconda)
    app._sessione_annulla()
    assert app._T_source == "explorer" and list(app._last_T_perm) == prima
    app._sessione_annulla()
    assert app._last_T_perm is None
    app._sessione_ripristina()
    app._sessione_ripristina()
    assert app._T_source == "tavola" and list(app._last_T_perm) == list(seconda)


# ── impostazioni ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("scala", [3.0, 1.45])
def test_salvare_le_impostazioni_non_cambia_cio_che_non_si_tocca(app, scala):
    from gioco27.gui import uifont
    app._cfg.commit({"help_font_scale": scala, "n_workers": None})
    dlg = app._open_settings()
    app.update()
    app._salva_impostazioni.invoke()
    app.update()
    assert not dlg.winfo_exists()
    assert app._cfg.get("help_font_scale") == scala
    assert app._cfg.get("n_workers") is None
    app._cfg.commit({"help_font_scale": 1.0})
    uifont.apply_scale(1.0, root=app)


# ── riga di comando ──────────────────────────────────────────────────────────

def _cli(*argomenti):
    env = {k: v for k, v in os.environ.items() if k != "DISPLAY"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, "-m", "gioco27", *map(str, argomenti)], cwd=ROOT,
                          env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)


@pytest.mark.parametrize("argomenti", [
    ("inesistente",), ("--json", "selftest"), ("esperimento.json",)])
def test_comando_sconosciuto_e_errore_d_uso(argomenti):
    r = _cli(*argomenti)
    assert r.returncode == 2 and "usage" in r.stderr and "Traceback" not in r.stderr


def test_property_all_rifiuta_cio_che_ignorerebbe(tmp_path, capsys):
    f = tmp_path / "x.json"
    assert cli.main(["property", "--all", "--out", str(f)]) == 2
    assert "--out" in capsys.readouterr().out and not f.exists()
    assert cli.main(["property", "--all", "--domain", "h"]) == 2


@pytest.mark.parametrize("argomenti", [
    [], ["--proc", "1,0", "--random", "3", "--seed", "1"], ["--proc", "1,0", "--seed", "1"]])
def test_sequence_vuole_una_sola_modalita(argomenti, capsys):
    assert cli.main(["sequence", *argomenti]) == 2
    assert "--random" in capsys.readouterr().out


def test_lang_con_uguale(capsys):
    try:
        assert cli.main(["property", "--lang=en", "inventata"]) == 3
        assert "unknown property" in capsys.readouterr().out
    finally:
        i18n.set_language("it")


def _simula(app):
    sim = app._simulator_frame
    sim._card_var.set(3)
    sim._target_var.set(20)
    sim._find_sequence()


@pytest.mark.parametrize("altra", [True, False])
def test_errore_explorer_salva_assenza_o_altra_fonte(app, tmp_path, altra):
    app._sessione_nuova()
    _simula(app)
    _calcola(app, "MSC o J")
    if altra:
        _simula(app)
    attesa = list(app._last_T_perm) if altra else None
    _calcola(app, "???")
    for fase in ("calcolo", "redo", "apertura"):
        if fase == "redo":
            app._sessione_annulla()
            assert app._T_source == "explorer"
            app._sessione_ripristina()
            # L'annullamento ha ripubblicato Explorer.
            attesa = None
        assert app._last_T_perm == attesa
        assert app._cycles_frame._perm is None if attesa is None else list(app._cycles_frame._perm) == attesa
        assert app._explorer_entry.get("1.0", "end-1c") == "???"
        assert app._exp_log.get("1.0", "end-1c").strip()
        if fase != "apertura":
            path = tmp_path / "errore.json"
            app._sessione_salva(path)
            app._sessione_nuova()
            assert app._sessione_carica(path).verificato


def test_cambio_t_senza_eventi_e_protezione_bozze(app, tmp_path, monkeypatch):
    from gioco27.gui import sessione_tab as gui
    monkeypatch.setattr(gui, "conferma_abbandono", lambda parent: "cancel")
    app._sessione_nuova()
    app._calcola_anteprima()
    assert not app._sessione_conferma_sostituzione()
    assert not app._sessione.cronologia.eventi
    app._sessione_salva(tmp_path / "anteprima.json")
    assert app._sessione_conferma_sostituzione()
    _simula(app)
    monkeypatch.setattr(gui.messagebox, "askokcancel", lambda *a, **k: False)
    app._sessione_salva(tmp_path / "sim.json")
    assert not app._sessione_conferma_sostituzione()
    app._sessione_nuova()
    _calcola(app, "MSC")
    _simula(app)
    app._sessione_salva(tmp_path / "due.json")
    eventi = app._sessione.cronologia.eventi
    app._seleziona_scheda("cicli")
    assert app._sessione_conferma_sostituzione()
    _calcola(app, "MSC")
    assert not app._sessione_conferma_sostituzione()
    assert app._sessione.cronologia.eventi == eventi


def test_cambio_sessione_preserva_calcoli_indipendenti(app, tmp_path, monkeypatch):
    from gioco27.services.analisi import servizio_analisi
    from gioco27.gui.distribution_tab import _compute_distribution_fast
    from gioco27.gui import sessione_tab as gui
    app._sessione_nuova()
    path = tmp_path / "vuota.json"
    app._sessione_salva(path)
    filtri = [dict(p0="SCD_U", p1="SCD_U", p2="SCD_U", j0="I_3", j1="I_3", j2="I_3")
              for _ in range(3)]
    rev = app._analisi_nuova_revisione()
    app._analisi_begin_work(rev, filtri)
    app._analisi_pubblica(servizio_analisi().da_filtri(filtri), rev)
    dist = app._distrib_frame
    risultato = dist._result = _compute_distribution_fast(n_workers=1)
    dist._show_results()
    monkeypatch.setattr(gui.messagebox, "askokcancel", lambda *a, **k: False)
    for nuova in (True, False):
        ric, lab, traccia = app._riconoscimento, app._laboratorio, app._shuffle_viewer
        app._explorer_entry.delete("1.0", "end")
        app._explorer_entry.insert("1.0", "MSC o J")
        traccia.load_formula()
        traccia.play()
        assert traccia._steps and traccia._playing
        assert not app._sessione_conferma_sostituzione()
        app._sessione_applica_strumento("riconoscimento", {"T": list(range(27))})
        lab._elenco.selection_clear(0, "end")
        lab._elenco.selection_set(1)
        lab._su_proprieta()
        assert ric._pi is not None and lab._verifica.proprieta != "separabile"
        if nuova:
            app._sessione_nuova()
        else:
            assert app._sessione_carica(path).verificato
        assert ric._pi is None and lab._verifica.proprieta == "separabile"
        assert not traccia._playing and not traccia._steps and traccia._traccia is None
        assert app._analisi_risultati and app._analisi_righe_raw and app._analisi_e_corrente(rev)
        assert dist._result is risultato


@pytest.mark.parametrize("sequenza", ["ES", "ST", "EST"])
def test_cronologia_storica_precede_il_ripiego(app, tmp_path, sequenza):
    app._sessione_nuova()
    for passo in sequenza:
        if passo == "E":
            _calcola(app, "MSC")
        elif passo == "S":
            _simula(app)
        else:
            app._tavola_frame._on_usa_T(list(range(27)))
    attesa = app._T_source
    assert attesa == ("simulatore" if sequenza.endswith("S") else "tavola")
    s = app._sessione
    s.imposta_annotazioni("nota", "ultimo evento estraneo")
    s.imposta_presentazione("laboratorio", "cicli")
    s.salva(tmp_path / "storico.json")
    assert app._sessione_carica(tmp_path / "storico.json").verificato
    assert app._T_source == attesa


def test_ripiego_senza_cronologia():
    from gioco27.gui.sessione_tab import SessioneMixin
    from gioco27.services.sessione import SessioneLavoro
    s = SessioneLavoro()
    stato = {"explorer": {}, "simulatore": {}}
    for scheda, attesa in (("simulatore", "simulatore"), ("cicli", "explorer")):
        s.imposta_presentazione("laboratorio", scheda)
        assert SessioneMixin._origine_salvata(s, stato) == attesa


def test_schema_digest_e_rifiuto_transazionale(app, tmp_path):
    import copy
    from gioco27.services import esperimento as e
    app._sessione_nuova()
    _calcola(app, "MSC")
    app._sessione_presentazione()
    prima = app._sessione.documento()
    app._calcola_anteprima()
    app._sessione_presentazione()
    seconda = app._sessione.documento()
    assert (prima["schema_version"], seconda["schema_version"]) == (1, 2)
    assert e.verifica_documento(prima).verificato and e.verifica_documento(seconda).verificato
    assert prima["digest"]["scientifico"] != seconda["digest"]["scientifico"]
    confronto = e.confronta(prima, seconda)
    assert "DIFFERENT_SCHEMA" in confronto and "SAME_SCIENTIFIC_CONTENT" in confronto
    for doc in (prima, seconda):
        for chiave in ("scientifico", "documento"):
            falso = copy.deepcopy(doc)
            falso["digest"][chiave] = "0" * 64
            assert not e.verifica_documento(falso).verificato
    corrente, t = app._sessione, list(app._last_T_perm)
    path = tmp_path / "invalido.json"

    def rifiuta(d, campo, codice="valore_non_valido"):
        d["digest"]["scientifico"] = e.digest_scientifico(d)
        d["digest"]["documento"] = e.digest_documento(d)
        path.write_bytes(e.json_canonico(d))
        r = app._sessione_carica(path)
        assert r.stato == e.Stato.CORRUPT and r.codice == codice
        assert r.diagnosi[0].campo == "$.presentazione." + campo
        assert app._sessione is corrente and app._last_T_perm == t

    stadi = seconda["presentazione"]["stadi_anteprima"]
    for valore in [None, stadi[:2], stadi * 2, [None] * 3, [stadi[0][:5]] * 3]:
        d = copy.deepcopy(seconda)
        d["presentazione"]["stadi_anteprima"] = valore
        rifiuta(d, "stadi_anteprima")
    for k in range(6):
        d = copy.deepcopy(seconda)
        d["presentazione"]["stadi_anteprima"][1][k] = "I_3" if k < 3 else "SCD_U"
        rifiuta(d, "stadi_anteprima")
    d = copy.deepcopy(seconda)
    del d["presentazione"]["stadi_anteprima"]
    rifiuta(d, "stadi_anteprima")
    for origine in ("simulatore", "altro", [], "laboratorio"):
        d["presentazione"]["origine_T"] = origine
        rifiuta(d, "origine_T")
    del d["presentazione"]["origine_T"]
    rifiuta(d, "origine_T", "campo_mancante")
    d = copy.deepcopy(seconda)
    d["presentazione"]["origine_T"] = "explorer"
    rifiuta(d, "stadi_anteprima")
    d = copy.deepcopy(prima)
    d["presentazione"]["origine_T"] = "explorer"
    rifiuta(d, "origine_T", "campo_sconosciuto")


def test_monitor_separati_e_dimensioni():
    schermo = (0, 0, 5760, 1440)
    aree = [(0, 0, 2560, 1400), (3840, 0, 1920, 1040), (-1920, 0, 1920, 1080)]
    for testo, attesa in [
        ("900x700+2700+100", "900x700+0+0"),
        ("900x700+200+-39", "900x700+0+0"),
        ("900x700+-1600+50", "900x700+-1600+50"),
        ("3840x2160+3900+10", "1904x1001+3840+0"),
        ("3840x2160+50+50", "2544x1361+0+0"),
    ]:
        assert geometria._colloca(testo, schermo, aree, (16, 39)) == attesa
    assert geometria._colloca("900x700+3900+10", schermo, aree[:1], (16, 39)) == "900x700+0+0"


def test_avvio_geometria_cache_e_hook(app, monkeypatch):
    from gioco27 import __main__
    from gioco27.core import log
    from gioco27.gui import app as gui
    avvio = threading.Event()
    monkeypatch.setattr(gui, "rimuovi_cache_storica", avvio.set)
    monkeypatch.setitem(app._cfg._data, "window_geometry", "956x632+15+30")
    monkeypatch.setitem(app._cfg._data, "window_zoomed", False)
    seconda = gui.App()
    try:
        seconda.update()
        assert avvio.wait(5)
        assert seconda.geometry().startswith("956x632+")
        seconda.geometry("968x650+20+40")
        seconda.update()
        normale = seconda.geometry()
        assert seconda._ultima_normale == normale
        monkeypatch.setattr(geometria, "massimizzata", lambda w: True)
        cfg = {}
        geometria.ricorda(seconda, cfg)
        assert cfg == {"window_zoomed": True, "window_geometry": normale}
    finally:
        seconda.destroy()
    chiamate = []
    monkeypatch.setattr(sys, "argv", ["gioco27", "--smoke-gui"])
    monkeypatch.setattr(log, "registra_eccezioni_non_gestite", lambda: chiamate.append("hook"))
    monkeypatch.setattr(__main__, "_smoke_gui", lambda: chiamate.append("gui"))
    __main__.main()
    assert chiamate == ["hook", "gui"]


def test_cache_non_segue_collegamenti(tmp_path, monkeypatch):
    from unittest.mock import Mock
    import stat
    cartella = Mock()
    cartella.is_dir.return_value = True
    cartella.lstat.return_value.st_file_attributes = 0
    monkeypatch.setattr(cache, "_CACHE_DIR", cartella)
    cartella.is_symlink.return_value = True
    assert cache.rimuovi_cache_storica() == 0
    cartella.iterdir.assert_not_called()
    cartella.is_symlink.return_value = False
    cartella.lstat.return_value.st_file_attributes = stat.FILE_ATTRIBUTE_REPARSE_POINT
    assert cache.rimuovi_cache_storica() == 0
    cartella.iterdir.assert_not_called()
    cartella.lstat.return_value.st_file_attributes = 0
    link = Mock()
    link.name = "dec_1234567890abcdef.json"
    link.lstat.return_value.st_mode = stat.S_IFLNK
    cartella.iterdir.return_value = [link]
    assert cache.rimuovi_cache_storica() == 0
    link.unlink.assert_not_called()
    if os.name == "posix":
        reale = tmp_path / "reale"
        reale.mkdir()
        bersaglio = tmp_path / "dati"
        bersaglio.write_bytes(b"ok")
        file_link = reale / link.name
        file_link.symlink_to(bersaglio)
        alias = tmp_path / "alias"
        alias.symlink_to(reale, target_is_directory=True)
        for directory in (alias, reale):
            monkeypatch.setattr(cache, "_CACHE_DIR", directory)
            assert cache.rimuovi_cache_storica() == 0
            assert file_link.is_symlink() and bersaglio.read_bytes() == b"ok"


def test_chiusura_durante_raccolta_e_figlio(monkeypatch):
    from unittest.mock import Mock
    from gioco27.gui import raccolta
    radice = Mock()
    iniziale = gc.isenabled()
    monkeypatch.setattr(raccolta, "_attive", 0)
    try:
        gc.enable()
        r = raccolta.RaccoltaSulThreadTk(radice)
        monkeypatch.setattr(gc, "get_count", lambda: (10**9, 0, 0))
        monkeypatch.setattr(gc, "collect", lambda *args: r.chiudi())
        r._passo()
        assert radice.after.call_count == 1 and gc.isenabled()
        raccolta._attiva()
        raccolta._dopo_fork()
        assert gc.isenabled() and raccolta._attive == 0
    finally:
        (gc.enable if iniziale else gc.disable)()


def test_solo_display_facoltativo_assente_salta(monkeypatch):
    from conftest import radice_tk
    from unittest.mock import Mock
    monkeypatch.delenv("CI", raising=False)
    for messaggio in ("init.tcl", "errore widget", "no display name and no $DISPLAY environment variable"):
        monkeypatch.setattr(tk, "Tk", Mock(side_effect=tk.TclError(messaggio)))
        with pytest.raises(pytest.skip.Exception if messaggio.startswith("no display") else tk.TclError):
            radice_tk()
    monkeypatch.setenv("CI", "true")
    with pytest.raises(tk.TclError):
        radice_tk()


def test_libretto_limite_decomposizioni():
    from gioco27.gui.export_dialog import ExportDialog
    d = object.__new__(ExportDialog)
    d._expression = "I"
    tutte = kronecker.find_all_kron_decompositions(list(range(27)))
    assert len(tutte) == 46656
    prima = i18n.get_language()
    try:
        for lingua in ("it", "en"):
            i18n.set_language(lingua)
            for inversa in (False, True):
                d._decomposition_context = {"inverse": inversa}
                for n in (0, 1, 200, 201, len(tutte)):
                    d._decomps = tutte[:n]
                    tex = d._latex_decomp("T")
                    assert tex.count(r"\multicolumn{4}{c}") == int(n > 200)
                    assert tex.count(r"\scriptscriptstyle") == min(n, 200) * 3
                    for riga in tex.splitlines():
                        assert riga.count("{") == riga.count("}")
    finally:
        i18n.set_language(prima)
