"""Colori e segni comuni della finestra.

I nomi dicono il ruolo, non la tinta. Un modulo passa a questi nomi quando lo si
modifica per altri motivi: non serve una sostituzione generale.

Ogni colore di testo ha un contrasto di almeno 4,5 a 1 con gli sfondi su cui e'
usato: lo controlla `tests/test_leggibilita_pratica.py`.
"""
import tkinter as tk
from tkinter import ttk

# ── sfondi ───────────────────────────────────────────────────────────────────
SFONDO          = "#F5F7FA"     # finestra, cornici, schede, etichette
SFONDO_AZIONI   = "#E8EDF5"     # barra delle azioni
SFONDO_PRESET   = "#FFF8F0"     # barra dei preset
SFONDO_P        = "#EBF5FB"     # sezione P dei filtri
SFONDO_J        = "#FFF3E0"     # sezione J dei filtri
SFONDO_RISULTATO = "#FAFBFC"    # aree di testo con i risultati
SFONDO_PULSANTE = "#E1E7EF"
EVIDENZA        = "#FFF59D"     # posizione appena cambiata
CARTA_SCELTA    = "#FFD700"

# ── testi ────────────────────────────────────────────────────────────────────
TESTO       = "#1A1A2E"
TESTO_TENUE = "#56616E"         # istruzioni, segnaposto, intestazioni minori
RISULTATO   = "#7A5200"         # risultato finale di una procedura
AVVISO      = "#8A5000"
MOSSO       = "#A34700"         # carta appena spostata, in un testo

#: Una tinta per ogni lunghezza di ciclo presente. Sono otto, piu' delle
#: lunghezze diverse possibili su 27 carte: 1+2+3+4+5+6+7 supera gia' 27.
#: Servono sia come testo su sfondo chiaro sia come sfondo per testo bianco.
TINTE_CICLI = ("#2F5F8F", "#9A4A00", "#B3262B", "#1C6B68",
               "#2F6E2A", "#6E5800", "#7D4A78", "#A82E63")

#: Segni che accompagnano un colore: l'informazione non dipende dalla tinta.
SEGNO_MOSSA = "•"
SEGNO_CARTA = "►"


def _disegna_casella(root, lato, bordo, fondo, segno=None):
    """Un quadrato, con il segno di spunta se `segno` e' un colore."""
    immagine = tk.PhotoImage(master=root, width=lato + 5, height=lato)
    immagine.put(bordo, to=(0, 0, lato, lato))
    immagine.put(fondo, to=(1, 1, lato - 1, lato - 1))
    if segno:
        spessore = max(2, round(lato / 7))
        gomito = (round(lato * .42), round(lato * .72))
        for inizio, fine in (((round(lato * .20), round(lato * .50)), gomito),
                             (gomito, (round(lato * .80), round(lato * .24)))):
            passi = max(abs(fine[0] - inizio[0]), abs(fine[1] - inizio[1]))
            for k in range(passi + 1):
                x = inizio[0] + round((fine[0] - inizio[0]) * k / passi)
                y = inizio[1] + round((fine[1] - inizio[1]) * k / passi)
                immagine.put(segno, to=(x, y - spessore // 2, x + 2,
                                        y - spessore // 2 + spessore))
    return immagine


def installa_spunta(root):
    """Caselle con il segno di spunta al posto della X del tema «clam».

    Nei filtri la X si puo' leggere come «escluso». L'aspetto cambia per tutte
    le caselle della finestra; la larghezza segue la scala dei caratteri.
    """
    stile = ttk.Style(root)
    nome = "Gioco27.Checkbutton.indicator"
    if nome in stile.element_names():
        return
    lato = max(13, round(11 * root.winfo_fpixels("1p")))     # pixel per punto
    vuota = _disegna_casella(root, lato, TESTO_TENUE, "#FFFFFF")
    piena = _disegna_casella(root, lato, "#1A5276", "#1A5276", "#FFFFFF")
    vuota_spenta = _disegna_casella(root, lato, "#B4BCC6", SFONDO)
    piena_spenta = _disegna_casella(root, lato, "#B4BCC6", "#D3D9E1", TESTO_TENUE)
    # Tk non trattiene le immagini: senza un riferimento sparirebbero.
    root._immagini_caselle = (vuota, piena, vuota_spenta, piena_spenta)
    stile.element_create(nome, "image", vuota,
                         ("disabled", "selected", piena_spenta),
                         ("disabled", vuota_spenta),
                         ("alternate", vuota),
                         ("selected", piena), sticky="")

    def sostituisci(voci):
        return [(nome if elemento == "Checkbutton.indicator" else elemento,
                 {k: sostituisci(v) if k == "children" else v
                  for k, v in (opzioni or {}).items()})
                for elemento, opzioni in voci]

    stile.layout("TCheckbutton", sostituisci(stile.layout("TCheckbutton")))
