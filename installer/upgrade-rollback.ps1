# Restore an explicitly backed-up Kapcatch installation on failed upgrade.
# Used by Inno Setup failure cleanup; NEVER touches user profile/download data.
param(
    [Parameter(Mandatory=$true)][string]$InstallDir,
    [switch]$Commit
)
$ErrorActionPreference='Stop'
$root=Join-Path $env:LOCALAPPDATA 'Kapcatch\upgrade-backups'
$marker=Join-Path $root 'pending-upgrade.json'
if (!(Test-Path -LiteralPath $marker -PathType Leaf)) { exit 0 }
try {
    $pending=Get-Content -LiteralPath $marker -Raw -Encoding UTF8 | ConvertFrom-Json
    $install=[IO.Path]::GetFullPath($InstallDir).TrimEnd('\')
    $record=[IO.Path]::GetFullPath([string]$pending.install_dir).TrimEnd('\')
    if (-not [string]::Equals($install,$record,[StringComparison]::OrdinalIgnoreCase)) {
        throw 'Yedek kaydı başka bir kurulum dizinine ait'
    }
    $backup=[IO.Path]::GetFullPath([string]$pending.backup_dir).TrimEnd('\')
    $parent=[IO.Path]::GetFullPath($root).TrimEnd('\')+'\'
    if (!$backup.StartsWith($parent,[StringComparison]::OrdinalIgnoreCase) -or
        !(Test-Path -LiteralPath $backup -PathType Container)) {
        throw 'Geri dönüş yedeği doğrulanamadı'
    }
    if ($Commit) {
        Remove-Item -LiteralPath $marker -Force
        Write-Host 'Kapcatch upgrade committed; backup retained for recovery.'
        exit 0
    }
    $running=@(Get-Process -Name 'Kapcatch','prism-motor','prism-native-host' -ErrorAction SilentlyContinue | Where-Object {
        try {
            $_.Path -and [IO.Path]::GetFullPath($_.Path).StartsWith(
                $install+'\',[StringComparison]::OrdinalIgnoreCase)
        } catch { $false }
    })
    if ($running.Count -gt 0) { throw 'Kurulum dosyaları çalışırken otomatik geri dönüş yapılamaz' }
    $mustHave=@('Kapcatch.exe','prism-motor.exe','prism-native-host.exe')
    foreach ($name in $mustHave) {
        if (!(Test-Path -LiteralPath (Join-Path $backup $name) -PathType Leaf)) {
            throw "Yedek eksik: $name"
        }
    }
    $quarantine=$install+'.failed-'+[guid]::NewGuid().ToString('N').Substring(0,8)
    $moved=$false
    if (Test-Path -LiteralPath $install -PathType Container) {
        Move-Item -LiteralPath $install -Destination $quarantine -ErrorAction Stop
        $moved=$true
    }
    try {
        New-Item -ItemType Directory -Path $install -Force | Out-Null
        Copy-Item -Path (Join-Path $backup '*') -Destination $install -Recurse -Force -ErrorAction Stop
        foreach ($name in $mustHave) {
            $original=(Get-FileHash -LiteralPath (Join-Path $backup $name) -Algorithm SHA256).Hash
            $restored=(Get-FileHash -LiteralPath (Join-Path $install $name) -Algorithm SHA256).Hash
            if ($original -ne $restored) { throw "Geri dönüş dosyası doğrulanamadı: $name" }
        }
        Remove-Item -LiteralPath $marker -Force
        Write-Host "Previous Kapcatch restored from $backup"
    } catch {
        if (Test-Path -LiteralPath $install) {
            Remove-Item -LiteralPath $install -Recurse -Force -ErrorAction SilentlyContinue
        }
        if ($moved -and (Test-Path -LiteralPath $quarantine)) {
            Move-Item -LiteralPath $quarantine -Destination $install -ErrorAction Stop
        }
        throw
    }
} catch {
    [Console]::Error.WriteLine('Kapcatch geri dönüş başarısız: '+$_.Exception.Message)
    exit 1
}
