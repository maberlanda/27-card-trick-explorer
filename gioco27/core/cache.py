"""Rimozione della vecchia cache su disco delle decomposizioni.

Fino alla 4.1.7 le decomposizioni venivano salvate in
``~/.gioco27/cache/dec_*.json``. La ricerca e la validazione delle 46.656
terne ora avvengono nel thread di lavoro, senza rilettura dalla GUI.
Dalla 4.1.8 la cache non esiste piu': qui resta soltanto la pulizia dei file
lasciati dalle versioni precedenti, che potevano occupare fino a 200 MB. Sono
risultati ricalcolabili. I nomi estranei al formato storico restano intatti.
"""
import pathlib
import re
import stat

from .log import get_logger

_log = get_logger(__name__)

_CACHE_DIR = pathlib.Path.home() / ".gioco27" / "cache"

#: Solo i nomi che il programma ha scritto: JSON (formato 2) e pickle (formato 1).
_NOME = re.compile(r"dec_[0-9a-f]{16}\.(?:json|pkl)")


def rimuovi_cache_storica() -> int:
    """Elimina i file della vecchia cache. Restituisce quanti ne ha rimossi.

    Un file occupato (per esempio da una versione precedente ancora aperta)
    resta dov'e' e sara' ritentato al prossimo avvio. La cartella viene tolta
    solo se rimane vuota.
    """
    rimossi = 0
    try:
        if not _CACHE_DIR.is_dir() or _CACHE_DIR.is_symlink():
            return 0
        if getattr(_CACHE_DIR.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return 0
        for percorso in _CACHE_DIR.iterdir():
            if not _NOME.fullmatch(percorso.name):
                continue
            try:
                if not stat.S_ISREG(percorso.lstat().st_mode):
                    continue
                percorso.unlink()
                rimossi += 1
            except OSError as errore:
                _log.info("Vecchia cache: %s non rimosso (%s)",
                          percorso.name, errore)
        if rimossi:
            _log.info("Vecchia cache delle decomposizioni: rimossi %d file", rimossi)
        if _CACHE_DIR.is_dir() and not any(_CACHE_DIR.iterdir()):
            _CACHE_DIR.rmdir()
    except OSError:
        _log.exception("Errore nella rimozione della vecchia cache")
    return rimossi
