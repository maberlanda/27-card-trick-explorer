"""EXP-02C — regole della distribuzione: versioni, nomi, riservatezza, flussi GitHub.

Prove rapide, senza costruire nulla. Lo ZIP vero si controlla con
`python tools/pacchetto.py verifica`, che lo estrae e lo avvia.
"""
import importlib.util
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def P():
    spec = importlib.util.spec_from_file_location("pacchetto", ROOT / "tools" / "pacchetto.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _leggi(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_versioni_bloccate_con_impronta(P):
    bloccate = P.bloccate()

    def numeri(v):
        return tuple(int(n) for n in v.split("."))
    # Ogni libreria che il programma dichiara e' bloccata a una versione che accetta.
    for riga in _leggi("requirements.txt").splitlines():
        riga = riga.split("#")[0].strip()
        if riga:
            nome, minima = re.fullmatch(r"([\w-]+)>=([\d.]+)", riga).groups()
            assert numeri(bloccate[P._canonico(nome)][0]) >= numeri(minima), riga
    for strumento in ("pyinstaller", "build", "setuptools"):
        assert strumento in bloccate
    with pytest.raises(P.ErrorePacchetto, match="impronta"):
        P.bloccate("numpy==1.0\n")


@pytest.mark.parametrize("nome", [
    ".private/audits/EXP-02C/RAPPORTO.md", "gioco27-4.1.8/.private/README.md",
    "audit/EXP-AUDIT-01/RAPPORTO.md", "CONTINUITA.md", "MANDATO.md", ".local-archive/x.zip",
    "Gioco27/.gioco27/config.json", ".claude/settings.local.json", "CLAUDE.md", ".env",
    "esperimenti/prova.json", "gioco27.log", "ricerca/appunti.md", ".github/workflows/ci.yml"])
def test_nomi_riservati_riconosciuti(P, nome):
    assert P.nomi_riservati([nome]) == [nome]


def test_i_file_pubblici_non_sono_riservati(P):
    pubblici = ["docs/README.md", "docs/PACCHETTI.md", "docs/audits/V4_COVERAGE_MATRIX.csv",
                "docs/release/ROADMAP_4.x.md", "gioco27/core/log.py", "gioco27/assets/DejaVuSans.ttf",
                "tests/fixtures/esperimento_j1_programma_3.1.3.json", "Gioco27.exe", "COMPONENTI.json"]
    assert P.nomi_riservati(pubblici) == []


def test_solo_l_etichetta_della_versione_da_un_nome_pubblicabile(P, monkeypatch):
    v = P.versione()

    def git(risposte):
        monkeypatch.setattr(P, "_git", lambda *a: risposte.get(a[0] if a[0] != "rev-parse" else a[-1]))
    base = {"--is-inside-work-tree": "true", "--show-toplevel": str(ROOT), "HEAD": "a" * 40,
            "status": "", "show": "1798600000", "tag": f"v{v}"}
    git(base)
    assert P.nome_zip(P.identita()) == f"27-card-trick-explorer-{v}.zip"
    git(dict(base, tag="v0.0.1"))
    assert P.nome_zip(P.identita()) == f"27-card-trick-explorer-{v}-prova-aaaaaaa.zip"
    git(dict(base, status=" M README.md"))
    assert P.nome_zip(P.identita()) == f"27-card-trick-explorer-{v}-prova-aaaaaaa-modificato.zip"
    git({})
    assert not P.identita("b" * 40)["pubblicabile"]


def test_zip_riproducibile_e_mai_sovrascritto(P, tmp_path):
    cartella = tmp_path / "Gioco27"
    (cartella / "sotto").mkdir(parents=True)
    (cartella / "b.txt").write_text("b", encoding="utf-8")
    (cartella / "sotto" / "à.txt").write_text("a", encoding="utf-8")
    P.comprimi(cartella, tmp_path / "1.zip", 1798600000)
    P.comprimi(cartella, tmp_path / "2.zip", 1798600000)
    assert P.impronta(tmp_path / "1.zip") == P.impronta(tmp_path / "2.zip")
    with zipfile.ZipFile(tmp_path / "1.zip") as z:
        assert z.namelist() == ["Gioco27/b.txt", "Gioco27/sotto/à.txt"]
    with pytest.raises(FileExistsError):
        P.comprimi(cartella, tmp_path / "1.zip", 1798600000)
    with pytest.raises(P.ErrorePacchetto, match="non e' vuota"):
        P._cartella_nuova(tmp_path)


def test_contenuto_estraneo_o_senza_licenza_rifiutato(P, tmp_path):
    dati = {"componenti": []}
    (tmp_path / ".private").mkdir()
    (tmp_path / ".private" / "nota.md").write_text("x", encoding="utf-8")
    with pytest.raises(P.ErrorePacchetto, match="riservati"):
        P.controlla_contenuto(tmp_path, dati)
    pulita = tmp_path / "pulita"
    pulita.mkdir()
    (pulita / "libro.pdf").write_bytes(b"%PDF-")
    with pytest.raises(P.ErrorePacchetto, match="estranei"):
        P.controlla_contenuto(pulita, dati)


@pytest.mark.parametrize("nome", ["_internal/lxml/etree.cp312-win_amd64.pyd", "_internal/ucrtbase.dll",
                                  "_internal/api-ms-win-crt-heap-l1-1-0.dll"])
def test_componenti_da_non_distribuire_rifiutati(P, tmp_path, nome):
    percorso = tmp_path / nome
    percorso.parent.mkdir(parents=True)
    percorso.write_bytes(b"x")
    with pytest.raises(P.ErrorePacchetto, match="non distribuire"):
        P.controlla_contenuto(tmp_path, {"componenti": []})
    assert not P.ESCLUSI.search("_internal/VCRUNTIME140.dll")
    assert 'excludes=["lxml"]' in _leggi("gioco27.spec")


def test_export_senza_lxml(tmp_path):
    """L'eseguibile non contiene lxml: PDF ed Excel non devono averne bisogno."""
    for libreria in ("reportlab", "openpyxl", "pypdf", "pikepdf"):
        pytest.importorskip(libreria)
    codice = (
        "import sys, pathlib\n"
        "sys.modules['lxml'] = None\n"                      # ogni import di lxml fallisce
        "from gioco27.collaudo import _pdf, _excel\n"
        "cartella = pathlib.Path(sys.argv[1])\n"
        "_pdf(cartella); _excel(cartella)\n"
        "assert 'lxml.etree' not in sys.modules\n")
    esito = subprocess.run([sys.executable, "-c", codice, str(tmp_path)], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120)
    assert esito.returncode == 0, esito.stderr


def test_impronte_dei_tre_file(P, tmp_path):
    v = P.versione()
    nomi = [f"27-card-trick-explorer-{v}.zip", f"gioco27-{v}-py3-none-any.whl", f"gioco27-{v}.tar.gz"]
    for nome in nomi[:2]:
        (tmp_path / nome).write_bytes(nome.encode())
    with pytest.raises(P.ErrorePacchetto):
        P.scrivi_impronte(tmp_path)
    (tmp_path / nomi[2]).write_bytes(b"x")
    P.scrivi_impronte(tmp_path)
    righe = (tmp_path / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
    assert [r.split("  ")[1] for r in righe] == nomi
    assert all(re.fullmatch(r"[0-9a-f]{64}", r.split("  ")[0]) for r in righe)


def test_testi_di_licenza_presenti(P):
    for testo in ("OpenSSL", "expat", "libffi", "zlib", "libmpdec"):
        assert re.search(rf"^{testo}\n-+$", _leggi("tools/licenze/python-3.12-license.rst"), re.M), testo

    for nome, (licenza, testi, sorgente) in P.NOTI.items():
        assert licenza and sorgente.startswith("https://") and (testi or nome in P.NOTE), nome


def test_metadati_dell_eseguibile_nella_ricetta():
    spec = _leggi("gioco27.spec")
    for campo in ("CompanyName", "ProductName", "FileDescription", "LegalCopyright",
                  "ProductVersion", "OriginalFilename"):
        assert f'"{campo}"' in spec
    assert spec.count("version=_versione_windows()") == 2
    assert "© 2026 Maurizio Berlanda" in spec and "© 2026 Maurizio Berlanda" in _leggi("README.md")


def test_la_guida_web_segue_le_release():
    flusso = _leggi(".github/workflows/help-pages.yml")
    eventi = flusso[flusso.index("\non:"):flusso.index("\npermissions:")]
    assert "types: [published]" in eventi and "workflow_dispatch" in eventi
    assert "push" not in eventi and "schedule" not in eventi
    assert "releases/latest" in flusso and "ref: refs/tags/" in flusso


def test_ci_prova_e_riunisce_gli_stessi_file(P):
    ci = _leggi(".github/workflows/ci.yml")
    lavori = dict(re.findall(r"(?ms)^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)", ci[ci.index("\njobs:") + 6:]))
    # Lo ZIP: costruito, provato e caricato nello stesso lavoro, in quest'ordine.
    zip_ = lavori["windows-pacchetto"]
    assert zip_.index("pacchetto.py windows") < zip_.index("pacchetto.py verifica") < zip_.index("name: parte-windows")
    python = lavori["packaging"]
    assert python.index("pacchetto.py sorgenti") < python.index("GIOCO27_ARTEFATTI") < python.index("name: parte-python")
    # L'artefatto della release richiede tutti gli altri lavori e non costruisce nulla.
    finale = lavori["distribuzione"]
    richiesti = re.search(r"needs: \[([^]]+)\]", finale)[1].split(", ")
    assert set(richiesti) == set(lavori) - {"distribuzione"}
    assert "pacchetto.py windows" not in finale and "pacchetto.py sorgenti" not in finale
    assert "continue-on-error: true" not in ci and "always()" not in ci
    # L'azione comune legge la versione di Python dallo strumento: non la ripete.
    assert "pacchetto.PYTHON" in _leggi(".github/actions/python-windows/action.yml")
    # Le prove elencate esistono.
    for prova in re.findall(r"tests/test_\w+\.py", ci):
        assert (ROOT / prova).is_file(), prova



def test_script_di_collaudo_assegna_ogni_prova_a_un_gruppo(tmp_path):
    script = ROOT / "tools" / "collaudo_release.ps1"
    script.read_text(encoding="ascii")          # PowerShell 5.1 leggerebbe male altri caratteri
    assert "tools\\collaudo_release.ps1" in _leggi("docs/PACCHETTI.md")
    if sys.platform != "win32":
        pytest.skip("lo script si esegue solo su Windows")
    esito = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                            "-Elenco"], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert esito.returncode == 0, esito.stderr
    passi = [p for p in json.loads(esito.stdout) if p["gruppo"] != "comandi"]
    assert sorted(p["nome"] for p in passi) == sorted(p.stem for p in (ROOT / "tests").glob("test_*.py"))
    gruppo = {p["nome"]: p["gruppo"] for p in passi}
    for nome in ("test_gui_stato", "test_layout_accessibilita_h2", "test_sessione_j_gui", "test_ux4_guidance"):
        assert gruppo[nome] == "con-finestra", nome
    assert gruppo["test_pacchetto_k"] == "pacchetto" and gruppo["test_cli_flussi"] == "senza-finestra"


def test_collaudo_del_pacchetto_rifiuta_un_passo_fallito(monkeypatch):
    from gioco27 import collaudo
    with pytest.raises(RuntimeError, match="guasto"):
        collaudo._richiedi(False, "guasto")
    versioni = pytest.importorskip("pikepdf") and pytest.importorskip("reportlab") and collaudo._versioni()
    assert json.dumps(versioni) and versioni["python"] == ".".join(map(str, sys.version_info[:3]))
