# Gioco delle 27 carte

**Italiano** · [English](README_EN.md) · [Guida e Aiuto](https://maberlanda.github.io/27-card-trick-explorer/)

[Scarica la versione 4.1.9 per Windows x64](https://github.com/maberlanda/27-card-trick-explorer/releases/download/v4.1.9/27-card-trick-explorer-4.1.9.zip) ·
[Release e pacchetti Python](https://github.com/maberlanda/27-card-trick-explorer/releases/tag/v4.1.9) ·
[Note della versione](docs/release/NOTE_VERSIONE_4.1.9.md) ·
[Impronte SHA-256](https://github.com/maberlanda/27-card-trick-explorer/releases/download/v4.1.9/SHA256SUMS.txt)

Estrai tutto lo ZIP e avvia `Gioco27/Gioco27.exe`. Python è incluso.
Per cambiare lingua apri **⚙ Impostazioni → Lingua**, scegli **English**,
premi **Salva** e riavvia il programma.

**[Dalla 4.1.9](docs/release/NOTE_VERSIONE_4.1.9.md)** — Una sessione troppo
grande non sostituisce più il file precedente, e quelle già scritte si recuperano.
La Pratica chiede i gesti senza suggerire la risposta. I testi sono più leggibili e
`avvia.bat` propone di installare le librerie mancanti. Il pacchetto per Windows
contiene le licenze e l'inventario dei componenti.

**[Dalla 4.1.8](docs/release/NOTE_VERSIONE_4.1.8.md)** — Gli errori imprevisti
lasciano una traccia nel log, l'esportazione per il libretto usa nomi e formule
corretti, le sessioni ripristinano la trasformazione corrente e la sottoscheda
dell'Explorer. La verifica delle decomposizioni avviene in background.

**Dalla 4.1.7** — In **Cicli → Fibre → Matrici** premi **Inizia con #91**.
Segui la carta 11 fino al posto 7 e osserva la cifra centrale delle altre otto carte.
In sette passi ricostruisci il tabellone e confronti conteggi e somme.
La [dispensa illustrata con la disposizione 175](https://github.com/maberlanda/27-card-trick-explorer/blob/v4.1.9/docs/matematica/tabellone-fibre-kronecker.pdf)
sviluppa un secondo esempio.

Programma didattico e di ricerca sul trucco delle 27 carte: simula il gioco
fisico carta per carta, ne descrive la matematica (base 3, prodotti di
Kronecker, il mescolamento MSC) e permette di verificarla, esplorarla e
riprodurla. Interfaccia grafica in italiano e inglese, con una **Guida
integrata** organizzata come percorso (scheda «Inizia qui»).

> Apri **Inizia qui → Prima prova · Pensa a una carta**.
> Scegli una carta a mente. Quante possibilità restano dopo ogni risposta?
> Puoi provare senza preparare un mazzo o impostare una trasformazione.
>
> Dal livello **Intermedio**, apri **Cicli → Prefissi**. Segui la carta 1
> dopo ogni raccolta e prova a prevedere il posto successivo. Cambia la
> seconda mossa e confronta i quattro mazzi. Che cosa resta uguale?
> Con **Prova tu** puoi controllare la tua previsione sulla seconda raccolta.
> Per studiare scelte indipendenti di P e J, calcola in **Anteprima** e passa
> a **Modello generale → Usa stadi**. **Confronto** affianca il risultato
> di ogni tappa a quello di un gioco equivalente senza rovesciamenti.
> In **Riepilogo filtri** puoi esplorare fino a 5.159.780.352 combinazioni
> per numero oppure scegliere una delle T ottenute e aprire il primo esempio.
>
> Apri **Cicli → Classi laterali di H in Γ** per confrontare
> le tre classi da 216 trasformazioni. **Gruppo H** mostra il grafo di Cayley
> del sottogruppo. **Espandi** offre lo schermo intero con **F11**.
> In un diagramma premi **F1** per leggere i simboli e provare un esempio.
> In **Cicli → Fibre → Tabellone delle fibre** scegli una cifra e segui le
> nove carte prima e dopo la trasformazione.
> In **Calcola F(i,t)** scegli la cifra da fissare e il suo valore. Premi
> una delle nove caselle per vedere come si ricava la posizione.
> Nelle schede avanzate **Prova tu** propone esercizi con un suggerimento
> e una soluzione spiegata.

**Documentazione web** · [Guida](https://maberlanda.github.io/27-card-trick-explorer/it/howto.html)
· [Aiuto](https://maberlanda.github.io/27-card-trick-explorer/it/help.html)
· [How-to](https://maberlanda.github.io/27-card-trick-explorer/en/howto.html)
· [Help](https://maberlanda.github.io/27-card-trick-explorer/en/help.html)

## Nomenclatura

* **H** — le 216 trasformazioni separabili (la Tavola 216; il libro la chiama
  Gaia, H ≅ S₃³).
* **Γ** — il gruppo esteso di 648 elementi, Γ = ⟨H, MSC⟩ = H ⊔ H∘MSC ⊔ H∘MSC²:
  le trasformazioni complete e intermedie.
* **S₂₇** — il gruppo ambiente di tutte le permutazioni delle 27 posizioni.
* **1 728** sono le *Procedure* di gioco (6³ mescolamenti × 2³ rovesciamenti),
  non 1 728 trasformazioni distinte: più procedure realizzano la stessa riga
  della Tavola (DP11, § sotto).
* Nel codice: `kronecker.appartiene_a_H` (216) e `kronecker.appartiene_a_Gamma`
  (648); `appartiene_a_G` resta come alias legacy di `appartiene_a_H`. Fino
  alla RC2 `appartiene_a_H` indicava Γ.
* Fasi e stadi: l'interfaccia numera le fasi 1–3, il modello matematico gli
  stadi h = 0, 1, 2 (fase k ↔ h = k − 1). Le posizioni sono 0–26; solo la
  verifica del protocollo numera le carte 1–27.
* I numeri dei risultati del libro citati dal programma stanno in un solo
  punto, `gioco27/riferimenti.py`.

## Funzionalità principali

* **Quattro livelli** — Base, Intermedio, Avanzato, Laboratorio: ogni livello
  mostra anche tutto ciò che mostrano i precedenti; cambiare livello non
  cambia i calcoli.
* **Simulatore e Pratica** — il trucco passo per passo, la vista esecutore a
  schermo intero, la pratica dei gesti del mago con punteggio, quella con
  conseguenze reali, errori fisici e recupero, lo spettatore con la carta
  ignota.
* **Tavola 216 e tabellone ternario** — righe, cifre, flussi delle carte,
  procedure equivalenti.
* **Explorer** — espressioni simboliche, forma canonica, decomposizioni,
  riconoscimento di una permutazione, laboratorio di proprietà con dominio
  dichiarato (H, Γ, S₂₇).
* **Esperimenti (🗂 Sessione)** — il JSON conserva gli input di Explorer,
  Simulatore e Pratica, Tavola, Riconoscimento, Laboratorio e Successione,
  le annotazioni e la cronologia con annulla/ripristina. Apri **ricalcola**
  i risultati e accetta solo file VERIFIED. Nuova e Apri conservano Analisi
  e Distribuzione, indipendenti dal file. Copia le formule di Mescolamento
  non registrate. Esporta Anteprima se la T corrente viene da un’altra vista.
  Una formula errata conserva la diagnosi e invalida solo la T di Explorer.
  Con lo schema 1 la fonte si deduce dalla cronologia, talvolta ambigua.
  Lo schema 2 memorizza la fonte esplicita, i fattori calcolati di Anteprima
  o l’assenza di T. Richiede almeno la 4.1.8 (la 4.1.7 indica UNSUPPORTED_SCHEMA).
  Un file occupa al massimo **5 MiB**. Una sessione più grande non sostituisce
  il file precedente: puoi crearne una copia senza cronologia, che conserva lo
  stato corrente e le annotazioni. Un documento più grande scritto da una
  versione precedente si apre dopo una conferma, fino a **32 MiB**, senza
  modificare l’originale. Un’espressione ha al massimo 4 096 caratteri.
* **Riga di comando** — `validate`, `replay`, `recognize`, `property`,
  `sequence`, `export`, `compare`, `selftest`, senza interfaccia grafica.
  `--recover` legge i documenti oltre 5 MiB. L’uscita 8 (`INTERNAL_ERROR`)
  indica un guasto del programma, non un file danneggiato (3, `CORRUPT`).
* **Export** — CSV, PDF matriciale, PDF dettagliato delle configurazioni, Excel, LaTeX, SVG,
  HTML (protocollo), TXT, JSON.

Il menu Genera offre **PDF matriciale** (tre stadi affiancati, matrici, riepilogo di T, assi, mappa e cicli) e **PDF dettagliato delle configurazioni** (carte e matrici). In inglese: **Matrix PDF** e **Detailed configuration PDF**. Entrambi usano D# a base 0 nell’insieme filtrato ordinato come l’elenco delle disposizioni; il progressivo è a base 1. Solo nel gioco classico compaiono gli alias P[...] e R[m] core. L’ordine di T è il mcm delle lunghezze dei cicli.

## Requisiti

Il pacchetto per Windows contiene già Python e tutte le librerie: non serve altro.
È provato su Windows 11 a 64 bit. Per eseguire i sorgenti servono:

* **Python 3.10 o superiore**. La suite corre su Ubuntu con le versioni 3.10–3.14;
  su Windows con la 3.12, la stessa del pacchetto.
* **numpy** — l'unica dipendenza obbligatoria.
* **tkinter / Tk** per l'interfaccia grafica: fa parte di Python
  (python.org, opzione «tcl/tk») o del sistema (Linux:
  `sudo apt install python3-tk`); non si installa con pip. Senza Tk funziona
  la riga di comando.
* Facoltative, solo per gli export: `reportlab` (PDF), `openpyxl` (Excel),
  `pypdf` e `pikepdf` (unione e deduplica dei PDF). Senza, il programma parte
  e l'export interessato dice quale libreria manca.

Windows 10, macOS e altre distribuzioni Linux dovrebbero funzionare, ma non sono
stati collaudati.

Verifica dell'ambiente:

    python controlla_requisiti.py          # uso
    python controlla_requisiti.py --dev    # anche test e build

## Installazione

Dalla cartella del programma (installazione desktop completa):

    pip install -r requirements.txt

oppure come pacchetto:

    pip install .              # solo numpy
    pip install ".[export]"    # con gli export

Politica: `pyproject.toml` è la fonte delle dipendenze; `requirements.txt`
installa runtime + export, `requirements-dev.txt` aggiunge test e build.
`requirements-pacchetto.txt` serve solo a costruire la distribuzione, con versioni
esatte e impronte.

## Avvio

    python gioco27.py          # GUI (oppure: python -m gioco27)
    avvia.bat                  # Windows, doppio clic (usa «py -3», poi «python»)
    gioco27                    # GUI, dopo pip install
    gioco27-cli --help         # riga di comando, dopo pip install
    python -m gioco27 --help   # riga di comando dal sorgente
    python -m gioco27 --version

Prima di avviare il programma, `avvia.bat` controlla senza rete le librerie e le
versioni richieste da `requirements.txt`. Se una indispensabile manca o è troppo
vecchia, chiede se installarle nello stesso Python; senza consenso non installa
nulla. Le facoltative sono soltanto segnalate.

## Riga di comando

I comandi non aprono finestre. Con `--json` l'uscita è adatta a un altro programma;
senza, è un testo in italiano o in inglese (`--lang en`). Il risultato si legge dal
codice di uscita:

| Codice | Significato |
|---|---|
| 0 | Riuscito; per un documento, verificato |
| 1 | Il controllo di integrità ha trovato un errore |
| 2 | Comando scritto in modo errato |
| 3 | Dati o documento non validi |
| 4 | Documento leggibile, ma diverso dal ricalcolo |
| 5 | Convenzioni matematiche diverse |
| 6 | Versione del formato non supportata |
| 7 | File non scrivibile |
| 8 | Guasto interno del programma, descritto nel log |

`avvia.bat` seguito da un comando restituisce lo stesso codice.

L'uscita rediretta è in UTF-8 senza BOM su tutti i sistemi; la variabile
`PYTHONIOENCODING`, se impostata, ha la precedenza. In una console si usa la codifica
della console. Un carattere che la codifica scelta non possiede appare come sequenza
`\u….` e non cambia il codice di uscita.

Windows PowerShell 5.1 rilegge e riscrive ciò che si redirige con `>`: per conservare
gli accenti e le lettere greche eseguire prima
`[Console]::OutputEncoding = [Text.Encoding]::UTF8`, oppure usare il Prompt dei comandi.

`Gioco27.exe` accetta gli stessi comandi ma non ha una console: l'uscita si vede solo
se rediretta.

## Verifica di integrità

    python -m gioco27 --selftest       # anche: gioco27-cli selftest --json

Confronta la simulazione fisica carta per carta con il modello matriciale
(1 728 Procedure), le ancore della tavola del libro (#100, #82), le
statistiche della Tavola date dal libro (App. B.9, § 7.1.5–7.1.6), la
ricostruzione dagli Assi e la soluzione del trucco per tutte le 729 coppie
carta/posizione. Disponibile anche dalla GUI con «Diagnostica programma».
I controlli non dipendono da `assert` (funzionano anche con `python -O`).

## Fonti matematiche esterne

La struttura matematica è sviluppata nell'articolo **27-Card Tensor
Structure** (https://github.com/maberlanda/27-card-tensor-structure) e nel
libro di riferimento. I due PDF (`LIBRO_MAIN.pdf`, `Articolo.pdf`) sono
**fonti esterne** (DP12): non sono versionati nel repository, non entrano in
sdist, wheel o eseguibile, e il programma non ne ha bisogno per funzionare. Se
sono presenti nella cartella del programma, un esperimento può registrarne
l'impronta SHA-256 come provenienza.

Il programma distingue due fonti. «App. D» è l'articolo come incorporato nel
libro (numerazione corrente, identica alla versione attuale dell'articolo).
«Articolo», dove è citato con numeri diversi (per esempio l'osservazione sulla
sola compatibilità delle somme), indica la versione originale del 10 settembre
2026 (sorgente `8a2e41a` del repository dell'articolo; non pubblicata
formalmente, nessun DOI). Numeri ed equivalenze stanno in
`gioco27/riferimenti.py`.

## Decisioni di prodotto della 4.0

* **DP11** — La Tavola è di **216 trasformazioni**. Le 1 728 Procedure
  (mescolamenti × rovesciamenti) sono Procedure, non trasformazioni distinte:
  nella 4.0 non esiste una «Tavola 1 728».
* **DP12** — I PDF delle fonti restano esterni e non tracciati (vedi sopra).

## Costruire dal sorgente

    pip install -r requirements-dev.txt    # test + build
    python -m pytest --capture=sys         # suite (le prove GUI richiedono un display)
    python -m build                        # sdist e wheel in dist/
    pyinstaller gioco27.spec               # eseguibile: dist/Gioco27/

La ricetta PyInstaller `gioco27.spec` è versionata; include i font DejaVu con
la loro licenza e la licenza del programma, mai i PDF delle fonti. Una build
per Windows va prodotta su Windows.

I file che si pubblicano si costruiscono e si provano con `tools/pacchetto.py`,
che fissa le versioni, raccoglie le licenze di tutti i componenti e calcola le
impronte: vedi [Pacchetti e pubblicazione](docs/PACCHETTI.md).

Il collaudo dell'eseguibile apre la finestra, esporta PDF ed Excel, usa più
processi, salva e riapre una sessione. Richiede un desktop disponibile e le
dipendenze di export.

    .\dist\Gioco27\Gioco27.exe --smoke-gui

## Limiti degli export

Con i filtri su «*» le combinazioni sono 1 728³ = 5 159 780 352: gli export
rifiutano subito i lavori oltre il proprio limite, spiegando come restringere
i filtri: 20 milioni di righe per il CSV, 19.230 pagine per il PDF matriciale
(circa 1 GB di memoria e 131 MB su disco) e 200.000 combinazioni per il PDF
dettagliato. Prima di creare un PDF matriciale di oltre 500 pagine il programma
mostra la dimensione stimata e la memoria necessaria. CSV e PDF standard/esteso
generano le combinazioni a flusso; il parallelismo limita i blocchi in volo.
Il PDF dettagliato mantiene invece combinazioni e annotazioni globali per
l'ordinamento e l'elenco delle trasposte. Le strutture interne delle librerie
PDF possono crescere con il numero di pagine: la memoria complessiva non è
costante rispetto alla dimensione dell'export.

La cancellazione è **cooperativa**, nei punti di controllo della generazione,
dell'attesa dei risultati e prima della pubblicazione del file. Non garantisce
un tempo massimo di risposta: un blocco già in esecuzione può terminare prima
dell'arresto. Se la cancellazione è rilevata prima della pubblicazione, la
destinazione precedente resta intatta e il temporaneo viene rimosso.

## Log e dati

Configurazione e log sono in `~/.gioco27/` (`config.json`, `gioco27.log`).
Dalla 4.1.8 il programma elimina all'avvio i file della vecchia cache in
`~/.gioco27/cache/` con prefisso `dec_`, 16 cifre esadecimali minuscole
ed estensione `.json` o `.pkl`.

## Limiti noti

* Alcuni identificatori interni conservano il nome storico G per il gruppo di
  216 (l'alias `appartiene_a_G`) o il nome tecnico `classe_estesa` per Γ
  (anche come chiave JSON degli esperimenti, per compatibilità); i testi per
  l'utente e gli export usano H e Γ.
* L'eseguibile Windows è distribuito con la relativa GitHub Release. Non è firmato:
  al primo avvio Windows può mostrare un avviso.

## Visualizzazioni strutturali

La 4.1.0 introduce un modello grafico comune e due viste. Dopo aver calcolato
una trasformazione in Anteprima o Explorer, apri **Cicli → Posizioni** per il diagramma delle
orbite oppure **Cicli → Fibre** per il trasporto tra fibre, le somme e la
ricostruzione dei fattori locali. Entrambe offrono una versione testuale e
l'export SVG. Nella scheda Cicli puoi anche esplorare il grafo di Cayley di H,
le classi laterali di H in Γ e i prefissi in tre modalità. [Roadmap 4.x](docs/release/ROADMAP_4.x.md)

## Documentazione

La Guida completa è integrata nel programma. La documentazione di progetto
(audit, decisioni, chiusure dei compartimenti, note di versione) è in
`docs/` — vedi [l’indice](docs/README.md) e le
[note della versione 4.1.9](docs/release/NOTE_VERSIONE_4.1.9.md). Autore e assistenza al progetto sono
indicati in `CONTRIBUTORS.md`.

## Licenza

Copyright © 2026 Maurizio Berlanda.

Il software è distribuito sotto GNU General Public License v3.0 (SPDX
`GPL-3.0-only`, file `LICENSE`). I font DejaVu inclusi in `gioco27/assets/`
hanno una licenza propria, riportata in `gioco27/assets/LICENSE-DejaVu.txt`.
Il pacchetto per Windows incorpora anche Python e altri componenti: le loro
licenze sono nella cartella `LICENZE/` dello ZIP, con versioni e sorgenti.
