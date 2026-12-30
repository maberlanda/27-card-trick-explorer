"""EXP-01 — integrita' e recupero delle sessioni: servizi e riga di comando.

I criteri T01–T06 del mandato, senza Tk (la finestra e' in
`test_exp01_sessioni_gui`). I documenti alterati hanno le impronte
ricalcolate: a rifiutarli deve essere il contenuto, non il digest.
"""
import copy
import io
import json
import os
import random

import pytest

from gioco27 import cli, i18n
from gioco27.core.algebra import Controller
from gioco27.core.espressione import LIMITE_ESPRESSIONE, lunghezza_espressione
from gioco27.diagnostica import conteggio, significato, spiega_errore, spiega_rapporto
from gioco27.services import archivio, esperimento as E
from gioco27.services.procedure import ProceduraGioco, servizio_procedure
from gioco27.services.sessione import SessioneLavoro
from gioco27.services.successione import IDENTITA

MSC = "(SCD_U x SDC_U x SDC_U) o MSC"
TAVOLA = {"mescolamenti": ["SCD", "SDC", "CSD"], "rovesciamenti": [0, 0, 0]}


def _trucco(carta, bersaglio=13):
    return {"carta": carta, "bersaglio": bersaglio, "disposizione_fissata": None,
            "modalita_pratica": "valutazione"}


def _cli(*argomenti):
    """(codice di uscita, oggetto JSON) del comando, nello stesso processo."""
    flusso = io.StringIO()
    codice = cli.main([*map(str, argomenti), "--json"], flusso)
    return codice, json.loads(flusso.getvalue())


def _firma(d):
    """Rende coerenti tutte le impronte di un documento alterato."""
    for v in d["voci"]:
        v["digest"] = E._digest_voce(v)
    d["digest"]["scientifico"] = E.digest_scientifico(d)
    d["digest"]["documento"] = E.digest_documento(d)
    return d


def _temporanei(cartella):
    return list(cartella.glob(".gioco27-*"))


@pytest.fixture(autouse=True)
def _italiano():
    precedente = i18n.get_language()
    i18n.set_language("it")
    yield
    i18n.set_language(precedente)


# ═══════════════════════════ T01 — dimensione ════════════════════════════════

def _sessione_di(byte):
    """Una sessione il cui documento, con caratteri multibyte, occupa `byte` byte."""
    def costruisci(nome):
        s = SessioneLavoro()
        s.registra("explorer", {"testo": MSC})
        s.imposta_annotazioni("Città", "nota: è € 𝄞")
        s.registra_export("csv", nome, None)
        return s
    manca = byte - len(E.json_canonico(costruisci("€𝄞").documento()))
    s = costruisci("€𝄞" + "è" * (manca // 2) + "x" * (manca % 2))
    assert len(E.json_canonico(s.documento())) == byte
    return s


@pytest.mark.parametrize("scarto", [-1, 0, 1])
def test_t01_salvabile_se_e_solo_se_riapribile(tmp_path, scarto):
    massimo = E.LIMITI["byte"]
    assert massimo == 5 * 1024 * 1024
    s = _sessione_di(massimo + scarto)
    f = tmp_path / "e.json"
    f.write_bytes(b"precedente")
    if scarto <= 0:
        s.salva(f)
        assert f.stat().st_size == massimo + scarto and not s.modificata
        assert len(f.read_text(encoding="utf-8")) < massimo * 0.6       # contano i byte
        nuova, r = SessioneLavoro.carica(f)
        assert r.verificato and nuova.stato_scientifico == s.stato_scientifico
        assert nuova.annotazioni == s.annotazioni
    else:
        numeri = s.cronologia.numeri
        with pytest.raises(E.DocumentoTroppoGrande) as e:
            s.salva(f)
        assert e.value.codice == "troppo_grande"
        assert e.value.dati == {"byte": massimo + 1, "massimo": massimo}
        assert f.read_bytes() == b"precedente"
        assert s.percorso is None and s.modificata and s.cronologia.numeri == numeri
    assert _temporanei(tmp_path) == []


@pytest.mark.parametrize("guasto", ["dimensione", "replace"])
def test_t01_salvataggio_fallito_non_cambia_file_ne_sessione(tmp_path, monkeypatch, guasto):
    s = SessioneLavoro()
    f = tmp_path / "e.json"
    for n in range(3):
        s.registra("simulatore", _trucco(n))
    s.salva(f)
    s.cronologia.annulla()                                  # un ramo da ripristinare
    s.imposta_bozza_annotazioni("bozza", "non ancora registrata")
    prima = (f.read_bytes(), s.cronologia.a_dati(), s.annotazioni, s.annotazioni_visibili)

    def esplodi(*a, **k):
        raise PermissionError("replace")
    if guasto == "dimensione":
        monkeypatch.setitem(E.LIMITI, "byte", 100)
    else:
        monkeypatch.setattr(os, "replace", esplodi)
    with pytest.raises((E.DocumentoTroppoGrande, PermissionError)):
        s.salva(f)
    assert (f.read_bytes(), s.cronologia.a_dati(), s.annotazioni, s.annotazioni_visibili) == prima
    assert s.cronologia.puo_ripristinare() and s.percorso == str(f) and s.modificata
    assert _temporanei(tmp_path) == []
    monkeypatch.undo()
    s.salva(f)                                               # e poi si salva normalmente
    assert SessioneLavoro.carica(f)[1].verificato and s.annotazioni["titolo"] == "bozza"


# ═══════════════════════════ T02 — recupero ══════════════════════════════════

CASO_AUDIT = 6_123_783          # byte del documento non riapribile trovato nell'audit


@pytest.fixture(scope="module")
def grande(tmp_path_factory):
    """Un documento valido come li scriveva la 4.1.8: oltre il limite, con due pile."""
    s = SessioneLavoro(seed=42)
    s.registra("explorer", {"testo": MSC})
    s.registra("tavola", TAVOLA)
    n = 0
    while sum(len(E.json_canonico(e)) for e in s.cronologia._eventi) < CASO_AUDIT:
        n += 1
        s.imposta_annotazioni(f"titolo {n}", f"{n} " + "però € " * 2400)
    s.registra("simulatore", _trucco(5))
    s.cronologia.annulla()
    s.imposta_presentazione("laboratorio", "explorer", None)
    f = tmp_path_factory.mktemp("grande") / "vecchio.json"
    fonte = {"nome": "LIBRO_MAIN.pdf", "ruolo": "libro", "sha256": "a" * 64, "disponibile": True}
    f.write_bytes(E.json_canonico(s.documento((fonte,))))
    assert f.stat().st_size > CASO_AUDIT
    return f, s


def test_t02_recupero_negato(grande):
    f, _ = grande
    dimensione = f.stat().st_size
    nuova, r = SessioneLavoro.carica(f)
    assert nuova is None and r.stato is E.Stato.CORRUPT and r.codice == "troppo_grande"
    assert r.recuperabile and r.categoria == "limite"
    assert r.dati == {"byte": dimensione, "massimo": E.LIMITI["byte"]}
    assert "danneggiato" not in significato(r) + spiega_rapporto(r)
    codice, esito = _cli("validate", f)
    assert codice == 3 and esito["result"]["codice"] == "troppo_grande"
    assert esito["result"]["categoria"] == "limite"
    testo = io.StringIO()
    assert cli.main(["validate", str(f)], testo) == 3 and "--recover" in testo.getvalue()


def test_t02_recupero_autorizzato_e_salvataggio_successivo(grande, tmp_path):
    f, origine = grande
    originale = f.read_bytes()
    s, r = SessioneLavoro.carica(f, recupero=True)
    assert r.verificato and s.stato_scientifico == origine.stato_scientifico
    assert s.annotazioni == origine.annotazioni and s.seed == 42 and not s.modificata
    assert [e["tipo"] for e in s.cronologia.esterni] == ["caricato"]
    assert s.cronologia.ripristina()["scientifico"]["simulatore"] == _trucco(5)
    s.cronologia.annulla()
    s.cronologia.annulla()
    assert s.annotazioni != origine.annotazioni
    s.cronologia.ripristina()
    # la sessione completa resta oltre il limite: l'originale non si tocca
    with pytest.raises(E.DocumentoTroppoGrande):
        s.salva(f)
    assert f.read_bytes() == originale and s.percorso == str(f)
    # la copia senza cronologia conserva lo stato corrente e la provenienza
    numeri, modificata = s.cronologia.numeri, s.modificata
    copia = tmp_path / "copia.json"
    s.salva_copia_senza_cronologia(copia)
    assert (s.cronologia.numeri, s.modificata, s.percorso) == (numeri, modificata, str(f))
    doc = json.loads(copia.read_bytes())
    assert doc["cronologia"] is None and doc["seed"] == 42
    assert (doc["id"], doc["creato"]) == (origine.id, origine.creato)
    assert doc["fonti"][0]["sha256"] == "a" * 64
    ridotta, r = SessioneLavoro.carica(copia)               # apertura ordinaria
    assert r.verificato and ridotta.stato_scientifico == origine.stato_scientifico
    assert ridotta.annotazioni == origine.annotazioni
    assert ridotta.presentazione == origine.presentazione
    ridotta.registra("simulatore", _trucco(7))
    ridotta.salva(copia)
    assert SessioneLavoro.carica(copia)[1].verificato
    assert f.read_bytes() == originale and _temporanei(tmp_path) == []


@pytest.mark.parametrize("comando,atteso", [
    (("validate",), "VERIFIED"), (("replay",), "VERIFIED"),
    (("export", "--csv", "c.csv", "--what", "cronologia"), "OK")])
def test_t02_opzione_della_cli(grande, tmp_path, monkeypatch, comando, atteso):
    f, _ = grande
    monkeypatch.chdir(tmp_path)
    prima = f.read_bytes()
    assert _cli(comando[0], f, *comando[1:])[0] == 3
    codice, esito = _cli(comando[0], f, *comando[1:], "--recover")
    assert codice == 0 and esito["status"] == atteso
    assert f.read_bytes() == prima


def test_t02_compare_con_recupero(grande):
    f, _ = grande
    assert _cli("compare", f, f)[0] == 3
    codice, esito = _cli("compare", f, f, "--recover")
    assert codice == 0 and "SAME_SCIENTIFIC_CONTENT" in esito["result"]["codici"]


def test_t02_oltre_il_secondo_limite(grande, tmp_path, monkeypatch):
    secondo = E.LIMITI["byte_recupero"]
    assert CASO_AUDIT < secondo < 2 ** 26
    f = tmp_path / "enorme.json"
    with open(f, "wb") as h:
        h.truncate(secondo + 1)
    for recupero in (False, True):
        r = archivio.carica_documento(f, recupero)
        assert (r.stato, r.codice) == (E.Stato.CORRUPT, "oltre_limite_recupero")
        assert not r.recuperabile and r.categoria == "limite"
        assert r.dati == {"byte": secondo + 1, "massimo": secondo}
    assert _cli("validate", f, "--recover")[0] == 3
    # lo stesso limite vale in ogni livello del percorso, non solo sul file
    vecchio, _ = grande
    dati = vecchio.read_bytes()
    assert E.verifica_testo(dati).codice == "troppo_grande"
    assert E.verifica_testo(dati.decode("utf-8")).codice == "troppo_grande"
    monkeypatch.setitem(E.LIMITI, "byte_recupero", len(dati) - 1)
    for contenuto in (dati, dati.decode("utf-8")):
        assert E.verifica_testo(contenuto, recupero=True).codice == "oltre_limite_recupero"
    monkeypatch.setitem(E.LIMITI, "byte_recupero", len(dati))
    assert E.verifica_testo(dati, recupero=True).verificato


def test_t02_copia_troppo_grande_o_sull_originale(tmp_path, monkeypatch):
    s = SessioneLavoro()
    s.registra("explorer", {"testo": MSC})
    f = tmp_path / "e.json"
    s.salva(f)
    prima = f.read_bytes()
    (tmp_path / "sub").mkdir()
    for percorso in (f, tmp_path / "sub" / ".." / "e.json"):
        with pytest.raises(E.EsperimentoNonValido) as e:
            s.salva_copia_senza_cronologia(percorso)
        assert e.value.codice == "copia_su_originale" and spiega_errore(e.value)
    monkeypatch.setitem(E.LIMITI, "byte", 100)
    with pytest.raises(E.DocumentoTroppoGrande):
        s.salva_copia_senza_cronologia(tmp_path / "copia.json")
    assert f.read_bytes() == prima
    assert sorted(p.name for p in tmp_path.iterdir()) == ["e.json", "sub"]


# ═══════════════════════════ T03 — espressioni ═══════════════════════════════

def _espressione(lunghezza):
    """Una composizione valida lunga esattamente `lunghezza` caratteri."""
    termini = (lunghezza - 3) // 6
    testo = "MSC o " * termini + "MSC"
    testo = testo.replace(" o ", " " * (1 + lunghezza - len(testo)) + "o ", 1)
    assert len(testo) == lunghezza
    return testo


def test_t03_un_solo_limite():
    assert E.LIMITI["espressione"] == LIMITE_ESPRESSIONE == 4096
    lunga = _espressione(4096)
    assert lunghezza_espressione(f"  T = {lunga} \n") == 4096   # conta cio' che si calcola


@pytest.mark.parametrize("testo", [_espressione(4096), f"T = {_espressione(4096)}"])
def test_t03_4096_calcolata_registrata_salvata(tmp_path, testo):
    s = SessioneLavoro()
    s.registra("explorer", {"testo": testo})
    f = tmp_path / "e.json"
    s.salva(f)
    nuova, r = SessioneLavoro.carica(f)
    assert r.verificato and nuova.input_di("explorer") == {"testo": testo}
    assert r.documento["voci"][0]["risultato"]["ok"] is True


def test_t03_4097_rifiutata_prima_del_calcolo(tmp_path, monkeypatch):
    s = SessioneLavoro()
    s.registra("explorer", {"testo": MSC})
    prima = s.cronologia.a_dati()
    troppo = {"testo": _espressione(4097)}
    with pytest.raises(E.EsperimentoNonValido) as e:
        s.registra("explorer", troppo)
    assert e.value.codice == "espressione_troppo_lunga"
    assert e.value.dati == {"lunghezza": 4097, "massimo": 4096}
    assert "4 097" in spiega_errore(e.value) and "espressione_troppo" not in spiega_errore(e.value)
    assert s.cronologia.a_dati() == prima
    s.salva(tmp_path / "e.json")                             # il lavoro precedente si salva
    assert SessioneLavoro.carica(tmp_path / "e.json")[1].verificato
    monkeypatch.setattr(E, "calcola_risultato", lambda *a, **k: pytest.fail("calcolata"))
    with pytest.raises(E.EsperimentoNonValido):
        E.crea_documento({"explorer": troppo})


def test_t03_espressione_lunga_in_una_vecchia_cronologia(tmp_path):
    """La 4.1.8 registrava testi piu' lunghi: il file resta leggibile, lo stato no."""
    s = SessioneLavoro()
    s.registra("explorer", {"testo": MSC})
    lungo = s.cronologia.stato
    lungo["scientifico"]["explorer"]["testo"] = _espressione(5000)
    s.cronologia.registra("modifica", "explorer", lungo)
    s.registra("explorer", {"testo": "MSC"})
    f = tmp_path / "e.json"
    s.salva(f)
    prima = f.read_bytes()
    nuova, r = SessioneLavoro.carica(f)
    assert r.verificato
    nuova.cronologia.annulla()
    with pytest.raises(E.EsperimentoNonValido) as e:
        nuova.salva(f)
    assert e.value.codice == "espressione_troppo_lunga" and f.read_bytes() == prima
    nuova.cronologia.annulla()
    nuova.salva(f)
    assert SessioneLavoro.carica(f)[1].verificato


@pytest.mark.parametrize("lingua,parola", [("it", "parentesi"), ("en", "parentheses")])
def test_t03_annidamento_eccessivo_spiegato(lingua, parola):
    i18n.set_language(lingua)
    r = Controller().process("(" * 2046 + "MSC" + ")" * 2046)
    assert not r["ok"] and parola in r["error"] and "RecursionError" not in r["error"]


# ═══════════════════════════ T04 — documenti alterati ════════════════════════

@pytest.fixture(scope="module")
def modello():
    """Applicati, annullati ed esterni insieme; ogni strumento presente."""
    s = SessioneLavoro(seed=3)
    s.registra("explorer", {"testo": MSC})
    s.registra("simulatore", _trucco(1))
    s.registra("laboratorio", {"proprieta": "centro_banale", "dominio": "h"})
    s.registra("tavola", TAVOLA)
    s.imposta_annotazioni("titolo", "nota")
    s.registra("simulatore", _trucco(2))
    s.registra("simulatore", _trucco(4))
    s.registra_export("csv", "e.csv", "0" * 64)
    s.cronologia.annulla()
    s.cronologia.annulla()
    s.imposta_presentazione("base")
    return E.json_canonico(s.documento())


def _cr(d):
    return d["cronologia"]


def _scambia(d):
    ev = _cr(d)["eventi"]
    ev[1], ev[2] = ev[2], ev[1]


ALTERAZIONI = {
    "strumento lista": (lambda d: d["voci"][0].__setitem__("strumento", ["explorer"]),
                        "tipo_errato", "struttura"),
    "strumento oggetto": (lambda d: d["voci"][0].__setitem__("strumento", {}),
                          "tipo_errato", "struttura"),
    "strumento nullo": (lambda d: d["voci"][0].__setitem__("strumento", None),
                        "tipo_errato", "struttura"),
    "strumento ignoto": (lambda d: d["voci"][0].__setitem__("strumento", "altro"),
                         "valore_non_valido", "coerenza"),
    "evento mancante": (lambda d: _cr(d)["eventi"].pop(2), "cronologia_interrotta", "coerenza"),
    "eventi scambiati": (_scambia, "cronologia_interrotta", "coerenza"),
    "redo mancante": (lambda d: _cr(d)["annullati"].pop(1), "stato_incoerente", "coerenza"),
    "redo in ordine inverso": (lambda d: _cr(d)["annullati"].reverse(),
                               "stato_incoerente", "coerenza"),
    "ultimo evento mancante": (lambda d: _cr(d)["eventi"].pop(), "stato_incoerente", "coerenza"),
    "tipo diverso con pari valore": (
        lambda d: _cr(d)["eventi"][2]["prima"]["scientifico"]["simulatore"].__setitem__(
            "carta", True), "cronologia_interrotta", "coerenza"),
    "id ripetuto": (lambda d: _cr(d)["esterni"][0].__setitem__("id", 1),
                    "id_duplicati", "coerenza"),
    "id nullo": (lambda d: _cr(d)["eventi"][0].__setitem__("id", 0),
                 "valore_non_valido", "coerenza"),
    "evento senza stato": (lambda d: _cr(d)["eventi"][0].__setitem__("prima", None),
                           "evento_non_reversibile", "coerenza"),
    "esterno reversibile": (lambda d: _cr(d)["esterni"][0].__setitem__("reversibile", True),
                            "evento_esterno_reversibile", "coerenza"),
    "esterno con stato": (lambda d: _cr(d)["esterni"][0].__setitem__(
        "prima", _cr(d)["eventi"][0]["prima"]), "evento_esterno_reversibile", "coerenza"),
    "esterno senza dati": (lambda d: _cr(d)["esterni"][0].__setitem__("dati", None),
                           "tipo_errato", "struttura"),
    "stato iniziale senza annotazioni": (
        lambda d: _cr(d)["eventi"][0]["prima"].pop("annotazioni"), "campo_mancante", "struttura"),
    "stato ripristinabile fuori dominio": (
        lambda d: _cr(d)["annullati"][0]["dopo"]["scientifico"]["simulatore"].__setitem__(
            "carta", 99), "valore_non_valido", "coerenza"),
    "stato ripristinabile con strumento ignoto": (
        lambda d: _cr(d)["annullati"][0]["dopo"]["scientifico"].__setitem__("altro", {}),
        "valore_non_valido", "coerenza"),
    "proprieta' ripristinabile inesistente": (
        lambda d: _cr(d)["annullati"][0]["dopo"]["scientifico"]["laboratorio"].__setitem__(
            "proprieta", "inventata"), "valore_non_valido", "coerenza"),
}


def _controlla_rifiuto(testo, tmp_path, codice, categoria):
    """Servizio, apertura della sessione e CLI danno lo stesso esito."""
    r = E.verifica_testo(testo)
    assert (r.stato, r.codice, r.categoria) == (E.Stato.CORRUPT, codice, categoria), r.diagnosi
    assert r.documento is None and spiega_rapporto(r) and codice not in spiega_rapporto(r)
    f = tmp_path / "alterato.json"
    f.write_bytes(testo)
    nuova, rapporto = SessioneLavoro.carica(f)
    assert nuova is None and (rapporto.stato, rapporto.codice) == (r.stato, r.codice)
    uscita, esito = _cli("validate", f)
    assert uscita == 3 and esito["status"] == "CORRUPT"
    assert (esito["result"]["codice"], esito["result"]["categoria"]) == (codice, categoria)


@pytest.mark.parametrize("nome", ALTERAZIONI)
def test_t04_documento_alterato_con_impronte_coerenti(modello, tmp_path, nome):
    altera, codice, categoria = ALTERAZIONI[nome]
    d = json.loads(modello)
    assert E.verifica_documento(copy.deepcopy(d)).verificato
    altera(d)
    try:
        _firma(d)
    except TypeError:                                        # strumenti non ordinabili
        pass
    _controlla_rifiuto(E.json_canonico(d), tmp_path, codice, categoria)


@pytest.mark.parametrize("vecchio,nuovo,codice", [
    (b'"nota":"nota"', b'"nota":"\\ud800"', "testo_non_codificabile"),
    (b'"algoritmi":{', b'"algoritmi":{"\\udfff":"x",', "testo_non_codificabile"),
    (b'"seed":3', b'"seed":1e999', "numero_non_valido"),
    (b'"seed":3', b'"seed":NaN', "json_invalido"),
])
def test_t04_surrogati_e_numeri_non_finiti(modello, tmp_path, vecchio, nuovo, codice):
    testo = modello.replace(vecchio, nuovo, 1)
    assert testo != modello
    _controlla_rifiuto(testo, tmp_path, codice, "struttura")


def test_t04_surrogato_nella_nota_scritta(tmp_path):
    s = SessioneLavoro()
    for azione in (lambda: s.imposta_annotazioni("t", "a\ud800b"),
                   lambda: s.registra("explorer", {"testo": "MSC\ud800"}),
                   lambda: (s.imposta_bozza_annotazioni("t", "a\ud800b"),
                            s.salva(tmp_path / "e.json"))):
        with pytest.raises(E.EsperimentoNonValido) as e:
            azione()
        assert e.value.codice == "testo_non_codificabile"
    assert e.value.percorso.endswith(".nota")
    assert s.cronologia.numero_eventi == 0 and list(tmp_path.iterdir()) == []
    assert E.verifica_testo('{"a": "\ud800"}').codice == "testo_non_codificabile"


def test_t04_bom_iniziale(modello, tmp_path):
    f = tmp_path / "bom.json"
    f.write_bytes(b"\xef\xbb\xbf" + modello)
    assert SessioneLavoro.carica(f)[1].verificato
    assert _cli("validate", f)[0] == 0
    assert E.verifica_testo("\ufeff" + modello.decode("utf-8")).verificato
    _controlla_rifiuto(b"\xef\xbb\xbf" * 2 + modello, tmp_path, "json_invalido", "struttura")


def test_t04_annidamento_nei_dati_liberi(modello, tmp_path):
    d = json.loads(modello)
    profondo = {}
    for _ in range(300):
        profondo = {"x": profondo}
    d["cronologia"]["esterni"][0]["dati"] = profondo
    _controlla_rifiuto(E.json_canonico(_firma(d)), tmp_path, "valore_non_valido", "coerenza")


def test_t04_errore_interno_non_e_corruzione(modello, tmp_path, monkeypatch, caplog):
    f = tmp_path / "e.json"
    f.write_bytes(modello)

    def guasto(*a, **k):
        raise RuntimeError("difetto del programma")
    monkeypatch.setattr(E, "calcola_risultato", guasto)
    with caplog.at_level("ERROR", logger="gioco27"):
        nuova, r = SessioneLavoro.carica(f)
    assert nuova is None and r.stato is E.Stato.INTERNAL_ERROR and r.categoria == "interno"
    assert any(x.exc_info and x.exc_info[0] is RuntimeError for x in caplog.records)
    assert "gioco27.log" in spiega_rapporto(r)
    uscita, esito = _cli("validate", f)
    assert uscita == 8 and esito["status"] == "INTERNAL_ERROR"
    monkeypatch.undo()
    monkeypatch.setattr(SessioneLavoro, "da_documento", classmethod(guasto))
    assert SessioneLavoro.carica(f)[1].stato is E.Stato.INTERNAL_ERROR


def test_t04_categorie_distinte(modello, tmp_path):
    futuro, convenzione, diverso = (json.loads(modello) for _ in range(3))
    futuro["schema_version"] = 9
    convenzione["convenzioni"]["versione"] = "J0"
    diverso["voci"][0]["risultato"]["ok"] = False
    attesi = {
        "formato": [E.verifica_documento(futuro), E.verifica_documento(convenzione)],
        "coerenza": [E.verifica_documento(diverso)],
        "file": [archivio.carica_documento(tmp_path / "manca.json")],
        "struttura": [E.verifica_testo(b"{")],
        "limite": [E.verifica_testo(b" " * (E.LIMITI["byte"] + 1))],
    }
    for categoria, rapporti in attesi.items():
        assert {r.categoria for r in rapporti} == {categoria}
    frasi = [spiega_rapporto(r[0]) for r in attesi.values()]
    assert len(set(frasi)) == len(frasi)


# ═══════════════════════════ T05 — cronologie valide ═════════════════════════

def test_t05_cronologia_accorciata_dal_programma(tmp_path):
    s = SessioneLavoro()
    for n in range(E.LIMITI["eventi"] + 5):
        s.registra("simulatore", _trucco(n % 27, (n // 27) % 27))
    s.registra_export("csv", "e.csv", None)
    for _ in range(3):
        s.cronologia.annulla()
    eventi = s.cronologia._eventi
    assert s.cronologia.numero_eventi == E.LIMITI["eventi"] and eventi[0]["id"] > 1
    assert eventi[0]["prima"]["scientifico"] != {}             # non parte dallo stato vuoto
    f = tmp_path / "e.json"
    s.salva(f)
    nuova, r = SessioneLavoro.carica(f)
    assert r.verificato and _cli("validate", f)[0] == 0
    assert nuova.cronologia.numeri["ripristinabili"] == 3
    while nuova.cronologia.annulla() is not None:
        pass
    primo = nuova.stato_scientifico
    assert primo == eventi[-len(nuova.cronologia._annullati) + 3]["prima"]["scientifico"]
    nuova.salva(f)                                            # solo eventi annullati
    ultima, r = SessioneLavoro.carica(f)
    assert r.verificato and not ultima.cronologia.puo_annullare()
    assert ultima.stato_scientifico == primo


@pytest.mark.parametrize("schema", [1, 2])
@pytest.mark.parametrize("seme", [1, 2, 3])
def test_t05_nessun_falso_rifiuto(tmp_path, schema, seme):
    """Modifiche, annulla, ripristina, export e riaperture in ordine casuale."""
    rng = random.Random(seme)
    s = SessioneLavoro(seed=rng.choice((None, 7)))
    f = tmp_path / "e.json"
    pres = {"livello": "avanzato", "scheda": "explorer", "sottoscheda": None}
    s.presentazione = pres if schema == 1 else {**pres, "origine_T": None}
    for _ in range(60):
        azione = rng.randrange(8)
        if azione <= 2:
            s.registra("simulatore", _trucco(rng.randrange(27), rng.randrange(27)))
        elif azione == 3:
            s.registra("explorer", rng.choice((None, {"testo": MSC}, {"testo": "non valida ("})))
        elif azione == 4:
            s.imposta_annotazioni(rng.choice("ab"), "è" * rng.randrange(3))
        elif azione == 5:
            s.cronologia.annulla()
        elif azione == 6:
            s.cronologia.ripristina()
        else:
            s.registra_export("csv", "e.csv", None, False)
        if rng.randrange(6) == 0:
            s.salva(f)
            precedente = s
            s, r = SessioneLavoro.carica(f)
            assert r.verificato, (r.codice, r.diagnosi)
            assert r.documento["schema_version"] == schema
            assert s.cronologia._annullati == precedente.cronologia._annullati
            assert s.stato_scientifico == precedente.stato_scientifico


# ═══════════════════════════ T06 — mazzo iniziale ════════════════════════════

def test_t06_mazzo_rovesciato_nei_servizi_e_nella_cli(tmp_path):
    procedure = [ProceduraGioco(("SCD", "SDC", "CSD"), (1, 0, 1)),
                 ProceduraGioco.da_identificatore(100, 0)]
    mazzo = list(reversed(range(27)))
    inp = {"procedure": [E.procedura_in_dati(p) for p in procedure],
           "mazzo_iniziale": mazzo, "generatore": None}
    f = tmp_path / "e.json"
    archivio.salva_documento(E.crea_documento({"successione": inp}), f)
    atteso = list(mazzo)                                     # carta per carta
    for p in procedure:
        T, dopo = servizio_procedure().trasformazione(p), [None] * 27
        for posizione, carta in enumerate(atteso):
            dopo[T[posizione]] = carta
        atteso = dopo
    s = E.successione_da_dati(inp)
    assert list(s.disposizione_finale()) == atteso
    # il cumulativo e' una permutazione di posizioni: non dipende dal mazzo
    assert s.cumulativo() == E.successione_da_dati({**inp, "mazzo_iniziale": None}).cumulativo()
    codice, esito = _cli("replay", f)
    assert codice == 0 and esito["result"]["voci"][0]["risultato"]["mazzo_finale"] == atteso
    assert esito["result"]["replay_inverso"][0] == atteso
    assert esito["result"]["replay_inverso"][-1] == mazzo
    assert E.successione_in_dati(s, inp) == inp
    ordinato = E.successione_da_dati({**inp, "mazzo_iniziale": list(IDENTITA)})
    assert E.successione_in_dati(ordinato)["mazzo_iniziale"] is None


def test_t06_generatore_solo_per_le_procedure_generate():
    from gioco27.services.successione import procedure_casuali
    inp = {"procedure": [E.procedura_in_dati(p) for p in procedure_casuali(4, 9)],
           "mazzo_iniziale": None, "generatore": {"n": 4}}
    s = E.successione_da_dati(inp)
    assert E.successione_in_dati(s, inp) == inp
    assert E.successione_in_dati(s.rimuovi(0), inp)["generatore"] is None


# ═══════════════════════════ UX-08 e testi ═══════════════════════════════════

@pytest.mark.parametrize("lingua", ["it", "en"])
def test_ux08_conteggio(lingua):
    i18n.set_language(lingua)
    diagnosi = tuple(E.Discrepanza("v1", f"c{i}", i, i + 1) for i in range(1203))
    r = E.RapportoVerifica(E.Stato.MISMATCH, "risultato_diverso", diagnosi)
    totale = "1 203" if lingua == "it" else "1,203"
    altre = "1 183" if lingua == "it" else "1,183"
    parziale = conteggio(r, 20)
    assert totale in parziale and "20" in parziale and altre in parziale
    assert conteggio(r) == conteggio(r, 5000) and totale in conteggio(r)
    assert altre not in conteggio(r)
    assert conteggio(E.RapportoVerifica(E.Stato.CORRUPT, "json_invalido", diagnosi[:1])) == ""


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_ogni_codice_ha_una_spiegazione(lingua):
    i18n.set_language(lingua)
    dati = {"byte": 5_242_881, "massimo": 5_242_880, "lunghezza": 4097}
    from gioco27 import diagnostica
    for codice in sorted(set(E._CATEGORIE) | diagnostica._CON_FRASE | {"campo_mancante"}):
        r = E.RapportoVerifica(E.Stato.CORRUPT, codice, dati=dati)
        assert spiega_rapporto(r) and codice not in spiega_rapporto(r) and significato(r)
        spiega_rapporto(r).encode("cp1252")                  # console di Windows
    for stato in E.Stato:
        assert significato(E.RapportoVerifica(stato, "x"))
        assert isinstance(cli._codice_uscita(stato), int)
    i18n.tr("cli.recover.hint").encode("cp1252")
    aiuto = i18n.tr("cli.help.recover")
    assert f"{E.LIMITI['byte'] >> 20} MiB" in aiuto and f"{E.LIMITI['byte_recupero'] >> 20} MiB" in aiuto
    for chiave in ("session.help.long", "ux4.help.A12.body", "guide.s29.session.body"):
        testo = i18n.tr(chiave)
        for atteso in ("5 MiB", "32 MiB", i18n.format_integer(LIMITE_ESPRESSIONE), "--recover"):
            assert atteso in testo, (chiave, atteso)
