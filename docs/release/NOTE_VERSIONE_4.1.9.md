# 4.1.9 — Consolidamento della serie 4.1

[Release 4.1.9 e pacchetti](https://github.com/maberlanda/27-card-trick-explorer/releases/tag/v4.1.9) · [Verifiche Linux e Windows](https://github.com/maberlanda/27-card-trick-explorer/actions/runs/52879118436) · [English](#english)

Nessuna novità matematica: i risultati sono quelli della 4.1.8.

## Sessioni

- Una sessione che supera 5 MiB non sostituisce più il file precedente. Prima veniva
  salvata, ma poi il programma rifiutava di riaprirla. Ora puoi creare una **copia
  senza cronologia**, che conserva lo stato corrente e le annotazioni.
- I documenti fra 5 e 32 MiB scritti dalle versioni precedenti si aprono dopo una
  conferma, senza modificare l'originale. Dalla riga di comando serve `--recover`.
- Finestra e riga di comando spiegano allo stesso modo perché un documento è rifiutato:
  struttura, coerenza, formato, limite o file. Un guasto del programma non viene più
  attribuito al documento.
- La cronologia viene controllata per intero, comprese le azioni annullate.
- Il mazzo iniziale scelto in una successione si conserva e si vede sempre.
- **Pulisci** nell'Explorer resta registrato, e Annulla riporta l'espressione.
- Nella **Nota**, Ctrl+Z annulla la battitura e non l'esperimento.
- Un'espressione ha al massimo 4.096 caratteri. Oltre, viene rifiutata prima del calcolo.

## Pratica

- In **Valutazione** ogni fase chiede dove va il mazzetto con la carta e con quale
  impilamento si mescola. In **Conseguenze reali** chiede la colonna, l'impilamento e la
  raccolta. Nessuna risposta è già selezionata o suggerita.
- La prova è superata solo senza errori. Il riepilogo distingue il punteggio dal
  risultato del gioco. Il giudizio «Discreto» richiede almeno 50 punti.
- A 1280×720 domanda, risposte e conferma sono visibili insieme.

## Finestra

- Testi, celle evidenziate, punti fissi e cicli hanno un contrasto più alto. Le posizioni
  cambiate e la carta scelta hanno anche un segno, oltre al colore.
- Le caselle usano la spunta. Ogni riga dei filtri dice quanti valori sono inclusi.
- La scheda «Classi di Γ» si chiama ora **Classi laterali di H in Γ**.
- Nel **Riconoscimento** un dato non valido svuota i risultati precedenti.
- In **Gruppo H** la conferma dell'esportazione resta visibile.

## Esportazione

- Il PDF matriciale ha un limite proprio di 19.230 pagine. Oltre 500 pagine il programma
  mostra prima la dimensione del file e la memoria stimate.

## Riga di comando

- L'uscita rediretta è in UTF-8 su tutti i sistemi: accenti e lettere greche non
  interrompono più il comando.
- Il nuovo codice 8 indica un guasto interno. `avvia.bat` seguito da un comando ne
  restituisce il codice. L'elenco è nel [README](../../README.md#riga-di-comando).

## Installazione e pacchetti

- `avvia.bat` controlla le librerie prima di partire. Se una indispensabile manca o è
  troppo vecchia propone di installarla, e lo fa solo con il tuo consenso.
- Il pacchetto per Windows usa Python 3.12.16. Contiene le licenze e l'inventario di
  tutti i componenti, e le proprietà di `Gioco27.exe` riportano versione e autore.
- Ogni release ha un file con le impronte SHA-256 dei pacchetti.
- Il pacchetto è provato su Windows 11 a 64 bit. Windows 10 dovrebbe funzionare, ma non è
  stato collaudato. [Pacchetti e pubblicazione](../PACCHETTI.md) elenca i sistemi provati.
- La Guida sul web corrisponde ora all'ultima versione pubblicata.

[Guida e Aiuto in italiano e inglese](https://maberlanda.github.io/27-card-trick-explorer/) ·
[Versione precedente](NOTE_VERSIONE_4.1.8.md)

---

# English

**4.1.9 — Consolidation of the 4.1 series.**

[Release 4.1.9 and downloads](https://github.com/maberlanda/27-card-trick-explorer/releases/tag/v4.1.9) · [Linux and Windows checks](https://github.com/maberlanda/27-card-trick-explorer/actions/runs/52879118436) · [English README](../../README_EN.md)

No mathematical changes: results are the same as in 4.1.8.

## Sessions

- A session larger than 5 MiB no longer replaces the previous file. It used to be saved,
  but the program then refused to reopen it. You can now create a **copy without
  history**, which keeps the current state and the notes.
- Documents between 5 and 32 MiB written by earlier versions open after a confirmation,
  leaving the original unchanged. On the command line use `--recover`.
- The window and the command line give the same explanation when a document is rejected:
  structure, consistency, format, limit or file. A fault in the program is no longer
  blamed on the document.
- The whole history is checked, including undone actions.
- The initial deck chosen in a sequence is kept and always shown.
- **Clear** in the Explorer is recorded, and Undo brings the expression back.
- In the **Note**, Ctrl+Z undoes typing, not the experiment.
- An expression has at most 4,096 characters. Longer ones are rejected before calculation.

## Practice

- In **Evaluation**, each phase asks where the pile with the card goes and which stacking
  the shuffle uses. In **Real consequences**, it asks for the column, the stacking and the
  pickup. No answer is preselected or hinted at.
- You pass only with no mistakes. The summary separates the score from the outcome of the
  trick. The grade “Fair” requires at least 50 points.
- At 1280×720 the question, the answers and the confirmation are visible together.

## Window

- Text, highlighted cells, fixed points and cycles have higher contrast. Changed positions
  and the chosen card also carry a mark, not only a colour.
- Checkboxes use a tick. Each filter row says how many values are included.
- The “Γ cosets” tab is now called **Cosets of H in Γ**.
- In **Recognition**, invalid input clears the previous results.
- In **Group H**, the export confirmation stays visible.

## Export

- The matrix PDF has its own limit of 19,230 pages. Above 500 pages the program first
  shows the estimated file size and memory.

## Command line

- Redirected output is UTF-8 on every system: accents and Greek letters no longer stop the
  command.
- The new code 8 marks an internal fault. `avvia.bat` followed by a command returns that
  command's code. The [README](../../README_EN.md#command-line) lists the codes.

## Installation and packages

- `avvia.bat` checks the libraries before starting. If a required one is missing or too
  old, it offers to install it, and does so only with your consent.
- The Windows package uses Python 3.12.16. It contains the licences and an inventory of all
  components, and the properties of `Gioco27.exe` show version and author.
- Each release has a file with the SHA-256 checksums of the packages.
- The package is tested on 64-bit Windows 11. Windows 10 should work but has not been
  tested.
- The web Guide now matches the latest published version.

[Guide and Help in Italian and English](https://maberlanda.github.io/27-card-trick-explorer/) ·
[Previous version (in Italian)](NOTE_VERSIONE_4.1.8.md)
