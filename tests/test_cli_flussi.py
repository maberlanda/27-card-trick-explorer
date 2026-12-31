"""Riga di comando con l'uscita rediretta: stesso testo, UTF-8, stessi codici.

I comandi girano come processi veri, con l'uscita su file e senza variabili che
cambino la codifica: e' la situazione in cui su Windows falliva la scrittura di
Γ, ≠ e ✗ e il codice di uscita diventava 1.
"""
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from gioco27 import cli, i18n
from gioco27.services import esperimento as E

ROOT = Path(__file__).resolve().parents[1]
IDENTITA = [str(i) for i in range(27)]


def _ambiente(**extra):
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONIOENCODING", "PYTHONUTF8", "PYTHONLEGACYWINDOWSSTDIO", "DISPLAY")}
    return dict(env, PYTHONDONTWRITEBYTECODE="1", **extra)


def _su_file(cartella, *args, **extra):
    """(codice, stdout, stderr) letti come byte da due file."""
    with open(cartella / "out.txt", "wb") as out, open(cartella / "err.txt", "wb") as err:
        p = subprocess.run([sys.executable, "-B", "-m", "gioco27", *map(str, args)], cwd=ROOT,
                           env=_ambiente(**extra), stdout=out, stderr=err, timeout=120)
    return p.returncode, (cartella / "out.txt").read_bytes(), (cartella / "err.txt").read_bytes()


def _testo(grezzo):
    assert not grezzo.startswith(b"\xef\xbb\xbf"), "nessun BOM"
    return grezzo.decode("utf-8").replace("\r\n", "\n")


def _atteso(*args):
    """Codice e testo dello stesso comando, senza passare da un flusso con codifica."""
    lingua, flusso = i18n.get_language(), io.StringIO()
    try:
        i18n.set_language("it")
        return cli.main([str(a) for a in args], flusso), flusso.getvalue()
    finally:
        i18n.set_language(lingua)


@pytest.fixture(scope="module")
def documenti(tmp_path_factory):
    """Un documento per ciascun esito, a partire dallo stesso esperimento valido."""
    base = tmp_path_factory.mktemp("documenti")
    buono = E.crea_documento({"riconoscimento": {"T": list(range(27))}})

    def scrivi(nome, modifica=None):
        d = json.loads(json.dumps(buono))
        if modifica:
            modifica(d)
        (base / nome).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        return base / nome

    return {
        "verificato": scrivi("verificato.json"),
        "diverso": scrivi("diverso Γ.json",
                          lambda d: d["voci"][0]["risultato"].__setitem__("numero_tavola", 5)),
        "convenzione": scrivi("convenzione.json",
                              lambda d: d["convenzioni"].__setitem__("versione", "J0")),
        "schema": scrivi("schema.json", lambda d: d.__setitem__("schema_version", 99)),
        "corrotto": scrivi("corrotto.json", lambda d: d.pop("digest")),
    }


@pytest.mark.parametrize("lingua", ["it", "en"])
@pytest.mark.parametrize("comando,codice,contiene", [
    (["recognize", *IDENTITA], 0, "Γ"),
    (["property", "--all"], 0, ""),
    (["sequence", "--proc", "100,0"], 0, "#100"),
    (["selftest"], 0, ""),
    (["validate", "verificato"], 0, "VERIFIED"),
    (["replay", "verificato"], 0, "VERIFIED"),
    (["validate", "diverso"], 4, "≠"),
    (["validate", "convenzione"], 5, ""),
    (["validate", "schema"], 6, ""),
    (["validate", "corrotto"], 3, ""),
    (["compare", "verificato", "verificato"], 0, "SAME_SCIENTIFIC_CONTENT"),
    (["recognize", "1", "2"], 3, ""),
])
def test_stesso_testo_e_stesso_codice(documenti, tmp_path, comando, codice, contiene, lingua):
    args = [documenti.get(a, a) for a in comando] + ["--lang", lingua]
    esito, out, err = _su_file(tmp_path, *args)
    assert (esito, _testo(out)) == _atteso(*args)
    assert esito == codice and contiene in _testo(out) and err == b""
    # Anche l'uscita per le macchine, con lo stesso codice.
    esito, out, _ = _su_file(tmp_path, *args, "--json")
    assert esito == codice and json.loads(_testo(out))["exit_code"] == codice


def test_selftest_storico_e_aiuto(tmp_path):
    esito, out, _ = _su_file(tmp_path, "--selftest")
    assert esito == 0 and "verifica di integrità" in _testo(out)
    esito, out, _ = _su_file(tmp_path, "--help")
    assert esito == 0 and "validate" in _testo(out)


def test_errore_d_uso_su_stderr(tmp_path):
    esito, out, err = _su_file(tmp_path, "validate", "a", "Γ≠")
    assert esito == 2 and out == b"" and "Γ≠" in _testo(err)


def test_codifica_scelta_dall_utente(tmp_path):
    """PYTHONIOENCODING resta valida; cio' che manca diventa un escape, non un errore."""
    esito, out, _ = _su_file(tmp_path, "recognize", *IDENTITA, PYTHONIOENCODING="cp1252")
    assert esito == 0 and b"\\u0393" in out


def test_salvataggio_riuscito_non_diventa_un_fallimento(tmp_path):
    esito, _, _ = _su_file(tmp_path, "recognize", *IDENTITA, "--out", tmp_path / "Γ.json")
    assert esito == 0
    assert _su_file(tmp_path, "validate", tmp_path / "Γ.json")[0] == 0


def test_guasto_interno_ha_il_suo_codice(monkeypatch):
    from gioco27.services import archivio

    def guasto(*_):
        raise RuntimeError("guasto simulato")
    monkeypatch.setattr(archivio, "carica_documento", guasto)
    flusso = io.StringIO()
    assert cli.main(["validate", "x.json", "--json"], flusso) == cli.USCITA["INTERNAL_ERROR"] == 8
    assert json.loads(flusso.getvalue())["status"] == "INTERNAL_ERROR"
    flusso = io.StringIO()
    assert cli.main(["validate", "x.json"], flusso) == 8 and "gioco27.log" in flusso.getvalue()


def test_flussi_assenti_o_sostituiti(monkeypatch):
    """Eseguibile senza console (None) e oggetti senza `reconfigure`: nessun errore."""
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", io.StringIO())
    cli.prepara_flussi()


def test_console_conserva_la_propria_codifica(monkeypatch):
    class Console(io.TextIOWrapper):
        def isatty(self):
            return True
    console = Console(io.BytesIO(), encoding="cp850")
    monkeypatch.setattr(sys, "stdout", console)
    cli.prepara_flussi()
    assert console.encoding == "cp850" and console.errors == "backslashreplace"


# ─────────────────────────────── avvia.bat ───────────────────────────────────

def _avvia(tmp_path, *args, **extra):
    """avvia.bat con l'interprete delle prove: il PATH non contiene `py`."""
    if sys.platform != "win32" or Path(sys.executable).name.lower() != "python.exe":
        pytest.skip("avvia.bat richiede Windows e un interprete di nome python.exe")
    pytest.importorskip("numpy")
    sistema = Path(os.environ["SystemRoot"]) / "System32"
    env = _ambiente(PATH=f"{Path(sys.executable).parent};{sistema}", **extra)
    with open(tmp_path / "out.txt", "wb") as out:
        p = subprocess.run([str(sistema / "cmd.exe"), "/d", "/c", r".\avvia.bat", *map(str, args)],
                           cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=out,
                           stderr=subprocess.STDOUT, timeout=180)
    return p.returncode, (tmp_path / "out.txt").read_bytes()


@pytest.mark.parametrize("nome,codice", [
    ("verificato", 0), ("corrotto", 3), ("diverso", 4), ("convenzione", 5), ("schema", 6)])
def test_avvia_bat_riporta_il_risultato_senza_chiamarlo_errore(documenti, tmp_path, nome, codice):
    esito, out = _avvia(tmp_path, "validate", documenti[nome])
    testo = _testo(out)
    assert esito == codice and "Esito:" in testo
    assert "si e' chiuso" not in testo and "Dipendenze" not in testo


def test_avvia_bat_riconosce_un_guasto(documenti, tmp_path):
    esito, out = _avvia(tmp_path, "selftest", "--opzione-inventata")
    assert esito == 2 and b"si e' chiuso" not in out          # errore d'uso, spiegato dalla CLI
    # Un guasto vero dentro un comando: il calcolo delle impronte non funziona.
    (tmp_path / "sitecustomize.py").write_text(
        "import hashlib\n"
        "def guasto(*a, **k):\n    raise RuntimeError('guasto simulato')\n"
        "hashlib.sha256 = guasto\n", encoding="utf-8")
    percorsi = os.pathsep.join(filter(None, [str(tmp_path), os.environ.get("PYTHONPATH")]))
    esito, out = _avvia(tmp_path, "validate", documenti["verificato"], PYTHONPATH=percorsi)
    assert esito == 8 and b"guasto del programma" in out and b"Dipendenze" in out
