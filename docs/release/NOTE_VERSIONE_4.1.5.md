# 4.1.5 — Leggibilità su schermi piccoli

Correzioni successive alla [4.1.4](NOTE_VERSIONE_4.1.4.md).

[Scarica lo ZIP per Windows x64](https://github.com/maberlanda/27-card-trick-explorer/releases/download/v4.1.5/27-card-trick-explorer-4.1.5.zip),
estrailo interamente e avvia `Gioco27/Gioco27.exe`. Python è incluso.

## Simulatore

In Pratica, con le conseguenze reali attive, le tre scelte di errore
fisico sono disposte una per riga. Si leggono nello stesso ordine in cui
le raggiungi con Tab. Con i font usati su Linux la riga precedente
allargava anche la scheda Spettatore, che condivide lo stesso contenitore.

## Explorer

La scheda Matrice usa margini più stretti per mostrare T e la sua inversa
a 1280×720. Le griglie 27×27, i fattori 3×3 e la larghezza minima del testo
rimangono invariati.

## Guida

La ricerca usa il testo Unicode della Guida per evitare un arresto di Tk su
Linux. Continua dal risultato precedente e riparte dall’inizio dopo l’ultimo.

## Verifica

Le prove di accessibilità controllano la navigazione a 1280×720, 1366×768
e 1920×1080. Il controllo di Pratica verifica anche che le tre scelte
abbiano spazio per il testo completo e siano allineate verticalmente.

[GitHub Actions](https://github.com/maberlanda/27-card-trick-explorer/actions/runs/49081058782) ha superato i 12 controlli sul codice della 4.1.5, incluse le suite Linux con Python da 3.10 a 3.14 e la compilazione Windows.
