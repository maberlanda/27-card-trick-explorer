"""Prefissi del gioco fisico e percorso interattivo della 4.1.4."""
import csv
import hashlib
import json
import tkinter as tk
from xml.etree import ElementTree as xml

import pytest

from gioco27 import i18n
from gioco27.core import gioco_reale as gr
from gioco27.gui import vista_prefissi as gui
from gioco27.gui.cycles_tab import CyclesFrame
from gioco27.services import laboratorio
from gioco27.services.prefissi import (combinazione, csv_prefissi, differenze, percorso,
                                       percorso_generale, quanti_classici, riepilogo_filtri, stadi_espliciti)
from gioco27.core.combinations import iter_combinations_ex
from gioco27.core.permutations import R_label, compute_T_perm
from gioco27.services.procedure import servizio_procedure


def test_tutti_i_prefissi():
    servizio = servizio_procedure()
    assert len(servizio.procedure) == 1728
    distinti = [set() for _ in range(4)]
    for procedura in servizio.procedure:
        nodi = percorso(procedura)
        assert len(nodi) == 4
        mazzo = list(range(27))
        for k, nodo in enumerate(nodi):
            if k:
                if procedura.rovesciamenti[k-1]:
                    mazzo.reverse()
                colonne = [mazzo[j::3] for j in range(3)]
                ordine = gr.MESCOLAMENTO[procedura.mescolamenti[k-1]]
                mazzo = [c for j in range(3) for c in colonne[ordine.index(j)]]
            assert tuple(mazzo) == nodo.mazzo
            assert tuple(mazzo.index(c) for c in range(27)) == nodo.elemento.perm
            for carta, passo in enumerate(nodo.passi):
                assert passo.posizione_prima == nodi[k-1].elemento.perm[carta]
                assert 9*passo.destinazione_blocco + passo.altezza == nodo.elemento.perm[carta]
            assert nodo.fase == k and nodo.elemento.r == k % 3
            distinti[k].add(nodo.elemento.indice)
        assert nodi[-1].elemento.perm == tuple(servizio.trasformazione(procedura))
    assert [len(d) for d in distinti] == [1] + [r.trasformazioni_con for r in laboratorio.stadi()]


@pytest.mark.parametrize("lingua", ("it", "en"))
def test_scheda(lingua, tmp_path, monkeypatch):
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
        s = f._prefissi
        s.master.select(s)
        root.update()
        assert s.carica.instate(["disabled"])
        assert s.indietro.instate(["disabled"])
        assert s.indizio.winfo_y() + s.indizio.winfo_height() <= s.winfo_height()
        assert [p.elemento.perm[1] for p in s.nodi] == [1, 9, 3, 1]
        assert [int(x) for x in s.tabella.item("1", "values")] == [1, 1, 9, 3, 1]
        s.tela.focus_force()
        root.update()
        s.tela.event_generate("<Right>")
        assert s.fase == 1
        assert "9 × 1 + 0 = 9" in s.dettaglio["text"]
        s.tela.event_generate("<F1>")
        root.update()
        assert s.schede.index("current") == 2
        s.schede.select(0)
        root.update()
        cella = s.tela.find_withtag("fase1&&carta7")[0]
        x, y, u, v = s.tela.coords(cella)
        punto = dict(x=round((x+u)/2-s.tela.canvasx(0)), y=round((y+v)/2-s.tela.canvasy(0)))
        s.tela.event_generate("<Motion>", **punto)
        assert s.carta.current() == 1
        assert i18n.tr("prefix.label", c=7, n=s.nodi[1].elemento.perm[7]) in s.indizio["text"]
        s.tela.event_generate("<Button-1>", **punto)
        root.update()
        assert s.carta.current() == 7
        s.avanti.invoke()
        assert s.fase == 2
        vecchi = s.nodi
        s.sigle[1].set("CSD")
        s.sigle[1].event_generate("<<ComboboxSelected>>")
        root.update()
        assert s.nodi[:2] == vecchi[:2] and s.nodi[2:] != vecchi[2:]
        s.rovesci[1].set(1)
        s._modifica()
        assert s.nodi[2].rovescia
        assert "→ J →" in s.dettaglio["text"]
        s.tabella.selection_set("14")
        root.update()
        assert s.carta.current() == 14
        s._apri()
        root.update()
        assert f._gamma.vista._indice == s.nodi[2].elemento.indice
        s.master.select(s)
        f.set_permutation(gr.riga_tavola(100)["T"])
        s.carica.invoke()
        assert list(s.nodi[-1].elemento.perm) == f._perm
        assert s.procedura.semplice
        copia = s.espandi()
        root.update()
        copia.scegli(3)
        copia.tela.focus_force()
        root.update()
        copia.tela.event_generate("<Escape>")
        root.update()
        assert s.fase == 3 and s.avanti.instate(["disabled"])
        for formato in ("csv", "svg"):
            nome = tmp_path / ("prefissi." + formato)
            monkeypatch.setattr(gui.filedialog, "asksaveasfilename", lambda **kw: str(nome))
            s.esporta(formato)
        dati = (tmp_path / "prefissi.csv").read_bytes()
        meta = json.loads((tmp_path / "prefissi.csv.manifest.json").read_bytes())
        assert meta["sha256"] == hashlib.sha256(dati).hexdigest()
        righe = list(csv.DictReader(dati.decode().splitlines(), delimiter=";"))
        assert len(righe) == 108
        assert int(righe[-1]["posizione"]) == f._perm[26]
        svg = xml.parse(tmp_path / "prefissi.svg")
        assert len(svg.findall(".//{*}rect")) == 112
        assert len(svg.findall(".//{*}rect[@fill='#096956']")) == 4
        params = _esempio()
        finale = compute_T_perm(params)[2]
        f.set_permutation(finale)
        s.imposta_originale(params, "Explorer", finale)
        s.modo.current(1)
        s._cambia()
        s.ultimo.invoke()
        assert s.nodi[1].elemento.perm[1] == 10
        s.modo.current(2)
        s._cambia()
        s.scegli(1)
        root.update()
        assert len(s.tela.find_withtag("serie1")) == 216
        assert "≠" in s.tabella.item("1", "values")[2]
        assert s.confronto[-1].mazzo == s.nodi[-1].mazzo
        copia = s.espandi()
        root.update()
        assert copia.confronto == s.confronto and copia.params == params
        copia.tela.focus_force()
        root.update()
        copia.tela.event_generate("<Escape>")
        root.update()
        assert s.modo.current() == 2 and s.fase == 1
        assert len(csv_prefissi(s.nodi, s.confronto)[1]) == 216
        svg = xml.fromstring(gui.svg_prefissi(s.nodi, 1, 1, s.confronto))
        assert len(svg.findall(".//{*}rect")) == 220
        f.set_permutation([1, 0, *range(2, 27)])
        assert s.originale is None and s.ultimo.instate(["disabled"])
        assert s.origine["text"] == i18n.tr("prefix.previous")
        assert s.indizio["text"] == i18n.tr("prefix.impossible")
        assert s.carica.instate(["disabled"])
        f.reset()
        assert s.fase == 0 and s.nodi == vecchi
    finally:
        root.destroy()
        i18n.set_language(prima)


def _esempio():
    identita = ("SCD_U",)*3 + ("I_3",)*3
    return (("CSD_U", *identita[1:]), identita, identita)


def test_modello_generale():
    from gioco27.services.procedure import ProceduraGioco
    params = _esempio()
    testo = R_label(params)
    assert stadi_espliciti(testo.replace(" x ", " ⊗ ").replace(" o ", " ∘ ")) == params
    assert stadi_espliciti("MSC") is None
    nodi = percorso_generale(params)
    assert [n.elemento.r for n in nodi] == [0, 1, 2, 0]
    assert (nodi[1].dopo_j[1], nodi[1].dopo_msc[1], nodi[1].elemento.perm[1]) == (1, 9, 10)
    gioco = percorso(ProceduraGioco.da_identificatore(nodi[-1].elemento.tavola, 0))
    assert differenze(nodi[1], gioco[1]) > 0
    assert differenze(nodi[3], gioco[3]) == 0


def test_miliardi():
    ff = [dict.fromkeys("p0 p1 p2 j0 j1 j2".split(), "*")]*3
    dati = riepilogo_filtri(ff)
    assert quanti_classici(ff) == 1728
    assert len(dati) == 216
    assert {n for n, i in dati.values()} == {23_887_872}
    for t, (_, i) in dati.items():
        assert percorso_generale(combinazione(ff, i))[-1].elemento.tavola == t
    fine = 5_159_780_352
    assert combinazione(ff, fine) == (("DCS_U",)*3 + ("R_U",)*3,)*3
    for i in (0, fine+1):
        with pytest.raises(ValueError):
            combinazione(ff, i)


def test_ordine_e_frequenze():
    base = dict(p0="SCD_U", p1="SCD_U", p2="*", j0="*", j1="*", j2="*", j_uniform=True)
    ff = [base, dict(base, p0=["CSD_U", "SCD_U"]), base]
    assert quanti_classici(ff) == 1728
    assert quanti_classici([dict(zip("p0 p1 p2 j0 j1 j2".split(), s)) for s in _esempio()]) == 0
    reference = {}
    for i, params in enumerate(iter_combinations_ex(ff), 1):
        assert tuple(params) == combinazione(ff, i)
        finale = tuple(compute_T_perm(params)[2])
        n, primo = reference.get(finale, (0, i))
        reference[finale] = (n+1, primo)
    from gioco27.services.tabellone import numero_di
    assert sum(n for n, _ in reference.values()) == 3456
    assert {numero_di(t): dati for t, dati in reference.items()} == riepilogo_filtri(ff)
