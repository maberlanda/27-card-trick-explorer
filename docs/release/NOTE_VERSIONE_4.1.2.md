# 4.1.2 — Vista Gruppo H

Versione interna, successiva al [consolidamento 4.1.1](NOTE_VERSIONE_4.1.1.md).
La [4.1.0](NOTE_VERSIONE_4.1.0.md) resta la versione pubblica.

## Prova guidata

1. Apri **Cicli → Gruppo H**, anche senza una trasformazione corrente.
2. Cerca **#5**. Con le tre trasposizioni disponibili su ciascun livello
   il cammino dall'identità #0 è lungo un passo.
3. Scegli **SDC, CSD**. La stessa trasformazione richiede ora tre passi,
   lungo #0 → #1 → #4 → #5. L'ordine della trasformazione resta 2.
4. Prova un generatore con i pulsanti o con i tasti numerici nel diagramma.
   **Vai a T** ritrova la trasformazione pubblicata se appartiene a H.
   **Apri in Tavola** porta alla riga selezionata dalla scheda principale.

## Diagramma e dati

La disposizione compatta divide i 216 vertici in sei blocchi, uno per M2.
M0 varia per colonna, M1 per riga. **Per distanza** ordina le colonne
secondo il numero minimo di passi dall'identità. Sono visibili il cammino
e i vicini del vertice corrente. **Tutti gli archi** aggiunge le altre linee.
La tabella consente di consultare tutti i vicini senza seguire gli incroci.

| Trasposizioni per livello | Grado | Archi non orientati | Diametro |
|---|---:|---:|---:|
| SDC, CSD, DCS | 9 | 972 | 6 |
| Una delle tre coppie | 6 | 648 | 9 |

Ogni passo applica un generatore a sinistra. Le quattro scelte generano H.
L'export SVG include tutti gli archi, il cammino evidenziato e il generatore
nel titolo di ogni linea. Il CSV riporta le 216 trasformazioni in ordine
di Tavola. Le colonne `g_N` indicano la destinazione sotto il generatore #N.
Conservare il manifesto accanto al CSV per controllarne il digest.

## Finestra espansa

In Posizioni, Fibre e Gruppo H, **Espandi** apre una finestra ridimensionabile.
**F11** alterna schermo intero e finestra normale. **Adatta** centra il disegno
e regola lo zoom al ridimensionamento. Con **+**, **−** o **Ctrl + rotellina**
si passa allo zoom manuale. Per avere più spazio si può nascondere il dettaglio.
**Esc** torna alla scheda con il vertice selezionato.

La [roadmap](ROADMAP_4.x.md) prosegue con le classi laterali di H in Γ.
