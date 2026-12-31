@echo off
REM Avvia il Gioco delle 27 Carte (Windows, doppio clic).
REM Eseguire dalla cartella che contiene questo file e la cartella gioco27\
REM
REM Interprete: prima il Python Launcher ufficiale (py -3), poi "python".
REM Ogni candidato deve eseguire davvero un controllo di versione (>= 3.10):
REM l'alias "python" del Microsoft Store, che apre lo Store invece di
REM eseguire codice, fallisce il controllo e viene scartato.

setlocal
cd /d "%~dp0"

set "GIOCO27_PY="
set "GIOCO27_CHECK=import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"

py -3 -c "%GIOCO27_CHECK%" >nul 2>nul
if not errorlevel 1 set "GIOCO27_PY=py -3"

if not defined GIOCO27_PY (
    python -c "%GIOCO27_CHECK%" >nul 2>nul
    if not errorlevel 1 set "GIOCO27_PY=python"
)

if not defined GIOCO27_PY goto :senza_python

REM Controllo rapido e senza rete di librerie e versioni (requirements.txt). Esce
REM con 3 se pip puo' rimediare: si propone l'installazione nello stesso
REM interprete, solo con il consenso. Esce con 4 se manca tkinter, che serve
REM alla finestra ma non ai comandi. Se e' tutto a posto non scrive nulla.
%GIOCO27_PY% controlla_requisiti.py --avvio
if %ERRORLEVEL%==3 goto :librerie
if %ERRORLEVEL%==4 if "%~1"=="" goto :fine

:avvio
%GIOCO27_PY% gioco27.py %*
set "GIOCO27_ESITO=%ERRORLEVEL%"
if "%GIOCO27_ESITO%"=="0" exit /b 0
REM Con un comando i codici da 2 a 7 sono un risultato (per esempio 4: un documento
REM diverso dal ricalcolo), gia' spiegato dal programma: si restituiscono e basta.
REM L'elenco e' nel README, "Riga di comando". Gli altri sono guasti.
if "%~1"=="" goto :errore
for %%C in (2 3 4 5 6 7) do if "%GIOCO27_ESITO%"=="%%C" exit /b %%C
goto :errore

:librerie
echo.
echo Si possono installare ora le librerie di requirements.txt: quelle
echo indispensabili e quelle facoltative per gli export. Serve la connessione a
echo Internet.
echo.
choice /C SN /N /M "Installarle adesso? [S/N] "
if errorlevel 2 goto :senza_librerie
if not errorlevel 1 goto :senza_librerie
echo.
%GIOCO27_PY% -m pip install -r requirements.txt
if errorlevel 1 goto :installazione_fallita
%GIOCO27_PY% controlla_requisiti.py --avvio
if %ERRORLEVEL%==3 goto :installazione_fallita
if %ERRORLEVEL%==4 if "%~1"=="" goto :fine
echo.
echo Librerie installate. Avvio del programma...
goto :avvio

:installazione_fallita
echo.
echo Installazione non riuscita: il motivo e' nelle righe qui sopra.
goto :comando_librerie

:senza_librerie
echo.
echo Nessuna libreria installata.

:comando_librerie
echo Per installarle in seguito, da questa cartella:
echo     %GIOCO27_PY% -m pip install -r requirements.txt

:fine
echo.
pause
exit /b 1

:senza_python
echo.
echo Errore: non trovo Python 3.10 o superiore.
echo  - Installa Python da https://www.python.org/downloads/ (con "tcl/tk" e il
echo    Python Launcher "py"), poi riprova.
echo  - Se "python" apre il Microsoft Store, disattiva l'alias in
echo    Impostazioni ^> App ^> Alias di esecuzione delle app.
echo.
pause
exit /b 1

:errore
echo.
echo Il programma si e' chiuso per un guasto del programma o dell'ambiente
echo (codice %GIOCO27_ESITO%). Controllo delle dipendenze:
echo.
%GIOCO27_PY% controlla_requisiti.py
echo.
echo Dettagli nel log: %USERPROFILE%\.gioco27\gioco27.log
pause
exit /b %GIOCO27_ESITO%
