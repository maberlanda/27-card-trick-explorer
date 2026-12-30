<#
.SYNOPSIS
    Collaudo di una release su un computer Windows con schermo reale.

.DESCRIPTION
    Esegue tutta la suite, un file di prova per processo, come fa GitHub:

      comandi          integrita' del motore e collaudo dal sorgente
      senza-finestra   piu' file insieme
      pacchetto        sdist, wheel e installazione in ambienti nuovi (serve Internet)
      con-finestra     un file alla volta, perche' le finestre non si disturbino
      zip              solo con -Zip: verifica di quel pacchetto

    Non installa nulla. Ogni campagna ha la propria cartella,
    .private\collaudi\VERSIONE\DATA-ORA-COMMIT, che Git ignora; -Uscita sceglie un altro
    posto al di sopra di VERSIONE. I file temporanei delle prove stanno fuori dal programma.
    Ogni esito e' salvato appena arriva: dopo un'interruzione o un fallimento, -SoloFallite
    esegue soltanto cio' che manca o non e' riuscito.

    Durante il gruppo con-finestra non usare mouse e tastiera. Le finestre le disegna il
    processore: Tkinter non usa direttamente la scheda grafica.

    Codice di uscita: 0 tutto superato, 1 qualcosa non superato, 2 collaudo non avviato.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\collaudo_release.ps1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\collaudo_release.ps1 -SoloFallite
#>
[CmdletBinding()]
param(
    # Interprete da usare. Senza, si cerca il primo che ha tutte le librerie.
    [string]$Python,
    # Dove salvare gli esiti. Senza, .private\collaudi nella cartella del programma.
    [string]$Uscita,
    # Riprende l'ultima campagna di questa versione (o quella di -Cartella): solo le
    # prove non superate.
    [switch]$SoloFallite,
    [string]$Cartella,
    # Pacchetto da verificare con tools\pacchetto.py.
    [string]$Zip,
    # Solo i passi indicati, per esempio -Solo selftest,test_cli*
    [string[]]$Solo,
    # File senza finestra eseguiti insieme. 0: un quarto dei processori, al massimo 16.
    [int]$Paralleli = 0,
    # Oltre questo tempo un file di prova viene interrotto.
    [double]$LimiteMinuti = 30,
    # Mostra i gruppi in JSON e termina.
    [switch]$Elenco
)

$ErrorActionPreference = 'Stop'
$Radice = Split-Path -Parent $PSScriptRoot
$GRUPPI = 'comandi', 'senza-finestra', 'pacchetto', 'con-finestra', 'zip'

function Write-Utf8([string]$Percorso, [string]$Testo) {
    [IO.File]::WriteAllText($Percorso, $Testo, (New-Object Text.UTF8Encoding($false)))
}

function Stop-Collaudo([string]$Motivo) {
    Write-Host "Collaudo non avviato. $Motivo" -ForegroundColor Red
    exit 2
}

# ---------------------------------------------------------------- gruppi di prove

function Get-Gruppo([IO.FileInfo]$File) {
    if ($File.BaseName -eq 'test_pacchetto_k') { return 'pacchetto' }
    # Criterio largo: nel dubbio il file va con le finestre, dove e' solo piu' lento.
    $testo = [IO.File]::ReadAllText($File.FullName)
    if ($testo -cmatch '\bApp\b|radice_tk|\bTk\(|Toplevel|smoke.gui|mainloop|\bwidget') { return 'con-finestra' }
    'senza-finestra'
}

function New-Passo([string]$Nome, [string]$Gruppo, [string]$Tipo, [string]$Argomenti) {
    [pscustomobject]@{
        nome = $Nome; gruppo = $Gruppo; tipo = $Tipo; argomenti = $Argomenti
        stato = 'non eseguito'; tentativi = 0; secondi = 0.0; codice = $null
        superate = 0; fallite = 0; errori = 0; saltate = 0
        fallimenti = @(); motivi = @(); registro = ''
    }
}

function Get-Passi {
    $filtri = @($Solo | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
    & {
        New-Passo 'selftest' 'comandi' 'comando' '-B gioco27.py --selftest'
        New-Passo 'selftest-O' 'comandi' 'comando' '-B -O gioco27.py --selftest'
        New-Passo 'collaudo-sorgente' 'comandi' 'comando' '-B gioco27.py --smoke-gui'
        Get-ChildItem (Join-Path $Radice 'tests') -Filter 'test_*.py' | Sort-Object Length -Descending |
            ForEach-Object { New-Passo $_.BaseName (Get-Gruppo $_) 'pytest' "tests/$($_.Name)" }
    } | Where-Object { $n = $_.nome; -not $filtri -or ($filtri | Where-Object { $n -like $_ }) }
    if ($Zip) {
        New-Passo 'zip' 'zip' 'comando' ('-B tools/pacchetto.py verifica "{0}"' -f (Resolve-Path $Zip).Path)
    }
}

if ($Elenco) {
    Get-Passi | Select-Object nome, gruppo | ConvertTo-Json
    exit 0
}

# ---------------------------------------------------------------- interprete e prerequisiti

# Solo apici semplici: PowerShell 5.1 toglie le virgolette doppie agli argomenti.
$ESAME = @'
import json, platform, sys
sys.path.insert(0, '.')
import controlla_requisiti as c
v = c.vincoli()
voci = [(d[0], d[1]) for d in c.DEPS] + [(d[0], d[1]) for d in c.DEV_DEPS]
if sys.version_info < (3, 11): voci.append(('tomli', 'tomli'))
esiti = {(n or i): c.esamina(i, n, v.get(n, ())) for i, n in voci}
print(json.dumps({'percorso': sys.executable, 'versione': platform.python_version(), 'bit': platform.architecture()[0],
 'librerie': {n: e[1] for n, e in esiti.items()}, 'mancano': [n for n, e in esiti.items() if e[0] != 'ok'],
 'adatto': sys.version_info >= c.PYTHON_MINIMO}))
'@

function Invoke-Muto([string]$Programma, [string[]]$Argomenti) {
    # L'uscita di errore di un programma non deve fermare lo script (PowerShell 5.1).
    $prima = $ErrorActionPreference
    $ErrorActionPreference = 'SilentlyContinue'
    try { $testo = & $Programma @Argomenti 2>$null } catch { $testo = $null; $global:LASTEXITCODE = 1 }
    $ErrorActionPreference = $prima
    if ($global:LASTEXITCODE -eq 0) { $testo }
}

function Find-Interprete {
    $candidati = if ($Python) { $Python } else {
        if ($env:VIRTUAL_ENV) { "$env:VIRTUAL_ENV\Scripts\python.exe" }
        "$Radice\.venv\Scripts\python.exe", 'py|-3.12', 'py|-3', 'python'
    }
    $visti = @()
    foreach ($c in $candidati) {
        $programma, $opzioni = $c -split '\|'
        if (-not (Get-Command $programma -ErrorAction SilentlyContinue)) { continue }
        $testo = Invoke-Muto $programma (@($opzioni | Where-Object { $_ }) + @('-B', '-c', $ESAME))
        if (-not $testo) { continue }
        $esame = ($testo | Select-Object -Last 1) | ConvertFrom-Json
        if ($visti.percorso -contains $esame.percorso) { continue }
        $visti += $esame
        if ($esame.adatto -and -not $esame.mancano) { return $esame }
    }
    if (-not $visti) { Stop-Collaudo 'Nessun Python utilizzabile. Indicarlo con -Python PERCORSO.' }
    foreach ($v in $visti) { Write-Host "Python $($v.versione), $($v.percorso): manca $($v.mancano -join ', ')" }
    Write-Host "`nLo script non installa nulla. Per farlo, dalla cartella del programma:"
    Write-Host "    & `"$($visti[0].percorso)`" -m pip install -r requirements-dev.txt`n"
    Stop-Collaudo 'Mancano librerie necessarie alle prove.'
}

# ---------------------------------------------------------------- codice e ambiente provati

function Get-Codice {
    $versione = [regex]::Match([IO.File]::ReadAllText("$Radice\gioco27\__init__.py"),
                               '(?m)^__version__\s*=\s*"([^"]+)"').Groups[1].Value
    $commit = 'sconosciuto'; $modificati = $null
    if ((Test-Path "$Radice\.git") -and (Get-Command git -ErrorAction SilentlyContinue)) {
        $letto = Invoke-Muto 'git' @('--no-optional-locks', '-C', $Radice, 'rev-parse', 'HEAD')
        if ($letto) {
            $commit = $letto
            $modificati = @(Invoke-Muto 'git' @('--no-optional-locks', '-C', $Radice, 'status', '--porcelain') |
                            Where-Object { $_ })
        }
    }
    # Impronta dei file provati: dice se fra due passaggi il codice e' rimasto lo stesso.
    $righe = Get-ChildItem "$Radice\gioco27", "$Radice\tests", "$Radice\tools", "$Radice\*.*" -File -Recurse:$false -ErrorAction SilentlyContinue
    $righe = @($righe) + @(Get-ChildItem "$Radice\gioco27\*", "$Radice\tests\*", "$Radice\tools\*" -Directory |
                           Where-Object Name -ne '__pycache__' | Get-ChildItem -File -Recurse)
    $elenco = $righe | Where-Object { $_.Extension -in '.py', '.json', '.bat', '.toml', '.txt', '.spec', '.ps1', '.in' } |
        Sort-Object FullName -Unique |
        ForEach-Object { $_.FullName.Substring($Radice.Length) + ' ' + (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
    $sha = [Security.Cryptography.SHA256]::Create()
    $impronta = -join ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($elenco -join "`n")) | ForEach-Object { $_.ToString('x2') })
    [pscustomobject]@{ versione = $versione; commit = $commit; modificati = $modificati; impronta = $impronta }
}

function Get-Ambiente($Interprete) {
    if (-not ('Gioco27.Schermo' -as [type])) {
        Add-Type -Namespace Gioco27 -Name Schermo -MemberDefinition @'
[DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr h);
[DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr h, IntPtr dc);
[DllImport("gdi32.dll")] public static extern int GetDeviceCaps(IntPtr dc, int i);
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);
'@
    }
    Add-Type -AssemblyName System.Windows.Forms
    $dc = [Gioco27.Schermo]::GetDC([IntPtr]::Zero)
    $reale = [Gioco27.Schermo]::GetDeviceCaps($dc, 118)      # pixel veri, senza la scala
    $alto = [Gioco27.Schermo]::GetDeviceCaps($dc, 117)
    $scala = [Math]::Max($reale / [Gioco27.Schermo]::GetDeviceCaps($dc, 8), [Gioco27.Schermo]::GetDeviceCaps($dc, 88) / 96)
    [void][Gioco27.Schermo]::ReleaseDC([IntPtr]::Zero, $dc)
    $os = Get-CimInstance Win32_OperatingSystem
    [pscustomobject]@{
        python = $Interprete.versione + ' ' + $Interprete.bit
        interprete = $Interprete.percorso
        librerie = $Interprete.librerie
        windows = "$($os.Caption) $($os.Version)"
        processore = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name.Trim()
        processori_logici = [Environment]::ProcessorCount
        memoria_gb = [Math]::Round($os.TotalVisibleMemorySize / 1MB)
        schede_grafiche = @(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name })
        schermo = "${reale}x$alto"
        numero_schermi = [Windows.Forms.Screen]::AllScreens.Count
        scala_percento = [Math]::Round(100 * $scala)
    }
}

# ---------------------------------------------------------------- esecuzione

function Start-Passo($Passo) {
    $script:Contatore++
    $base = Join-Path $Giro ('{0:d3}-{1}' -f $script:Contatore, $Passo.nome)
    $argomenti = $Passo.argomenti
    $parziale = $false
    if ($Passo.tipo -eq 'pytest') {
        $cache = Join-Path $Lavoro "cache\$($Passo.nome)"
        # La cache di pytest ricorda le singole prove fallite: si ripetono solo quelle.
        $parziale = $Passo.stato -eq 'fallito' -and (Test-Path "$cache\v\cache\lastfailed")
        # -u e -v: se il processo si blocca, l'ultima riga del registro dice in quale prova.
        $argomenti = "-B -u -m pytest -v -rfEs -o `"cache_dir=$cache`" -o faulthandler_timeout=900 " +
            "`"--junitxml=$base.xml`" `"--basetemp=$(Join-Path $Temporanei "t\$($script:Contatore)")`" $argomenti"
        if ($parziale) { $argomenti += ' --last-failed --last-failed-no-failures none' }
    }
    $i = New-Object Diagnostics.ProcessStartInfo
    $i.FileName = $Interprete.percorso
    $i.Arguments = $argomenti
    $i.WorkingDirectory = $Radice
    $i.UseShellExecute = $false
    $i.CreateNoWindow = $true
    $i.RedirectStandardOutput = $true
    $i.RedirectStandardError = $true
    $i.RedirectStandardInput = $true
    $i.EnvironmentVariables['PYTHONDONTWRITEBYTECODE'] = '1'
    # Profilo finto: le prove non leggono e non cambiano le impostazioni personali.
    $i.EnvironmentVariables['USERPROFILE'] = $Profilo
    $i.EnvironmentVariables['HOME'] = $Profilo
    # Git conserva la configurazione vera: senza, alcune prove sarebbero saltate.
    if (-not $env:GIT_CONFIG_GLOBAL -and (Test-Path "$env:USERPROFILE\.gitconfig")) {
        $i.EnvironmentVariables['GIT_CONFIG_GLOBAL'] = "$env:USERPROFILE\.gitconfig"
    }
    $processo = [Diagnostics.Process]::Start($i)
    $processo.StandardInput.Close()
    $uscita = [IO.File]::Create("$base.txt")
    $errori = [IO.File]::Create("$base.err")
    [pscustomobject]@{
        passo = $Passo; processo = $processo; base = $base; parziale = $parziale; inizio = Get-Date
        flussi = @($uscita, $errori)
        copie = @($processo.StandardOutput.BaseStream.CopyToAsync($uscita),
                  $processo.StandardError.BaseStream.CopyToAsync($errori))
    }
}

function Stop-Albero($Corsa) {
    if (-not $Corsa.processo.HasExited) {
        [void](Invoke-Muto 'taskkill' @('/PID', "$($Corsa.processo.Id)", '/T', '/F'))
        [void]$Corsa.processo.WaitForExit(5000)
    }
}

function Complete-Passo($Corsa, [bool]$Scaduto) {
    $p = $Corsa.passo
    foreach ($c in $Corsa.copie) { try { [void]$c.Wait(5000) } catch { } }
    foreach ($f in $Corsa.flussi) { $f.Dispose() }
    if ((Get-Item "$($Corsa.base).err").Length) {
        [IO.File]::AppendAllText("$($Corsa.base).txt", "`r`n--- errori ---`r`n" + [IO.File]::ReadAllText("$($Corsa.base).err"))
    }
    Remove-Item "$($Corsa.base).err"
    $p.tentativi++
    $p.secondi = [Math]::Round(((Get-Date) - $Corsa.inizio).TotalSeconds, 1)
    $p.codice = if ($Scaduto) { $null } else { $Corsa.processo.ExitCode }
    $p.registro = Split-Path -Leaf (Split-Path -Parent $Corsa.base)
    $p.registro += '\' + (Split-Path -Leaf $Corsa.base) + '.txt'
    if (-not $Corsa.parziale) { $p.superate = 0; $p.saltate = 0; $p.motivi = @() }
    $p.fallite = 0; $p.errori = 0; $p.fallimenti = @()

    $letto = $false
    if ($p.tipo -eq 'pytest' -and (Test-Path "$($Corsa.base).xml")) {
        $xml = New-Object Xml.XmlDocument
        try { $xml.Load("$($Corsa.base).xml"); $letto = $true } catch { }
    }
    if ($letto) {
        foreach ($caso in $xml.SelectNodes('//testcase')) {
            $nodo = $caso.SelectSingleNode('failure|error')
            if ($nodo) {
                if ($nodo.Name -eq 'failure') { $p.fallite++ } else { $p.errori++ }
                $messaggio = ($nodo.GetAttribute('message') -split "`n")[0]
                $p.fallimenti += [pscustomobject]@{
                    prova = "$($caso.GetAttribute('classname'))::$($caso.GetAttribute('name'))"
                    messaggio = $messaggio.Substring(0, [Math]::Min(300, $messaggio.Length)) }
            } elseif ($caso.SelectSingleNode('skipped')) {
                $p.saltate++
                $p.motivi += "$($caso.GetAttribute('name')): $($caso.SelectSingleNode('skipped').GetAttribute('message'))"
            } else { $p.superate++ }
        }
    }
    $p.stato = if ($Scaduto) { 'interrotto' }
        elseif ($p.codice -eq 0) { 'superato' }
        elseif ($letto -and $p.fallimenti) { 'fallito' }
        else { 'errore' }
    if ($p.stato -in 'interrotto', 'errore') {
        $motivo = if ($Scaduto) { "interrotto dopo $LimiteMinuti minuti" } else { "codice di uscita $($p.codice)" }
        $p.fallimenti += [pscustomobject]@{ prova = $p.nome; messaggio = "$motivo; vedi il registro" }
    }
    $script:Fatti++
    $conteggio = if ($p.tipo -eq 'pytest') { "$($p.superate) superate, $($p.fallite + $p.errori) fallite, $($p.saltate) saltate" } else { '' }
    $colore = if ($p.stato -eq 'superato') { 'Gray' } else { 'Red' }
    Write-Host ('[{0}/{1}] {2,-12} {3}  {4}  {5} s' -f $script:Fatti, $DaFare.Count, $p.stato, $p.nome, $conteggio, $p.secondi) -ForegroundColor $colore
    Save-Esiti
}

function Invoke-Gruppo($Passi, [int]$Insieme) {
    $coda = New-Object Collections.Queue
    foreach ($p in $Passi) { $coda.Enqueue($p) }
    while ($coda.Count -or $script:Attive.Count) {
        while ($coda.Count -and $script:Attive.Count -lt $Insieme) {
            [void]$script:Attive.Add((Start-Passo $coda.Dequeue()))
        }
        Start-Sleep -Milliseconds 200
        foreach ($corsa in @($script:Attive)) {
            $scaduto = ((Get-Date) - $corsa.inizio).TotalMinutes -gt $LimiteMinuti
            if ($scaduto) { Stop-Albero $corsa }
            if ($corsa.processo.HasExited) {
                $script:Attive.Remove($corsa)
                Complete-Passo $corsa $scaduto
            }
        }
    }
}

# ---------------------------------------------------------------- rapporto

function Save-Esiti {
    Write-Utf8 (Join-Path $Lavoro 'esiti.json') ($Collaudo | ConvertTo-Json -Depth 8)
}

function Format-Durata([double]$Secondi) {
    $t = [TimeSpan]::FromSeconds([Math]::Round($Secondi))
    if ($t.TotalHours -ge 1) { '{0} h {1} min' -f [int][Math]::Floor($t.TotalHours), $t.Minutes }
    elseif ($t.TotalMinutes -ge 1) { '{0} min {1} s' -f $t.Minutes, $t.Seconds }
    else { "$($t.Seconds) s" }
}

function Hide-Personali([string]$Testo) {
    foreach ($nome in $env:USERPROFILE, $env:USERPROFILE.Replace('\', '\\'), $env:USERPROFILE.Replace('\', '/')) {
        $Testo = $Testo -replace [regex]::Escape($nome), '~'
    }
    $Testo -replace ('\b' + [regex]::Escape($env:COMPUTERNAME) + '\b'), 'COMPUTER'
}

function Write-Rapporto {
    $c = $Collaudo.codice; $a = $Collaudo.ambiente; $passi = @($Collaudo.passi)
    $male = @($passi | Where-Object stato -ne 'superato')
    $stato = if ($c.commit -eq 'sconosciuto') { 'commit non leggibile' }
        elseif ($c.modificati) { "commit $($c.commit), con $(@($c.modificati).Count) file modificati" }
        else { "commit $($c.commit), nessuna modifica" }
    $esito = if ($male) { "**NON SUPERATO**: $($male.Count) passi da chiarire." } else { '**SUPERATO.**' }
    if ($Collaudo.solo) { $esito += " Collaudo PARZIALE, solo: $($Collaudo.solo)." }
    if ($Collaudo.codice_cambiato) { $esito += " Il codice e' CAMBIATO fra un passaggio e l'altro: per la release serve un collaudo nuovo." }
    $r = @("# Collaudo $($c.versione)", '', $esito, '',
        "- Codice: $stato",
        "- Impronta dei file provati: ``$($c.impronta.Substring(0, 16))``",
        "- Python $($a.python): ``$($a.interprete)``",
        "- Librerie: $(($a.librerie.PSObject.Properties | ForEach-Object { "$($_.Name) $($_.Value)" }) -join ', ')",
        "- Sistema: $($a.windows), $($a.processore), $($a.processori_logici) processori logici, $($a.memoria_gb) GB",
        "- Schermo: $($a.schermo) al $($a.scala_percento)%, collegati $($a.numero_schermi). Schede grafiche: $($a.schede_grafiche -join ', ') (Tkinter non le usa direttamente)",
        '', '| Gruppo | Passi | Superate | Fallite | Saltate | Durata |', '|---|---|---|---|---|---|')
    foreach ($g in $GRUPPI) {
        $del = @($passi | Where-Object gruppo -eq $g)
        if (-not $del) { continue }
        $n = @{}
        foreach ($k in 'superate', 'fallite', 'errori', 'saltate') { $n[$k] = ($del | Measure-Object $k -Sum).Sum }
        $riusciti = @($del | Where-Object stato -eq 'superato').Count
        $r += "| $g | $riusciti di $($del.Count) | $($n.superate) | $($n.fallite + $n.errori) | $($n.saltate) | $(Format-Durata $Collaudo.durate.$g) |"
    }
    $r += @('') + @($Collaudo.giri | ForEach-Object { "- $_" })
    if ($male) {
        $r += @('', '## Da chiarire', '')
        foreach ($p in $male) {
            $r += "- **$($p.nome)** ($($p.gruppo)): $($p.stato), tentativi $($p.tentativi). $($p.registro)"
            foreach ($f in $p.fallimenti) { $r += "  - ``$($f.prova)`` - $($f.messaggio)" }
        }
    }
    $motivi = @($passi | ForEach-Object { $n = $_.nome; $_.motivi | Where-Object { $_ } | ForEach-Object { "- $n, $_" } })
    if ($motivi) { $r += @('', '## Prove saltate', '') + $motivi }
    if ($Collaudo.residui) { $r += @('', '## File rimasti nella cartella del programma', '') + @($Collaudo.residui | ForEach-Object { "- ``$_``" }) }
    $lenti = @($passi | Sort-Object secondi -Descending | Select-Object -First 5 | ForEach-Object { "$($_.nome) $($_.secondi) s" })
    $r += @('', "Passi piu' lunghi: $($lenti -join ', ').", '')
    $testo = Hide-Personali ($r -join "`r`n")
    Write-Utf8 (Join-Path $Lavoro 'RAPPORTO.md') $testo

    # Un solo file da inviare: rapporto, esiti e registri di cio' che non e' riuscito.
    $invio = Join-Path $Lavoro 'invio'
    if (Test-Path $invio) { Remove-Item $invio -Recurse -Force }
    [void](New-Item -ItemType Directory $invio)
    Write-Utf8 (Join-Path $invio 'RAPPORTO.md') $testo
    Write-Utf8 (Join-Path $invio 'esiti.json') (Hide-Personali ([IO.File]::ReadAllText((Join-Path $Lavoro 'esiti.json'))))
    foreach ($p in ($male | Where-Object registro)) {
        Write-Utf8 (Join-Path $invio (Split-Path -Leaf $p.registro)) (Hide-Personali ([IO.File]::ReadAllText((Join-Path $Lavoro $p.registro))))
    }
    $file = Join-Path $Lavoro "collaudo-$($c.versione)-$(Split-Path -Leaf $Lavoro).zip"
    Compress-Archive (Join-Path $invio '*') $file -Force
    Remove-Item $invio -Recurse -Force
    $file
}

function Get-Residui {
    # Primo livello della cartella e file non versionati. L'elenco completo dei file
    # ignorati da Git sarebbe lento: comprende gli ambienti virtuali.
    @(Get-ChildItem $Radice -Force -Name) +
        @(Invoke-Muto 'git' @('--no-optional-locks', '-C', $Radice, 'status', '--porcelain') |
          Where-Object { $_ -match '^\?\?' })
}

$CONTRASSEGNO = 'gioco27-collaudo.json'

function Remove-Orfane {
    # Toglie i temporanei di una campagna chiusa bruscamente. Il nome non basta: la cartella
    # deve avere il contrassegno di questo script con il proprio percorso, non contenere
    # altro e non essere in uso. Nel dubbio resta dov'e'.
    foreach ($d in Get-ChildItem ([IO.Path]::GetTempPath()) -Directory -Filter 'gioco27-collaudo-*') {
        try {
            if ($d.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            # L'apertura esclusiva fallisce finche' la campagna o un suo processo e' attivo.
            $file = [IO.File]::Open((Join-Path $d.FullName $CONTRASSEGNO), 'Open', 'Read', 'None')
            try { $dati = (New-Object IO.StreamReader($file)).ReadToEnd() | ConvertFrom-Json } finally { $file.Dispose() }
            $estranei = Get-ChildItem $d.FullName -Force -Name | Where-Object { $_ -notin $CONTRASSEGNO, 't', 'profilo' }
            if ($dati.creata_da -ne 'collaudo_release.ps1' -or $dati.cartella -ne $d.FullName -or $estranei) { continue }
        } catch { continue }
        $esito = 'eliminata'
        try {
            # Il contrassegno per ultimo: se qualcosa resiste, si riprova la volta dopo.
            Get-ChildItem $d.FullName -Directory -Force | Remove-Item -Recurse -Force
            Remove-Item $d.FullName -Recurse -Force
        } catch { $esito = "non eliminata del tutto ($($_.Exception.Message))" }
        $riga = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') cartella temporanea orfana $esito`: $($d.FullName), campagna $($dati.campagna)"
        [IO.File]::AppendAllText((Join-Path $Lavoro 'pulizia.log'), "$riga`r`n")
        Write-Host $riga
    }
}

# ---------------------------------------------------------------- avvio

if (-not $Uscita) { $Uscita = Join-Path $Radice '.private\collaudi' }
$Uscita = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Uscita)
if ("$Uscita\".StartsWith("$Radice\", 'OrdinalIgnoreCase') -and -not "$Uscita\".StartsWith("$Radice\.private\", 'OrdinalIgnoreCase')) {
    Stop-Collaudo 'Nella cartella del programma gli esiti possono stare solo in .private, che Git ignora.'
}
$unico = New-Object Threading.Mutex($false, 'Local\Gioco27-collaudo')
try { $libero = $unico.WaitOne(0) } catch [Threading.AbandonedMutexException] { $libero = $true }
if (-not $libero) { Stop-Collaudo 'Un altro collaudo e'' gia'' in corso: le finestre si disturberebbero.' }

if ($env:PYTHONPATH) { Write-Warning 'PYTHONPATH e'' impostata: le prove di installazione del gruppo pacchetto possono fallire per questo.' }
$Interprete = Find-Interprete
$codice = Get-Codice
$ambiente = Get-Ambiente $Interprete
$ora = Get-Date
if ($SoloFallite) {
    if (-not $Cartella) {
        # Il nome comincia con data e ora: l'ultimo in ordine alfabetico e' il piu' recente.
        $Cartella = Get-ChildItem (Join-Path $Uscita $codice.versione) -Directory -ErrorAction SilentlyContinue |
            Where-Object { Test-Path "$($_.FullName)\esiti.json" } |
            Sort-Object Name | Select-Object -Last 1 -ExpandProperty FullName
    }
    if (-not $Cartella -or -not (Test-Path "$Cartella\esiti.json")) {
        Stop-Collaudo "Nessun collaudo della $($codice.versione) da riprendere in $(if ($Cartella) { $Cartella } else { $Uscita })."
    }
    $Lavoro = (Resolve-Path $Cartella).Path
    $Collaudo = [IO.File]::ReadAllText("$Lavoro\esiti.json") | ConvertFrom-Json
    $uguale = $Collaudo.codice.impronta -eq $codice.impronta
    $nota = 'ripetizione, stesso codice'
    if (-not $uguale) {
        $Collaudo.codice_cambiato = $true
        $nota = "ripetizione, codice cambiato: commit $($codice.commit), impronta $($codice.impronta.Substring(0, 16))"
        Write-Warning "Il codice e' cambiato: le prove superate prima non vengono ripetute."
    }
} else {
    $Lavoro = Join-Path $Uscita ('{0}\{1:yyyyMMdd-HHmmss}-{2}' -f $codice.versione, $ora, $codice.commit.Substring(0, 7))
    [void](New-Item -ItemType Directory $Lavoro)
    $durate = [pscustomobject]@{}
    foreach ($g in $GRUPPI) { $durate | Add-Member $g 0.0 }
    $Collaudo = [pscustomobject]@{
        codice = $codice; codice_cambiato = $false; ambiente = $ambiente; solo = ($Solo -join ','); giri = @()
        durate = $durate; residui = @(); passi = @(Get-Passi) }
    $nota = 'primo passaggio'
}
if (-not $Collaudo.passi) { Stop-Collaudo 'Nessun passo corrisponde a -Solo.' }
$DaFare = @($Collaudo.passi | Where-Object stato -ne 'superato')
if (-not $DaFare) { Write-Host 'Tutto gia'' superato: niente da ripetere.'; exit 0 }
$Giro = Join-Path $Lavoro ('giro-{0}' -f (@($Collaudo.giri).Count + 1))
# Fuori dal programma: alcune prove richiedono una cartella esterna al checkout.
# Il numero del processo distingue una ripresa dal passaggio precedente, se e' ancora attivo.
$Temporanei = Join-Path ([IO.Path]::GetTempPath()) "gioco27-collaudo-$(Split-Path -Leaf $Lavoro)-$PID"
Remove-Orfane
[void](New-Item -ItemType Directory $Temporanei)   # si ferma se esiste gia': non e' di questo passaggio
$Profilo = Join-Path $Temporanei 'profilo'
foreach ($d in $Giro, $Profilo, "$Temporanei\t") { [void](New-Item -ItemType Directory $d -Force) }
# Resta aperto, anche nei processi avviati, finche' la campagna e' in corso.
$Segno = [IO.File]::Open((Join-Path $Temporanei $CONTRASSEGNO), 'Create', 'Write', 'Read, Inheritable')
$dati = [Text.Encoding]::UTF8.GetBytes(([pscustomobject]@{
    creata_da = 'collaudo_release.ps1'; cartella = $Temporanei; campagna = $Lavoro } | ConvertTo-Json))
$Segno.Write($dati, 0, $dati.Length)
$Segno.Flush()
$Contatore = 0; $Fatti = 0
$Attive = New-Object Collections.ArrayList
if ($Paralleli -lt 1) { $Paralleli = [Math]::Max(1, [Math]::Min(16, [Math]::Floor([Environment]::ProcessorCount / 4))) }

$a = $Collaudo.ambiente
Write-Host "Versione $($codice.versione), commit $($codice.commit)$(if ($codice.modificati) { " con $(@($codice.modificati).Count) file modificati" })"
Write-Host "Python $($Interprete.versione): $($Interprete.percorso)"
Write-Host "$($a.processori_logici) processori logici, schermo $($a.schermo) al $($a.scala_percento)%"
Write-Host "Esiti in $Lavoro`n$($DaFare.Count) passi da eseguire ($nota)`n"

Save-Esiti
$prima = Get-Residui
[void][Gioco27.Schermo]::SetThreadExecutionState([uint32]'0x80000003')   # niente sospensione dello schermo
$completo = $false
try {
    foreach ($g in $GRUPPI) {
        $del = @($DaFare | Where-Object gruppo -eq $g)
        if (-not $del) { continue }
        $insieme = if ($g -eq 'senza-finestra') { $Paralleli } else { 1 }
        $come = if ($insieme -gt 1) { "fino a $insieme insieme" } else { 'uno alla volta' }
        Write-Host "`n== $g`: $($del.Count) passi, $come" -ForegroundColor Cyan
        if ($g -eq 'con-finestra') { Write-Host '   Le finestre si aprono e si chiudono da sole: non usare mouse e tastiera.' -ForegroundColor Yellow }
        $avvio = Get-Date
        try { Invoke-Gruppo $del $insieme }
        finally { $Collaudo.durate.$g = [Math]::Round($Collaudo.durate.$g + ((Get-Date) - $avvio).TotalSeconds, 1) }
    }
    $completo = $true
} finally {
    foreach ($corsa in @($Attive)) {
        Stop-Albero $corsa
        foreach ($f in $corsa.flussi) { $f.Dispose() }
    }
    [void][Gioco27.Schermo]::SetThreadExecutionState([uint32]'0x80000000')
    $rimasti = @($Collaudo.passi | Where-Object stato -ne 'superato').Count
    $fine = if ($completo) { "$rimasti ancora da chiarire" } else { "INTERROTTO, $rimasti da eseguire o chiarire" }
    $Collaudo.giri = @($Collaudo.giri) + "$($ora.ToString('yyyy-MM-dd HH:mm')), $nota`: $($DaFare.Count) passi in $(Format-Durata ((Get-Date) - $ora).TotalSeconds), $fine"
    $Collaudo.residui = @(Get-Residui | Where-Object { $_ -notin $prima })
    Save-Esiti
    $Segno.Dispose()
    Remove-Item $Temporanei -Recurse -Force -ErrorAction SilentlyContinue
    $file = Write-Rapporto
    $colore = if ($rimasti) { 'Red' } else { 'Green' }
    Write-Host "`n$fine." -ForegroundColor $colore
    Write-Host "Rapporto:      $Lavoro\RAPPORTO.md"
    Write-Host "Da inviare:    $file"
    if ($rimasti) {
        $opzioni = ''
        if ($PSBoundParameters.ContainsKey('Python')) { $opzioni += " -Python `"$Python`"" }
        if ($PSBoundParameters.ContainsKey('Cartella')) { $opzioni += " -Cartella `"$Lavoro`"" }
        elseif ($PSBoundParameters.ContainsKey('Uscita')) { $opzioni += " -Uscita `"$Uscita`"" }
        Write-Host "Per ripetere solo cio' che manca:`n    powershell -ExecutionPolicy Bypass -File tools\collaudo_release.ps1 -SoloFallite$opzioni"
    }
    $unico.ReleaseMutex()
}
exit [int]($rimasti -gt 0)
