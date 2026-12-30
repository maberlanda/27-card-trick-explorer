"""EXP-01 — integrita' e recupero delle sessioni nella finestra.

Applicazione reale. I dialoghi di sistema (scelta del file, avvisi) sono
sostituiti; le conferme del programma si provano sia sostituite sia vere.
"""
import copy
import io
import json
import tkinter as tk
from tkinter import ttk

import pytest

from gioco27 import cli, i18n
from gioco27.core import cache, config
from gioco27.gui import dialoghi_stato, sessione_tab
from gioco27.services import archivio, esperimento as E
from gioco27.services.procedure import ProceduraGioco, servizio_procedure
from gioco27.services.sessione import SessioneLavoro

A = "(SCD_U x SDC_U x SDC_U) o MSC"
B = "(CDS_U x SCD_U x SCD_U) o MSC"


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    cartella = tmp_path_factory.mktemp("profilo-exp01")
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "_CONFIG_DIR", cartella)
    mp.setattr(config, "_CONFIG_FILE", cartella / "config.json")
    mp.setattr(cache, "_CACHE_DIR", cartella / "cache")
    cfg = config.Config()
    cfg._data.update(ui_intro_done=True, livello="laboratorio", language="it")
    mp.setattr(config, "_instance", cfg)
    i18n.set_language("it")
    from conftest import radice_tk
    from gioco27.gui import app as modulo
    radice_tk().destroy()
    a = modulo.App()
    a.update()
    yield a
    if not a._closing:
        a.destroy()
    mp.undo()
    i18n.set_language("it")


@pytest.fixture
def finestra(app, monkeypatch):
    app._sessione_nuova()
    d = app._open_sessione()
    d._scrivi(d._esito, [])
    monkeypatch.setattr(sessione_tab.messagebox, "showerror",
                        lambda *a, **k: pytest.fail(f"errore inatteso: {a}"))
    app.update()
    return d


def _testo(w):
    return w.get("1.0", "end-1c")


def _explorer(app, testo):
    app._explorer_entry.delete("1.0", "end")
    app._explorer_entry.insert("1.0", testo)
    app._explorer_calc()
    app.update()


def _cli(*argomenti):
    flusso = io.StringIO()
    codice = cli.main([*map(str, argomenti), "--json"], flusso)
    return codice, json.loads(flusso.getvalue())


# ═══════════════════════════ ROB-01 — salvataggio ════════════════════════════

@pytest.fixture
def oltre(app, finestra, monkeypatch, tmp_path):
    """Sessione salvata, poi cresciuta oltre un limite abbassato per la prova."""
    _explorer(app, A)
    f = tmp_path / "sessione.json"
    assert finestra.salva_come(f) == f
    _explorer(app, B)
    finestra._nota.insert("1.0", "nota però lunga " * 400)
    app.update()
    ridotto = SessioneLavoro()
    ridotto.registra("explorer", {"testo": B})
    ridotto.imposta_annotazioni("", _testo(finestra._nota))
    limite = len(E.json_canonico(ridotto._documento(ridotto.annotazioni, None, ()))) + 1000
    monkeypatch.setitem(E.LIMITI, "byte", limite)
    return f


@pytest.mark.parametrize("scelta", ["annulla", "nessun file", "copia"])
def test_oltre_il_limite_si_annulla_o_si_copia(app, finestra, oltre, monkeypatch, tmp_path, scelta):
    f, copia = oltre, tmp_path / "copia.json"
    prima, richieste = f.read_bytes(), []

    def conferma(parent, errore, numeri):
        richieste.append((errore.dati, numeri))
        return scelta != "annulla"
    monkeypatch.setattr(sessione_tab, "conferma_copia", conferma)
    monkeypatch.setattr(sessione_tab.filedialog, "asksaveasfilename",
                        lambda **k: str(copia) if scelta == "copia" else "")
    sessione = app._sessione
    assert finestra.salva() is None
    assert richieste[0][0]["byte"] > richieste[0][0]["massimo"] == E.LIMITI["byte"]
    assert richieste[0][1] == sessione.cronologia.numeri
    # in ogni caso l'originale e la sessione completa restano come erano
    assert f.read_bytes() == prima and app._sessione is sessione
    assert sessione.percorso == str(f) and app._sessione_modificata()
    assert "●" in finestra._stato_lbl.cget("text")
    assert copia.exists() == (scelta == "copia")
    if scelta == "copia":
        doc = archivio.carica_documento(copia).documento
        assert doc["cronologia"] is None and doc["voci"][0]["input"] == {"testo": B}
        assert doc["annotazioni"]["nota"] == _testo(finestra._nota)
        assert "non è stata salvata" in _testo(finestra._esito)
    # neppure la copia permette di abbandonare la sessione come se fosse salvata
    monkeypatch.setattr(sessione_tab, "conferma_abbandono", lambda _: "save")
    assert not app._sessione_conferma_sostituzione()


def test_copia_non_riuscita_spiegata(app, finestra, oltre, monkeypatch):
    errori = []
    monkeypatch.setattr(sessione_tab.messagebox, "showerror", lambda *a, **k: errori.append(a))
    monkeypatch.setattr(sessione_tab, "conferma_copia", lambda *a: True)
    monkeypatch.setattr(sessione_tab.filedialog, "asksaveasfilename", lambda **k: str(oltre))
    prima = oltre.read_bytes()
    assert finestra.salva() is None
    assert oltre.read_bytes() == prima
    assert "diverso da quello della sessione" in errori[0][1]
    assert "copia_su_originale" not in errori[0][1]


@pytest.mark.parametrize("lingua", ["it", "en"])
@pytest.mark.parametrize("conferma", [True, False])
def test_dialoghi_veri(app, finestra, lingua, conferma):
    """Testo completo, Annulla predefinito, risposta corretta dei due pulsanti."""
    i18n.set_language(lingua)
    visti = []

    def rispondi():
        dlg = [w for w in finestra.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        etichetta, riga = dlg.winfo_children()
        bottoni = [w for w in riga.winfo_children() if isinstance(w, ttk.Button)]
        visti.append((etichetta.cget("text"), len(bottoni)))
        dlg.update_idletasks()
        assert dlg.winfo_reqheight() < 600
        bottoni[0 if conferma else 1].invoke()
    dati = {"byte": 6_123_783, "massimo": 5_242_880}
    atteso = i18n.format_integer(6_123_783)
    try:
        finestra.after(50, rispondi)
        assert dialoghi_stato.conferma_recupero(finestra, "vecchio.json", dati) is conferma
        finestra.after(50, rispondi)
        assert dialoghi_stato.conferma_copia(
            finestra, E.DocumentoTroppoGrande("troppo_grande", "$", **dati),
            {"annullabili": 41, "ripristinabili": 42, "esterni": 43}) is conferma
    finally:
        i18n.set_language("it")
    assert [n for _, n in visti] == [2, 2] and all(atteso in t for t, _ in visti)
    assert "vecchio.json" in visti[0][0] and all(x in visti[1][0] for x in ("41", "42", "43"))


# ═══════════════════════════ ROB-01 — recupero ═══════════════════════════════

@pytest.mark.parametrize("consenti", [False, True])
def test_apertura_oltre_il_limite(app, finestra, monkeypatch, tmp_path, consenti):
    s = SessioneLavoro()
    s.registra("explorer", {"testo": A})
    s.registra("explorer", {"testo": B})
    s.imposta_annotazioni("vecchio", "nota " * 500)
    f = tmp_path / "vecchio.json"
    s.salva(f)
    prima, richieste = f.read_bytes(), []
    monkeypatch.setitem(E.LIMITI, "byte", len(prima) - 1)
    monkeypatch.setattr(sessione_tab, "conferma_recupero",
                        lambda p, nome, dati: richieste.append((nome, dati)) or consenti)
    corrente = app._sessione
    r = finestra.apri(f)
    assert richieste == [("vecchio.json", {"byte": len(prima), "massimo": len(prima) - 1})]
    esito = _testo(finestra._esito)
    if not consenti:
        assert r.recuperabile and app._sessione is corrente
        assert "danneggiato" not in esito and "limite ordinario" in esito
        return
    assert r.verificato and app._sessione.id == s.id and "VERIFIED" in esito
    assert _testo(app._explorer_entry) == B and finestra._titolo_var.get() == "vecchio"
    finestra.verifica()                                      # si verifica anche se non si salva
    assert "VERIFIED" in _testo(finestra._esito)
    assert "non si può salvare per intero" in _testo(finestra._esito)
    monkeypatch.setattr(sessione_tab, "conferma_copia", lambda *a: False)
    assert finestra.salva() is None and f.read_bytes() == prima


def test_oltre_il_secondo_limite_nessuna_domanda(app, finestra, monkeypatch, tmp_path):
    f = tmp_path / "enorme.json"
    f.write_bytes(b" " * 300)
    monkeypatch.setitem(E.LIMITI, "byte", 100)
    monkeypatch.setitem(E.LIMITI, "byte_recupero", 200)
    monkeypatch.setattr(sessione_tab, "conferma_recupero", lambda *a: pytest.fail("domanda"))
    assert finestra.apri(f).codice == "oltre_limite_recupero"


def test_cronologia_interrotta_non_adottata(app, finestra, tmp_path):
    s = SessioneLavoro()
    for testo in (A, B, "MSC"):
        s.registra("explorer", {"testo": testo})
    d = json.loads(E.json_canonico(s.documento()))
    del d["cronologia"]["eventi"][1]
    d["digest"]["documento"] = E.digest_documento(d)
    f = tmp_path / "interrotta.json"
    f.write_bytes(E.json_canonico(d))
    _explorer(app, A)
    app._sessione_salva(tmp_path / "corrente.json")
    prima = (app._sessione, app._last_T_perm, _testo(app._explorer_entry))
    r = finestra.apri(f)
    assert (r.stato, r.codice) == (E.Stato.CORRUPT, "cronologia_interrotta")
    assert (app._sessione, app._last_T_perm, _testo(app._explorer_entry)) == prima
    assert "interrotta" in _testo(finestra._esito)
    assert _cli("validate", f)[1]["result"]["codice"] == r.codice


# ═══════════════════════════ BUG-01 — espressioni ════════════════════════════

def _espressione(lunghezza):
    testo = "MSC o " * ((lunghezza - 3) // 6) + "MSC"
    return testo.replace(" o ", " " * (1 + lunghezza - len(testo)) + "o ", 1)


def test_espressione_ai_limiti(app, finestra, tmp_path):
    ammessa, rifiutata = _espressione(4096), _espressione(4097)
    _explorer(app, ammessa)
    assert app._explorer_last_result["ok"]
    assert app._sessione.input_di("explorer") == {"testo": ammessa}
    risultato, T, eventi = (app._explorer_last_result, list(app._last_T_perm),
                            app._sessione.cronologia.numero_eventi)
    app._explorer_entry.delete("1.0", "end")
    app._explorer_entry.insert("1.0", rifiutata)
    app.update()
    app._explorer_calc()
    assert "4 097" in app._explorer_status.get() and "4 096" in app._explorer_status.get()
    # il lavoro precedente resta visibile, registrato e salvabile
    assert app._explorer_last_result is risultato and app._last_T_perm == T
    assert app._sessione.input_di("explorer") == {"testo": ammessa}
    assert app._sessione.cronologia.numero_eventi == eventi
    f = tmp_path / "e.json"
    assert finestra.salva_come(f) == f
    assert finestra.apri(f).verificato and _testo(app._explorer_entry) == ammessa


def test_verifica_e_salvataggio_spiegano_il_rifiuto(app, finestra, monkeypatch, tmp_path):
    finestra._nota.insert("1.0", "x" * (E.LIMITI["nota"] + 1))
    finestra.applica_annotazioni()
    finestra.verifica()                                      # prima: eccezione non gestita
    esito = _testo(finestra._esito)
    assert "20 001" in esito and "20 000" in esito
    errori = []
    monkeypatch.setattr(sessione_tab.messagebox, "showerror", lambda *a, **k: errori.append(a))
    assert finestra.salva_come(tmp_path / "e.json") is None
    assert "20 001" in errori[0][1] and "$.annotazioni" not in errori[0][1]
    assert not (tmp_path / "e.json").exists()


def test_annulla_verso_una_vecchia_espressione_troppo_lunga(app, finestra, tmp_path):
    s = SessioneLavoro()
    stato = s.cronologia.stato
    stato["scientifico"]["explorer"] = {"testo": _espressione(5000)}
    s.cronologia.registra("modifica", "explorer", stato)
    s.registra("explorer", {"testo": A})
    f = tmp_path / "vecchio.json"
    s.salva(f)
    assert finestra.apri(f).verificato and app._T_source == "explorer"
    finestra.annulla()
    assert len(_testo(app._explorer_entry)) == 5000
    assert app._explorer_last_result is None and app._last_T_perm is None
    finestra.ripristina()
    assert _testo(app._explorer_entry) == A and app._explorer_last_result["ok"]


# ═══════════════════════════ BUG-04 — Pulisci ════════════════════════════════

@pytest.mark.parametrize("modo", ["pulisci", "calcola vuoto"])
def test_pulisci_persiste_e_si_annulla(app, finestra, tmp_path, modo):
    _explorer(app, A)
    T = list(app._last_T_perm)
    if modo == "pulisci":
        app._explorer_clear()
    else:
        _explorer(app, "")
    assert "explorer" not in app._sessione.stato_scientifico
    assert app._last_T_perm is None and app._T_source is None
    finestra.annulla()
    assert _testo(app._explorer_entry) == A and app._last_T_perm == T
    eventi = app._sessione.cronologia.numero_eventi
    finestra.ripristina()
    assert _testo(app._explorer_entry) == "" and app._last_T_perm is None
    assert app._sessione.cronologia.numero_eventi == eventi
    f = tmp_path / "e.json"
    finestra.salva_come(f)
    _explorer(app, B)
    app._sessione_salva(tmp_path / "altra.json")
    assert finestra.apri(f).verificato
    assert _testo(app._explorer_entry) == "" and "explorer" not in app._sessione.stato_scientifico
    finestra.annulla()                                       # la cronologia salvata la riporta
    assert _testo(app._explorer_entry) == A


def test_pulisci_non_tocca_la_t_di_un_altra_vista(app, finestra):
    _explorer(app, A)
    app._tavola_frame._on_usa_T(list(range(27)))
    app._explorer_clear()
    assert app._T_source == "tavola" and app._last_T_perm == list(range(27))
    n = app._sessione.cronologia.numero_eventi
    app._explorer_clear()                                    # gia' vuoto: nessun evento
    assert app._sessione.cronologia.numero_eventi == n


# ═══════════════════════════ BUG-03 — mazzo iniziale ═════════════════════════

def _cammino(procedure, mazzo):
    """Oracolo carta per carta: le disposizioni v0 … vN."""
    tappe = [list(mazzo)]
    for p in procedure:
        T, dopo = servizio_procedure().trasformazione(p), [None] * 27
        for posizione, carta in enumerate(tappe[-1]):
            dopo[T[posizione]] = carta
        tappe.append(dopo)
    return tappe


def test_mazzo_rovesciato_in_ogni_fase(app, finestra, tmp_path):
    P = [ProceduraGioco(("SCD", "SDC", "CSD"), (1, 0, 1)), ProceduraGioco.da_identificatore(100, 0),
         ProceduraGioco.da_identificatore(91, 5)]
    mazzo = list(reversed(range(27)))
    f = tmp_path / "rovesciato.json"
    archivio.salva_documento(E.crea_documento({"successione": {
        "procedure": [E.procedura_in_dati(p) for p in P], "mazzo_iniziale": mazzo,
        "generatore": None}}), f)

    def controlla(procedure):
        tappe = _cammino(procedure, mazzo)
        inp = app._sessione.input_di("successione")
        assert inp["mazzo_iniziale"] == mazzo
        assert inp["procedure"] == [E.procedura_in_dati(p) for p in procedure]
        righe = [finestra._albero.item(i)["values"][4] for i in finestra._albero.get_children()]
        assert righe == [" ".join(map(str, v[:9])) + " …" for v in tappe[1:]]
        finestra._passo = 0
        for k, tappa in enumerate(tappe):
            finestra.replay(0 if k == 0 else 1)
            mostrato = _testo(finestra._replay).splitlines()
            assert mostrato[1] == " ".join(map(str, tappa))
            assert mostrato[2] == i18n.tr("sequence.custom_deck")
            assert mostrato[3] == " ".join(map(str, mazzo))
        finestra.ritorno_compresso()
        assert _testo(finestra._replay).splitlines()[-1] == " ".join(map(str, mazzo))
        g = tmp_path / "corrente.json"
        app._sessione_salva(g)
        voce = _cli("replay", g)[1]["result"]["voci"][0]["risultato"]
        assert voce["mazzo_finale"] == tappe[-1]

    assert finestra.apri(f).verificato
    controlla(P)
    nuova = ProceduraGioco(("CDS", "SCD", "DCS"), (0, 1, 0))
    finestra.aggiungi(nuova)
    controlla([*P, nuova])
    finestra._albero.selection_set("3")
    finestra.sposta(-1)
    controlla([P[0], P[1], nuova, P[2]])
    finestra._albero.selection_set("0")
    finestra.rimuovi()
    controlla([P[1], nuova, P[2]])
    for attese in ([P[0], P[1], nuova, P[2]], [*P, nuova], P):
        finestra.annulla()
        controlla(attese)
    finestra.ripristina()
    controlla([*P, nuova])
    g = tmp_path / "riaperto.json"
    app._sessione_salva(g)
    app._sessione_nuova()
    assert finestra.apri(g).verificato
    controlla([*P, nuova])
    while finestra._albero.get_children():                    # il mazzo resta senza procedure
        finestra._albero.selection_set("0")
        finestra.rimuovi()
    controlla([])
    finestra.aggiungi(P[1])
    controlla([P[1]])


def test_successione_ordinata_come_prima(app, finestra):
    finestra.aggiungi(ProceduraGioco.da_identificatore(100, 0))
    assert app._sessione.input_di("successione")["mazzo_iniziale"] is None
    assert i18n.tr("sequence.custom_deck") not in _testo(finestra._replay)
    finestra._albero.selection_set("0")
    finestra.rimuovi()
    assert app._sessione.input_di("successione") is None


# ═══════════════════════════ UX-07 — Ctrl+Z nella nota ═══════════════════════

def _fuoco(d, w):
    d._schede.select(0)
    d.deiconify()
    d.lift()
    w.focus_force()
    d.update()
    assert str(d.focus_get()) == str(w)


def test_ctrl_z_nella_nota_annulla_solo_il_testo(app, finestra):
    _explorer(app, A)
    _explorer(app, B)
    stato = app._sessione.stato_scientifico
    eventi = app._sessione.cronologia.a_dati()
    d = finestra
    _fuoco(d, d._nota)
    d._nota.insert("insert", "prima ")
    d._nota.edit_separator()
    d._nota.insert("insert", "seconda")
    d.update()
    d._nota.event_generate("<Control-z>")
    d.update()
    assert _testo(d._nota) == "prima "
    assert app._sessione.annotazioni_visibili["nota"] == "prima "
    d._nota.event_generate("<<Redo>>")
    d.update()
    assert _testo(d._nota) == "prima seconda"
    _fuoco(d, d._titolo)
    d._titolo.event_generate("<Control-z>")
    d._titolo.event_generate("<Control-y>")
    d.update()
    assert app._sessione.stato_scientifico == stato
    assert app._sessione.cronologia.a_dati() == eventi and _testo(app._explorer_entry) == B
    # fuori dal testo la scorciatoia agisce ancora sull'esperimento
    _fuoco(d, d._pulsanti["verify"])
    d._pulsanti["verify"].event_generate("<Control-z>")
    d.update()
    assert app._sessione.input_di("explorer") == {"testo": A} and _testo(app._explorer_entry) == A


def test_ctrl_z_non_riporta_la_nota_di_un_altra_sessione(app, finestra, tmp_path):
    d = finestra
    d._nota.insert("1.0", "nota della prima sessione")
    d.update()
    app._sessione_salva(tmp_path / "prima.json")
    altra = SessioneLavoro()
    altra.imposta_annotazioni("", "nota della seconda")
    altra.salva(tmp_path / "seconda.json")
    assert d.apri(tmp_path / "seconda.json").verificato
    _fuoco(d, d._nota)
    for _ in range(3):
        d._nota.event_generate("<Control-z>")
        d.update()
    assert _testo(d._nota) == "nota della seconda"
    assert not app._sessione_modificata()


# ═══════════════════════════ UX-08 — discrepanze ═════════════════════════════

@pytest.mark.parametrize("quante", [3, 20, 25])
def test_conteggio_delle_discrepanze(finestra, quante):
    diagnosi = tuple(E.Discrepanza("v1", f"campo{i}", i, i + 1) for i in range(quante))
    finestra.mostra_rapporto(E.RapportoVerifica(E.Stato.MISMATCH, "risultato_diverso", diagnosi))
    righe = _testo(finestra._esito).splitlines()
    assert sum(r.startswith("  v1 · campo") for r in righe) == min(quante, 20)
    conteggio = next(r for r in righe if r.startswith("Discrepanze: "))
    assert f"Discrepanze: {quante}." in conteggio
    assert ("altre 5" in conteggio) == (quante == 25)


def test_input_rifiutato_non_perso_in_silenzio(app, finestra, monkeypatch):
    prima = copy.deepcopy(app._sessione.cronologia.a_dati())
    app.status_var.set("")
    monkeypatch.setattr(app, "_sessione_leggi", lambda *a: {"testo": _espressione(4097)})
    assert app._sessione_nota("explorer") is None
    assert "4 097" in app.status_var.get() and app._sessione.cronologia.a_dati() == prima
