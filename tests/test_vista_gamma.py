import csv
import hashlib
import json
import tkinter as tk
from xml.etree import ElementTree as xml

import pytest

from gioco27 import i18n
from gioco27.core.algebra import AlgebraEngine
from gioco27.core.gioco_reale import riga_tavola
from gioco27.gui import vista_gamma as gui
from gioco27.gui.cycles_tab import CyclesFrame
from gioco27.services.classi_gamma import elementi_gamma, indice_gamma


def test_classi_e_composizione_destra():
    elementi = elementi_gamma()
    assert len({e.perm for e in elementi}) == 648
    for e in elementi:
        assert indice_gamma(e.perm) == e.indice
        assert (e.r, e.tavola) == divmod(e.indice, 216)
        assert elementi[e.successivo].perm == tuple(e.perm[i] for i in AlgebraEngine.MSC_PERM)
        assert elementi[elementi[e.successivo].successivo].successivo == e.indice
        assert elementi[e.tavola].perm == tuple(riga_tavola(e.tavola)["T"])
    assert indice_gamma([1, 0, *range(2, 27)]) is None


def test_modello_gamma():
    g, punti, righe = gui.prepara_gamma()
    assert [len(p.vertici) for p in g.partizione] == [216]*3
    assert len(set(punti.values())) == len(g.archi) == len(righe) == 648
    for a in g.archi:
        assert righe[a.origine]["factor"] == righe[a.destinazione]["factor"]
        assert righe[a.origine]["target"] == int(a.destinazione)
        assert punti[a.origine][1] == punti[a.destinazione][1]


@pytest.mark.parametrize("lingua", ("it", "en"))
def test_gui_gamma(lingua, tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as errore:
        pytest.skip(str(errore))
    prima = i18n.get_language()
    i18n.set_language(lingua)
    try:
        root.geometry("1160x510")
        f = CyclesFrame(root)
        f.pack(fill="both", expand=True)
        s = f._gamma
        assert s.vista is None
        f.set_permutation(elementi_gamma()[221].perm)
        s.master.select(s)
        root.update()
        v = s.vista
        assert v._indice == 221 and s.classe.current() == 1
        assert len(v._tabella.get_children()) == 648
        assert v._canvas.winfo_height() > 70
        v._canvas.focus_force()
        root.update()
        for i in (437, 5, 221):
            v._canvas.event_generate("<Return>")
            assert v._indice == i and v._tabella.selection() == (str(i),)
            assert s.numero.get() == "5"
        s.numero.set("215")
        s.cerca()
        assert v._indice == 431
        v._tabella.selection_set("647")
        root.update()
        assert s.classe.current() == 2
        s.vai_t.invoke()
        assert v._indice == 221
        for formato in ("csv", "svg"):
            p = tmp_path / f"gamma.{formato}"
            monkeypatch.setattr(gui.filedialog, "asksaveasfilename", lambda **kw: str(p))
            s.esporta(formato)
        svg = xml.parse(tmp_path / "gamma.svg")
        assert len(svg.findall(".//{*}g")) == 648
        assert svg.find(".//{*}g[@data-index='221']").get("data-next") == "437"
        dati = (tmp_path / "gamma.csv").read_bytes()
        meta = json.loads((tmp_path / "gamma.csv.manifest.json").read_bytes())
        assert meta["sha256"] == hashlib.sha256(dati).hexdigest()
        righe = list(csv.DictReader(dati.decode().splitlines(), delimiter=";"))
        assert len(righe) == 648 and righe[221]["T_composta_MSC"] == "437"
        win = s.espandi()
        win.geometry("1250x650")
        root.update()
        copia = next(w for w in win.winfo_children() if isinstance(w, gui.SchedaGamma))
        c = copia.vista._canvas
        assert copia.vista._indice == 221
        x, y, u, b = c.bbox("all")
        assert abs((x+u)/2 - c.canvasx(c.winfo_width()/2)) < 4
        assert abs((y+b)/2 - c.canvasy(c.winfo_height()/2)) < 4
        copia.vista.avanza()
        win.focus_force()
        root.update()
        win.event_generate("<Escape>")
        root.update()
        assert v._indice == 437
        s.apri_h()
        root.update()
        assert f._gruppo.vista._indice == 5
        f.set_permutation([1, 0, *range(2, 27)])
        assert s.vai_t.instate(["disabled"])
        f.reset()
        assert s.vai_t.instate(["disabled"])
    finally:
        root.destroy()
        i18n.set_language(prima)
