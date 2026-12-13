# 4.1.4 — Una procedura, stadio per stadio

Versione pubblica dopo la [4.1.3](NOTE_VERSIONE_4.1.3.md), commit `345dab3`.
Obiettivo della [roadmap §1.5](ROADMAP_4.x.md) è seguire i prefissi di
una procedura di tre stadi. La formalizzazione di S_F resta alla 4.2.

## Segui una carta

Dal livello **Intermedio** apri **Cicli → Prefissi** e premi **Esempio**.
I quattro riquadri mostrano la partenza e il risultato delle tre raccolte.
Il numero sulla carta identifica il suo posto iniziale. Il bordo spesso
indica la tappa selezionata. Usa **Avanti** e **Indietro**, oppure fai clic
nel diagramma e usa le frecce. Con **F1** apri la spiegazione.

1. Segui la carta 1. Con SCD finisce nel mazzetto centrale, al posto 0.
   Un mazzetto di nove carte la precede. Il nuovo posto è 9 × 1 + 0 = 9.
2. Prevedi il terzo indirizzo dopo 001 → 100 → 010. Nella tabella puoi
   verificare il percorso 1 → 9 → 3 → 1 per la carta scelta.
3. Cambia solo lo stadio 2 in CSD. Le prime due immagini rimangono uguali.
   Prova poi **Rovescia**. Il rovesciamento J precede la distribuzione
   dello stadio selezionato e manda il posto p in 26 − p.

Il collegamento **Prova tu** nella barra di Cicli propone una domanda
sulla seconda raccolta, con un indizio e una soluzione spiegata. La stessa
attività è disponibile in italiano e inglese nella Guida e negli aiuti.

## Dalla procedura a Γ

Il cumulativo dopo lo stadio k contiene tutti gli stadi eseguiti fino a k.
Le classi attraversate sono H → H ∘ MSC → H ∘ MSC² → H. Una procedura
completa può dare un mazzo diverso da quello iniziale. **Apri in Γ** porta
alla trasformazione della tappa scelta. Aggiungere uno stadio fisico è
un’operazione distinta dal comando **T ∘ MSC** della vista Classi di Γ.

**Usa T** è disponibile quando la trasformazione corrente appartiene a H.
Carica la procedura equivalente senza rovesciamenti. Le prove locali lasciano
invariata la T dell’Explorer.

**Espandi** apre una vista ridimensionabile. F11 alterna lo schermo intero
ed Esc riporta le scelte nella scheda principale. L’SVG conserva i quattro
mazzi e la carta evidenziata. Il CSV riporta 108 righe, una per ciascuna
carta a ogni tappa, con manifesto SHA-256.

## Tre modalità e filtri

- **Gioco reale** segue le raccolte e i rovesciamenti delle 1.728 procedure.
- **Modello generale** segue i sei fattori di ciascuno stadio. In Anteprima
  imposta solo P₀ del primo stadio su CSD_U, lasciando gli altri fattori
  identità. Premi Calcola, poi in Prefissi scegli Usa stadi. La carta 1 passa
  per 9 dopo MSC e arriva a 10 dopo P. Il fattore P₀ sposta la carta dentro
  il mazzetto. La scelta è già fuori dal preset, anche se è una sola.
- **Confronto** mostra sopra il modello e sotto una procedura equivalente
  senza rovesciamenti. Δ conta le posizioni diverse a ogni tappa. Alla
  fine vale zero. La procedura equivalente può essere esclusa dai filtri.
  L’SVG contiene otto mazzi e il CSV 216 righe.

**Calcola in Anteprima** sostituisce i fattori in Anteprima e pubblica T per le
viste collegate. La sola permutazione non consente di ricostruire gli stadi.
La vista recupera gli stadi espliciti da Anteprima, Simulatore e formule
estese a tre stadi di Explorer. Fuori da H manca un percorso completo di
tre stadi. Cicli, Posizioni e Fibre restano utilizzabili sulla T corrente.

**Riepilogo filtri** si apre da Prefissi, Analisi e Distribuzione. Separa
la parte classica dalle altre scelte e conta le combinazioni per T senza
costruire l’elenco completo. Con tutti i fattori liberi ci sono 5.159.780.352
combinazioni, 23.887.872 per T. La tabella mostra il primo esempio per T
e si esporta in CSV. Per aprire un altro esempio digita il suo numero
da 1 in poi, nello stesso ordine del CSV delle combinazioni. Cambiando
filtri cambia la numerazione. Il PDF dettagliato usa un proprio ordinamento.

I limiti di memoria e dimensione degli elenchi dettagliati restano attivi.
Il riepilogo è disponibile anche oltre tali limiti. Distribuzione mantiene
il conteggio globale delle decomposizioni. Le prove del Laboratorio sui
gesti riguardano il preset fisico e il Protocollo si riferisce alla T di Explorer.

## Verifiche

Per tutte le 1.728 procedure, i test confrontano i quattro mazzi con una
distribuzione indipendente e verificano l’arrivo di ciascuna delle 27 carte.
Controllano anche le classi di Γ, le posizioni della tabella, la selezione
con mouse e tastiera, il ritorno dalla finestra espansa e i file esportati.
La visualizzazione a 1280×720 è stata verificata in italiano e inglese.

Il conteggio per T e il primo esempio coincidono con l’enumerazione diretta
di 3.456 combinazioni. Con tutti i filtri aperti sono stati verificati i 216
esempi e l’accesso diretto alla combinazione 5.159.780.352.

## Download

Dalla [release 4.1.4](https://github.com/maberlanda/27-card-trick-explorer/releases/tag/v4.1.4)
scarica lo ZIP per Windows x64, estrailo interamente e avvia Gioco27.exe
nella cartella Gioco27. Per Python sono disponibili la wheel e i sorgenti.
