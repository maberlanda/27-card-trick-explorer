import tkinter as tk

import numpy as np
import pytest

from gioco27 import i18n
from gioco27.gui.cycles_tab import CyclesFrame
from gioco27.gui.vista_fibre import VistaFibre
from gioco27.services import laboratorio, riconoscimento as rc
from gioco27.services.incidenza import CONFRONTI, ESEMPI, trasporti
from tools.export_help import esporta


def test_trasporti_e_kronecker_su_gamma():
    trovati = 0
    for p in laboratorio._gamma():
        globale = np.eye(27, dtype=int)[:, list(p)]
        livelli = trasporti(p)
        diretta = rc.separabile(p)
        for i, livello in enumerate(livelli):
            u = np.array(livello.incidenza)
            assert np.array_equal(u.T @ u, 9 * np.eye(3))
            assert np.array_equal(globale @ u, livello.immagini)
            assert np.array_equal(u.T @ globale @ u, livello.conteggi)
            m = np.array(livello.matrice)
            assert all(m.sum(axis=0) == 1) and all(m.sum(axis=1) == 1)
            assert livello.fattore == diretta.livelli[i].fattore
        if diretta.separabile:
            p0, p1, p2 = (np.array(l.matrice) for l in livelli)
            assert np.array_equal(np.kron(np.kron(p2, p1), p0), globale)
            trovati += 1
    assert trovati == 216


def test_esempi_e_controesempi():
    libro, dispensa, msc, scambio = ESEMPI
    assert libro[11] == 7 and libro.index(11) == 4
    assert rc.somme_di_fibra(libro)[1] == (144, 90, 117)
    assert trasporti(libro)[1].fattore == (2, 0, 1)
    assert rc.separabile(dispensa).sigle == ("SDC", "DCS", "CDS")
    assert all(l.conteggi == ((3, 3, 3),) * 3 for l in trasporti(msc))
    assert trasporti(scambio)[0].conteggi == ((9, 0, 0), (0, 8, 1), (0, 1, 8))
    (a, b), (c, d) = CONFRONTI
    assert [l.matrice for l in trasporti(a)] == [l.matrice for l in trasporti(b)]
    assert [rc.somme_di_fibra(p)[0][0] for p in (a, b)] == [112, 106]
    assert rc.somme_di_fibra(c) == rc.somme_di_fibra(d)
    assert [trasporti(p)[0].conteggi[0][0] for p in (c, d)] == [9, 7]


def test_guide_web(tmp_path):
    esporta(tmp_path)
    for lingua in ("it", "en"):
        for pagina in ("help", "howto"):
            assert "144 − 90" in (tmp_path / lingua / f"{pagina}.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("lingua", ("it", "en"))
def test_scheda_matrici(lingua):
    try:
        root = tk.Tk()
    except tk.TclError as errore:
        pytest.skip(str(errore))
    precedente = i18n.get_language()
    try:
        i18n.set_language(lingua)
        root.geometry("900x560")
        vista = VistaFibre(root)
        vista.pack(fill="both", expand=True)
        originale = rc.analizza_fibre(range(27))
        vista.mostra_analisi(originale)
        m = vista.matrici
        vista._schede.select(m)
        root.update()
        assert not vista._dettaglio.winfo_viewable()
        assert m.passo.winfo_x() + m.passo.winfo_width() <= m.winfo_width()
        for n in range(5):
            m.fonte.current(n)
            m._cambia(None)
            m.passo.current(0)
            m.aggiorna()
            assert m.indietro.instate(["disabled"])
            for passo in range(7):
                assert m.passo.current() == passo
                testo = m.testo.get("1.0", "end")
                if passo == 0:
                    assert "Uᵀ" not in testo and "Σ" not in testo
                if passo == 1 and n in (3, 4):
                    assert ("1/3" if n == 3 else "8/9") in testo
                if passo == 2:
                    assert "Uᵀ P U" in testo
                if passo == 3 and n == 2:
                    assert "SDC, DCS, DSC" in testo
                if passo == 4 and n == 1:
                    assert "P[7,11] = P₂[0,1] × P₁[2,0] × P₀[1,2]" in testo
                if passo == 5 and n == 1:
                    assert "144 − 90" in testo
                if passo == 6:
                    assert "112" in testo
                    assert m.avanti.instate(["disabled"])
                else:
                    m.avanti.invoke()
            assert vista._analisi is originale
        m.indietro.invoke()
        assert m.passo.current() == 5
        m._inizia()
        assert m.passo.current() == 0 and m.fibra.get() == "F(1,0)"
        m.fonte.current(0)
        m._cambia(None)
        m.fibra.current(7)
        m._scegli(None)
        assert vista.selezionato.id == "F(2,1)"
        vista._schede.select(vista.tabellone)
        root.update()
        assert vista._dettaglio.winfo_viewable()
        vista.mostra_analisi(None)
        assert i18n.tr("inc.empty") in m.testo.get("1.0", "end")
    finally:
        root.destroy()
        i18n.set_language(precedente)


def test_espansione_mantiene_esempio_e_passo():
    try:
        root = tk.Tk()
    except tk.TclError as errore:
        pytest.skip(str(errore))
    try:
        root.geometry("1280x720")
        cicli = CyclesFrame(root)
        cicli.pack(fill="both", expand=True)
        cicli.set_permutation(range(27))
        vista = cicli._vista_fibre
        vista.master.master.select(vista.master)
        vista._schede.select(vista.matrici)
        vista.matrici.fonte.current(1)
        vista.matrici._cambia(None)
        vista.matrici.passo.current(4)
        vista.matrici.aggiorna()
        root.update()
        vista.espandi.invoke()
        root.update()
        finestra = root.grab_current()
        copia = next(w for w in finestra.winfo_children() if isinstance(w, VistaFibre))
        assert copia.matrici.winfo_viewable()
        assert copia.matrici.fibra.get() == "F(1,0)"
        assert "P[7,11]" in copia.matrici.testo.get("1.0", "end")
        assert not copia._dettaglio.winfo_viewable()
        copia._schede.select(0)
        root.update()
        assert copia._dettaglio.winfo_viewable()
    finally:
        root.destroy()
