"""Configurazione pytest: rende importabile il package `gioco27` dai test."""
import os
import sys

# La cartella che contiene questo file contiene anche il package gioco27/.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def radice_tk():
    """Solo un display facoltativo assente giustifica uno skip."""
    import tkinter as tk
    import pytest
    try:
        root = tk.Tk()
        root.update_idletasks()
        return root
    except tk.TclError as exc:
        if not os.environ.get("CI") and str(exc).startswith((
                "no display name and no $DISPLAY", "couldn't connect to display")):
            pytest.skip(str(exc))
        raise
