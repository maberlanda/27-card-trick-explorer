"""Leggibilità, Pratica e correzioni collegate (EXP-02B).

Ogni prova riguarda un difetto corretto: contrasto e segni, caselle, domande ed
esito della Pratica, comandi raggiungibili a 1280×720, nome delle classi
laterali, Riconoscimento con ingressi non validi, conferma della tavola di
Cayley, limite del PDF delle matrici.

Il contrasto è calcolato sui colori dichiarati dai componenti: non sostituisce
il controllo a vista.
"""
import pathlib
from tkinter import ttk

import pytest

from gioco27 import i18n
from gioco27.core import config, gioco_reale as gr, parallel
from gioco27.core.constants import PERM3_COLORS
from gioco27.gui import cayley_dialog, stile
from gioco27.gui.pratica_reale import GESTI_CONSEGUENZE
from gioco27.gui.scorrimento import area_di

RADICE = pathlib.Path(__file__).resolve().parents[1]
SOGLIA = 4.5


def _contrasto(a, b):
    def luminanza(colore):
        canali = [int(colore[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
                   for c in canali)
        return .2126 * r + .7152 * g + .0722 * b
    x, y = sorted((luminanza(a), luminanza(b)), reverse=True)
    return (x + .05) / (y + .05)


def _esadecimale(widget, colore):
    return "#" + "".join(f"{c // 257:02x}" for c in widget.winfo_rgb(colore))


def _contrasto_etichetta(w):
    return _contrasto(_esadecimale(w, w.cget("fg")), _esadecimale(w, w.cget("bg")))


def _tag_sotto_soglia(testo):
    """I segni di stile di un Text usati davvero e sotto la soglia."""
    fondo = _esadecimale(testo, testo.cget("background"))
    return [(tag, testo.tag_cget(tag, "foreground")) for tag in testo.tag_names()
            if testo.tag_ranges(tag) and testo.tag_cget(tag, "foreground")
            and _contrasto(_esadecimale(testo, testo.tag_cget(tag, "foreground")),
                           _esadecimale(testo, testo.tag_cget(tag, "background"))
                           if testo.tag_cget(tag, "background") else fondo) < SOGLIA]


@pytest.fixture(scope="module", params=("it", "en"))
def app(request, tmp_path_factory):
    """La finestra vera a 1280×720, una volta per lingua."""
    from conftest import radice_tk
    radice_tk().destroy()                      # senza schermo la prova si salta
    precedente = i18n.get_language()
    cartella = tmp_path_factory.mktemp("leggibilita")
    patch = pytest.MonkeyPatch()
    patch.setattr(config, "_CONFIG_DIR", cartella)
    patch.setattr(config, "_CONFIG_FILE", cartella / "config.json")
    cfg = config.Config()
    cfg._data.update(language=request.param, livello="laboratorio",
                     ui_intro_done=True, use_parallel=False)
    patch.setattr(config, "_instance", cfg)
    from gioco27.gui.app import App
    finestra = App()
    finestra.geometry("1280x720")
    finestra.deiconify()
    finestra.update()
    yield finestra
    finestra.destroy()
    patch.undo()
    i18n.set_language(precedente)


# ═══════════════════════════ T01 — contrasto e segni ════════════════════════

def test_t01_colori_comuni_leggibili():
    fondi = (stile.SFONDO, stile.SFONDO_RISULTATO, "#FFFFFF", "#F0F0F0")
    for nome in ("TESTO", "TESTO_TENUE", "RISULTATO", "AVVISO", "MOSSO"):
        for fondo in fondi:
            assert _contrasto(getattr(stile, nome), fondo) >= SOGLIA, (nome, fondo)
    for fondo in (stile.EVIDENZA, stile.CARTA_SCELTA):
        assert _contrasto(stile.TESTO, fondo) >= SOGLIA
    assert len(set(stile.TINTE_CICLI)) >= 6         # lunghezze diverse in 27 carte
    for tinta in stile.TINTE_CICLI:                 # come testo e come sfondo
        assert _contrasto(tinta, stile.SFONDO_RISULTATO) >= SOGLIA, tinta
        assert _contrasto("#FFFFFF", tinta) >= SOGLIA, tinta
    for nome, tinta in PERM3_COLORS.items():        # legenda in fondo alla finestra
        assert _contrasto(tinta, stile.SFONDO) >= SOGLIA, nome


def test_t01_mescolamento_leggibile_e_con_segno(app):
    app._seleziona_scheda("explorer")
    app._explorer_nb.select(app._sottoschede_explorer["mescolamento"])
    vista = app._shuffle_viewer
    app._explorer_entry.delete("1.0", "end")
    app._explorer_entry.insert("1.0", "MSC")
    vista.load_formula()
    vista.step_once()
    app.update()
    celle = [c for riga in vista._cell_labels for c in riga]
    for etichetta in celle + vista._inv_labels:
        assert _contrasto_etichetta(etichetta) >= SOGLIA, etichetta.cget("text")
    # la posizione cambiata si riconosce anche senza il colore
    for gruppo in (celle, vista._inv_labels):
        mosse = [c for c in gruppo if c.cget("bg") == stile.EVIDENZA]
        assert mosse
        assert all(c.cget("text").startswith(stile.SEGNO_MOSSA) for c in mosse)
        assert not any(c.cget("text").startswith(stile.SEGNO_MOSSA)
                       for c in gruppo if c not in mosse)
    vista.clear_all()
    app._explorer_clear()


def test_t01_cicli_e_simulatore_leggibili(app):
    # un punto fisso e cicli di lunghezza 2, 3, 4, 5, 6 e 6: sei tinte insieme
    perm, inizio = list(range(27)), 1
    for lunghezza in (2, 3, 4, 5, 6, 6):
        for i in range(lunghezza):
            perm[inizio + i] = inizio + (i + 1) % lunghezza
        inizio += lunghezza
    app._cycles_frame.set_permutation(perm)
    assert app._cycles_frame._cycles_txt.tag_ranges("fixed")
    assert _tag_sotto_soglia(app._cycles_frame._cycles_txt) == []
    sim = app._simulator_frame
    sim._card_var.set(5)
    sim._target_var.set(18)
    sim._find_sequence()
    assert sim._istr_txt.tag_ranges("result")
    assert _tag_sotto_soglia(sim._istr_txt) == []


# ═══════════════════ T02 — sfondi, caselle e stato dei filtri ═══════════════

def test_t02_sfondi_uniformi_e_spunta(app):
    s = ttk.Style(app)
    for nome in ("TFrame", "TLabel", "TLabelframe", "TLabelframe.Label",
                 "TNotebook", "TCheckbutton", "TRadiobutton"):
        assert s.lookup(nome, "background") == stile.SFONDO, nome
    assert "Gioco27.Checkbutton.indicator" in str(s.layout("TCheckbutton"))
    vuota, piena, vuota_spenta, piena_spenta = app._immagini_caselle

    def pixel(immagine):
        return {immagine.get(x, y) for x in range(immagine.height())
                for y in range(immagine.height())}
    assert (255, 255, 255) in pixel(piena)           # il segno bianco c'è
    assert pixel(vuota) != pixel(piena) != pixel(piena_spenta) != pixel(vuota_spenta)


def test_t02_i_filtri_dicono_quanti_valori_sono_inclusi(app):
    filtri = app.filter_frames[0]
    filtri.reset()
    for nome, sfondo in (("P0", stile.SFONDO_P), ("J0", stile.SFONDO_J)):
        fisso, caselle = filtri._vars[nome]
        etichetta = filtri._inclusi[nome]
        assert str(etichetta.cget("background")) == sfondo
        for _, scelta in caselle:
            scelta.set(True)
        filtri._scrivi_inclusi(nome)
        assert etichetta.cget("text") == i18n.tr(
            "filter.included", count=len(caselle), total=len(caselle))
        filtri._caselle[nome][0].invoke()
        assert etichetta.cget("text") == i18n.tr(
            "filter.included", count=len(caselle) - 1, total=len(caselle))
        fisso.set(caselle[1][0])
        assert etichetta.cget("text") == i18n.tr(
            "filter.included.fixed", value=caselle[1][0])
    filtri.reset()


# ═══════════════════════════ T03 — la Pratica ═══════════════════════════════

def _prepara(app, modo, carta=5, bersaglio=18):
    app._seleziona_scheda("simulatore")
    sim = app._simulator_frame
    sim.reset()
    sim._notebook.select(str(sim._practice_tab))
    sim._card_var.set(carta)
    sim._target_var.set(bersaglio)
    sim._find_sequence()
    sim._p_modo_var.set(modo)
    sim._su_modo()
    app.update()
    return sim


def _svolgi(sim, sbagliate):
    """Risponde alle sei domande; quelle in `sbagliate` (0-5) con un errore."""
    for fase in range(3):
        giusta = sim._p_risposta_attesa()
        sim._practice_answer((giusta + 1) % 3 if 2 * fase in sbagliate else giusta)
        atteso = sim._p_impilamento_atteso()
        sim._p_order_var.set(next(s for s in gr.SIGLE if s != atteso)
                             if 2 * fase + 1 in sbagliate else atteso)
        sim._practice_confirm_order()
    sim.update()
    return sim._p_log.get("1.0", "end")


@pytest.mark.parametrize("modo", ["valutazione", "conseguenze"])
@pytest.mark.parametrize("sbagliate", [(), (1,), range(6)])
def test_t03_punteggio_errori_ed_esito(app, modo, sbagliate):
    sim = _prepara(app, modo)
    registro = _svolgi(sim, sbagliate)
    n = len(sbagliate)
    massimo = GESTI_CONSEGUENZE if modo == "conseguenze" else sim.RISPOSTE_VALUTAZIONE
    punteggio = {("valutazione", 0): 100, ("valutazione", 1): 83, ("valutazione", 6): 0,
                 ("conseguenze", 0): 100, ("conseguenze", 1): 89,
                 ("conseguenze", 6): 33}[modo, n]
    assert sim._p_errors == n and sim._p_err_count_lbl.cget("text") == str(n)
    assert i18n.tr("simulator.practice.completed_log",
                   score=punteggio) in sim._p_question_lbl.cget("text")
    esatte = ("practice.real.summary.correct_gestures" if modo == "conseguenze"
              else "simulator.summary.correct_answers")
    assert i18n.tr(esatte, count=massimo - n, maximum=massimo) in registro
    assert i18n.tr("simulator.summary.errors." + ("one" if n == 1 else "many"),
                   count=n, maximum=massimo) in registro
    # superata solo senza errori, qualunque sia il risultato del gioco
    superata = (i18n.tr("simulator.practice.completed") in sim._pstep_lbl.cget("text"),
                i18n.tr("simulator.summary.verdict.passed") in registro,
                i18n.tr("simulator.summary.verdict.errors") not in registro,
                "✅" in sim._pstep_lbl.cget("text"))
    assert superata == (n == 0,) * 4
    # il risultato dei gesti corretti ha una riga sua
    assert i18n.tr("simulator.summary.final_success", position=18) in registro
    if modo == "valutazione":
        assert sim._p_deck.index(5) == 18
        assert i18n.tr("simulator.summary.section.outcome") in registro
    else:
        assert i18n.tr("practice.real.summary.section") in registro


def test_t03_valutazione_dice_dove_avrebbero_portato_i_gesti_sbagliati(app):
    # DSC al posto di CDS nella prima fase del trucco 0 → 20 porta in 19: è lo
    # stesso caso verificato con le conseguenze reali in test_pratica_reale_i3.
    sim = _prepara(app, "valutazione", 0, 20)
    for fase in range(3):
        sim._practice_answer(sim._p_risposta_attesa())
        sim._p_order_var.set("DSC" if fase == 0 and sim._p_impilamento_atteso() != "DSC"
                             else "CDS" if fase == 0 else sim._p_impilamento_atteso())
        sim._practice_confirm_order()
    testo = i18n.tr("simulator.summary.your_stackings.other", position=19, target=20)
    assert sim._p_deck.index(0) == 20
    assert testo in sim._p_log.get("1.0", "end")
    assert testo in sim._p_question_lbl.cget("text")


@pytest.mark.parametrize("modo", ["valutazione", "conseguenze"])
def test_t03_nessuna_risposta_suggerita_o_preselezionata(app, modo):
    sim = _prepara(app, modo, 0, 20)
    atteso = sim._sessione.piano["impilamenti"][0]
    assert atteso != sim._sessione.piano["mescolamenti"][0]     # CDS e DSC
    assert atteso not in sim._p_log.get("1.0", "end")
    for fase in range(3):
        # la carta scelta è visibile, con un segno oltre al colore
        carte = [c for colonna in sim._p_deck_col_labels for c in colonna]
        assert [c.cget("text") for c in carte].count(f"{stile.SEGNO_CARTA}C00") == 1
        assert all("?" not in c.cget("text") for c in carte)
        assert all(_contrasto_etichetta(c) >= SOGLIA for c in carte)
        giusta = sim._p_risposta_attesa()
        nome_giusto = sim._p_risposte_btn[giusta].cget("text").strip()
        assert nome_giusto not in sim._p_question_lbl.cget("text") or modo == "conseguenze"
        sim._practice_answer((giusta + 1) % 3 if modo == "valutazione" else giusta)
        if modo == "valutazione":        # l'errore non rivela la risposta giusta
            assert f"«{nome_giusto}»" not in sim._p_col_feedback.cget("text")
            assert f"“{nome_giusto}”" not in sim._p_col_feedback.cget("text")
        if fase == 0:
            assert atteso not in sim._p_question_lbl.cget("text")
        errori = sim._p_errors
        assert sim._p_order_var.get() == ""
        assert sim._p_confirm_btn.instate(["disabled"])
        sim._practice_confirm_order()                    # senza scelta non fa nulla
        assert sim._pstate == "order_q" and sim._p_errors == errori
        sim._p_order_var.set(sim._p_impilamento_atteso())
        assert sim._p_confirm_btn.instate(["!disabled"])
        sim._practice_confirm_order()


def test_t03_la_prima_domanda_riguarda_la_raccolta(app):
    """La risposta è il posto del mazzetto della carta, contato dal dorso."""
    for carta, bersaglio in ((0, 20), (5, 18), (13, 13), (26, 0)):
        sim = _prepara(app, "valutazione", carta, bersaglio)
        for _ in range(3):
            mazzo = gr.raccogli(sim._p_cols, sim._sessione.piano["mescolamenti"][sim._pstep - 1])
            assert sim._p_risposta_attesa() == mazzo.index(carta) // 9
            sim._practice_answer(sim._p_risposta_attesa())
            sim._p_order_var.set(sim._p_impilamento_atteso())
            sim._practice_confirm_order()
        assert sim._p_errors == 0


# ════════════════════ T04 — comandi raggiungibili a 1280×720 ════════════════

@pytest.mark.parametrize("modo", ["valutazione", "conseguenze"])
def test_t04_domanda_e_risposte_visibili_insieme(app, modo):
    app.geometry("1280x720")
    app.update()
    if (app.winfo_width(), app.winfo_height()) != (1280, 720):
        pytest.skip("lo schermo non consente una finestra di 1280×720")
    sim = _prepara(app, modo)
    area = area_di(sim)

    def fuori_vista(*controlli):
        app.update()
        sinistra, alto = area._tela.winfo_rootx(), area._tela.winfo_rooty()
        destra = sinistra + area._tela.winfo_width()
        basso = alto + area._tela.winfo_height()
        return [str(w) for w in controlli if not (
            w.winfo_ismapped() and w.winfo_rootx() >= sinistra
            and w.winfo_rooty() >= alto
            and w.winfo_rootx() + w.winfo_width() <= destra
            and w.winfo_rooty() + w.winfo_height() <= basso)]

    for _ in range(3):
        assert fuori_vista(sim._p_question_lbl, *sim._p_risposte_btn) == []
        sim._practice_answer(sim._p_risposta_attesa())
        fisici = sim._p_fisico_radios if modo == "conseguenze" else ()
        assert fuori_vista(sim._p_question_lbl, sim._p_order_cb, *fisici,
                           sim._p_confirm_btn) == []
        sim._p_order_var.set(sim._p_impilamento_atteso())
        sim._practice_confirm_order()
    assert fuori_vista(sim._p_question_lbl) == []


# ═════════════════════════ T05 — nome delle classi laterali ═════════════════

def test_t05_classi_laterali(app):
    italiano = i18n.get_language() == "it"
    atteso = "Classi laterali di H in Γ" if italiano else "Cosets of H in Γ"
    schede = next(w for w in app._cycles_frame.winfo_children()
                  if isinstance(w, ttk.Notebook))
    assert atteso in [schede.tab(t, "text").strip() for t in schede.tabs()]
    for lingua, vecchio in (("it", "Classi di Γ"), ("en", "Γ cosets")):
        assert [k for k, v in i18n.CATALOGS[lingua].items() if vecchio in v] == []
    assert "lassi di Γ" not in (RADICE / "README.md").read_text(encoding="utf-8")


# ══════════════ T06 — Riconoscimento: valido, non valido, valido ════════════

def _risultati(r):
    return [t.get("1.0", "end").strip() for t in
            (r._diretto_txt, r._somme_txt, r._estesa_txt, r._vw_txt, r._guide_txt)]


def test_t06_un_ingresso_non_valido_toglie_i_risultati(app):
    r = app._riconoscimento
    r.reset()
    r._imposta(r._campo1, " ".join(map(str, gr.riga_tavola(100)["T"])))
    r.analizza()
    primi = _risultati(r)
    assert r._pi is not None and primi[0] and primi[1]
    r._imposta(r._campo1, " ".join(map(str, range(26))))         # manca una carta
    r.analizza()
    assente = i18n.tr("ux2.result.absent")
    assert r._errore_lbl.cget("text") and r._pi is None
    assert r._esito_lbl.cget("text") == assente
    assert _risultati(r)[:4] == [assente] * 4
    r._imposta(r._campo1, " ".join(map(str, gr.riga_tavola(5)["T"])))
    r.analizza()
    nuovi = _risultati(r)
    assert not r._errore_lbl.cget("text") and r._pi is not None
    assert assente not in nuovi[:2] and nuovi[:2] != primi[:2]


def test_t06_le_guide_dei_mazzi_non_restano_per_un_altro_ingresso(app):
    from gioco27.gui.riconoscimento_tab import MODO_MAZZI
    r = app._riconoscimento
    r.reset()
    r._modo_var.set(MODO_MAZZI)
    r._su_modo()
    r._imposta(r._campo1, " ".join(map(str, range(27))))
    r._imposta(r._campo2, " ".join(map(str, gr.riga_tavola(100)["T"])))
    r.analizza()
    r.guide_da_mazzi()
    guide = _risultati(r)[4]
    assert guide and guide != i18n.tr("ux2.result.absent")
    r._imposta(r._campo2, "0 0 1")
    r.analizza()
    assert _risultati(r)[4] == i18n.tr("ux2.result.absent")
    r.reset()


# ════════════════════ T07 — conferma della tavola di Cayley ═════════════════

def test_t07_la_conferma_di_esportazione_resta(app, monkeypatch, tmp_path):
    monkeypatch.setattr(cayley_dialog, "run_in_thread", lambda widget, job, **k: job())
    monkeypatch.setattr(cayley_dialog, "ui_call", lambda widget, job: job())
    monkeypatch.setattr("webbrowser.open", lambda *a, **k: True)
    avvisi = []
    for nome in ("showinfo", "showerror"):
        monkeypatch.setattr(cayley_dialog.messagebox, nome,
                            lambda *a, _n=nome, **k: avvisi.append(_n))
    percorso = {"valore": ""}
    monkeypatch.setattr("tkinter.filedialog.asksaveasfilename",
                        lambda **k: percorso["valore"])
    d = cayley_dialog.CayleyDialog(app)
    try:
        d._calc()
        corrente = d._status.get()
        d._export_csv()                                    # annullata
        d._export_html()
        assert d._status.get() == corrente and avvisi == []
        for esporta, nome, chiave in (
                (d._export_csv, "c.csv", "cayley.status.exported"),
                (d._export_html, "c.html", "cayley.status.exported_html")):
            percorso["valore"] = str(tmp_path / nome)
            esporta()
            d.update()
            assert d._status.get().startswith(i18n.tr(chiave))
            assert corrente in d._status.get()             # e lo stato del calcolo
            assert (tmp_path / nome).stat().st_size > 0
        d._combo_a.current((d._combo_a.current() + 1) % 8)
        d._input_changed()                                 # nuova scelta
        assert i18n.tr("cayley.status.exported_html") not in d._status.get()
        percorso["valore"] = str(tmp_path / "manca" / "c.csv")
        d._export_csv()                                    # errore
        assert avvisi[-1] == "showerror"
        assert i18n.tr("cayley.status.exported") not in d._status.get()
    finally:
        d.destroy()


# ═════════════════════ T08 — limite del PDF delle matrici ═══════════════════

def test_t08_il_limite_nasce_dalla_memoria_ed_e_distinto_dal_csv():
    limite = parallel.MAX_MATRIX_PDF_PAGES
    assert limite * parallel.MEMORIA_PAGINA_PDF <= parallel.MEMORIA_PDF_MATRICI
    assert (limite + 1) * parallel.MEMORIA_PAGINA_PDF > parallel.MEMORIA_PDF_MATRICI
    assert limite < parallel.MAX_EXPORT_ITEMS
    parallel.check_export_size(limite, limite)
    with pytest.raises(parallel.ExportTooLarge) as exc:
        parallel.check_export_size(limite + 1, limite)
    assert (exc.value.requested, exc.value.limit) == (limite + 1, limite)
    parallel.check_export_size(parallel.MAX_EXPORT_ITEMS)          # il CSV non cambia


@pytest.mark.parametrize("lingua, limite, disco, memoria", [
    ("it", "19 230", "131 MB", "1 000 MB"), ("en", "19,230", "131 MB", "1,000 MB")])
def test_t08_conferma_con_stima_e_rifiuto_preventivo(monkeypatch, lingua, limite,
                                                     disco, memoria):
    from test_i18n_audit_finale import _export_harness, _gen
    precedente = i18n.get_language()
    i18n.set_language(lingua)
    try:
        # al limite: la conferma mostra le dimensioni, e un «no» si ferma lì
        finto, dialoghi, _ = _export_harness(
            monkeypatch, n=parallel.MAX_MATRIX_PDF_PAGES, confirm=False)
        _gen(finto, "_gen_pdf")
        assert [d[0] for d in dialoghi] == ["ask"]
        for valore in (limite, disco, memoria):
            assert valore in dialoghi[0][2]
        # appena oltre: rifiuto senza chiedere dove salvare
        finto, dialoghi, _ = _export_harness(
            monkeypatch, n=parallel.MAX_MATRIX_PDF_PAGES + 1)
        _gen(finto, "_gen_pdf")
        assert [d[0] for d in dialoghi] == ["showerror"]
        assert limite in dialoghi[0][2] and disco in dialoghi[0][2]
        assert not finto._export_busy
        # la stessa quantità resta ammessa per il CSV
        finto, dialoghi, _ = _export_harness(
            monkeypatch, n=parallel.MAX_MATRIX_PDF_PAGES + 1)
        _gen(finto, "_gen_csv")
        assert "save" in [d[0] for d in dialoghi]
    finally:
        i18n.set_language(precedente)


def test_t08_la_stima_del_file_e_realistica(tmp_path):
    """Un PDF vero di 216 pagine: la stima non è inferiore e non è esagerata."""
    pytest.importorskip("reportlab")
    from gioco27.core.combinations import generate_pdf_ex
    fermo = dict(p0="SCD_U", p1="SCD_U", p2="SCD_U", j0="I_3", j1="I_3", j2="I_3")
    filtri = [dict(fermo, p0="*", p1="*", p2="*"), fermo, fermo]
    uscita = tmp_path / "216.pdf"
    assert generate_pdf_ex(uscita, filtri) == 216
    per_pagina = uscita.stat().st_size / 216
    assert .5 * parallel.DISCO_PAGINA_PDF <= per_pagina <= 1.25 * parallel.DISCO_PAGINA_PDF
