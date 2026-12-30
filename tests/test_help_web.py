"""Verifica la corrispondenza con la Guida e i collegamenti delle pagine web."""

from html.parser import HTMLParser
from urllib.parse import urlsplit

from gioco27 import __version__, i18n
from gioco27.gui.context_help import TOPICS
from gioco27.gui.esercizi import RISPOSTE
from gioco27.gui.guide import SEZIONI
from tools.export_help import esporta


class Documento(HTMLParser):
    def __init__(self, percorso):
        super().__init__()
        self.ids = set()
        self.links = []
        self.lingua = None
        self.feed(percorso.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attributi = dict(attrs)
        if tag == "html":
            self.lingua = attributi["lang"]
        if "id" in attributi:
            assert attributi["id"] not in self.ids
            self.ids.add(attributi["id"])
        if "href" in attributi:
            self.links.append(attributi["href"])


def test_export_bilingue_con_indici_e_collegamenti(tmp_path):
    precedente = i18n.get_language()
    esporta(tmp_path)
    assert i18n.get_language() == precedente
    documenti = {p: Documento(p) for p in tmp_path.rglob("*.html")}
    assert len(documenti) == 5
    indice = tmp_path / "index.html"
    readme = "https://github.com/maberlanda/27-card-trick-explorer#readme"
    repo = readme.split("#")[0]
    esterni = {readme, f"{repo}/releases/tag/v{__version__}",
               f"{repo}/blob/v{__version__}/docs/matematica/tabellone-fibre-kronecker.pdf"}
    assert esterni <= set(documenti[indice].links)
    for lingua, novita in (("it", "Fibre"), ("en", "Fibres")):
        guida = tmp_path / lingua / "howto.html"
        aiuto = tmp_path / lingua / "help.html"
        assert documenti[guida].lingua == documenti[aiuto].lingua == lingua
        assert "../index.html" in documenti[guida].links
        assert "../index.html" in documenti[aiuto].links
        assert set(SEZIONI) == documenti[guida].ids - {"content"}
        assert set(TOPICS) <= documenti[aiuto].ids
        assert novita in guida.read_text(encoding="utf-8")
        esempio = "dati.csv.manifest.json" if lingua == "it" else "data.csv.manifest.json"
        for pagina in (guida, aiuto):
            contenuto = pagina.read_text(encoding="utf-8")
            assert ("Quale T ritrovi?" if lingua == "it" else "Which T will you see?") in contenuto
            assert "300%" in contenuto and "dec_" in contenuto
            assert f"property --all --lang={lingua}" in contenuto
            assert ("riepilogo TXT" if lingua == "it" else "TXT summary") in contenuto
            assert i18n.CATALOGS[lingua]["first.guide"] in contenuto
            for chiave in ("prefix.help", "prefix.lesson", "prefix.modes"):
                for riga in i18n.CATALOGS[lingua][chiave].splitlines():
                    assert riga in contenuto
            for prova in RISPOSTE:
                for parte in ("q", "hint", "a"):
                    for riga in i18n.CATALOGS[lingua][f"try.{prova}.{parte}"].splitlines():
                        assert riga in contenuto
            for chiave in ("definition", "ternary", "algebra", "sets", "experiment", "positions"):
                for riga in i18n.CATALOGS[lingua]["read." + chiave].splitlines():
                    assert riga in contenuto
            assert esempio in pagina.read_text(encoding="utf-8")
            assert ("Gruppo H" if lingua == "it" else "Group H") in pagina.read_text(encoding="utf-8")
            assert ("Classi laterali di H in Γ" if lingua == "it" else "Cosets of H in Γ") in pagina.read_text(encoding="utf-8")
            assert ("Tabellone delle fibre" if lingua == "it" else "Fibre board") in pagina.read_text(encoding="utf-8")
    for file, documento in documenti.items():
        for link in documento.links:
            if file == indice and link in esterni:
                continue
            url = urlsplit(link)
            assert not url.scheme
            destinazione = (file.parent / url.path).resolve() if url.path else file
            assert destinazione.is_file(), link
            if url.fragment:
                assert url.fragment in documenti[destinazione].ids, link
