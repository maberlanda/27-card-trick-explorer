"""Collaudo del pacchetto: `--smoke-gui [RAPPORTO.json]`.

Percorre nel programma vero, e quindi nell'eseguibile distribuito, cio' che
dipende dal pacchetto e non dal codice: finestra, librerie degli export,
processi figli, lettura e scrittura delle sessioni. Usa una configurazione e una
cartella temporanee. Un passo che fallisce solleva un'eccezione.

Il rapporto facoltativo elenca i passi superati, le versioni delle librerie
native e i moduli caricati: serve a verificare che nulla arrivi da un Python
installato sul computer.
"""
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

__all__ = ["esegui"]

#: 216 configurazioni: abbastanza perche' l'export usi davvero piu' processi.
_FILTRI_PARALLELI = [dict(p0="*", p1="*", p2="*", j0="I_3", j1="I_3", j2="I_3")] + [
    dict(p0="SCD_U", p1="SCD_U", p2="SCD_U", j0="I_3", j1="I_3", j2="I_3") for _ in range(2)]
_FILTRI_UNO = [dict(p0="SCD_U", p1="SCD_U", p2="SCD_U", j0="I_3", j1="I_3", j2="I_3")
               for _ in range(3)]


def _richiedi(condizione, messaggio):
    # Non un `assert`: il controllo deve valere anche con `python -O`.
    if not condizione:
        raise RuntimeError(messaggio)


def _processo(_):
    return os.getpid()


def _pdf(cartella):
    from pypdf import PdfReader
    from .core.combinations import generate_pdf_ex_parallel
    from .core.detail_pdf import generate_detail_pdf_parallel

    for nome, genera in (("matrix", generate_pdf_ex_parallel),
                         ("detail", generate_detail_pdf_parallel)):
        percorso = cartella / f"{nome}.pdf"
        _richiedi(genera(percorso, _FILTRI_UNO, n_workers=1) == 1
                  and len(PdfReader(percorso).pages) == 1, f"Verifica PDF fallita: {nome}")


def _excel(cartella):
    from openpyxl import load_workbook
    from .core.export_analisi import scrivi_excel

    percorso = cartella / "analisi.xlsx"
    scrivi_excel([], percorso)
    libro = load_workbook(percorso, read_only=True)
    try:
        _richiedi(bool(libro.sheetnames), "Verifica Excel fallita")
    finally:
        libro.close()


def _multiprocesso(cartella):
    from pypdf import PdfReader
    from .core.combinations import generate_pdf_ex_parallel
    from .core.parallel import imap_ordered, plan_workers, COSTO_PAGINA_PDF

    # L'export torna da solo al calcolo sequenziale se i processi figli non
    # partono: qui si controlla prima che partano davvero.
    figli = set(imap_ordered(_processo, range(8), 2))
    _richiedi(figli and os.getpid() not in figli, "I processi figli non sono partiti")
    _richiedi(plan_workers(216, 2, cost_per_item=COSTO_PAGINA_PDF) is not None,
              "L'export di prova non usa piu' processi")
    percorso = cartella / "parallelo.pdf"
    _richiedi(generate_pdf_ex_parallel(percorso, _FILTRI_PARALLELI, n_workers=2) == 216
              and len(PdfReader(percorso).pages) == 216, "Verifica dell'export parallelo fallita")


def _sessione(app, cartella):
    percorso = cartella / "sessione.json"
    app._sessione_applica_strumento("explorer", {"testo": "MSC"})
    app._sessione_nota("explorer")
    prima = app._sessione.stato_scientifico
    _richiedi(prima.get("explorer") == {"testo": "MSC"}, "Sessione di prova non registrata")
    app._sessione_salva(percorso)
    app._sessione_nuova()
    _richiedi(not app._sessione.stato_scientifico, "Nuova sessione non vuota")
    _richiedi(app._sessione_carica(percorso).verificato
              and app._sessione.stato_scientifico == prima, "Sessione riaperta diversa da quella salvata")


def _versioni():
    """Versioni dichiarate dalle librerie incorporate, dove si possono leggere."""
    import platform
    import ssl
    import tkinter
    import zlib
    import numpy
    import openpyxl
    import pikepdf
    import PIL
    import pyexpat
    import pypdf
    import reportlab

    versioni = {"python": platform.python_version(), "openssl": ssl.OPENSSL_VERSION,
                "tcl/tk": tkinter.Tcl().eval("info patchlevel"), "zlib": zlib.ZLIB_RUNTIME_VERSION,
                "expat": pyexpat.EXPAT_VERSION, "numpy": numpy.__version__,
                "reportlab": reportlab.__version__, "openpyxl": openpyxl.__version__,
                "pypdf": pypdf.__version__, "pikepdf": pikepdf.__version__,
                "qpdf": pikepdf.__libqpdf_version__, "pillow": PIL.__version__}
    # lxml non e' una dipendenza del programma: la portano openpyxl e pikepdf.
    etree = sys.modules.get("lxml.etree")
    if etree is not None:
        for nome, valore in (("lxml", etree.LXML_VERSION[:3]), ("libxml2", etree.LIBXML_VERSION),
                             ("libxslt", etree.LIBXSLT_VERSION)):
            versioni[nome] = ".".join(map(str, valore))
    return versioni


def _moduli_caricati():
    """File .dll e .pyd caricati dal processo (solo Windows)."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.K32EnumProcessModules.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE),
                                          wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    k32.GetModuleFileNameW.argtypes = [wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
    moduli, serve = (wintypes.HMODULE * 2048)(), wintypes.DWORD()
    if not k32.K32EnumProcessModules(k32.GetCurrentProcess(), moduli, ctypes.sizeof(moduli),
                                     ctypes.byref(serve)):
        return []
    nome, trovati = ctypes.create_unicode_buffer(32768), []
    for modulo in moduli[:serve.value // ctypes.sizeof(wintypes.HMODULE)]:
        if k32.GetModuleFileNameW(modulo, nome, len(nome)):
            trovati.append(nome.value)
    return sorted(trovati, key=str.lower)


def esegui(rapporto=None):
    """Esegue tutti i passi; con `rapporto` scrive anche un file JSON."""
    from . import __version__
    from .core import config
    from .gui.app import App

    superati = []
    with TemporaryDirectory(prefix="gioco27-smoke-") as nome:
        cartella = Path(nome)
        config._CONFIG_DIR = cartella
        config._CONFIG_FILE = cartella / "config.json"
        app = App()
        try:
            app.update()
            _richiedi(app.winfo_viewable(), "Finestra principale non visualizzata")
            superati.append("finestra")
            for passo, azione in (("pdf", lambda: _pdf(cartella)),
                                  ("excel", lambda: _excel(cartella)),
                                  ("multiprocesso", lambda: _multiprocesso(cartella)),
                                  ("sessione", lambda: _sessione(app, cartella))):
                azione()
                superati.append(passo)
        finally:
            app.destroy()
    if rapporto:
        Path(rapporto).write_text(json.dumps({
            "programma": __version__, "congelato": bool(getattr(sys, "frozen", False)),
            "passi": superati, "versioni": _versioni(), "moduli": _moduli_caricati(),
        }, ensure_ascii=False, indent=1), encoding="utf-8")
    return superati
