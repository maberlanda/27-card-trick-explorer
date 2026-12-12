# 4.1.3 — Le tre classi laterali di H in Γ

Tappa interna dopo la [Vista Gruppo H](NOTE_VERSIONE_4.1.2.md).
La [4.1.0](NOTE_VERSIONE_4.1.0.md) rimane la versione pubblica.
La scheda **Guida** è sempre l’ultima a destra, a tutti e quattro i livelli.

## Un primo esperimento senza prerequisiti

Da **Inizia qui** apri **Prima prova · Pensa a una carta**. Scegli una
carta mentalmente e indica la sua colonna per tre volte. Dopo ogni
risposta puoi osservare le carte ancora possibili prima della raccolta.
**Indietro** permette di correggere la scelta. La prova è indipendente
dalla partita in corso e usa le regole della modalità Spettatore.

## Leggere i grafi

In Posizioni, Fibre, Gruppo H e Classi di Γ, apri **Come si legge** o
premi **F1** nel diagramma. Passa con il mouse su un elemento per leggerne
il significato senza cambiare selezione.

In **Cicli → Fibre → Tabellone delle fibre** scegli 1 nella riga n₂.
Le posizioni da 9 a 17 condividono la prima cifra ternaria. Scegli poi
1 nella riga n₀ e osserva le posizioni 1, 4, 7, …, 25. Segui una carta
nelle due griglie e confronta le cifre prima e dopo. Per verificare la
separabilità, controlla se ciascuna delle nove fibre mantiene il livello.
Il tabellone si apre anche dal **Criterio delle somme** nel verso selezionato.

Nella scheda **Come si legge**, la tabella confronta per ciascuna carta
la posizione decimale e le tre cifre ternarie prima e dopo T. Per esempio,
in F(0,1) la cifra delle unità è sempre 1. Seleziona MSC e cerca quella
cifra nelle destinazioni. La ritrovi a sinistra, nella colonna di peso 9.

Gli esempi in italiano e inglese spiegano anche come leggere un ciclo,
calcolare l’ordine, distinguere composizione e prodotto di Kronecker
e ricavare le dimensioni di H e Γ. Aiuto e Guida condividono questi
esempi con le rispettive pagine web.

## Dalla formula alle nove posizioni

Apri **Cicli → Fibre → Calcola F(i,t)** anche senza aver calcolato T.
Il polinomio P(x) = n₂x² + n₁x + n₀, valutato in 3, dà la posizione.
In F(1,2) la cifra centrale è 2. La posizione è quindi 9a + 6 + b.
Scegli la riga a = 1 e confronta i risultati 15, 16 e 17. Quando T
è disponibile, la selezione segue quella del diagramma e del tabellone.

**Prova tu** propone sette esperimenti su molteplicità, composizione,
matrici, separabilità, tavola di Cayley, coniugazione e istogrammi.
Una risposta errata dà un indizio. **Mostra la soluzione** spiega il calcolo.
Gli esempi sono indipendenti dai dati di lavoro.

## Prova guidata

Apri **Cicli → Classi di Γ**. Seleziona H e cerca il fattore **#5**.
Premi **T ∘ MSC** tre volte, oppure usa Invio nel diagramma.

| Indice Γ | Classe | Fattore h | r | Trasformazione |
|---|---|---|---|---|
| 5 | H | #5 | 0 | completa |
| 221 | H ∘ MSC | #5 | 1 | intermedia |
| 437 | H ∘ MSC² | #5 | 2 | intermedia |

Il terzo passo riporta a Γ[5]. La composizione a destra mantiene h nella
forma T = h ∘ MSCʳ. Ciascun pannello contiene i 216 fattori della Tavola.
L'indice del Laboratorio è 216r + numero di Tavola. Il bordo più spesso
indica la selezione fra le tre caselle evidenziate.

**Apri h in Gruppo H** seleziona il fattore nel grafo di Cayley.
**Vai a T** ritrova la trasformazione corrente se appartiene a Γ.
La navigazione lascia invariata la trasformazione corrente.

**Espandi** apre una finestra centrata con zoom e F11. Esc riporta la selezione
alla scheda. L'SVG contiene i tre pannelli e i dati dei vertici. Il CSV
comprende tutte le 648 trasformazioni e l'indice di destinazione per T ∘ MSC.
Il manifesto contiene l'impronta SHA-256 del CSV.

La [roadmap](ROADMAP_4.x.md) prosegue con il grafo dei prefissi.
L'aggiunta di uno stadio è un'operazione distinta dalla composizione a destra
usata qui per confrontare le classi.
