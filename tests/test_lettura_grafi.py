"""Spiegazioni contestuali e confronto sulle 27 posizioni."""

import tkinter as tk

import pytest

from gioco27 import i18n
from gioco27.core.algebra import AlgebraEngine
from gioco27.core.gioco_reale import riga_tavola
from gioco27.gui.cycles_tab import CyclesFrame
from gioco27.gui.esercizi import Esercizio, PROVE, RISPOSTE
from gioco27.gui.help_banner import HelpBanner
from gioco27.gui.riconoscimento_tab import RiconoscimentoFrame
from gioco27.gui.vista_fibre import VistaFibre, esito
from gioco27.services import riconoscimento as rc


@pytest.fixture(params=["it", "en"])
def root(request):
    try:
        win = tk.Tk()
    except tk.TclError as errore:
        pytest.skip(str(errore))
    prima = i18n.get_language()
    i18n.set_language(request.param)
    win.geometry("1100x600")
    try:
        yield win
    finally:
        win.destroy()
        i18n.set_language(prima)


def test_fibre_tabellone(root):
    root.geometry("1160x510")
    f = CyclesFrame(root)
    f.pack(fill="both", expand=True)
    v = f._vista_fibre
    v.master.master.select(v.master)
    b = v.tabellone
    v._schede.select(b)
    for perm in (riga_tavola(100)["T"], AlgebraEngine.MSC_PERM, [1, 0, *range(2, 27)]):
        f.set_permutation(perm)
        root.update()
        assert b.winfo_viewable()
        assert b._nota.winfo_y() + b._nota.winfo_height() <= b.winfo_height()
        for i in range(3):
            for t in range(3):
                nome = f"F({i},{t})"
                b._bottoni[nome].invoke()
                assert v._tabella.selection() == (nome,)
                assert nome in v._spiegazione.get("1.0", "end")
                partenze = {n for n in range(27) if (n//3**i) % 3 == t}
                testo = v._spiegazione.get("1.0", "end")
                assert i18n.tr("read.definition") in testo
                assert len(v._spiegazione.tag_ranges("prima")) == 18
                assert len(v._spiegazione.tag_ranges("dopo")) == (18 if v._analisi.fibre[v._indice].arrivo else 0)
                def base3(n):
                    return f"{n//9}{n//3%3}{n%3}"
                for n in partenze:
                    assert f"{n}\t{base3(n)}\t{perm[n]}\t{base3(perm[n])}\n" in testo
                for lato, attesi in enumerate((partenze, {perm[n] for n in partenze})):
                    assert {n for n in range(27) if b._celle[lato, n]["relief"] == "solid"} == attesi
                assert esito(v._analisi) in b._nota.cget("text")
        b._segui(1, perm[7])
        assert b._coppia == (7, perm[7])
        b._ripristina()
        assert b._coppia is None
    f.reset()
    assert not v._tabella.get_children()
    assert all(w.instate(["disabled"]) for w in b._bottoni.values())


def test_polynomial(root):
    root.geometry("1160x510")
    f = CyclesFrame(root)
    f.pack(fill="both", expand=True)
    v = f._vista_fibre
    v.master.master.select(v.master)
    c = v.calcolo
    v._schede.select(c)
    for attiva in (False, True):
        if attiva:
            f.set_permutation(AlgebraEngine.MSC_PERM)
        root.update()
        assert c.winfo_viewable()
        assert c.conto.winfo_y() + c.conto.winfo_height() <= c.winfo_height()
        for i in range(3):
            for t in range(3):
                c.livello.set(i)
                c.valore.set(t)
                c._scegli()
                valori = [int(btn["text"]) for btn in c.celle.values()]
                assert valori == [n for n in range(27) if n//3**i % 3 == t]
                for btn in c.celle.values():
                    btn.invoke()
                    assert c.conto["text"].endswith("= " + str(btn["text"]))
                if attiva:
                    assert v.tabellone._scelta.get() == v.selezionato.id == f"F({i},{t})"
    v.tabellone._bottoni["F(0,1)"].invoke()
    assert (c.livello.get(), c.valore.get()) == (0, 1)


def test_esercizi(root):
    for sid, prove in PROVE.items():
        banner = HelpBanner(root, "", guide_section=sid)
        banner.pack()
        root.update()
        banner.prova.event_generate("<Button-1>")
        finestra = next(w for w in banner.winfo_children() if isinstance(w, Esercizio))
        for prova in prove:
            assert finestra.prova == prova
            assert not finestra.esito["text"]
            opzioni, risposta = RISPOSTE[prova]
            indice = opzioni.index(risposta)
            finestra.pulsanti[(indice+1) % 3].invoke()
            assert i18n.tr("try.no") in finestra.esito["text"]
            assert i18n.tr(f"try.{prova}.hint") in finestra.esito["text"].splitlines()
            finestra.pulsanti[indice].invoke()
            root.update()
            assert i18n.tr(f"try.{prova}.a") in finestra.esito["text"]
            finestra._altra()
        finestra._chiudi()
        banner.destroy()


def test_sorvolo_e_tastiera(root):
    f = CyclesFrame(root)
    f.pack(fill="both", expand=True)
    f.set_permutation(AlgebraEngine.MSC_PERM)
    for scheda in (f._vista_posizioni.master, f._vista_fibre.master, f._gruppo, f._gamma):
        scheda.master.select(scheda)
        root.update()
        v = (f._vista_posizioni if scheda is f._vista_posizioni.master else
             f._vista_fibre if scheda is f._vista_fibre.master else scheda.vista)
        c = v._canvas
        v._seleziona(0)
        v._mostra_selezione(v._contorni[1])
        x, y, u, b = c.coords(v._contorni[1])
        c.event_generate("<Motion>", x=round((x+u)/2-c.canvasx(0)), y=round((y+b)/2-c.canvasy(0)))
        assert v._suggerimento.text == v._interpreta(1)
        assert v._indice == 0
        c.focus_force()
        root.update()
        c.event_generate("<F1>")
        root.update()
        assert v._spiegazione.winfo_viewable()
        assert v._interpreta(0) in v._spiegazione.get("1.0", "end")


def test_riconoscimento_verso(root):
    perm = tuple(AlgebraEngine.MSC_PERM)
    r = RiconoscimentoFrame(root, lambda: perm)
    r.pack(fill="both", expand=True)
    assert r._fibre_btn.instate(["disabled"])
    r.usa_T_explorer()
    r._verso_var.set(rc.INDIETRO)
    win = r._apri_fibre()
    root.update()
    vista = next(w for w in win.winfo_children() if isinstance(w, VistaFibre))
    assert vista.tabellone.winfo_viewable()
    assert vista._analisi.separabilita.permutazione == tuple(perm.index(n) for n in range(27))
    win.destroy()
    r.reset()
    assert r._fibre_btn.instate(["disabled"])
