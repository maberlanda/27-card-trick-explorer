"""
La Guida deve restare allineata al programma.

La documentazione integrata (`gui/guide.py`) è lunga oltre mille righe e
descrive schede, sotto-tab, pulsanti, limiti e dipendenze. Nulla impediva che
divergesse dal codice, ed è successo: elencava sei sotto-tab dell'Explorer
quando erano sette, descriveva la scheda Distribuzione con contenuti che non ha
mai avuto, dichiarava Python 3.8 mentre il pacchetto ne richiede 3.9, e il piè
di pagina era fermo alla v2.7.2.

Questi test leggono il SORGENTE della Guida e lo confrontano con il programma
vero, così una divergenza diventa un test rosso invece di una nota sbagliata
letta dall'utente.
"""
import ast
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GUIDE = ROOT / "gioco27" / "gui" / "guide.py"
APP = ROOT / "gioco27" / "gui" / "app.py"


def _norm(t):
    """Normalizza gli spazi: la Guida usa spaziature diverse per estetica."""
    return re.sub(r"\s+", " ", t).strip()


def _testo_guida(lingua):
    """
    Testo della Guida così come viene mostrato, nella lingua indicata.

    Dal Blocco i18n 14 i testi stanno nei cataloghi di i18n.py: la Guida va
    quindi letta RENDERIZZATA, non nel sorgente di guide.py.
    """
    from gioco27.gui.guide import render_guide_segments
    return "".join(testo for _tag, testo in render_guide_segments(lingua))


@pytest.fixture(scope="module")
def guida_src():
    return GUIDE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def guida():
    return _testo_guida("it")


@pytest.fixture(scope="module")
def guida_en():
    return _testo_guida("en")


@pytest.fixture(scope="module")
def guida_norm(guida):
    return _norm(guida)


@pytest.fixture(scope="module")
def guida_en_norm(guida_en):
    return _norm(guida_en)


@pytest.fixture(scope="module")
def app_src():
    return APP.read_text(encoding="utf-8")


# ───────────────────────────── indice e sezioni ────────────────────────────

def _segmenti(lingua):
    from gioco27.gui.guide import render_guide_segments
    return render_guide_segments(lingua)


def _voci_indice(lingua="it"):
    """[(numero, titolo)] dalle righe dell'indice (tag «toc»)."""
    out = []
    for tag, testo in _segmenti(lingua):
        if tag == "toc":
            m = re.match(r"\s*(\d+)\.\s+(.*)", testo)
            out.append((int(m.group(1)), m.group(2).strip()))
    return out


def _intestazioni(lingua="it"):
    """[(numero, titolo)] dalle intestazioni h2 (le stesse lette da app.py)."""
    out = []
    for tag, testo in _segmenti(lingua):
        if tag == "h2":
            m = re.match(r"(\d+)\.\s+(.*)", testo)
            out.append((int(m.group(1)), m.group(2).strip()))
    return out


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_indice_e_intestazioni_coincidono(lingua):
    """Ogni voce dell'indice deve avere la sua sezione, e viceversa."""
    toc = _voci_indice(lingua)
    heads = _intestazioni(lingua)
    from gioco27.gui.guide import SEZIONI
    assert len(toc) == len(SEZIONI) == 41
    assert [n for n, _ in toc] == [n for n, _ in heads], (
        "numeri di sezione disallineati fra indice e intestazioni")
    for (n1, t1), (n2, t2) in zip(toc, heads):
        assert _norm(t1) == _norm(t2), \
            f"sezione {n1}: indice «{t1}» ≠ intestazione «{t2}»"


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_sezioni_numerate_senza_buchi(lingua):
    numeri = [n for n, _ in _intestazioni(lingua)]
    assert numeri == list(range(1, len(numeri) + 1)), \
        f"numerazione non consecutiva: {numeri}"


def test_riferimenti_incrociati_puntano_a_sezioni_esistenti(guida, guida_en):
    """«vedi sezione N» deve riferirsi a una sezione che esiste davvero."""
    esistenti = {n for n, _ in _intestazioni()}
    riferimenti = re.findall(r'\bsezion[ei]\s+(\d+)(?:\s+e\s+(\d+))?\b', guida)
    riferimenti += re.findall(r'\bsections?\s+(\d+)(?:\s+and\s+(\d+))?\b', guida_en)
    assert riferimenti
    for coppia in riferimenti:
        for n in filter(None, coppia):
            assert int(n) in esistenti, f"riferimento a una sezione inesistente: {n}"


def test_riferimenti_incrociati_uguali_nelle_due_lingue(guida, guida_en):
    it = [n for c in re.findall(r'\bsezion[ei]\s+(\d+)(?:\s+e\s+(\d+))?\b', guida)
          for n in c if n]
    en = [n for c in re.findall(r'\bsections?\s+(\d+)(?:\s+and\s+(\d+))?\b', guida_en)
          for n in c if n]
    assert sorted(it) == sorted(en)


def test_banner_puntano_a_sezioni_esistenti(app_src):
    """
    I `section=` passati ai banner d'aiuto devono esistere nella Guida:
    altrimenti «Apri Guida» non porta da nessuna parte.
    """
    from gioco27.gui.guide import SEZIONI
    usate = set(re.findall(r'section="(\w+)"', app_src))
    usate |= {m for m in re.findall(r'_wrap_tab\([^)]*?,\s*"(\w+)"\)', app_src)}
    assert usate, "nessun riferimento di sezione trovato in app.py"
    # I7: i banner usano l'identificatore stabile della sezione, non il numero
    assert usate <= set(SEZIONI), f"sezioni citate ma inesistenti: {usate - set(SEZIONI)}"


def test_ogni_scheda_ha_un_riferimento_alla_guida(app_src):
    """
    Ogni scheda costruita con _wrap_tab deve indicare la sua sezione: passare
    None lasciava il link «Apri Guida» del banner senza destinazione.
    """
    senza = re.findall(r'_wrap_tab\(self\._build_(\w+)_tab,\s*"\w+",\s*None\)',
                       app_src)
    assert not senza, f"schede senza sezione di Guida: {senza}"


def test_open_guide_usa_davvero_il_parametro_section(app_src):
    """
    `_open_guide(section)` accettava il parametro e lo ignorava: ogni link
    apriva la Guida in cima.
    """
    corpo = app_src.split("def _open_guide(", 1)[1].split("\n    def ", 1)[0]
    assert "_guide_marks" in corpo, \
        "_open_guide non usa le ancore di sezione"


# ──────────────────────── coerenza con il programma ────────────────────────

def test_versione_nel_pie_di_pagina_e_quella_reale(guida_src, guida, guida_en):
    """Il piè di pagina citava «v2.7.2» con il programma alla 3.x."""
    from gioco27 import __version__
    from gioco27.gui.i18n import CATALOGS
    assert "__version__ as _ver" in guida_src, \
        "la versione nel piè di pagina dev'essere presa da gioco27.__version__"
    for lingua in ("it", "en"):
        footer = CATALOGS[lingua]["guide.footer"]
        assert "{version}" in footer
        assert not re.search(r"gioco27 v\d+\.\d+\.\d+", footer), \
            "versione scritta a mano nel testo della Guida"
    assert f"gioco27 v{__version__}" in guida and f"gioco27 v{__version__}" in guida_en


def test_versione_minima_di_python_coerente_con_pyproject(guida):
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'requires-python\s*=\s*">=(\d+\.\d+)"', pyproject)
    assert m, "requires-python non trovato in pyproject.toml"
    attesa = m.group(1)
    assert f"Python {attesa} o superiore" in guida, \
        f"la Guida non dichiara Python {attesa} (valore di pyproject.toml)"
    assert not re.search(r"Python\s+3\.8\s+o superiore", guida), \
        "la Guida conserva anche il vecchio requisito Python 3.8"


def test_versione_minima_di_python_anche_in_inglese(guida_en):
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    attesa = re.search(r'requires-python\s*=\s*">=(\d+\.\d+)"', pyproject).group(1)
    assert f"Python {attesa} or later" in guida_en


def test_requisito_python_rifiuta_formulazioni_contraddittorie(guida):
    with pytest.raises(AssertionError, match="vecchio requisito"):
        test_versione_minima_di_python_coerente_con_pyproject(
            guida + "\nPython 3.8 o superiore")


def test_numero_di_sottotab_explorer(guida):
    """La Guida diceva «sei sotto-tab» quando erano sette."""
    src = (ROOT / "gioco27" / "gui" / "explorer_tab.py").read_text(encoding="utf-8")
    n = len(re.findall(r'nb\.add\(', src))
    # articolo corretto: «I sette», «Gli otto» (I5), «I nove» (I6 aggiunge Laboratorio)
    parole = {5: ("I", "cinque"), 6: ("I", "sei"), 7: ("I", "sette"), 8: ("Gli", "otto"),
              9: ("I", "nove")}
    assert n in parole, f"numero inatteso di sotto-tab: {n}"
    articolo, numero = parole[n]
    assert f"{articolo} {numero} sotto-tab" in guida, \
        f"l'Explorer ha {n} sotto-tab: la Guida deve dire «{articolo} {numero} sotto-tab»"
    assert f"{articolo.lower()} {numero} sotto-tab" in guida, \
        f"anche il flusso di lavoro deve citare {numero} sotto-tab"


def _verifica_assenza_vecchio_numero_sottotab(guida):
    assert not re.search(r"\bsei\s+sotto-tab\b", guida, re.IGNORECASE), \
        "la Guida conserva sei sotto-tab insieme ai sette effettivi"


def test_explorer_non_conserva_il_numero_obsoleto(guida):
    _verifica_assenza_vecchio_numero_sottotab(guida)


def test_controllo_sottotab_rifiuta_formulazioni_contraddittorie():
    corretto = "I sette sotto-tab. Naviga i sette sotto-tab."
    _verifica_assenza_vecchio_numero_sottotab(corretto)
    with pytest.raises(AssertionError, match="sei sotto-tab"):
        _verifica_assenza_vecchio_numero_sottotab(corretto + " Organizzato in sei sotto-tab.")


def _etichette_tab(path):
    """Etichette dei tab (`text="..."` in nb.add) di un modulo GUI."""
    src = pathlib.Path(path).read_text(encoding="utf-8")
    out = []
    for m in re.findall(r'nb\.add\([^,]+,\s*text=("(?:[^"\\]|\\.)*")', src):
        out.append(ast.literal_eval(m).strip())
    return out


def test_nomi_dei_sottotab_explorer_citati_nella_guida(guida_norm):
    """
    Ogni sotto-tab dell'Explorer dev'essere nominato nella Guida con la sua
    etichetta reale: «📝 Traccia» non esiste, l'etichetta è
    «✏️ Traccia riscrittura».
    """
    mancanti = [e for e in _etichette_tab(ROOT / "gioco27" / "gui" / "explorer_tab.py")
                if _norm(e) not in guida_norm]
    assert not mancanti, f"sotto-tab non documentati con l'etichetta reale: {mancanti}"
    assert _norm("📝 Traccia") not in guida_norm, \
        "la Guida conserva anche l'etichetta obsoleta della Traccia"


def test_nomi_sottotab_rifiutano_anche_etichetta_obsoleta(guida_norm):
    with pytest.raises(AssertionError, match="etichetta obsoleta"):
        test_nomi_dei_sottotab_explorer_citati_nella_guida(guida_norm + " 📝 Traccia")


def test_sottotab_di_cicli_e_distribuzione_documentati(guida_norm):
    for modulo in ("cycles_tab.py", "distribution_tab.py"):
        for etichetta in _etichette_tab(ROOT / "gioco27" / "gui" / modulo):
            assert _norm(etichetta) in guida_norm, \
                f"{modulo}: sotto-tab «{etichetta}» non documentato nella Guida"


def test_limiti_export_citati_correttamente(guida):
    """I numeri dei limiti nella Guida devono essere quelli del codice."""
    from gioco27.core.parallel import MAX_EXPORT_ITEMS, MAX_MATRIX_PDF_PAGES
    from gioco27.core.detail_pdf import MAX_DETAIL_COMBOS

    def formato(n):
        return f"{n:,}".replace(",", " ")

    assert formato(MAX_EXPORT_ITEMS) in guida, \
        f"la Guida non cita il limite reale {formato(MAX_EXPORT_ITEMS)}"
    assert formato(MAX_MATRIX_PDF_PAGES) in guida, \
        f"la Guida non cita il limite reale {formato(MAX_MATRIX_PDF_PAGES)}"
    assert formato(MAX_DETAIL_COMBOS) in guida, \
        f"la Guida non cita il limite reale {formato(MAX_DETAIL_COMBOS)}"


def test_totale_combinazioni_citato_correttamente(guida):
    from gioco27.core.combinations import count_combinations_ex
    from gioco27.core.constants import ANY
    filtri = [{k: ANY for k in ("p0", "p1", "p2", "j0", "j1", "j2")}
              for _ in range(3)]
    totale = count_combinations_ex(filtri)
    assert f"{totale:,}".replace(",", " ") in guida, \
        "la Guida non cita il numero reale di combinazioni senza filtri"


def test_dipendenze_citate_sono_quelle_di_controlla_requisiti(guida):
    """L'elenco delle librerie nella Guida deve coincidere con quello reale."""
    src = (ROOT / "controlla_requisiti.py").read_text(encoding="utf-8")
    blocco = src.split("DEPS = [", 1)[1].split("]", 1)[0]
    moduli = re.findall(r'\("(\w+)",', blocco)
    assert moduli, "DEPS non interpretabile"
    for m in moduli:
        assert m in guida, f"dipendenza «{m}» non documentata nella Guida"


def _pulsanti_barra_azioni():
    """
    Etichette di tutti i pulsanti della barra azioni e della barra preset,
    estratte da _build_ui() con l'AST (niente regex sulle emoji).
    """
    from gioco27.i18n import CATALOGS

    tree = ast.parse(APP.read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_build_ui")

    def _testo(nodo):
        """Il testo di un `text=`: costante, oppure f-string con un tr()."""
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
            return nodo.value
        if isinstance(nodo, ast.JoinedStr):
            # H2: le etichette sono f-string con dentro tr("button.x"). Prima
            # c'era anche il testo italiano scritto a mano, poi sovrascritto
            # da `.configure(text=...)`: era quello che questo test leggeva.
            pezzi = []
            for pezzo in nodo.values:
                if isinstance(pezzo, ast.Constant):
                    pezzi.append(str(pezzo.value))
                elif (isinstance(pezzo, ast.FormattedValue)
                        and isinstance(pezzo.value, ast.Call)
                        and getattr(pezzo.value.func, "id", "") == "tr"
                        and pezzo.value.args
                        and isinstance(pezzo.value.args[0], ast.Constant)):
                    pezzi.append(CATALOGS["it"].get(pezzo.value.args[0].value, ""))
            return "".join(pezzi)
        return None

    etichette = []
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        nome = getattr(f, "attr", None) or getattr(f, "id", None)
        if nome not in ("Button", "Checkbutton", "Menubutton"):
            continue
        for kw in node.keywords:
            if kw.arg == "text":
                testo = _testo(kw.value)
                if testo:
                    etichette.append(testo)
    # Le etichette costruite in ciclo (barra preset) stanno in una tupla di
    # f-string: si leggono allo stesso modo, fuori dalle chiamate a Button.
    for node in ast.walk(fn):
        if isinstance(node, ast.Tuple):
            for elemento in node.elts:
                if isinstance(elemento, ast.Tuple) and elemento.elts:
                    testo = _testo(elemento.elts[0])
                    if testo:
                        etichette.append(testo)
    return etichette


def test_pulsanti_della_barra_azioni_documentati(guida_norm):
    """
    Ogni pulsante delle barre in alto deve comparire nella Guida.

    Ha trovato tre lacune reali: «↺ Reset tutto» (la Guida parlava solo del
    preset «↺ Reset filtri», che è un altro pulsante), «⬇ Genera…» e
    «✔ Verifica».
    """
    etichette = _pulsanti_barra_azioni()
    assert len(etichette) >= 8, f"pulsanti non individuati: {etichette}"
    mancanti = []
    for e in etichette:
        # si confronta il testo senza icona e senza la parte fra parentesi
        testo = _norm(re.sub(r"^[^\w(]+", "", e).split("(")[0])
        if testo and testo not in guida_norm:
            mancanti.append(e)
    assert not mancanti, f"pulsanti non documentati nella Guida: {mancanti}"


_ETICHETTE_SCHEDE = {
    "inizio": "tab.start", "simulatore": "tab.simulator", "tavola": "tab.table",
    "guida": "tab.guide", "anteprima": "tab.preview", "cicli": "tab.cycles",
    "explorer": "tab.explorer", "analisi": "tab.analysis",
    "distribuzione": "tab.distribution", "stadio0": "tab.stage",
    "stadio1": "tab.stage", "stadio2": "tab.stage",
}


@pytest.mark.parametrize("lingua", ["it", "en"])
def test_livelli_documentati_come_nel_mapping(lingua):
    """
    I7 (DP7): la Guida (§ «Livelli») e «Inizia qui» descrivono i livelli con
    le stesse righe `level.desc.*`; ogni scheda compare nella descrizione del
    SUO livello minimo, cosi' Guida e mapping non possono divergere.
    """
    from gioco27.gui import livelli
    from gioco27.gui.i18n import CATALOGS
    cat = CATALOGS[lingua]
    guida = _norm(_testo_guida(lingua))
    assert set(_ETICHETTE_SCHEDE) == set(livelli.SCHEDE)
    for chiave, etichetta in _ETICHETTE_SCHEDE.items():
        nome = cat[etichetta].replace(" {number}", "")
        assert nome in cat[f"level.desc.{livelli.SCHEDE[chiave]}"], (chiave, nome)
    for livello in livelli.LIVELLI:
        assert _norm(cat[f"level.name.{livello}"]) in guida
        assert _norm(cat[f"level.desc.{livello}"]) in guida


def test_glossario_tab_help_copre_tutte_le_schede(app_src):
    """Ogni chiave TAB_HELP usata da app.py deve esistere nel glossario."""
    from gioco27.gui.glossary import TAB_HELP
    usate = set(re.findall(r'_wrap_tab\(self\._build_\w+_tab,\s*"(\w+)"', app_src))
    usate |= set(re.findall(r'TAB_HELP\["(\w+)"\]', app_src))
    mancanti = usate - set(TAB_HELP)
    assert not mancanti, f"chiavi TAB_HELP mancanti nel glossario: {mancanti}"


def test_azioni_rapide_di_inizia_qui_documentate(guida_norm):
    """
    §29 elencava tre azioni rapide quando erano quattro: mancava
    «Prova il Simulatore».
    """
    from gioco27.gui.i18n import tr
    src = (ROOT / "gioco27" / "gui" / "onboarding_tab.py").read_text(encoding="utf-8")
    chiavi = re.findall(r"ttk\.Button\(qa, text=f\"[^\"]*\{tr\('([\w.]+)'\)\}", src)
    etichette = [tr(k) for k in chiavi]
    assert len(etichette) == 1  # The remaining quick action opens Guide.
    percorsi = re.findall(r'"(ux3.start.(?:trick|recognize|study))"', src)
    assert set(percorsi) == {"ux3.start.trick", "ux3.start.recognize", "ux3.start.study"}
    etichette += [tr(k) for k in percorsi]
    for e in etichette:
        assert _norm(e) in guida_norm, \
            f"azione rapida «{e}» di «Inizia qui» non documentata nella Guida"


def test_passi_di_onboarding_documentati(guida_norm):
    """I titoli dei tre passi della scheda «Inizia qui»."""
    from gioco27.gui.i18n import tr
    for chiave in ("ux3.start.trick", "ux3.start.recognize", "ux3.start.study"):
        titolo = tr(chiave)
        assert _norm(titolo) in guida_norm, \
            f"passo «{titolo}» di «Inizia qui» non documentato nella Guida"
