# Post-install payload and motor-health check. No download is initiated.
param([Parameter(Mandatory=$true)][string]$InstallDir,
      [string]$ExpectedVersion='0.4.0-rc1')
$ErrorActionPreference='Stop'
$engine=$null
$previousHome=$env:KLIPIVO_HOME
$isolatedHome=$null
try {
    $install=[IO.Path]::GetFullPath($InstallDir)
    $manifestPath=Join-Path $install 'kapcatch-component-manifest.json'
    if (!(Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
        throw 'Bileşen SHA-256 manifesti eksik'
    }
    $manifest=Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($manifest.version -ne $ExpectedVersion) { throw 'Kurulan bileşen sürümü uyumsuz' }
    $root=$install.TrimEnd('\')+'\'
    foreach ($entry in $manifest.files.PSObject.Properties) {
        $name=[string]$entry.Name
        if (!$name -or [IO.Path]::IsPathRooted($name)) {
            throw 'Bileşen manifestinde mutlak yol yasak'
        }
        $path=[IO.Path]::GetFullPath((Join-Path $install $name))
        if (!$path.StartsWith($root,[StringComparison]::OrdinalIgnoreCase) -or
            !(Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Bileşen eksik veya geçersiz: $name"
        }
        $digest=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
        if ($digest -ne [string]$entry.Value) { throw "Bileşen SHA-256 uyuşmuyor: $name" }
    }
    $motor=Join-Path $install 'prism-motor.exe'
    if (!(Test-Path -LiteralPath $motor -PathType Leaf)) { throw 'Motor EXE eksik' }
    # Ephemeral localhost port avoids clashing with a running test instance.
    $listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $listener.Start()
    $port=$listener.LocalEndpoint.Port
    $listener.Stop()
    # Never start the health-test engine against the real user's task
    # history or security token: that could overwrite live queue state.
    $isolatedHome=Join-Path $env:TEMP ('kapcatch-install-health-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $isolatedHome -Force | Out-Null
    $env:KLIPIVO_HOME=$isolatedHome
    $engine=Start-Process -FilePath $motor -ArgumentList @('--host','127.0.0.1','--port',[string]$port) -WorkingDirectory $install -PassThru -WindowStyle Hidden
    $tokenPath=Join-Path $isolatedHome 'engine-token'
    $good=$false
    for ($i=0;$i -lt 45;$i++) {
        if ($engine.HasExited) { throw 'Motor sağlık kontrolünden önce kapandı' }
        try {
            if (Test-Path -LiteralPath $tokenPath -PathType Leaf) {
                $token=(Get-Content -LiteralPath $tokenPath -Raw).Trim()
                if ($token) {
                    $status=Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/health" -Headers @{'X-Prism-Token'=$token} -TimeoutSec 2
                    if ($status.status -eq 'ok') { $good=$true; break }
                }
            }
        } catch { }
        Start-Sleep -Milliseconds 250
    }
    if (!$good) { throw 'Kurulan motor sağlık testi başarısız' }
    Write-Host "Kapcatch SHA-256 and motor health verified on port $port"
    exit 0
} catch {
    [Console]::Error.WriteLine('Kapcatch kurulum doğrulaması başarısız: '+$_.Exception.Message)
    exit 1
} finally {
    if ($engine -and !$engine.HasExited) {
        Stop-Process -Id $engine.Id -Force -ErrorAction SilentlyContinue
        try { $engine.WaitForExit(5000) | Out-Null } catch { }
    }
    $env:KLIPIVO_HOME=$previousHome
    if ($isolatedHome -and (Test-Path -LiteralPath $isolatedHome -PathType Container)) {
        Remove-Item -LiteralPath $isolatedHome -Recurse -Force -ErrorAction SilentlyContinue
    }
}
