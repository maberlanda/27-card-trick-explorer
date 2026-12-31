"""Punto di ingresso: python -m gioco27  [--selftest | <comando batch> …] (vedi cli.py)"""
import sys


def _comandi_cli():
    from .cli import COMANDI
    return COMANDI


def _smoke_gui(*rapporto):
    """Collaudo del pacchetto: finestra, export, processi figli, sessioni."""
    from .collaudo import esegui
    esegui(*rapporto)


def main():
    from .cli import prepara_flussi
    prepara_flussi()
    # J: comandi batch senza Tk (python -m gioco27 validate|replay|…|--help)
    if len(sys.argv) > 1 and (sys.argv[1] in _comandi_cli() or sys.argv[1] in ("-h", "--help", "--version")):
        from .cli import main as cli_main
        sys.exit(cli_main(sys.argv[1:]))

    from . import __version__
    from .core.log import get_logger, registra_eccezioni_non_gestite
    log = get_logger("main")
    registra_eccezioni_non_gestite()

    if sys.argv[1:2] == ["--smoke-gui"] and len(sys.argv) <= 3:
        try:
            _smoke_gui(*sys.argv[2:])
        except Exception:
            log.exception("Collaudo del pacchetto fallito")
            sys.exit(1)
        return

    sconosciuti = sys.argv[1:]
    if sconosciuti and "--selftest" not in sconosciuti:
        # L'eseguibile Windows non ha console: li' un errore d'uso sarebbe
        # invisibile (per esempio trascinando un file sull'icona), quindi si
        # annota nel log e si apre comunque la finestra.
        if sys.stderr is not None:
            from .cli import main as cli_main
            sys.exit(cli_main(sconosciuti) or 2)
        log.warning("Argomenti ignorati: %s", sconosciuti)

    if "--selftest" in sys.argv:
        from .core.gioco_reale import selftest
        print(f"Gioco delle 27 carte v{__version__} — verifica di integrità")
        try:
            for k, v in selftest().items():
                print(f"  {k:28s} {v}")
        except AssertionError as e:
            print(f"  ✗ INCOERENZA: {e}")
            sys.exit(1)
        sys.exit(0)

    log.info("Avvio Gioco delle 27 carte v%s", __version__)
    try:
        from .gui.app import App
        App().mainloop()
    except Exception:
        log.exception("Errore fatale all'avvio")
        raise


# Guard obbligatorio per il multiprocessing su Windows (spawn re-importa il modulo).
if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
