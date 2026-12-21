# Private and reusable test environments; dot-source from verify-source.ps1.
# Never installs packages into the global/system Python.
function Initialize-KapcatchPythonEnvironment {
    param([string]$Root, [switch]$Force)
    $venv = Join-Path $Root '.venv'
    $marker = Join-Path $venv '.kapcatch-deps.sha256'
    $venvPython = Join-Path $venv 'Scripts\python.exe'
    $requirements = Join-Path $Root 'prism-engine\requirements.txt'
    # Prefer the Python selected by setup-python (GitHub runner) or PATH.
    $source = Get-Command python.exe -ErrorAction SilentlyContinue
    $baseCommand = @()
    if ($source) {
        $candidateVersion = & $source.Source -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
        if ($LASTEXITCODE -eq 0 -and $candidateVersion.Trim() -eq '3.12') {
            $baseCommand = @($source.Source)
        }
    }
    if ($baseCommand.Count -eq 0) {
        $launcher = Get-Command py.exe -ErrorAction Stop
        $baseCommand = @($launcher.Source, '-3.12')
    }
    $baseExe = $baseCommand[0]
    $baseArgs = @($baseCommand | Select-Object -Skip 1)
    $identity = & $baseExe @baseArgs -c 'import sys; print(sys.version); print(sys.executable)'
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 is required to create the Kapcatch test environment' }
    $version = & $baseExe @baseArgs -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
    if ($version.Trim() -ne '3.12') { throw "Expected Python 3.12, got $version" }
    $reqHash = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
    $fingerprintInput = ($identity -join '|') + '|' + $reqHash + '|PySide6>=6.8,<7|pytest-qt>=4.4'
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $fingerprint = ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($fingerprintInput)))).Replace('-', '')
    } finally { $sha.Dispose() }
    if (!$Force -and (Test-Path $venvPython) -and (Test-Path $marker) -and
        (Get-Content $marker -Raw).Trim() -eq $fingerprint) {
        Write-Host '[Ortam] Python .venv yeniden kullaniliyor.' -ForegroundColor Cyan
        return $venvPython
    }
    Write-Host '[Ortam] Izole Python 3.12 ortami kuruluyor/guncelleniyor...' -ForegroundColor Cyan
    $backup = Join-Path $Root '.venv-kapcatch-backup'
    if (Test-Path $backup) { throw "Old environment backup exists: $backup" }
    $hadOld = Test-Path $venv
    if ($hadOld) { Move-Item -LiteralPath $venv -Destination $backup }
    try {
        & $baseExe @baseArgs -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
        & $venvPython -m pip install --disable-pip-version-check -r $requirements 'PySide6>=6.8,<7' 'pytest-qt>=4.4'
        if ($LASTEXITCODE -ne 0) { throw 'Kapcatch venv dependency install failed' }
        Set-Content -LiteralPath $marker -Value $fingerprint -Encoding ascii
    } catch {
        if (Test-Path $venv) { Remove-Item -LiteralPath $venv -Force -Recurse }
        if ($hadOld) { Move-Item -LiteralPath $backup -Destination $venv }
        throw
    }
    if ($hadOld) { Remove-Item -LiteralPath $backup -Recurse -Force }
    return $venvPython
}

function Initialize-KapcatchNodeEnvironment {
    param([string]$Root, [switch]$Force)
    $extensionRoot = Join-Path $Root 'prism-extension'
    $lock = Join-Path $extensionRoot 'package-lock.json'
    $marker = Join-Path $extensionRoot 'node_modules\.kapcatch-lock.sha256'
    if (!(Test-Path $lock)) { throw 'package-lock.json is required for npm ci' }
    $npm = Get-Command npm.cmd -ErrorAction Stop
    $node = Get-Command node.exe -ErrorAction Stop
    $nodeVersion = (& $node.Source --version).Trim()
    $hash = (Get-FileHash -LiteralPath $lock -Algorithm SHA256).Hash + '|' + $nodeVersion
    $tools = @('tsc.cmd', 'vite.cmd', 'vitest.cmd')
    $ready = !$Force -and (Test-Path $marker) -and (Get-Content $marker -Raw).Trim() -eq $hash
    foreach ($tool in $tools) {
        if (!(Test-Path (Join-Path $extensionRoot "node_modules\.bin\$tool"))) { $ready = $false }
    }
    if ($ready) {
        Write-Host '[Ortam] node_modules yeniden kullaniliyor.' -ForegroundColor Cyan
        return
    }
    Write-Host '[Ortam] npm ci (kilit dosyasi veya Node surumu degisti).' -ForegroundColor Cyan
    Push-Location $extensionRoot
    try {
        & $npm.Source ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed' }
        Set-Content -LiteralPath $marker -Value $hash -Encoding ascii
    } finally { Pop-Location }
}
