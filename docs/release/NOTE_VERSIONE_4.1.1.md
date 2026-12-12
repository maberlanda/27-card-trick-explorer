# 4.1.1 — consolidamento interno

La [4.1.0](NOTE_VERSIONE_4.1.0.md) rimane la versione pubblica.
Questa tappa è registrata con un commit, senza tag né distribuzione.

## Salvataggi ed export

- Prima di sostituire un esperimento, il programma sincronizza su disco
  il contenuto del file temporaneo. Il formato degli esperimenti resta invariato.
- GUI e CLI preparano e sincronizzano CSV e manifesto prima di sostituirli.
  Se la seconda sostituzione fallisce, il programma ripristina i dati del CSV
  precedente o elimina il nuovo CSV se il file prima era assente.
- Se anche il recupero fallisce, controllare il manifesto prima di usare
  il CSV. Il messaggio indica la copia precedente, quando disponibile.
  La CLI mantiene il codice 7 e in JSON restituisce `CSV_ROLLBACK_FAILED`
  e il percorso `backup`. È necessario spazio per una copia del CSV precedente.
- La procedura presuppone un solo autore per destinazione. I due file
  restano distinti. Un arresto improvviso fra le sostituzioni può ancora
  interrompere l'operazione. La sincronizzazione non comprende la directory.

## Laboratorio e controlli

- Aiuto sulle esportazioni e Guida alla Sessione condividono le istruzioni
  di recupero in italiano e inglese. Il test delle pagine web verifica
  che l'esempio del manifesto appaia in tutte e quattro le pagine.

- Verificata la conversione in entrambi i versi fra numeri di tavola e
  indici del core per tutti i 216 elementi di H e i rispettivi vicini.
  L'ordinamento dei dati esistenti rimane invariato.
- Un solo algoritmo costruisce le tabelle di Cayley del core. Ogni grafo
  immutabile del Laboratorio riutilizza adiacenza e diametro già calcolati.
- Prima di pubblicare le pagine web, il workflow verifica indice, lingue,
  ancore e collegamenti interni. I controlli delle dipendenze includono
  anche gli strumenti locali.
- La wheel elenca esplicitamente font e licenza. Il workflow Windows
  controlla le dipendenze e conserva l'inventario dell'ambiente di build
  separatamente dall'eseguibile.
- La matrice Python resta 3.10–3.14. Per il collaudo Windows è stato usato
  Python 3.12.16 con Pillow 13.0.0, pypdf 7.3.1 e setuptools 84.2.1.
  L'ambiente Python 3.10 preesistente resta separato.
  [Pillow 13](https://pypi.org/project/pillow/13.0.0/) richiede Python 3.11
  o successivo. Per costruire il bundle Windows usare Python 3.12 come in CI.
  Al collaudo, l'[API di PyPI](https://docs.pypi.org/api/json/) non riportava
  avvisi per le 26 versioni dei pacchetti dell'ambiente 3.12. Ripetere
  il controllo prima di distribuire una release. La verifica riguarda
  i pacchetti Python, non le librerie native o l'interprete.

## Collaudo locale Windows

- Python 3.12.16 ha superato i 2.616 test della suite completa.
  Dopo l'aggiornamento bilingue sono stati ripetuti i 100 test di Aiuto,
  Guida, Web e pacchetti, tutti superati.
- Su Python 3.10.11, 3.11.18, 3.13.18 e 3.14.11 sono passati 143 test
  mirati per versione su matematica, Laboratorio, persistenza, CLI,
  metadati e pagine web.
- Eseguibile interno verificato con `--version`, `--selftest`, `selftest`
  e `--smoke-gui` (avvio e PDF). Analisi statica superata.

Prossima tappa della [roadmap](ROADMAP_4.x.md) — Vista Gruppo su H.
