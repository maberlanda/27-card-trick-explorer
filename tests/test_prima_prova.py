"""L'esperimento deve funzionare per qualunque carta pensata."""

import tkinter as tk

import pytest

from gioco27 import i18n
from gioco27.gui.prima_prova import PrimaProva


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_prima_prova(lingua):
    try:
        root = tk.Tk()
    except tk.TclError as errore:
        pytest.skip(str(errore))
    precedente = i18n.get_language()
    try:
        i18n.set_language(lingua)
        root.geometry("1000x640")
        root.update()
        v = PrimaProva(root)
        v.geometry("940x580")
        root.update()
        for carta in range(27):
            v._inizia()
            for fase, quanti in enumerate((9, 3, 1)):
                numeri = [int(c["text"]) for c in v.celle]
                colonna = numeri.index(carta) % 3
                assert colonna == carta // 3**fase % 3
                v.colonne[colonna].invoke()
                if carta < 3:
                    root.update()
                    assert v.avanti.winfo_viewable()
                    assert v.avanti.winfo_rooty() + v.avanti.winfo_height() < v.indietro.winfo_rooty()
                assert sum(c["relief"] == "solid" for c in v.celle) == quanti
                v.avanti.invoke()
            assert int(v.celle[13]["text"]) == carta
            assert v.titolo["text"] == i18n.tr("first.answer", card=carta)
            assert "27 → 9 → 3 → 1" in v.conteggio["text"]
            v.indietro.invoke()
            v.indietro.invoke()
            assert v.storia[-1].fase == 2
            assert all(b.instate(["!disabled"]) for b in v.colonne)
    finally:
        root.destroy()
        i18n.set_language(precedente)
