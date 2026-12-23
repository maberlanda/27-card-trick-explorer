# 4.1.8 — Correzioni di affidabilità

[Versione pubblicata e pacchetti 4.1.8](https://github.com/maberlanda/27-card-trick-explorer/releases/tag/v4.1.8) · [Verifiche Linux e Windows](https://github.com/maberlanda/27-card-trick-explorer/actions/runs/51445232386)

Nessuna novità matematica: i risultati sono quelli della 4.1.7.

## Errori ed esportazione

- Un errore imprevisto in un comando ora viene scritto nel log e segnalato con
  un avviso. Prima, nell'eseguibile Windows, non lasciava traccia.
- **Esporta per libretto** usa sempre `T` nei nomi dei file e nelle formule.
  L'espressione dell'Explorer compare come commento nei file LaTeX e come riga
  nel riepilogo di testo. Prima un'espressione lunga interrompeva l'esportazione
  e i simboli `⊗` e `∘` finivano dentro le formule.

- Il libretto LaTeX elenca al massimo 200 decomposizioni. La riga che
  indica le omissioni ora ha le graffe bilanciate anche per l’identità
  (46.656 decomposizioni). Carica amsmath, booktabs e longtable.
  Per i cicli lunghi e le tabelle larghe verifica i margini.

## Decomposizioni

- La cache su disco è stata eliminata: rileggerla richiedeva più tempo del
  calcolo e bloccava la finestra per circa un secondo. All'avvio vengono rimossi
  solo i file ordinari in `cache/` con prefisso `dec_`, 16 cifre esadecimali
  minuscole ed estensione `.json` o `.pkl`. Un file come `dec_appunti.json` resta intatto.
- Durante l'uso della finestra la raccolta automatica dei riferimenti ciclici
  è affidata al ciclo degli eventi di Tk.

## Finestra, sessioni e impostazioni

- La posizione della finestra è ricordata anche con coordinate negative
  (monitor a sinistra) e da massimizzata. Su Windows si usano le aree di lavoro dei monitor
  rilevati. Con scale DPI diverse verificare posizione e dimensioni.
- Apri ripristina la sottoscheda dell'Explorer e la T mostrata in Cicli.
  Per Anteprima contano i fattori dell'ultimo calcolo. Nuova sessione
  azzera anche Presentazione e l'esportazione di Anteprima.
- Per i vecchi file si usa la cronologia quando disponibile. Con più strumenti
  l'origine può restare incerta. I file semplici restano nello schema 1.
  Lo schema 2 memorizza la fonte esplicita, i fattori calcolati di Anteprima
  o l’assenza di T. La 4.1.7 risponde UNSUPPORTED_SCHEMA. La 4.1.8 verifica
  entrambi i formati con i digest originali.
- Se Explorer segnala un errore, il testo e la diagnosi restano consultabili.
  Una T di Explorer viene rimossa, una T di altra provenienza resta disponibile.
- Nuova e Apri conservano Analisi e Distribuzione. La riproduzione di
  Mescolamento si arresta. Prima di procedere puoi annullare per copiare una
  formula non registrata o esportare un’Anteprima che non alimenta Cicli.
- In Pratica la descrizione dell’impilamento passa sotto la scelta per ridurre
  la larghezza minima anche in Spettatore.
- Il numero di processi può accelerare gli export CSV e PDF grandi.
  La ricerca delle decomposizioni resta sequenziale.
- Nuova dimensione degli aiuti **Massima (300%)**. Salvare le impostazioni non
  cambia più le scelte che non hai toccato.

## Riga di comando

- `--lang=en` è accettato come `--lang en`.
- `property --all` con ID, `--domain` o `--out`, e `sequence` con `--proc` e
  `--random` insieme o senza nessuno dei due, terminano con codice 2 e una
  spiegazione. Prima parte della richiesta veniva ignorata in silenzio.
- Un comando sconosciuto dà un errore d'uso invece di aprire la finestra.

[Guida e Aiuto in italiano e inglese](https://maberlanda.github.io/27-card-trick-explorer/) ·
[Versione precedente](NOTE_VERSIONE_4.1.7.md)
