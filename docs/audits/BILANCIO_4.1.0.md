# Dopo la 4.1.0 — bilancio e priorità proposte

12 dicembre 2026 · base esaminata `e5d5674` · revisione mirata, senza modifiche al programma.
La [roadmap](../release/ROADMAP_4.x.md) resta il riferimento per il perimetro.
L'[audit di ottobre](AUDIT_ROADMAP_4x.md) fotografa una fase precedente.

## Dove siamo

| Tappa | Stato | Passaggio successivo |
|---|---|---|
| 4.1.0 | Rilasciata. M0, Posizioni e Fibre, tabelle, dettagli, SVG e guida bilingue | Conservare i test di regressione delle due viste |
| Dopo il tag | Riordino del repository e pubblicazione di Guida e Aiuto bilingui su Pages | Verificare i collegamenti prima di ogni pubblicazione |
| 4.1.x | Nel Laboratorio esiste già il Cayley di H con generatori fissi | Vista Gruppo interattiva su H, poi classi laterali e Γ |
| 4.2 | Analisi matematica. Alcuni risultati, incluse le somme inverse, sono già visibili | Censire ciò che manca per S_F, J, procedure equivalenti e dominio esteso |
| 4.3 | Wreath product e tutor | Prima stabilizzare il dominio esteso su 27 carte |

Il core calcola le permutazioni, i servizi organizzano esperimenti e analisi,
la GUI Tk li presenta. La CLI condivide la persistenza con la GUI. Una correzione
nel servizio di archivio copre quindi entrambi gli accessi. Le pagine web
derivano dai testi dell'applicazione e seguono main.

## 1. Integrità dei dati — prima correzione proposta

**Riprodotto** in [scrivi_csv](../../gioco27/services/archivio.py#L122).
In una cartella temporanea ho esportato una coppia valida, poi cambiato una
riga e simulato un errore di permessi sulla sola sostituzione del manifesto.
La funzione segnala errore, ma resta il CSV nuovo accanto al manifesto vecchio.
Il digest SHA-256 non corrisponde. Il problema riguarda l'export con manifesto,
non il salvataggio della sessione in un singolo file.

- Aggiungere prove per prima creazione e sovrascrittura, con errore su ciascuna sostituzione.
- Preparare entrambi i file prima di pubblicarli. In caso di errore gestito
  ripristinare la coppia precedente o segnalare chiaramente i file incoerenti
  se anche il recupero fallisce. Verificare sempre il digest nei test.
- Scegliere separatamente la garanzia necessaria in caso di arresto improvviso.
  Due sostituzioni distinte lasciano una finestra di incoerenza anche con
  [fsync](../../gioco27/core/parallel.py#L471). Valutare un contenitore unico
  solo se occorre una consegna indivisibile, mantenendo compatibile il CSV.

## 2. Vista Gruppo — rischio di integrazione e primo prototipo

**Verificato** confrontando le permutazioni complete di 27 posizioni.
L'[ordine del Laboratorio](../../gioco27/services/laboratorio.py#L202) e
[quello di GroupData](../../gioco27/core/group_theory.py#L33) coincidono
in 64 indici su 216. Per esempio, all'indice 3 del primo corrisponde il 4
del secondo (indici da zero). Le due enumerazioni sono valide. Dopo la
conversione per permutazione, tutti i 216 insiemi di vicini coincidono
con la composizione a sinistra per le nove trasposizioni locali.

1. Conservare i numeri di tavola esistenti. Testare la corrispondenza biunivoca,
   l'identità, i vicini e la composizione di ogni passo prima di collegare la GUI.
2. Partire da [cayley_h](../../gioco27/services/laboratorio.py#L995).
   Attesi 216 vertici, 972 archi non orientati, grado 9, diametro 6 e
   livelli dall'identità di dimensioni 1, 9, 33, 63, 66, 36, 8.
   Mostrare i livelli, evidenziare i vicini e il cammino minimo selezionato.
   Offrire ricerca per tavola, tabella completa, dettaglio e SVG.
3. Distinguere gli archi non orientati dai versi del [modello M0](../../gioco27/services/grafi.py).
   Conservare l'informazione sul generatore in diagramma, tabella ed export.
   Verificare la navigazione da tastiera a 1280×720 in entrambe le lingue.
4. Solo dopo introdurre generatori selezionabili. L'[adiacenza attuale](../../gioco27/services/laboratorio.py#L950)
   aggiunge sempre il verso inverso. Per generatori non involutivi specificare
   i versi, gestire gli elementi irraggiungibili e distinguere il diametro
   della componente da quello del grafo. Poi estendere a Γ (648 vertici).

## 3. Prestazioni — misurare prima di cambiare

- [VistaGrafo](../../gioco27/gui/vista_grafo.py#L146) verifica tutte le coppie
  di punti e ricrea l'intero disegno. Da 27 a 216 a 648 vertici si passa da
  351 a 23.220 a 209.628 confronti. Misurare separatamente primo disegno,
  cambio selezione e SVG. Aggiornare solo gli elementi evidenziati se necessario.
- Il diametro di H ha richiesto circa 32 ms in media su tre esecuzioni locali.
  L'adiacenza viene ricostruita per ogni ricerca. Riutilizzarla a generatori
  invariati. Per le distanze dall'identità basta una sola visita in ampiezza.
- [Analysis](../../gioco27/core/analysis.py#L200) e [GroupData](../../gioco27/core/group_theory.py#L56)
  producono tabelle di Cayley identiche, con lo stesso ordine, in memoria
  separata (186.624 byte ciascuna). Condividere prima il costruttore per
  evitare divergenze. Il risparmio di memoria è secondario.

## 4. Controlli di manutenzione e sicurezza

- [Caricamento](../../gioco27/services/archivio.py#L46) con limite di byte,
  JSON rigoroso e ricalcolo dei risultati. Mantenere queste garanzie e verificare
  anche durata e annullabilità del ricalcolo al limite dei dati ammessi.
- La [CI](../../.github/workflows/ci.yml) già costruisce e avvia l'eseguibile Windows.
  Distinguere queste prove dalla pubblicazione della release. Verificare su
  una build pulita se il vecchio avviso setuptools sugli asset è ancora attuale.
- Registrare le versioni effettivamente incluse nel pacchetto distribuito e
  controllare gli avvisi di sicurezza sulle dipendenze prima della release.
  Le versioni minime dichiarate non identificano il contenuto del bundle.
- Il [workflow web](../../.github/workflows/help-pages.yml) esporta e pubblica
  senza eseguire direttamente il [test dei link](../../tests/test_help_web.py).
  Farlo nel lavoro di export prima di caricare l'artefatto.

## Portata della verifica

165 test superati nelle suite baseline matematica, grafi M0, Posizioni,
Fibre, limiti del parallelismo, esperimenti J, Help web e servizio Laboratorio I6.
Prove aggiuntive locali su ordinamenti, adiacenze, tabelle e interruzione
dell'export. Nessuna scansione delle dipendenze del bundle, certificazione
di sicurezza o regressione completa in questa revisione.
