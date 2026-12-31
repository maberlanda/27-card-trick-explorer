# Documentazione del progetto

La documentazione **per l'utente** è la Guida integrata nel programma
(scheda «Guida»; si parte dalla scheda «Inizia qui») e il README del programma in [italiano](../README.md) e in [inglese](../README_EN.md).
Questa cartella raccoglie la documentazione di progetto e una dispensa matematica.

## Dal tabellone al prodotto di Kronecker

La [dispensa in PDF](https://github.com/maberlanda/27-card-trick-explorer/blob/v4.1.9/docs/matematica/tabellone-fibre-kronecker.pdf) segue la disposizione
175 e mostra come ricostruire il tabellone a partire dalle fibre digitali.
Il [sorgente LaTeX](https://github.com/maberlanda/27-card-trick-explorer/blob/v4.1.9/docs/matematica/tabellone-fibre-kronecker.tex) è autonomo.
Il PDF e il sorgente sono disponibili nel repository, anche per chi usa
l’archivio sorgente della release, che non li include. Per generare il PDF
compilare il sorgente due volte con pdfLaTeX.

## Riprendere lo sviluppo

Il [bilancio dopo la 4.1.0](audits/BILANCIO_4.1.0.md) descrive i problemi iniziali.
Le [note della 4.1.1](release/NOTE_VERSIONE_4.1.1.md) registrano il consolidamento.
La [4.1.2 interna](release/NOTE_VERSIONE_4.1.2.md) aggiunge il Cayley di H e le finestre espanse.

1. Le [note della 4.1.0](release/NOTE_VERSIONE_4.1.0.md) descrivono le nuove viste strutturali.
2. La [roadmap 4.x](release/ROADMAP_4.x.md) raccoglie gli sviluppi pianificati.
   La [4.1.3 interna](release/NOTE_VERSIONE_4.1.3.md) mostra le classi laterali di H in Γ
   e introduce esercizi guidati e un tabellone interattivo per le fibre.
   La [4.1.4](release/NOTE_VERSIONE_4.1.4.md) segue i prefissi delle procedure.
   La [4.1.5](release/NOTE_VERSIONE_4.1.5.md) migliora la leggibilità su schermi piccoli e corregge la ricerca nella Guida.
   La [4.1.6](release/NOTE_VERSIONE_4.1.6.md) introduce il percorso guidato sulle matrici delle fibre.
   La [4.1.7](release/NOTE_VERSIONE_4.1.7.md) lo pubblica con gli aiuti estesi scorrevoli.
   La [4.1.8](release/NOTE_VERSIONE_4.1.8.md) corregge errori invisibili, esportazione, sessioni e riga di comando.
   La [4.1.9](release/NOTE_VERSIONE_4.1.9.md) protegge le sessioni grandi, rende più leggibili finestra e Pratica e verifica il pacchetto per Windows.
3. L'[audit della roadmap](audits/AUDIT_ROADMAP_4x.md) censisce le capacità
   disponibili al 5 ottobre 2026 e propone un diverso raggruppamento di alcune attività.
   Per le decisioni recepite vale la roadmap corrente. Prima di aprire una voce, confrontare
   roadmap e audit con il codice corrente.

## Orientarsi nel Laboratorio

| Area | Riferimenti |
|---|---|
| Laboratorio matematico nell'Explorer | [Vista](../gioco27/gui/laboratorio_tab.py), [servizio](../gioco27/services/laboratorio.py), [chiusura I6](archive/compartments/I6_MATHEMATICAL_LAB_CLOSED.md) |
| Cicli e orbite | [Calcoli](../gioco27/core/analysis.py) e [vista](../gioco27/gui/cycles_tab.py) |
| Fibre e ricostruzione | [Servizio di riconoscimento](../gioco27/services/riconoscimento.py) |
| Riproducibilità degli esperimenti | [Servizio](../gioco27/services/esperimento.py) e [chiusura J](archive/compartments/J_EXPERIMENTS_REPRODUCIBILITY_CLOSED.md) |

## Struttura della documentazione

| Cartella | Contenuto |
|---|---|
| [release/](release/) | Note della versione corrente e roadmap 4.x |
| [decisions/](decisions/) | Decisioni di progetto che descrivono convenzioni e contratti del programma |
| [audits/](audits/) | Audit di riferimento e matrice di copertura usata dai test |
| [archive/](archive/README.md) | Note precedenti, audit conclusi e documenti di chiusura |

Il codice applicativo è in `gioco27/`, i test e le fixture sono in `tests/`
e il benchmark manuale è in [tools/](../tools/benchmark_k.py).

[Pacchetti e pubblicazione](PACCHETTI.md) spiega come si costruiscono, si provano e si
pubblicano i file di una release, quali sistemi sono collaudati e quali licenze contengono.

## Guida e aiuto sul web

Per ogni modifica visibile all'utente, aggiornare insieme l'Aiuto contestuale
e la Guida (How-to) in italiano e inglese. Riutilizzare i testi comuni in
`gioco27/i18n.py`. Verificare le finestre interessate e le quattro pagine
generate con `python -m pytest -q tests/test_help_web.py tests/test_guida_allineata.py tests/test_i18n_guida.py tests/test_ux4_guidance.py`.

`python tools/export_help.py` genera le quattro pagine HTML in
`build/help-web/`. Apri `build/help-web/index.html` per consultarle anche
offline. L’esportazione usa i testi dell’app e conserva l’indice, i
collegamenti agli argomenti e il passaggio fra italiano e inglese.
La Guida pubblica corrisponde sempre all'ultima release: si aggiorna quando se ne pubblica
una nuova, non con le modifiche su `main`.
