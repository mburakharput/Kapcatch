# Kapcatch installer preflight. Abort rather than overwrite a locked DLL.
# Runs only after the user explicitly starts a Windows upgrade.
param([Parameter(Mandatory=$true)][string]$InstallDir)
$ErrorActionPreference = 'Stop'

function Fail([string]$message) {
    [Console]::Error.WriteLine($message)
    exit 1
}

try {
    $install = [IO.Path]::GetFullPath($InstallDir).TrimEnd('\')
    if (!(Test-Path -LiteralPath $install -PathType Container)) {
        Write-Host 'New installation - no old payload to protect.'
        exit 0
    }
    $running = @(Get-Process -Name 'prism-motor','prism-native-host','Kapcatch' -ErrorAction SilentlyContinue | Where-Object {
        try {
            $path = $_.Path
            $path -and [IO.Path]::GetFullPath($path).StartsWith($install + '\',[StringComparison]::OrdinalIgnoreCase)
        } catch { $false }
    })
    $motor = @($running | Where-Object { $_.ProcessName -eq 'prism-motor' })
    if ($motor.Count -gt 0) {
        $tokenFile = Join-Path $HOME '.prism\engine-token'
        if (!(Test-Path -LiteralPath $tokenFile)) {
            Fail 'Motor çalışıyor fakat güvenlik belirteci bulunamadı. Kurulum iptal edildi.'
        }
        $token = (Get-Content -LiteralPath $tokenFile -Raw).Trim()
        if (!$token) { Fail 'Motorun güvenlik belirteci boş; kurulum engellendi.' }
        $headers = @{'X-Prism-Token'=$token}
        try {
            $tasks = @(Invoke-RestMethod -Uri 'http://127.0.0.1:9999/api/tasks' -Headers $headers -TimeoutSec 5)
        } catch {
            Fail 'Çalışan motorun görevleri doğrulanamadı. Motoru güvenle kapatıp tekrar deneyin.'
        }
        $active = @($tasks | Where-Object { $_.status -in @('pending','downloading','processing') })
        if ($active.Count -gt 0) {
            Fail "Aktif indirmeler var ($($active.Count)). İşlemler bitmeden Kapcatch güncellenemez."
        }
        try {
            Invoke-RestMethod -Method POST -Uri 'http://127.0.0.1:9999/api/update/prepare' -Headers $headers -ContentType 'application/json' -Body '{}' -TimeoutSec 5 | Out-Null
        } catch {
            Fail 'Motor güncelleme kilidini onaylamadı. Kurulum iptal edildi.'
        }
    }
    # Do not terminate unrelated browser processes or other installations.
    foreach ($process in $running) {
        try {
            if ($process.ProcessName -eq 'Kapcatch') {
                $null = $process.CloseMainWindow()
                if ($process.WaitForExit(5000)) { continue }
            }
            Stop-Process -Id $process.Id -Force -ErrorAction Stop
            $process.WaitForExit(5000) | Out-Null
            if (!$process.HasExited) {
                Fail "Kilitli süreç sonlandırılamadı: $($process.ProcessName)"
            }
        } catch {
            Fail "Çalışan bileşen kapatılamadı: $($process.ProcessName). Kurulumu tekrar deneyin."
        }
    }
    $backupRoot = Join-Path $env:LOCALAPPDATA 'Kapcatch\upgrade-backups'
    New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
    $backup = Join-Path $backupRoot ('before-upgrade-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8))
    New-Item -ItemType Directory -Path $backup -Force | Out-Null
    Copy-Item -Path (Join-Path $install '*') -Destination $backup -Recurse -Force -ErrorAction Stop
    # A successful preflight must leave a durable recovery pointer.
    # Setup commits this pointer only after component+health verification.
    $marker = Join-Path $backupRoot 'pending-upgrade.json'
    $pending = @{ install_dir = $install; backup_dir = $backup;
                  recorded_utc = [DateTime]::UtcNow.ToString('o') }
    $tempMarker = $marker + '.tmp'
    try {
        $pending | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $tempMarker -Encoding UTF8
        Move-Item -LiteralPath $tempMarker -Destination $marker -Force
    } finally {
        Remove-Item -LiteralPath $tempMarker -Force -ErrorAction SilentlyContinue
    }
    Write-Host "Previous Kapcatch payload backed up: $backup"
    exit 0
} catch {
    Fail ('Kapcatch güvenli yükseltme hazırlığı başarısız: ' + $_.Exception.Message)
}
