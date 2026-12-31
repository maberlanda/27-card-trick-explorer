"""Costruisce e verifica cio' che si distribuisce (vedi docs/PACCHETTI.md).

    python tools/pacchetto.py windows  --uscita CARTELLA   eseguibile, licenze, inventario, ZIP
    python tools/pacchetto.py verifica ZIP                 controlla e avvia proprio quello ZIP
    python tools/pacchetto.py sorgenti --uscita CARTELLA   sdist e wheel
    python tools/pacchetto.py archivi  CARTELLA            contenuto di sdist e wheel
    python tools/pacchetto.py impronte CARTELLA            SHA256SUMS.txt dei tre file

Lo ZIP ha il nome della release solo se il codice e' esattamente quello
dell'etichetta `v<versione>`. In ogni altro caso il nome contiene «prova» e il
commit: un file cosi' non si pubblica. Una cartella di uscita gia' occupata non
viene mai sovrascritta. Le verifiche non usano `assert`, quindi valgono anche con
`python -O`.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUISITI = ROOT / "requirements-pacchetto.txt"
TESTI = ROOT / "tools" / "licenze"
NOME = "27-card-trick-explorer"
CARTELLA = "Gioco27"
LICENZE = "LICENZE"

#: Interprete incorporato nell'eseguibile. python.org non pubblica installatori
#: Windows della 3.12 dopo la 3.12.10: questa versione, con le correzioni di
#: sicurezza successive, arriva da python-build-standalone tramite uv.
PYTHON = "3.12.16"

#: Costruzione installata da uv (file BUILD dell'interprete) e versione di liblzma
#: che incorpora. Il modulo _lzma non la riporta: la dichiara la ricetta, in
#: pythonbuild/downloads.json all'etichetta con questo stesso nome.
COSTRUZIONE = "20261211"
LIBLZMA = "5.8.5"

#: Componenti che l'eseguibile non deve contenere (motivi in gioco27.spec).
ESCLUSI = re.compile(r"(^|/)(lxml/|(ucrtbase|api-ms-win-[^/]*)\.dll$)", re.IGNORECASE)

#: Mai in un archivio distribuito: documenti riservati, dati e file personali.
RISERVATI = re.compile(
    r"(^|/)(\.private|\.local-archive|\.claude|\.git|\.github|\.gioco27|\.venv|Claude outputs|"
    r"ricerca|esperimenti)(/|$)|"
    r"(^|/)(EXP-[A-Z0-9]|CONTINUITA|MANDATO|PARERE_CODEX|PROSPETTO_OPERATIVO|PIANO_EVOLUTIVO|"
    r"RICONCILIAZIONE|CLAUDE\.md|\.env)|"
    r"\.(log|bak|tmp|orig)$", re.IGNORECASE)
_RESIDUI = re.compile(r"\.pdf$|\.py[cod]$|(^|/)(__pycache__|\.pytest_cache)(/|$)", re.IGNORECASE)


class ErrorePacchetto(Exception):
    """Un controllo non superato: il pacchetto non va distribuito."""


def _richiedi(condizione, messaggio):
    if not condizione:
        raise ErrorePacchetto(messaggio)


def _git(*args):
    try:
        r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def versione():
    testo = (ROOT / "gioco27" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'^__version__\s*=\s*"([^"]+)"', testo, re.M)[1]


def identita(commit=None):
    """Commit, data e stato del codice; `pubblicabile` solo sull'etichetta della versione."""
    v, dentro_git = versione(), _git("rev-parse", "--is-inside-work-tree") == "true"
    radice = _git("rev-parse", "--show-toplevel") if dentro_git else None
    if radice is None or Path(radice).resolve() != ROOT:
        dentro_git = False
    if dentro_git:
        commit = _git("rev-parse", "HEAD")
        modificato = bool(_git("status", "--porcelain"))
        epoca = int(_git("show", "-s", "--format=%ct", "HEAD"))
        etichette = (_git("tag", "--points-at", "HEAD") or "").split()
    else:
        commit, modificato, epoca, etichette = commit or "sconosciuto", True, 315532800, []
    pubblicabile = not modificato and f"v{v}" in etichette
    return {"versione": v, "commit": commit, "modificato": modificato, "epoca": epoca,
            "etichetta": f"v{v}" if pubblicabile else None, "pubblicabile": pubblicabile}


def nome_zip(chi):
    if chi["pubblicabile"]:
        return f"{NOME}-{chi['versione']}.zip"
    segno = "-modificato" if chi["modificato"] else ""
    return f"{NOME}-{chi['versione']}-prova-{chi['commit'][:7]}{segno}.zip"


# ───────────────────────────── ambiente bloccato ─────────────────────────────

def bloccate(testo=None):
    """{nome: (versione, vale_su_questo_sistema)} da requirements-pacchetto.txt."""
    testo = REQUISITI.read_text(encoding="utf-8") if testo is None else testo
    trovate = {}
    for riga in re.sub(r"\\\n\s*", " ", testo).splitlines():
        m = re.match(r"([A-Za-z0-9][\w.-]*)==([\w.]+)([^#]*)", riga.strip())
        if m:
            _richiedi("--hash=sha256:" in m[3], f"{m[1]}: manca l'impronta")
            solo_windows = "sys_platform" in m[3]
            trovate[_canonico(m[1])] = (m[2], not solo_windows or sys.platform == "win32")
    return trovate


def _canonico(nome):
    return re.sub(r"[-_.]+", "-", nome).lower()


def _installate():
    from importlib import metadata
    return {_canonico(d.metadata["Name"]): d for d in metadata.distributions()}


def controlla_ambiente():
    import platform
    _richiedi(sys.platform == "win32" and platform.machine() == "AMD64",
              "Il pacchetto Windows si costruisce su Windows a 64 bit")
    _richiedi(platform.python_version() == PYTHON,
              f"Serve Python {PYTHON}, qui c'e' {platform.python_version()}")
    segno = Path(sys.base_prefix) / "BUILD"
    costruzione = segno.read_text(encoding="ascii").strip() if segno.is_file() else "sconosciuta"
    _richiedi(costruzione == COSTRUZIONE, f"Costruzione di Python {costruzione}, attesa {COSTRUZIONE}: "
              "se e' cambiata, aggiornare COSTRUZIONE e LIBLZMA")
    presenti = _installate()
    for nome, (attesa, vale) in bloccate().items():
        trovata = presenti[nome].version if nome in presenti else "assente"
        _richiedi(not vale or trovata == attesa, f"{nome}: serve {attesa}, trovata {trovata}")
    return presenti


# ─────────────────────────────── componenti ──────────────────────────────────

#: Librerie native che accompagnano Python nella radice del pacchetto.
NATIVE = (
    (r"python3\d*\.dll", "Python"),
    (r"(libcrypto|libssl)-.*\.dll", "OpenSSL"),
    (r"libffi-.*\.dll", "libffi"),
    (r"zlib1?\.dll", "zlib"),
    (r"(tcl|tk)\d+t?\.dll", "Tcl/Tk"),
    (r"sqlite3\.dll", "SQLite"),
    (r"(vcruntime|msvcp|concrt)\d+.*\.dll", "Microsoft Visual C++ Runtime"),
)

#: componente: (licenza, testi da allegare, pagina da cui si ottiene il sorgente).
#: «python» e' il LICENSE.txt dell'interprete, «incorporati» la pagina di Python
#: sulle opere incluse (OpenSSL, expat, libffi, zlib, libmpdec e altre).
NOTI = {
    "Python": ("PSF-2.0", ("python", "incorporati"), "https://www.python.org/downloads/source/"),
    "OpenSSL": ("Apache-2.0", ("incorporati",), "https://openssl-library.org/source/"),
    "libffi": ("MIT", ("incorporati",), "https://github.com/libffi/libffi"),
    "zlib": ("Zlib", ("incorporati",), "https://zlib.net/"),
    "expat": ("MIT", ("incorporati",), "https://github.com/libexpat/libexpat"),
    "libmpdec": ("BSD-2-Clause", ("incorporati",), "https://www.bytereef.org/mpdecimal/"),
    "bzip2": ("bzip2-1.0.6", ("python",), "https://sourceware.org/bzip2/"),
    "liblzma (XZ Utils)": ("0BSD", (), "https://github.com/tukaani-project/xz/releases/tag/v" + LIBLZMA),
    "Tcl/Tk": ("TCL", ("python", "tk"), "https://www.tcl-lang.org/software/tcltk/"),
    "Microsoft Visual C++ Runtime": ("Microsoft Distributable Code", ("python",),
                                     "https://learn.microsoft.com/cpp/windows/redistributing-visual-cpp-files"),
}

#: Moduli di Python che contengono una libreria collegata staticamente.
INCORPORATE = {"pyexpat": "expat", "_decimal": "libmpdec", "_bz2": "bzip2", "_lzma": "liblzma (XZ Utils)"}


#: Note per chi verifica gli obblighi; finiscono nell'inventario.
NOTE = {
    "Python": f"Costruzione python-build-standalone {COSTRUZIONE}, installata con uv.",
    "Microsoft Visual C++ Runtime": "File firmati da Microsoft e non modificati, alle condizioni riportate "
                                    "in LICENSE.txt di Python; numpy e pikepdf ne portano una propria copia "
                                    "(msvcp140). La Universal CRT non e' inclusa: fa parte di Windows.",
    "pikepdf": "qpdf.dll incorpora libjpeg-turbo, OpenSSL e zlib: vedi third-party-licenses/README.md.",
    "numpy": "Incorpora OpenBLAS, LAPACK e la libreria di GCC con la sua eccezione.",
    "pyinstaller": "Avviatore dell'eseguibile, GPL-2.0-or-later con eccezione per i programmi distribuiti.",
    "liblzma (XZ Utils)": "La licenza 0BSD non richiede attribuzione; il testo e' anche in quella di Pillow.",
}


def _moduli_dell_eseguibile(exe):
    """Nomi dei moduli Python e degli script contenuti nell'eseguibile."""
    from PyInstaller.archive.readers import CArchiveReader
    archivio = CArchiveReader(str(exe))
    nomi, script = set(), set()
    for nome, voce in archivio.toc.items():
        if nome.lower().endswith(".pyz"):
            nomi |= set(archivio.open_embedded_archive(nome).toc)
        elif voce[-1] in ("s", "m", "M"):
            script.add(nome)
    return nomi, script


def _proprietari(presenti):
    """{percorso relativo del file installato: libreria}."""
    return {str(f).replace("\\", "/"): nome for nome, d in presenti.items() for f in (d.files or ())}


def _modulo(nome):
    """`numpy/_core/x.cp312-win_amd64.pyd` oppure `numpy.linalg` -> primo livello."""
    return re.split(r"[./]", nome)[0]


def componenti(cartella, presenti):
    """{componente: [file]}; un file di origine sconosciuta e' un errore."""
    interno = cartella / "_internal"
    proprietari = _proprietari(presenti)
    from importlib import metadata
    pacchetti = {m: _canonico(d[0]) for m, d in metadata.packages_distributions().items()}
    standard = set(sys.stdlib_module_names)
    trovati, ignoti = {}, []

    def aggiungi(componente, voce):
        trovati.setdefault(componente, []).append(voce)

    def di_modulo(modulo, voce):
        primo = _modulo(modulo)
        if primo == "gioco27":
            aggiungi("gioco27", voce)
        elif primo in standard:
            aggiungi("Python", voce)
            if primo in INCORPORATE:
                aggiungi(INCORPORATE[primo], voce)
        elif primo in pacchetti:
            aggiungi(pacchetti[primo], voce)
        elif primo.startswith(("pyi", "_pyi", "struct")):
            aggiungi("pyinstaller", voce)
        else:
            ignoti.append(voce)

    exe = cartella / f"{CARTELLA}.exe"
    aggiungi("pyinstaller", exe.name)                       # l'avviatore
    moduli, script = _moduli_dell_eseguibile(exe)
    for modulo in sorted(moduli):
        di_modulo(modulo, f"{exe.name}!{modulo}")
    for nome in sorted(script - {"gioco27"}):
        di_modulo(nome, f"{exe.name}!{nome}")

    for percorso in sorted(p for p in interno.rglob("*") if p.is_file()):
        rel = percorso.relative_to(interno).as_posix()
        primo = rel.split("/")[0]
        nativa = next((c for schema, c in NATIVE if re.fullmatch(schema, rel, re.I)), None)
        if rel in proprietari:
            aggiungi(proprietari[rel], rel)
        elif nativa:
            aggiungi(nativa, rel)
        elif primo in ("_tcl_data", "_tk_data") or re.fullmatch(r"tcl\d", primo):
            aggiungi("Tcl/Tk", rel)
        elif rel == "LICENSE" or primo == "gioco27":
            aggiungi("DejaVu" if rel.lower().endswith(".ttf") else "gioco27", rel)
        elif rel == "base_library.zip":
            aggiungi("Python", rel)
        elif primo.endswith(".dist-info"):
            aggiungi(_canonico(primo.rsplit("-", 1)[0]), rel)
        else:
            di_modulo(rel, rel)
    _richiedi(not ignoti, "Componenti di origine sconosciuta: " + ", ".join(ignoti[:20]))
    return trovati


def _versione_nel_file(percorso, schema):
    """La versione che una libreria collegata staticamente riporta nel proprio codice."""
    trovate = {m.decode() for m in re.findall(schema, percorso.read_bytes())} if percorso.is_file() else ()
    return " e ".join(sorted(trovate)) or "non dichiarata"


def _versioni_native(interno):
    import pyexpat
    import ssl
    import tkinter
    import zlib
    from _decimal import __libmpdec_version__
    # zlib c'e' due volte: dentro Python e come zlib1.dll, usata da Tcl.
    di_tcl = _versione_nel_file(interno / "zlib1.dll", rb"deflate (\d[\d.]+) Copyright")
    di_python = zlib.ZLIB_RUNTIME_VERSION
    return {"Python": PYTHON, "OpenSSL": ssl.OPENSSL_VERSION.split()[1],
            "zlib": di_python if di_tcl == di_python else f"{di_python} (Python), {di_tcl} (zlib1.dll)",
            "expat": pyexpat.EXPAT_VERSION.replace("expat_", ""), "libmpdec": __libmpdec_version__,
            "bzip2": _versione_nel_file(interno / "_bz2.pyd", rb"(\d\.\d\.\d), \d+-\w{3}-\d{4}"),
            "libffi": _versione_nel_file(interno / "libffi-8.dll", rb"(?<![\d.])(3\.\d\.\d+)(?![\d.])"),
            "liblzma (XZ Utils)": LIBLZMA,
            "Microsoft Visual C++ Runtime": _metadati_exe(interno / "VCRUNTIME140.dll").get(
                "040904b0.FileVersion", "non dichiarata"),
            "Tcl/Tk": tkinter.Tcl().eval("info patchlevel")}


def _testi_di(dist):
    """[(nome, contenuto)] delle licenze che la libreria porta con se'."""
    base = Path(dist._path)
    nomi = dist.metadata.get_all("License-File") or []
    trovati = []
    for nome in nomi:
        candidati = [base / "licenses" / nome, base / nome, base / "license_files" / nome]
        p = next((c for c in candidati if c.is_file()), None)
        _richiedi(p is not None, f"{dist.metadata['Name']}: licenza dichiarata ma assente: {nome}")
        trovati.append((nome.replace("/", "_"), p.read_bytes()))
    if not trovati:
        for p in sorted(base.rglob("*")):
            if p.is_file() and re.match(r"(licen[cs]e|copying|notice)", p.name, re.I):
                trovati.append((p.name, p.read_bytes()))
    return trovati


def _licenza_dichiarata(dist):
    m = dist.metadata
    return m.get("License-Expression") or next(
        (c.split("::")[-1].strip() for c in m.get_all("Classifier") or () if c.startswith("License ::")),
        None) or (m.get("License") or "").splitlines()[0]


def _testo_noto(chiave, interno):
    if chiave == "python":
        return ("LICENSE.txt", (Path(sys.base_prefix) / "LICENSE.txt").read_bytes())
    if chiave == "incorporati":
        return ("opere-incorporate.rst", (TESTI / "python-3.12-license.rst").read_bytes())
    return ("license.terms", (interno / "_tk_data" / "license.terms").read_bytes())


def inventario(cartella, presenti, chi):
    """Scrive LICENZE/ e COMPONENTI.json; fallisce se a un componente manca la licenza."""
    interno, dest = cartella / "_internal", cartella / LICENZE
    trovati, native, voci = componenti(cartella, presenti), _versioni_native(interno), []
    dest.mkdir()
    for nome in sorted(trovati, key=str.lower):
        if nome == "gioco27":
            v, licenza, sorgente = chi["versione"], "GPL-3.0-only", \
                "https://github.com/maberlanda/27-card-trick-explorer"
            testi = [("LICENSE", (ROOT / "LICENSE").read_bytes())]
        elif nome == "DejaVu":
            v, licenza, sorgente = "2.37", "Bitstream-Vera e Arev", "https://dejavu-fonts.github.io/"
            testi = [("LICENSE-DejaVu.txt", (ROOT / "gioco27/assets/LICENSE-DejaVu.txt").read_bytes())]
        elif nome in NOTI:
            licenza, chiavi, sorgente = NOTI[nome]
            v, testi = native.get(nome, "non dichiarata"), [_testo_noto(k, interno) for k in chiavi]
            _richiedi(testi or nome in NOTE, f"{nome}: nessuna licenza")
        else:
            _richiedi(nome in presenti, f"{nome}: componente senza licenza nota")
            dist = presenti[nome]
            v, licenza = dist.version, _licenza_dichiarata(dist)
            sorgente = f"https://pypi.org/project/{nome}/{v}/#files"
            testi = _testi_di(dist)
            _richiedi(testi, f"{nome}: nessun testo di licenza")
        sotto = dest / re.sub(r"[^\w.-]+", "-", nome).strip("-")
        scritti = []
        for file, contenuto in testi:
            _richiedi(contenuto.strip(), f"{nome}: licenza vuota ({file})")
            sotto.mkdir(exist_ok=True)
            (sotto / file).write_bytes(contenuto)
            scritti.append(f"{LICENZE}/{sotto.name}/{file}")
        voci.append({"componente": nome, "versione": v, "licenza": licenza, "testi": scritti,
                     "sorgente": sorgente, "nota": NOTE.get(nome, ""), "elementi": len(trovati[nome])})
    dati = {"programma": "Gioco delle 27 carte", **{k: chi[k] for k in (
        "versione", "commit", "modificato", "etichetta", "pubblicabile")},
        "ambiente": {"python": sys.version, "sistema": "Windows AMD64",
                     "strumenti": {n: presenti[n].version for n in (
                         "pyinstaller", "pyinstaller-hooks-contrib", "setuptools")}},
        "componenti": voci}
    (cartella / "COMPONENTI.json").write_text(
        json.dumps(dati, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (dest / "LEGGIMI.txt").write_text(_indice(dati), encoding="utf-8", newline="\r\n")
    return dati


def _indice(dati):
    righe = [f"Gioco delle 27 carte {dati['versione']} (commit {dati['commit']})", "",
             "Il programma e' distribuito con licenza GPL-3.0-only. I componenti elencati qui",
             "conservano la propria: i testi sono nelle sottocartelle.", "",
             "The program is distributed under GPL-3.0-only. The components listed here keep",
             "their own licenses: the texts are in the subfolders.", ""]
    for c in dati["componenti"]:
        righe += [f"{c['componente']} {c['versione']} - {c['licenza']}", f"    {c['sorgente']}"]
        righe += [f"    {c['nota']}"] if c["nota"] else []
    return "\n".join(righe) + "\n"


# ─────────────────────────────── costruzione ─────────────────────────────────

def nomi_riservati(nomi):
    """I nomi che non devono stare in un archivio distribuito."""
    return [n for n in nomi if RISERVATI.search(n)]


def controlla_contenuto(cartella, dati):
    """Il pacchetto contiene quanto dichiarato e niente di riservato."""
    nomi = [p.relative_to(cartella).as_posix() for p in cartella.rglob("*") if p.is_file()]
    _richiedi(not nomi_riservati(nomi), f"File riservati: {nomi_riservati(nomi)[:10]}")
    residui = [n for n in nomi if _RESIDUI.search(n) and not n.startswith("_internal/_t")]
    residui = [n for n in residui if not n.endswith(".pyd")]
    _richiedi(not residui, f"File estranei: {residui[:10]}")
    esclusi = [n for n in nomi if ESCLUSI.search(n)]
    _richiedi(not esclusi, f"Componenti da non distribuire: {esclusi[:10]}")
    for atteso in (f"{CARTELLA}.exe", "COMPONENTI.json", f"{LICENZE}/LEGGIMI.txt", "_internal/LICENSE",
                   "_internal/gioco27/assets/DejaVuSans.ttf",
                   "_internal/gioco27/assets/LICENSE-DejaVu.txt"):
        _richiedi(atteso in nomi, f"Manca {atteso}")
    for c in dati["componenti"]:
        for testo in c["testi"]:
            _richiedi(testo in nomi, f"{c['componente']}: manca {testo}")
        _richiedi(c["testi"] or c["nota"], f"{c['componente']}: nessuna licenza")
    nomi_componenti = {c["componente"] for c in dati["componenti"]}
    for obbligatorio in ("gioco27", "DejaVu", "Python", "OpenSSL", "Tcl/Tk", "numpy", "reportlab",
                         "openpyxl", "pypdf", "pikepdf", "pillow", "pyinstaller"):
        _richiedi(obbligatorio in nomi_componenti, f"{obbligatorio}: componente atteso e assente")
    return nomi


def comprimi(cartella, destinazione, epoca):
    """ZIP con ordine e date fissi: stessa cartella, stessa impronta."""
    data = time.gmtime(max(epoca, 315532800))[:6]
    with zipfile.ZipFile(destinazione, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted((p for p in cartella.rglob("*") if p.is_file()),
                        key=lambda p: p.relative_to(cartella).as_posix()):
            voce = zipfile.ZipInfo(f"{cartella.name}/{p.relative_to(cartella).as_posix()}", data)
            voce.compress_type, voce.create_system, voce.external_attr = zipfile.ZIP_DEFLATED, 0, 0x20
            with p.open("rb") as origine, z.open(voce, "w") as f:
                shutil.copyfileobj(origine, f, 1 << 20)


def impronta(percorso):
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def _cartella_nuova(percorso):
    percorso = Path(percorso).resolve()
    _richiedi(not percorso.exists() or not any(percorso.iterdir()),
              f"La cartella di uscita non e' vuota: {percorso}")
    percorso.mkdir(parents=True, exist_ok=True)
    return percorso


def costruisci_windows(uscita, commit=None):
    presenti, chi = controlla_ambiente(), identita(commit)
    uscita = _cartella_nuova(uscita)
    with tempfile.TemporaryDirectory(prefix="gioco27-pacchetto-") as lavoro:
        lavoro = Path(lavoro)
        env = dict(os.environ, SOURCE_DATE_EPOCH=str(chi["epoca"]), PYTHONHASHSEED="1",
                   GIOCO27_COMMIT=chi["commit"] + (" (modificato)" if chi["modificato"] else ""),
                   PYINSTALLER_CONFIG_DIR=str(lavoro / "config"))
        r = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                            "--distpath", str(lavoro / "dist"), "--workpath", str(lavoro / "work"),
                            str(ROOT / "gioco27.spec")], cwd=lavoro, env=env)
        _richiedi(r.returncode == 0, "PyInstaller non riuscito")
        cartella = lavoro / "dist" / CARTELLA
        dati = inventario(cartella, presenti, chi)
        controlla_contenuto(cartella, dati)
        destinazione = uscita / nome_zip(chi)
        comprimi(cartella, destinazione, chi["epoca"])
    print(f"{destinazione}\nsha256 {impronta(destinazione)}\n{len(dati['componenti'])} componenti, "
          f"{'pubblicabile' if chi['pubblicabile'] else 'PROVA, da non pubblicare'}")
    return destinazione


# ─────────────────────────── verifica dello ZIP ──────────────────────────────

def _metadati_exe(exe):
    """Le stringhe di versione dell'eseguibile, lette da Windows."""
    import ctypes
    v = ctypes.WinDLL("version")
    dimensione = v.GetFileVersionInfoSizeW(str(exe), None)
    _richiedi(dimensione, "Eseguibile senza metadati")
    dati = ctypes.create_string_buffer(dimensione)
    v.GetFileVersionInfoW(str(exe), 0, dimensione, dati)
    trovati = {}
    for lingua in ("041004b0", "040904b0"):
        for campo in ("ProductName", "FileDescription", "CompanyName", "LegalCopyright",
                      "ProductVersion", "FileVersion", "OriginalFilename", "Comments"):
            p, n = ctypes.c_void_p(), ctypes.c_uint()
            if v.VerQueryValueW(dati, f"\\StringFileInfo\\{lingua}\\{campo}",
                                ctypes.byref(p), ctypes.byref(n)) and n.value:
                trovati[f"{lingua}.{campo}"] = ctypes.wstring_at(p.value)
    return trovati


def _senza_python(casa):
    """Ambiente di un Windows senza Python: solo le cartelle di sistema nel PATH."""
    sistema = os.environ["SystemRoot"]
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PYTHON", "VIRTUAL_ENV", "UV_", "PIP_", "CONDA", "TCL_", "TK_"))}
    env.update(PATH=f"{sistema}\\System32;{sistema}", USERPROFILE=str(casa), HOME=str(casa))
    return env


def _esegui(exe, env, *args, attesa=180):
    """(codice, uscita) dell'eseguibile, con stdout e stderr rediretti su un file."""
    with tempfile.TemporaryFile() as f:
        r = subprocess.run([str(exe), *args], cwd=exe.parent, env=env, stdin=subprocess.DEVNULL,
                           stdout=f, stderr=subprocess.STDOUT, timeout=attesa)
        f.seek(0)
        return r.returncode, f.read().decode("utf-8")


def _moduli_esterni(moduli, cartella):
    """Estensioni e DLL di Python caricate da fuori della cartella del pacchetto.

    Entrambi i percorsi si risolvono: Windows puo' scrivere la stessa cartella in forma
    abbreviata (RUNNER~1) o estesa, e il confronto del solo testo le crede diverse.
    """
    base = Path(cartella).resolve()
    return [m for m in moduli if not Path(m).resolve().is_relative_to(base)
            and (m.lower().endswith(".pyd") or re.search(r"\\python\d*\.dll$", m, re.I))]


def verifica_zip(zip_, rapporto=None):
    """Estrae lo ZIP in una cartella nuova, lo controlla e lo avvia senza Python nel PATH."""
    zip_ = Path(zip_).resolve()
    prima = impronta(zip_)
    with tempfile.TemporaryDirectory(prefix="gioco27 verifica à ", ignore_cleanup_errors=True) as t:
        t = Path(t)
        with zipfile.ZipFile(zip_) as z:
            _richiedi(z.testzip() is None, "ZIP danneggiato")
            _richiedi(all(n.startswith(f"{CARTELLA}/") and ".." not in n for n in z.namelist()),
                      "Percorsi inattesi nello ZIP")
            z.extractall(t)
        cartella = t / CARTELLA
        dati = json.loads((cartella / "COMPONENTI.json").read_text(encoding="utf-8"))
        nomi = controlla_contenuto(cartella, dati)
        _richiedi(zip_.name == nome_zip(dati), f"Nome incoerente: {zip_.name}, atteso {nome_zip(dati)}")
        exe, casa = cartella / f"{CARTELLA}.exe", t / "profilo"
        casa.mkdir()
        meta = _metadati_exe(exe)
        for lingua, prodotto in (("041004b0", "Gioco delle 27 carte"), ("040904b0", "27-card trick")):
            _richiedi(meta.get(f"{lingua}.ProductName") == prodotto
                      and meta.get(f"{lingua}.ProductVersion") == dati["versione"]
                      and meta.get(f"{lingua}.CompanyName") == "Maurizio Berlanda"
                      and "Maurizio Berlanda" in meta.get(f"{lingua}.LegalCopyright", "")
                      and dati["commit"] in meta.get(f"{lingua}.Comments", ""),
                      f"Metadati incompleti: {meta}")
        env = _senza_python(casa)
        for args in (["--selftest"], ["selftest", "--json"], ["--version"]):
            codice, _ = _esegui(exe, env, *args)
            _richiedi(codice == 0, f"{args}: codice {codice}")
        codice, _ = _esegui(exe, env, "validate", str(t / "assente.json"))
        _richiedi(codice == 3, f"validate su un file assente: codice {codice}, atteso 3")
        esito = t / "collaudo.json"
        codice, _ = _esegui(exe, env, "--smoke-gui", str(esito), attesa=300)
        registro = casa / ".gioco27" / "gioco27.log"
        _richiedi(codice == 0, "Collaudo fallito:\n" + (
            registro.read_text(encoding="utf-8", errors="replace")[-3000:] if registro.is_file() else ""))
        collaudo = json.loads(esito.read_text(encoding="utf-8"))
        _richiedi(collaudo["congelato"] and collaudo["programma"] == dati["versione"]
                  and collaudo["passi"] == ["finestra", "pdf", "excel", "multiprocesso", "sessione"],
                  f"Collaudo incompleto: {collaudo['passi']}")
        esterni = _moduli_esterni(collaudo["moduli"], cartella)
        _richiedi(collaudo["moduli"] and not esterni, f"Moduli Python esterni al pacchetto: {esterni}")
        for c in dati["componenti"]:
            letta = collaudo["versioni"].get(c["componente"].lower())
            if letta:
                letta = letta.replace("expat_", "").replace("OpenSSL ", "").split()[0]
                _richiedi(letta == c["versione"].split()[0],
                          f"{c['componente']}: inventario {c['versione']}, eseguibile {letta}")
        time.sleep(1)                       # l'antivirus puo' trattenere l'eseguibile appena chiuso
    _richiedi(impronta(zip_) == prima, "Lo ZIP e' cambiato durante la verifica")
    risultato = {"file": zip_.name, "sha256": prima, "versione": dati["versione"], "commit": dati["commit"],
                 "pubblicabile": dati["pubblicabile"], "voci": len(nomi), "passi": collaudo["passi"],
                 "versioni": collaudo["versioni"], "metadati": meta}
    if rapporto:
        Path(rapporto).write_text(json.dumps(risultato, ensure_ascii=False, indent=1) + "\n",
                                  encoding="utf-8")
    print(f"{zip_.name}: verificato\nsha256 {prima}")
    return risultato


# ───────────────────────────── sdist e wheel ─────────────────────────────────

def costruisci_sorgenti(uscita):
    """sdist e wheel dai soli file versionati, con gli strumenti gia' installati."""
    chi, uscita = identita(), _cartella_nuova(uscita)
    tracciati = _git("ls-files", "-z")
    _richiedi(tracciati, "Serve un checkout Git: si impacchettano solo i file versionati")
    presenti = _installate()
    for nome in ("build", "setuptools"):
        attesa = bloccate()[nome][0]
        trovata = presenti[nome].version if nome in presenti else "assente"
        _richiedi(trovata == attesa, f"{nome}: serve {attesa}, trovata {trovata}")
    with tempfile.TemporaryDirectory(prefix="gioco27-sorgenti-") as t:
        for rel in tracciati.split("\0"):
            if rel:
                (Path(t) / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, Path(t) / rel)
                os.utime(Path(t) / rel, (chi["epoca"], chi["epoca"]))
        r = subprocess.run([sys.executable, "-m", "build", "--no-isolation", "--outdir", str(uscita), t],
                           cwd=t, env=dict(os.environ, SOURCE_DATE_EPOCH=str(chi["epoca"])))
    _richiedi(r.returncode == 0, "Costruzione non riuscita")
    controlla_archivi(uscita)


def controlla_archivi(cartella):
    """sdist e wheel: solo file versionati, documentazione pubblica presente, niente di riservato."""
    v, cartella = versione(), Path(cartella)
    with zipfile.ZipFile(cartella / f"gioco27-{v}-py3-none-any.whl") as z:
        ruota = z.namelist()
    with tarfile.open(cartella / f"gioco27-{v}.tar.gz") as t:
        sorgente = [m.name.split("/", 1)[1] for m in t.getmembers() if m.isfile()]
    for nome, elenco in (("wheel", ruota), ("sdist", sorgente)):
        _richiedi(not nomi_riservati(elenco), f"{nome}: file riservati {nomi_riservati(elenco)[:10]}")
        residui = [n for n in elenco if _RESIDUI.search(n)]
        _richiedi(not residui, f"{nome}: file estranei {residui[:10]}")
    tracciati = _git("ls-files", "-z")
    if tracciati:
        noti = set(tracciati.split("\0"))
        generati = re.compile(r"PKG-INFO|setup\.cfg|gioco27\.egg-info/.*|gioco27-[^/]+\.dist-info/.*")
        for nome, elenco in (("wheel", ruota), ("sdist", sorgente)):
            estranei = [n for n in elenco if n not in noti and not generati.fullmatch(n)]
            _richiedi(not estranei, f"{nome}: file non versionati {estranei[:10]}")
        pubblici = {n for n in noti if n.startswith("docs/") and n.endswith((".md", ".csv"))}
        _richiedi(pubblici <= set(sorgente),
                  f"sdist: manca documentazione pubblica {sorted(pubblici - set(sorgente))[:10]}")
    print(f"wheel: {len(ruota)} voci; sdist: {len(sorgente)} voci; nessun file riservato")


def scrivi_impronte(cartella):
    """SHA256SUMS.txt dei tre file della release, tutti della stessa versione."""
    cartella, v = Path(cartella), versione()
    zips = sorted(cartella.glob(f"{NOME}-{v}*.zip"))
    attesi = [*zips, cartella / f"gioco27-{v}-py3-none-any.whl", cartella / f"gioco27-{v}.tar.gz"]
    _richiedi(len(zips) == 1 and all(p.is_file() for p in attesi),
              f"Servono uno ZIP, la wheel e la sdist della {v}")
    testo = "".join(f"{impronta(p)}  {p.name}\n" for p in attesi)
    (cartella / "SHA256SUMS.txt").write_text(testo, encoding="ascii", newline="\n")
    print(testo, end="")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="comando", required=True)
    s = sub.add_parser("windows")
    s.add_argument("--uscita", required=True)
    s.add_argument("--commit", help="solo fuori da un checkout Git: da quale commit vengono i file")
    s = sub.add_parser("verifica")
    s.add_argument("zip")
    s.add_argument("--rapporto")
    s = sub.add_parser("sorgenti")
    s.add_argument("--uscita", required=True)
    sub.add_parser("archivi").add_argument("cartella")
    sub.add_parser("impronte").add_argument("cartella")
    a = p.parse_args(argv)
    try:
        if a.comando == "windows":
            costruisci_windows(a.uscita, a.commit)
        elif a.comando == "verifica":
            verifica_zip(a.zip, a.rapporto)
        elif a.comando == "sorgenti":
            costruisci_sorgenti(a.uscita)
        elif a.comando == "archivi":
            controlla_archivi(a.cartella)
        else:
            scrivi_impronte(a.cartella)
    except ErrorePacchetto as errore:
        print(f"NON SUPERATO: {errore}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
