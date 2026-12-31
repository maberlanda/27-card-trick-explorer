# -*- mode: python ; coding: utf-8 -*-
# Spec PyInstaller ufficiale di «Gioco delle 27 carte» (versionata dal
# compartimento K, N04).
#
# Uso (dalla radice del repository, con le dipendenze di build e di export):
#     pip install .[export,build]
#     pyinstaller gioco27.spec
#
# Il pacchetto che si pubblica si costruisce invece con
#     python tools/pacchetto.py windows --uscita CARTELLA
# che usa questa stessa ricetta con versioni bloccate e aggiunge licenze,
# inventario e controlli (docs/PACCHETTI.md).
#
# Risultato: dist/Gioco27/Gioco27[.exe] (cartella autonoma, niente Python
# richiesto). Per un singolo file portatile impostare `onefile = True` qui
# sotto (avvio piu' lento).
#
# Tutti i percorsi sono ancorati alla cartella di questo file (SPECPATH),
# non alla cartella corrente. I PDF fonte (LIBRO_MAIN.pdf, Articolo.pdf) NON
# fanno parte del bundle (DP12).

import os
import re
import sys

onefile = False
_radice = SPECPATH  # noqa: F821 — definita da PyInstaller durante l'esecuzione della spec


def _qui(*parti):
    return os.path.join(_radice, *parti)


def _versione_windows():
    """Proprieta' del file mostrate da Windows; None sugli altri sistemi."""
    if sys.platform != "win32":
        return None
    from PyInstaller.utils.win32 import versioninfo as vi
    with open(_qui("gioco27", "__init__.py"), encoding="utf-8") as f:
        versione = re.search(r'^__version__\s*=\s*"([^"]+)"', f.read(), re.M)[1]
    numeri = tuple((list(map(int, re.findall(r"\d+", versione))) + [0] * 4)[:4])
    commit = os.environ.get("GIOCO27_COMMIT", "sconosciuto")

    def tabella(codice, nome, descrizione, copyright_, sorgente):
        campi = {"CompanyName": "Maurizio Berlanda", "ProductName": nome,
                 "FileDescription": descrizione, "LegalCopyright": copyright_,
                 "FileVersion": versione, "ProductVersion": versione,
                 "InternalName": "Gioco27", "OriginalFilename": "Gioco27.exe",
                 "Comments": f"{sorgente}: https://github.com/maberlanda/27-card-trick-explorer"
                             f" - commit {commit}"}
        return vi.StringTable(codice, [vi.StringStruct(k, v) for k, v in campi.items()])

    return vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=numeri, prodvers=numeri),
        kids=[vi.StringFileInfo([
                  tabella("041004b0", "Gioco delle 27 carte",
                          "Gioco delle 27 carte - Analisi combinazioni",
                          "© 2026 Maurizio Berlanda. Licenza GPL-3.0-only.", "Codice sorgente"),
                  tabella("040904b0", "27-card trick", "27-card trick - Combination analysis",
                          "© 2026 Maurizio Berlanda. License GPL-3.0-only.", "Source code")]),
              vi.VarFileInfo([vi.VarStruct("Translation", [0x0410, 1200, 0x0409, 1200])])])


a = Analysis(  # noqa: F821
    [_qui("gioco27.py")],              # launcher: freeze_support() + gioco27.__main__.main
    pathex=[_radice],
    binaries=[],
    datas=[
        (_qui("gioco27", "assets"), os.path.join("gioco27", "assets")),  # font DejaVu + LICENSE-DejaVu.txt
        (_qui("LICENSE"), "."),                                            # GPL-3.0 del programma
    ],
    # Export facoltativi (extra `export` di pyproject.toml): importati in modo
    # pigro dal codice, quindi vanno dichiarati. Se mancano nell'ambiente di
    # build, PyInstaller avvisa e l'eseguibile li segnala come non disponibili.
    # Il renderer del PDF matriciale è caricato dinamicamente da combinations.
    hiddenimports=["reportlab", "openpyxl", "pypdf", "pikepdf", "gioco27.core.matrix_pdf"],
    # openpyxl e pikepdf la usano solo se c'e', e per funzioni che il programma non
    # chiama. Senza, l'eseguibile non incorpora libiconv (LGPL) e libxml2.
    excludes=["lxml"],
    noarchive=False,
)
# La Universal CRT fa parte di Windows 10 e 11, che ignorano una copia accanto al
# programma: non si ridistribuisce.
a.binaries = [voce for voce in a.binaries
              if not re.fullmatch(r"(ucrtbase|api-ms-win-.*)\.dll", os.path.basename(voce[0]), re.I)]
pyz = PYZ(a.pure)  # noqa: F821

if onefile:
    exe = EXE(  # noqa: F821
        pyz, a.scripts, a.binaries, a.datas,
        name="Gioco27",
        console=False,            # niente finestra console: e' una GUI
        upx=False,
        version=_versione_windows(),
    )
else:
    exe = EXE(  # noqa: F821
        pyz, a.scripts,
        exclude_binaries=True,
        name="Gioco27",
        console=False,
        upx=False,
        version=_versione_windows(),
    )
    coll = COLLECT(exe, a.binaries, a.datas, name="Gioco27")  # noqa: F821
