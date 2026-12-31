#!/usr/bin/env python3
"""
Controlla che le dipendenze di «Gioco delle 27 carte» siano installate.

Uso:
    python controlla_requisiti.py          # uso del programma
    python controlla_requisiti.py --dev    # anche test, analisi statica e build
    python controlla_requisiti.py --avvio  # controllo rapido, usato da avvia.bat

Mostra per gruppi (Python, interfaccia grafica, runtime, export facoltativi e,
con --dev, test/build) che cosa e' presente, che cosa manca e che cosa ha una
versione non adatta, e in fondo il comando pip per rimediare. Le versioni
richieste si leggono da requirements.txt e requirements-dev.txt: qui non sono
ripetute.

Codice di uscita 1 solo se manca qualcosa di OBBLIGATORIO per avviare il
programma (Python troppo vecchio, numpy, tkinter); le librerie facoltative e
quelle di sviluppo non sono mai un errore fatale. Senza tkinter la CLI batch
(`python -m gioco27 --help`) funziona comunque.

Con --avvio non importa le librerie e non usa la rete: legge le versioni
installate. Se e' tutto a posto non scrive nulla; altrimenti scrive su stderr,
perche' stdout appartiene al programma. Codici di uscita:
    0  si puo' partire (le facoltative mancanti sono soltanto segnalate);
    3  una libreria indispensabile manca o ha una versione non adatta: pip puo' rimediare;
    4  manca tkinter, che non si installa con pip.
"""
import importlib
import importlib.util
import operator
import re
import sys
from pathlib import Path

#: requires-python di pyproject.toml (un test ne verifica la coerenza).
PYTHON_MINIMO = (3, 10)

# (modulo_da_importare, nome_pip, obbligatorio, descrizione)
DEPS = [
    ("tkinter",   None,        True,  "interfaccia grafica (inclusa in Python / pacchetto di sistema)"),
    ("numpy",     "numpy",     True,  "calcolo matriciale (runtime)"),
    ("reportlab", "reportlab", False, "export PDF (extra export)"),
    ("openpyxl",  "openpyxl",  False, "export Excel .xlsx (extra export)"),
    ("pypdf",     "pypdf",     False, "unione PDF nell'export parallelo (extra export)"),
    ("pikepdf",   "pikepdf",   False, "deduplica risorse nei PDF uniti (extra export)"),
]

# Solo con --dev: non servono per usare il programma.
DEV_DEPS = [
    ("pytest",      "pytest",      "test (extra test)"),
    ("pyflakes",    "pyflakes",    "analisi statica (extra test)"),
    ("pypdfium2",   "pypdfium2",   "rasterizzazione PDF in un test (extra test)"),
    ("PIL",         "pillow",      "immagini per pypdfium2 (extra test)"),
    ("build",       "build",       "sdist e wheel (extra build)"),
    ("PyInstaller", "pyinstaller", "eseguibile desktop (extra build)"),
]

_CONFRONTI = {">=": operator.ge, "<=": operator.le, "==": operator.eq,
              "!=": operator.ne, ">": operator.gt, "<": operator.lt}

# Etichette per obbligatorie e facoltative.
_ETICHETTE = {"manca": ("MANCA!", "manca "), "versione": ("VERS.!", "vers. "),
              "guasta": ("GUASTA", "guasta")}


def vincoli():
    """{libreria: ((confronto, versione), ...)} da requirements*.txt."""
    trovati = {}
    for nome in ("requirements.txt", "requirements-dev.txt"):
        try:
            testo = Path(__file__).resolve().with_name(nome).read_text(encoding="utf-8")
        except OSError:
            continue
        for riga in testo.splitlines():
            m = re.match(r"([A-Za-z0-9][\w.-]*)([^#;]*)", riga.strip())
            if m:
                trovati[m[1].lower()] = tuple(re.findall(r"(>=|<=|==|!=|>|<)\s*([\d.]+)", m[2]))
    return trovati


def _numeri(versione):
    """La parte numerica, senza zeri finali: «10.13.0.post1» diventa (10, 13)."""
    m = re.match(r"\d+(?:\.\d+)*", versione)
    numeri = [int(n) for n in m[0].split(".")] if m else []
    while numeri and numeri[-1] == 0:
        numeri.pop()
    return tuple(numeri)


def _installata(nome):
    """Versione dichiarata dalla libreria installata, senza importarla."""
    from importlib import metadata
    try:
        return metadata.version(nome)
    except metadata.PackageNotFoundError:
        return None


def esamina(imp, nome, richiesti=()):
    """(esito, versione) con esito «ok», «manca» o «versione»; non importa la libreria."""
    versione = _installata(nome) if nome else None
    if versione is None:
        spec = importlib.util.find_spec(imp)
        # Una cartella omonima nella directory corrente (es. `build/`) non e' la libreria.
        return ("manca", "") if spec is None or spec.origin is None else ("ok", "?")
    numeri = _numeri(versione)
    adatta = not numeri or all(_CONFRONTI[c](numeri, _numeri(v)) for c, v in richiesti)
    return ("ok" if adatta else "versione"), versione


def _serve(richiesti):
    return "serve " + ", ".join(c + v for c, v in richiesti) if richiesti else ""


def _version(mod):
    for attr in ("__version__", "Version", "VERSION", "version"):
        v = getattr(mod, attr, None)
        if v and isinstance(v, str):
            return v
    if getattr(mod, "__name__", "") == "tkinter":
        return str(getattr(mod, "TkVersion", "?"))
    return "?"


def _prova(imp):
    try:
        mod = importlib.import_module(imp)
    except Exception:
        return None
    # Una cartella omonima nella directory corrente (es. `build/`) si importa
    # come namespace package vuoto: non e' la libreria.
    if getattr(mod, "__file__", None) is None and imp not in sys.builtin_module_names:
        return None
    return mod


def _aiuto_tkinter():
    return ("tkinter non si installa con pip:\n"
            "  - Windows/macOS: reinstalla Python da python.org lasciando spuntato 'tcl/tk'\n"
            "  - Linux:         sudo apt install python3-tk\n"
            "  Senza tkinter funziona solo la CLI batch:  python -m gioco27 --help")


def avvio():
    """Controllo rapido prima di avviare il programma (vedi i codici in testa al file)."""
    richiesti = vincoli()
    indispensabili, facoltative, tkinter_mancante = [], [], False
    for imp, nome, obbligatoria, _desc in DEPS:
        servono = richiesti.get(nome, ())
        esito, versione = esamina(imp, nome, servono)
        if esito == "ok":
            continue
        if nome is None:
            tkinter_mancante = True
            continue
        voce = f"{nome} {versione}" if versione else f"{nome} (manca)"
        (indispensabili if obbligatoria else facoltative).append(
            f"{voce}: {_serve(servono)}" if servono else voce)
    righe, codice = [], 0
    if indispensabili:
        codice = 3
        righe = ["Librerie indispensabili mancanti o con una versione non adatta in questo Python:",
                 f"    {sys.executable}", *(f"  - {v}" for v in indispensabili)]
    elif tkinter_mancante:
        codice = 4
        righe = ["Manca tkinter, necessario per la finestra del programma.", _aiuto_tkinter()]
    elif facoltative:
        righe = ["Librerie facoltative, solo per gli export, da installare o aggiornare:",
                 *(f"  - {v}" for v in facoltative),
                 "Il programma si avvia comunque. Per averle:",
                 f'    "{sys.executable}" -m pip install -r requirements.txt']
    if righe:
        print("\n".join(righe), file=sys.stderr)
    return codice


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--avvio" in argv:
        return avvio()
    dev = "--dev" in argv
    fatali = []

    versione = sys.version_info[:2]
    ok_py = versione >= PYTHON_MINIMO
    print(f"Python {sys.version.split()[0]}  "
          f"({'OK' if ok_py else 'TROPPO VECCHIO'}: serve {'.'.join(map(str, PYTHON_MINIMO))} o superiore)")
    print(f"    {sys.executable}")
    if not ok_py:
        fatali.append("python")
    print("\nDipendenze di Gioco delle 27 carte:\n")

    richiesti = vincoli()
    da_installare, da_reinstallare = [], []

    def controlla(imp, nome, required, desc):
        servono = richiesti.get(nome, ())
        esito, installata = esamina(imp, nome, servono)
        if esito == "ok":
            mod = _prova(imp)
            if mod is not None:
                print(f"  [ OK ]  {imp:11} {_version(mod):>10}   {desc}")
                return
            esito = "guasta" if nome else "manca"
        nota = {"versione": f" - {_serve(servono)}",
                "guasta": " - installata ma non si carica"}.get(esito, "")
        print(f"  [{_ETICHETTE[esito][not required]}] {imp:11} {installata:>10}   {desc}{nota}")
        if required:
            fatali.append(imp)
        if nome and esito == "guasta":
            da_reinstallare.append(nome)
        elif nome:
            da_installare.append(
                f'"{nome}{",".join(c + v for c, v in servono)}"' if esito == "versione" else nome)

    for imp, nome, required, desc in DEPS:
        controlla(imp, nome, required, desc)
    if dev:
        print("\nSviluppo, test e build (--dev, mai obbligatorie):\n")
        for imp, nome, desc in DEV_DEPS:
            controlla(imp, nome, False, desc)

    print()
    if da_installare:
        print("Per installare o aggiornare le librerie segnalate:")
        print("    python -m pip install " + " ".join(dict.fromkeys(da_installare)))
        print("(tutto per l'uso: python -m pip install -r requirements.txt; "
              "per lo sviluppo: python -m pip install -r requirements-dev.txt)")
    if da_reinstallare:
        print("Per reinstallare le librerie che non si caricano:")
        print("    python -m pip install " + " ".join(da_reinstallare) + " --force-reinstall")
    if "tkinter" in fatali:
        print(_aiuto_tkinter())
    if not da_installare and not da_reinstallare and not fatali:
        print("Tutto a posto: nessuna dipendenza mancante.")

    # 1 solo se manca qualcosa di OBBLIGATORIO (Python, numpy, tkinter).
    return 1 if fatali else 0


if __name__ == "__main__":
    sys.exit(main())
