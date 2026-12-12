"""Cayley di H, controllato sulle permutazioni di 27 posizioni."""

import csv
import hashlib
import json
import tkinter as tk
from xml.etree import ElementTree as xml

import pytest

from gioco27 import i18n
from gioco27.core import gioco_reale as gr
from gioco27.gui import vista_gruppo as gui
from gioco27.gui.cycles_tab import CyclesFrame
from gioco27.services import laboratorio as lab
from gioco27.services.gruppo_h import cayley_h


def _centrato(vista):
    c = vista._canvas
    x, y, u, v = c.bbox("all")
    assert abs((x + u)/2 - c.canvasx(c.winfo_width()/2)) <= 4
    assert abs((y + v)/2 - c.canvasy(c.winfo_height()/2)) <= 4


@pytest.mark.parametrize("esclusa", [None, "SDC", "CSD", "DCS"])
def test_cayley(esclusa):
    h = cayley_h(esclusa)
    if esclusa is None:
        assert h.grafo is lab.grafo("cayley_h")
    assert h.grafo.diametro == (9 if esclusa else 6)
    assert len(h.grafo.archi) == (648 if esclusa else 972)
    t = [gr.riga_tavola(i)["T"] for i in range(216)]
    dist = h.grafo.distanze(0)
    for n, percorso in enumerate(h.percorsi):
        assert set(h.vicini[n]) == set(h.grafo.adiacenza[n])
        assert percorso[0] == 0 and percorso[-1] == n
        assert len(percorso) - 1 == dist[n]
        for g, v in zip(h.generatori, h.vicini[n], strict=True):
            assert [t[g][x] for x in t[n]] == t[v]
            assert h.passo(v, n) == g
        for a, b, g in zip(percorso[:-1], percorso[1:], h.parola(n), strict=True):
            assert [t[g][x] for x in t[a]] == t[b]


def test_modello_gruppo():
    for scelta in gui._SCELTE:
        h = cayley_h(scelta)
        compatto, griglia, _ = gui.prepara_gruppo(h)
        assert len(set(griglia.values())) == 216
        assert griglia["0"] == (42, 42) and griglia["215"] == (1195, 678)
        modello, punti, righe = gui.prepara_gruppo(h, compatto=False)
        assert compatto == modello
        assert len(modello.vertici) == len(set(punti.values())) == len(righe) == 216
        assert {(int(a.origine), int(a.destinazione)) for a in modello.archi} == set(h.grafo.archi)
        for a in modello.archi:
            assert abs(punti[a.origine][0] - punti[a.destinazione][0]) == 106
        assert righe["5"]["distance"] == (3 if scelta == "DCS" else 1)


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_interazione_e_export(lingua, monkeypatch, tmp_path):
    try:
        root = tk.Tk()
    except tk.TclError as errore:
        pytest.skip(str(errore))
    prima = i18n.get_language()
    i18n.set_language(lingua)
    try:
        root.geometry("1160x510")
        frame = CyclesFrame(root, on_mostra_nella_tavola=lambda n: None)
        frame.pack(fill="both", expand=True)
        scheda = frame._gruppo
        assert scheda.vista is None
        scheda.master.select(scheda)
        root.update()
        v = scheda.vista
        assert v.selezionato.id == "0" and scheda._t.instate(["disabled"])
        assert len(v._tabella.get_children()) == 216
        assert v._canvas.winfo_height() > 70
        assert len(v._canvas.find_withtag("arco")) == 972
        assert len(v._attivi) == 9
        v.mostra_tutti(True)
        assert all(v._canvas.itemcget(i, "state") == "normal" for i in v._linee.values())
        v.mostra_tutti(False)
        scheda.numero.set("#5")
        scheda.cerca()
        assert v._tabella.selection() == ("5",)
        scheda.scelta.current(1)
        scheda._cambia()
        root.update()
        assert v.selezionato.id == "5"
        assert "#0 → #1 → #4 → #5" in v._dettaglio.get("1.0", "end")
        assert len(v._canvas.find_withtag("arco")) == 648
        for formato in ("csv", "svg"):
            p = tmp_path / f"h.{formato}"
            monkeypatch.setattr(gui.filedialog, "asksaveasfilename", lambda **kw: str(p))
            scheda.esporta(formato)
        svg = xml.parse(tmp_path / "h.svg")
        assert len(svg.findall(".//{*}circle")) == 216
        archi = svg.findall(".//{*}polyline")
        assert len(archi) == 648
        assert sum(float(a.get("stroke-width")) == 4 for a in archi) == 3
        assert {int(a.get("data-generator")) for a in archi} == set(v.h.generatori)
        dati = (tmp_path / "h.csv").read_bytes()
        meta = json.loads((tmp_path / "h.csv.manifest.json").read_bytes())
        assert meta["sha256"] == hashlib.sha256(dati).hexdigest()
        righe = list(csv.DictReader(dati.decode().splitlines(), delimiter=";"))
        assert len(righe) == 216 and righe[5]["cammino"] == "0 1 4 5"
        assert righe[0]["g_1"] == "1"
        v._canvas.focus_force()
        root.update()
        v._canvas.event_generate("<Home>")
        v._canvas.event_generate("1")
        assert v.selezionato.id == "1"
        v._tabella.selection_set("215")
        root.update()
        assert scheda.numero.get() == "215"
        scheda.pulsanti[0].invoke()
        assert v._indice == v.h.vicini[215][0]
        frame.set_permutation(gr.riga_tavola(100)["T"])
        scheda._t.invoke()
        assert v._indice == 100
        fen = scheda.espandi()
        root.update()
        copia = next(w for w in fen.winfo_children() if isinstance(w, gui.SchedaGruppo))
        assert copia.vista._indice == 100 and copia.scelta.current() == 1
        fen.geometry("1250x650")
        root.update()
        _centrato(copia.vista)
        fen.focus_force()
        root.update()
        for atteso in (True, False):
            fen.event_generate("<F11>")
            root.update()
            if fen.tk.call("tk", "windowingsystem") == "win32":
                assert bool(fen.attributes("-fullscreen")) == atteso
            _centrato(copia.vista)
        scala = copia.vista._scala
        copia.vista._canvas.event_generate("<Control-MouseWheel>", delta=-120)
        assert copia.vista._scala == pytest.approx(scala * .8)
        _centrato(copia.vista)
        copia.vista._seleziona(17)
        svg_ridotto = xml.fromstring(copia.vista.esporta_svg("H"))
        assert svg_ridotto.get("viewBox") == svg.getroot().get("viewBox")
        copia.scelta.current(0)
        copia.distanze.set(True)
        copia._cambia()
        assert copia.vista._scala == pytest.approx(scala * .8)
        fen.focus_force()
        root.update()
        fen.event_generate("<Escape>")
        root.update()
        assert v._indice == 17 and scheda.scelta.current() == 0 and not v.compatto
        for originale in (frame._vista_posizioni, frame._vista_fibre):
            originale.espandi.invoke()
            root.update()
            finestra = next(w for w in originale.winfo_children() if isinstance(w, tk.Toplevel))
            copia = next(w for w in finestra.winfo_children() if isinstance(w, type(originale)))
            _centrato(copia)
            copia.zoom(.6)
            _centrato(copia)
            copia.zoom(1.5)
            copia._seleziona(3)
            finestra.focus_force()
            root.update()
            finestra.event_generate("<Escape>")
            root.update()
            assert originale._indice == 3
        frame.reset()
        assert scheda._t.instate(["disabled"])
    finally:
        root.destroy()
        i18n.set_language(prima)
