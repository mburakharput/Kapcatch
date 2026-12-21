# Kapcatch 0.4 source-mode Windows acceptance runner.
# No GitHub Actions, no PyInstaller, no Inno Setup, no publication.
# A dedicated local port and profile avoid interfering with installed Kapcatch.
param(
    [int]$Port = 10099,
    [switch]$SkipSourceTests,
    [switch]$SkipDependencyInstall
)
$ErrorActionPreference = 'Stop'
if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Port must be between 1024 and 65535' }
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
# Use the same isolated interpreter as verify-source.ps1, including when
# /test was not requested and the previously prepared venv exists.
$isolatedPython = Join-Path $root '.venv\Scripts\python.exe'
$python = if (Test-Path $isolatedPython) { $isolatedPython } else { (Get-Command python.exe -ErrorAction Stop).Source }
$previousPort = $env:KLIPIVO_PORT
$previousHome = $env:KLIPIVO_HOME
$env:KLIPIVO_PORT = "$Port"
$env:KLIPIVO_HOME = Join-Path $root '.kapcatch-test-data'
New-Item -ItemType Directory -Path $env:KLIPIVO_HOME -Force | Out-Null
$engineProcess = $null
$reuseExistingEngine = $false
$engineScript = [IO.Path]::GetFullPath((Join-Path $root 'prism-engine\main.py'))

function Get-AvailableLoopbackPort {
    # Kernel chooses an available ephemeral port, then we release it before
    # starting uvicorn. The startup identity/health check still detects races.
    $listener = [System.Net.Sockets.TcpListener]::new(
        [System.Net.IPAddress]::Loopback, 0)
    try {
        $listener.Start()
        return [int]$listener.LocalEndpoint.Port
    } finally {
        $listener.Stop()
    }
}

function Test-SameSourceEngine {
    param([int[]]$ProcessIds, [int]$ExpectedPort, [string]$ScriptPath, [string]$ProfileDir)
    # A listener is not proof of ownership: check the actual Windows process,
    # its source entry point, its expected port and authenticated health.
    if ($ProcessIds.Count -ne 1) { return $false }
    $ownerPid = $ProcessIds[0]
    try {
        $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId=$ownerPid" -ErrorAction Stop
        if (!$processInfo) { return $false }
        $command = [string]$processInfo.CommandLine
        $executable = [string]$processInfo.ExecutablePath
        if ([IO.Path]::GetFileName($executable) -notmatch '^python(?:w)?(?:[0-9.]*)?\.exe$') { return $false }
        # Escape both source path and argument boundaries; do not accept
        # a different project containing this path as a substring.
        $escaped = [regex]::Escape($ScriptPath)
        if ($command -notmatch ('(?i)(?:^|["\s])' + $escaped + '(?:["\s]|$)')) { return $false }
        if ($command -notmatch ('(?:^|\s)--port\s+' + $ExpectedPort + '(?:\s|$)')) { return $false }
        if ($command -notmatch '(?:^|\s)--host\s+127\.0\.0\.1(?:\s|$)') { return $false }
        $tokenFile = Join-Path $ProfileDir 'engine-token'
        if (!(Test-Path -LiteralPath $tokenFile)) { return $false }
        $secret = (Get-Content -LiteralPath $tokenFile -Raw -ErrorAction Stop).Trim()
        if (!$secret) { return $false }
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:$ExpectedPort/api/health" `
            -Headers @{'X-Prism-Token'=$secret} -TimeoutSec 2 -ErrorAction Stop
        return ($health.status -eq 'ok' -and $health.version -eq '0.4.0')
    } catch { return $false }
}

try {
    # Preflight runs before expensive source verification. Never terminate an
    # unrelated process or attach to a motor from a different source folder.
    $occupied = @(Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $Port `
        -State Listen -ErrorAction SilentlyContinue)
    $otherListeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen `
        -ErrorAction SilentlyContinue)
    if ($otherListeners.Count -gt 0) {
        $owners = @($otherListeners | Select-Object -ExpandProperty OwningProcess -Unique)
        $reuseExistingEngine = ($occupied.Count -eq $otherListeners.Count) -and `
            (Test-SameSourceEngine -ProcessIds $owners -ExpectedPort $Port `
                -ScriptPath $engineScript -ProfileDir $env:KLIPIVO_HOME)
        if (!$reuseExistingEngine) {
            $ownerList = ($owners -join ', ')
            $oldPort = $Port
            $Port = Get-AvailableLoopbackPort
            $env:KLIPIVO_PORT = "$Port"
            # A different listener may be a live Kapcatch with active tasks.
            # Never share its queue/token/data directory with a second engine.
            $env:KLIPIVO_HOME = Join-Path $root ('.kapcatch-test-data-' + $Port)
            New-Item -ItemType Directory -Path $env:KLIPIVO_HOME -Force | Out-Null
            Write-Host "Port $oldPort baska bir islemde (PID: $ownerList); isleme dokunulmadi." -ForegroundColor Yellow
            Write-Host "Kapcatch bu oturumda bos 127.0.0.1:$Port portunu kullanacak." -ForegroundColor Yellow
        }
        else {
            Write-Host "Port ${Port}: bu kaynak klasorune ait calisan Kapcatch motoru yeniden kullanilacak." -ForegroundColor Green
        }
    }
    if (!$SkipSourceTests) {
        $argsList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                      (Join-Path $root 'installer\verify-source.ps1'))
        if (!$SkipDependencyInstall) { $argsList += '-InstallDependencies' }
        & powershell.exe @argsList
        if ($LASTEXITCODE -ne 0) { throw 'Source validation failed; desktop was not started' }
    }

    # Source verification may have created/refreshed .venv; choose it afterwards.
    if (Test-Path $isolatedPython) { $python = $isolatedPython }
    $ready = $reuseExistingEngine
    $engineOut = Join-Path $env:KLIPIVO_HOME 'engine-stdout.log'
    $engineErr = Join-Path $env:KLIPIVO_HOME 'engine-stderr.log'
    if (!$reuseExistingEngine) {
        $engineProcess = Start-Process -FilePath $python -ArgumentList @(
            ('"' + $engineScript + '"'), '--host', '127.0.0.1', '--port', "$Port"
        ) -WorkingDirectory (Join-Path $root 'prism-engine') -PassThru -WindowStyle Hidden `
          -RedirectStandardOutput $engineOut -RedirectStandardError $engineErr
        for ($attempt = 0; $attempt -lt 50; $attempt++) {
            if ($engineProcess.HasExited) { throw 'Engine exited before health check succeeded' }
            # Authenticated health: an unrelated service cannot spoof /health.
            $listeners = @(Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $Port `
                -State Listen -ErrorAction SilentlyContinue)
            if (@($listeners | Where-Object { $_.OwningProcess -eq $engineProcess.Id }).Count -gt 0) {
                if (Test-SameSourceEngine -ProcessIds @($engineProcess.Id) -ExpectedPort $Port `
                    -ScriptPath $engineScript -ProfileDir $env:KLIPIVO_HOME) {
                    $ready = $true; break
                }
            }
            Start-Sleep -Milliseconds 300
        }
    }
    if (!$ready) { throw "Engine health/identity verification failed. Read $engineErr" }
    if ($reuseExistingEngine) {
        $currentListeners = @(Get-NetTCPConnection -LocalAddress '127.0.0.1' `
            -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
        $currentOwners = @($currentListeners | Select-Object -ExpandProperty OwningProcess -Unique)
        if (!(Test-SameSourceEngine -ProcessIds $currentOwners -ExpectedPort $Port `
            -ScriptPath $engineScript -ProfileDir $env:KLIPIVO_HOME)) {
            throw 'Existing Kapcatch motor changed or stopped; launch again safely.'
        }
    }
    Write-Host "Motor ready at http://127.0.0.1:$Port" -ForegroundColor Green
    Write-Host 'Opening Kapcatch PySide6 in source mode. Close the window to stop the test engine.' -ForegroundColor Cyan
    # Print Python thread stacks on native failures (including access violations).
    & $python -X faulthandler (Join-Path $root 'desktop\kapcatch_qt.py')
    if ($LASTEXITCODE -ne 0) { throw "Desktop exited with code $LASTEXITCODE" }
} finally {
    if ($engineProcess -and !$engineProcess.HasExited) {
        $tasksStillRunning = $true
        try {
            $secret = (Get-Content -LiteralPath (Join-Path $env:KLIPIVO_HOME 'engine-token') -Raw).Trim()
            $tasks = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/tasks" `
                -Headers @{'X-Prism-Token'=$secret} -TimeoutSec 4
            $tasksStillRunning = @($tasks | Where-Object {
                $_.status -in @('pending','downloading','processing')
            }).Count -gt 0
        } catch {
            # On uncertainty, do not kill a process that could be downloading.
            $tasksStillRunning = $true
        }
        if ($tasksStillRunning) {
            Write-Host "Motor $($engineProcess.Id) arka planda korundu. " `
                "Aktif görevler bittiğinde kontrol ederek kapatabilirsin." -ForegroundColor Yellow
        } else {
            Stop-Process -Id $engineProcess.Id -Force -ErrorAction SilentlyContinue
        }
    }
    $env:KLIPIVO_PORT = $previousPort
    $env:KLIPIVO_HOME = $previousHome
}
