# Pacchetti e pubblicazione

Una release contiene quattro file, prodotti e provati insieme:

| File | Contenuto |
|---|---|
| `27-card-trick-explorer-X.Y.Z.zip` | Programma per Windows a 64 bit, con Python e librerie |
| `gioco27-X.Y.Z-py3-none-any.whl` | Pacchetto Python |
| `gioco27-X.Y.Z.tar.gz` | Codice sorgente, prove e documentazione pubblica |
| `SHA256SUMS.txt` | Impronte dei tre file |

## Sistemi e versioni di Python

| | Provato | Compatibile in teoria, non collaudato |
|---|---|---|
| ZIP per Windows | Windows 11 e Windows Server (GitHub), a 64 bit | Windows 10 a 64 bit |
| Sorgenti e wheel | Windows 11 e Ubuntu, a 64 bit | macOS, altre distribuzioni Linux, ARM |

I sorgenti richiedono Python 3.10 o superiore; la suite completa corre su Linux con
le versioni dalla 3.10 alla 3.14. Lo ZIP incorpora una sola versione, **3.12.16**: è
quella delle prove su Windows. python.org non pubblica installatori per Windows della
3.12 dopo la 3.12.10, perciò l'interprete aggiornato arriva dalle costruzioni
[python-build-standalone](https://github.com/astral-sh/python-build-standalone),
installate con `uv`.

## Dipendenze

| Ruolo | Componenti | Dove sono dichiarate |
|---|---|---|
| Esecuzione | numpy; Tk, che accompagna Python | `pyproject.toml`, `requirements.txt` |
| Esportazione, facoltative | reportlab, openpyxl, pypdf, pikepdf e ciò che richiedono (lxml, Pillow, charset-normalizer, packaging, et_xmlfile) | `pyproject.toml`, `requirements.txt` |
| Sviluppo e prove | pytest, pyflakes, pypdfium2 | `requirements-dev.txt` |
| Costruzione | PyInstaller, build, setuptools | `requirements-pacchetto.txt` |
| Incorporate nello ZIP | Python, le librerie delle prime due righe tranne lxml, OpenSSL, Tcl/Tk e altre librerie native | `COMPONENTI.json` nello ZIP |

`requirements.txt` ammette un intervallo di versioni. `requirements-pacchetto.txt`
fissa invece le versioni esatte della distribuzione, con l'impronta pubblicata da PyPI:
si cambia solo per un motivo (una correzione di sicurezza, un difetto) e poi si ripete
la verifica del pacchetto.

## Licenze

Nello ZIP la cartella `LICENZE/` contiene i testi di ogni componente e un indice con
versione, licenza e indirizzo dei sorgenti; `COMPONENTI.json` riporta gli stessi dati in
forma verificabile. L'inventario nasce dai file realmente inclusi: se compare un
componente di origine sconosciuta o senza licenza, la costruzione si ferma.

Wheel e sdist contengono soltanto il programma e i font DejaVu, con le loro licenze.

Due componenti restano fuori dallo ZIP, e la costruzione si ferma se vi rientrano:

- **lxml**: openpyxl e pikepdf la usano soltanto se è presente, per funzioni che il
  programma non chiama. Le sue ruote per Windows incorporano libiconv, con licenza
  LGPL-2.1, che chiederebbe di fornire anche i sorgenti e il modo di sostituirla.
- **Universal CRT** di Microsoft: fa parte di Windows 10 e 11, che ignorano una copia
  accanto al programma.

Le altre librerie di Microsoft (`VCRUNTIME140`, `msvcp140`) servono a Python, numpy e
pikepdf: sono i file originali, firmati e non modificati, alle condizioni riportate in
`LICENZE/Python/LICENSE.txt`.

## Costruire e verificare

    python -m pip install --require-hashes -r requirements-pacchetto.txt
    python tools/pacchetto.py windows  --uscita CARTELLA
    python tools/pacchetto.py verifica CARTELLA/27-card-trick-explorer-….zip
    python tools/pacchetto.py sorgenti --uscita ALTRA_CARTELLA

La cartella di uscita deve essere vuota. Il nome definitivo dello ZIP si ottiene solo da
un checkout pulito sull'etichetta `vX.Y.Z`; in ogni altro caso il nome contiene `prova` e
il commit, e il file non si pubblica. Versione, commit e ambiente sono scritti in
`COMPONENTI.json` e nelle proprietà di `Gioco27.exe`.

`verifica` controlla contenuto, licenze, metadati e assenza di documenti riservati, poi
estrae lo ZIP in una cartella nuova e avvia proprio quell'eseguibile senza Python nel
`PATH`: controllo di integrità, codici di uscita, finestra, PDF, Excel, calcolo su più
processi, salvataggio e riapertura di una sessione.

L'eseguibile non è firmato: Windows può mostrare un avviso al primo avvio.

## Prove

| Tipo | Dove |
|---|---|
| Automatiche senza finestra | Linux e Windows, a ogni push |
| Con finestra, su uno schermo reale o virtuale | Linux (xvfb) a ogni push; su Windows una scelta a ogni push e la suite intera sui candidati |
| Aspetto, leggibilità, scala dello schermo | Collaudo visivo dell'autore: non è automatizzato |

Su un computer Windows con schermo reale un solo comando, dalla cartella del programma,
esegue l'intera suite:

    powershell -ExecutionPolicy Bypass -File tools\collaudo_release.ps1

Lo script non installa nulla: se manca una libreria indica il comando per aggiungerla.
Esegue insieme i file di prova senza finestra e uno alla volta quelli che ne aprono,
durante i quali non si usano mouse e tastiera. Ogni campagna ha una cartella propria in
`.private/collaudi/VERSIONE/`, che Git ignora, con un rapporto e uno ZIP da inviare;
`-Uscita CARTELLA` sceglie un altro posto. Con `-SoloFallite` ripete soltanto ciò che non
è riuscito o è rimasto interrotto; con `-Zip FILE` verifica anche un pacchetto.

## Dal ramo alla release

1. **Ramo `verifica-X.Y.Z`** — GitHub esegue tutte le prove e produce l'artefatto
   `distribuzione` con uno ZIP di prova, per il collaudo visivo.
2. **`main`** — si unisce il ramo quando i controlli sono superati. La Guida pubblica non
   cambia.
3. **Etichetta `vX.Y.Z`** — gli stessi controlli producono l'artefatto `distribuzione`
   definitivo. Se uno solo fallisce l'artefatto non esiste.
4. **Release** — si crea in bozza allegando i quattro file di quell'artefatto, senza
   ricostruirli, dopo aver confrontato le impronte. Poi si pubblica.
5. **Guida web** — la pubblicazione della release avvia `help-pages.yml`, che esporta la
   Guida dal codice dell'ultima release. Le bozze e le versioni preliminari non contano.

## Documentazione dopo la pubblicazione

Su `main` aggiornare insieme [README italiano](../README.md), [README inglese](../README_EN.md)
e note bilingui. Indicare nei primi collegamenti il download Windows, la release, le
note e le impronte della versione stabile. Tenere separati i riferimenti storici.
Le note della release su GitHub devono usare collegamenti assoluti per raggiungere
i documenti del repository.

Il workflow `readme.yml` controlla la documentazione di `main` alla pubblicazione
e dopo le modifiche ai README o alle note. Usa il tag della release stabile
restituito da GitHub. Per verificare localmente una versione specifica eseguire
`python tools/verifica_readme.py v4.1.9` sostituendo il tag se necessario.
