"""Persistenza degli esperimenti e export interoperabili (compartimento J).

Salvataggio: serializza → file temporaneo accanto alla destinazione → replace
atomico, con la primitiva gia' usata da tutti gli export
(`core.parallel.atomic_write`). Un errore prima del replace lascia intatta la
destinazione precedente e cancella il temporaneo. Un documento piu' grande di
quanto il programma accetti in lettura viene rifiutato prima di toccare il
disco: cio' che risulta salvato si puo' sempre riaprire.

Caricamento: dimensione controllata prima di leggere, JSON rigoroso, poi
`esperimento.verifica_documento` (ricalcolo). Restituisce sempre un rapporto:
chi chiama decide se adottare il documento, e lo fa solo se VERIFIED. Con
``recupero=True`` vale il limite piu' ampio ``LIMITI["byte_recupero"]``; il
file letto non viene mai modificato.

CSV: solo dati tabellari (successione, replay, cronologia, verifiche I6,
mapping di T), separatore «;» come il resto del programma, sempre con un
manifesto accanto (``<file>.manifest.json``) che dichiara schema, convenzioni,
provenienza e digest del CSV. Un CSV non finge di essere una sessione.
"""

from __future__ import annotations

import csv
import io
import os
import shutil
from contextlib import ExitStack, suppress
from pathlib import Path

from ..core.parallel import atomic_write, staged_write
from . import esperimento as E

__all__ = [
    "salva_documento", "carica_documento", "scrivi_csv", "EXPORT_SCHEMA",
    "righe_successione", "righe_replay", "righe_cronologia", "righe_proprieta",
    "righe_mapping", "manifesto_export",
]

EXPORT_SCHEMA = "gioco27.export"


def salva_documento(doc: dict, percorso) -> str:
    """Scrive il documento (valido) in modo atomico; restituisce il digest del file.

    Solleva `E.DocumentoTroppoGrande` se i byte serializzati superano il limite
    di lettura ordinario: la destinazione resta com'era.
    """
    E.valida_documento(doc)
    dati = E.json_canonico(doc)                  # serializza PRIMA di toccare il disco
    massimo = E.LIMITI["byte"]
    if len(dati) > massimo:
        raise E.DocumentoTroppoGrande("troppo_grande", "$", byte=len(dati), massimo=massimo)
    with atomic_write(percorso, "wb", sincronizza=True) as f:
        f.write(dati)
    return E.sha256(dati)


def carica_documento(percorso, recupero: bool = False) -> E.RapportoVerifica:
    p = Path(percorso)
    try:
        E.controlla_dimensione(p.stat().st_size, recupero)
        with open(p, "rb") as f:
            dati = f.read(E.LIMITI["byte_recupero" if recupero else "byte"] + 1)
    except E.DocumentoTroppoGrande as e:
        return E.rapporto_di(e)
    except OSError:
        return E.RapportoVerifica(E.Stato.CORRUPT, "file_non_leggibile")
    return E.verifica_testo(dati, recupero)


# ═══════════════════════════════ CSV ═══════════════════════════════════════

def _lista(v):
    return " ".join(str(x) for x in v)


def righe_successione(s):
    intest = ("passo", "mescolamenti", "rovesciamenti", "numero_tavola", "identificatore",
              "T", "numero_cumulativo", "cumulativo", "disposizione")
    righe = [(p.indice, _lista(p.procedura.mescolamenti), _lista(p.procedura.rovesciamenti),
              p.numero_tavola, _lista(p.procedura.identificatore), _lista(p.T),
              p.numero_cumulativo, _lista(p.cumulativo), _lista(p.disposizione))
             for p in s.passi()]
    return intest, righe


def righe_replay(s):
    intest = ("tappa", "direzione", "disposizione")
    avanti = [(j, "avanti", _lista(v)) for j, v in enumerate(s.disposizioni())]
    n = s.lunghezza
    indietro = [(n - j, "indietro", _lista(v)) for j, v in enumerate(s.replay_inverso())]
    return intest, avanti + indietro


def righe_cronologia(eventi):
    intest = ("id", "tipo", "origine", "revisione", "reversibile")
    return intest, [(e["id"], e["tipo"], e["origine"], e["revisione"], e["reversibile"])
                    for e in eventi]


def righe_proprieta(voci):
    """Record I6 da voci di tipo 'proprieta' (gia' ricalcolate)."""
    intest = ("proprieta", "dominio", "metodo", "controllati", "totale", "esito",
              "controesempio", "seed", "convenzioni", "algoritmo", "digest")
    righe = []
    for v in voci:
        r = v["risultato"]
        righe.append((v["input"]["proprieta"], v["input"]["dominio"], r["metodo"],
                      r["controllati"], "" if r["totale"] is None else r["totale"],
                      r["esito"], "" if r["controesempio"] is None else
                      E.json_canonico(r["controesempio"]).decode("utf-8"),
                      "", E.CONVENTION_VERSION, v["algoritmo"], v["digest"]))
    return intest, righe


def righe_mapping(T):
    return ("origine", "destinazione"), [(i, t) for i, t in enumerate(T)]


def manifesto_export(contenuto: str, dati_csv: bytes, righe: int, fonti=()) -> dict:
    return {
        "schema": EXPORT_SCHEMA, "schema_version": 1, "formato": "csv",
        "separatore": ";", "contenuto": contenuto, "righe": righe,
        "sha256": E.sha256(dati_csv),
        "convenzioni": {"versione": E.CONVENTION_VERSION, "regole": dict(E.CONVENZIONI)},
        "programma": {"nome": "gioco27", "versione": E._VERSIONE_PROGRAMMA},
        "fonti": [dict(f) for f in fonti],
    }


class RipristinoFallito(OSError):
    """Il CSV è stato sostituito ma il manifesto non è aggiornato."""

    def __init__(self, percorso, copia):
        self.copia = copia
        super().__init__(str(percorso))


def _elimina_temporaneo(nome):
    with suppress(OSError):
        os.unlink(nome)


def _pubblica_coppia(csv_path, dati, metadati):
    """Ripristina il CSV se fallisce il secondo replace. Richiede un solo scrittore."""
    manifest_path = csv_path.with_name(csv_path.name + ".manifest.json")
    with ExitStack() as pulizia:
        with staged_write(csv_path, sincronizza=True) as (f, nuovo):
            f.write(dati)
        pulizia.callback(_elimina_temporaneo, nuovo)
        with staged_write(manifest_path, sincronizza=True) as (f, meta):
            f.write(metadati)
        pulizia.callback(_elimina_temporaneo, meta)
        copia = None
        if csv_path.is_symlink() or (csv_path.exists() and not csv_path.is_file()):
            raise OSError(str(csv_path))
        if csv_path.exists():
            with csv_path.open("rb") as prima, staged_write(csv_path) as (f, copia):
                shutil.copyfileobj(prima, f)
        try:
            os.replace(nuovo, csv_path)
            try:
                os.replace(meta, manifest_path)
            except BaseException:
                try:
                    if copia is None:
                        csv_path.unlink()
                    else:
                        os.replace(copia, csv_path)
                except OSError as errore:
                    # Conserva la copia per il recupero manuale.
                    residuo, copia = copia, None
                    raise RipristinoFallito(csv_path, residuo) from errore
                raise
        finally:
            if copia is not None:
                _elimina_temporaneo(copia)


def scrivi_csv(percorso, contenuto: str, intestazione, righe, fonti=()) -> dict:
    """Prepara entrambi i file prima di sostituirli. Restituisce il manifesto."""
    buf = io.StringIO(newline="")
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(intestazione)
    w.writerows(righe)
    dati = buf.getvalue().encode("utf-8")
    manifesto = manifesto_export(contenuto, dati, len(righe), fonti)
    _pubblica_coppia(Path(percorso), dati, E.json_canonico(manifesto))
    return manifesto
