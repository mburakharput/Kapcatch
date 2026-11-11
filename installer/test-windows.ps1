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
$python = (Get-Command python.exe -ErrorAction Stop).Source
$previousPort = $env:KLIPIVO_PORT
$previousHome = $env:KLIPIVO_HOME
$env:KLIPIVO_PORT = "$Port"
$env:KLIPIVO_HOME = Join-Path $root '.kapcatch-test-data'
New-Item -ItemType Directory -Path $env:KLIPIVO_HOME -Force | Out-Null
$engineProcess = $null
try {
    if (!$SkipSourceTests) {
        $argsList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                      (Join-Path $root 'installer\verify-source.ps1'))
        if (!$SkipDependencyInstall) { $argsList += '-InstallDependencies' }
        & powershell.exe @argsList
        if ($LASTEXITCODE -ne 0) { throw 'Source validation failed; desktop was not started' }
    }

    $ready = $false
    try {
        $existing = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
        if ($existing.status -eq 'ok') {
            throw "Port $Port is already occupied by another engine. Choose a different -Port."
        }
    } catch {
        if ($_.Exception.Message -like "Port * is already occupied*") { throw }
    }

    $engineScript = Join-Path $root 'prism-engine\main.py'
    $engineOut = Join-Path $env:KLIPIVO_HOME 'engine-stdout.log'
    $engineErr = Join-Path $env:KLIPIVO_HOME 'engine-stderr.log'
    $engineProcess = Start-Process -FilePath $python -ArgumentList @(
        ('"' + $engineScript + '"'), '--host', '127.0.0.1', '--port', "$Port"
    ) -WorkingDirectory (Join-Path $root 'prism-engine') -PassThru -WindowStyle Hidden `
      -RedirectStandardOutput $engineOut -RedirectStandardError $engineErr
    for ($attempt = 0; $attempt -lt 50; $attempt++) {
        if ($engineProcess.HasExited) { throw 'Engine exited before health check succeeded' }
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
            if ($health.status -eq 'ok') { $ready = $true; break }
        } catch {
            Start-Sleep -Milliseconds 300
        }
    }
    if (!$ready) { throw "Engine health endpoint did not become ready. Read $engineErr" }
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
