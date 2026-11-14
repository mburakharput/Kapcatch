# Runtime dependency installer for Kapcatch's optional thin setup.
# PackPilot must pin HTTPS URLs and SHA-256 values at build time.
# Never executes downloaded data before hash verification, does not change PATH.
param(
    [ValidateSet('Scan','Install')][string]$Action = 'Scan',
    [Parameter(Mandatory=$true)][string]$InstallDir,
    [Parameter(Mandatory=$true)][string]$ManifestPath,
    [string]$ReportPath = '',
    [switch]$AllowDownload
)
$ErrorActionPreference = 'Stop'
$names = @('ffmpeg','ffprobe','deno')
function Fail([string]$Message) { throw $Message }
function Digest([string]$Path) { (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }
function Is-ValidTool([string]$Path,[string]$Name,[string]$ExpectedDigest) {
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    try {
        if ((Digest $Path) -ne $ExpectedDigest.ToLowerInvariant()) { return $false }
        $flags = if ($Name -eq 'deno') { @('--version') } else { @('-version') }
        $job = Start-Process -FilePath $Path -ArgumentList $flags -PassThru -WindowStyle Hidden -Wait
        return ($job.ExitCode -eq 0)
    } catch { return $false }
}
function Find-CompatibleTool([string]$Name,[string]$ExpectedDigest) {
    # Read-only discovery. Copy only exact pinned binaries; never change PATH.
    $candidates = @(Get-Command ($Name + '.exe') -All -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandType -eq 'Application' } |
        ForEach-Object { $_.Source })
    foreach ($path in ($candidates | Select-Object -Unique)) {
        if (Is-ValidTool $path $Name $ExpectedDigest) { return $path }
    }
    return $null
}
function Manifest-Check([string]$Path) {
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { Fail 'Runtime manifest missing' }
    $config = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($config.schema -ne 1 -or $null -eq $config.tools) { Fail 'Invalid runtime manifest schema' }
    $allowedHosts = @('github.com','objects.githubusercontent.com','release-assets.githubusercontent.com')
    foreach ($name in $names) {
        $item = $config.tools.$name
        if ($null -eq $item) { Fail "Runtime manifest missing: $name" }
        foreach ($field in @('sha256','binary_sha256','url','archive_entry')) {
            if (-not ($item.$field -is [string]) -or [string]::IsNullOrWhiteSpace($item.$field)) {
                Fail "Runtime manifest incomplete: $name.$field"
            }
        }
        if ([string]$item.sha256 -notmatch '^[0-9a-fA-F]{64}$' -or
            [string]$item.binary_sha256 -notmatch '^[0-9a-fA-F]{64}$') {
            Fail "Invalid SHA-256 for $name"
        }
        $url = $null
        if (-not [Uri]::TryCreate([string]$item.url, [UriKind]::Absolute, [ref]$url) -or
            $url.Scheme -ne 'https' -or $url.Host -notin $allowedHosts -or
            $url.UserInfo -or $url.Fragment) { Fail "Untrusted runtime URL: $name" }
        if ($item.archive_entry -notmatch '^[A-Za-z0-9_.\\/-]+$' -or
            $item.archive_entry -match '(^|[\\/])\\.\\.([\\/]|$)') { Fail "Unsafe ZIP entry: $name" }
    }
    return $config
}
$tempDir = $null
try {
    $install = [IO.Path]::GetFullPath($InstallDir)
    $manifest = Manifest-Check $ManifestPath
    $report = @()
    foreach ($name in $names) {
        $item = $manifest.tools.$name
        $target = Join-Path $install ($name + '.exe')
        $found = Is-ValidTool $target $name ([string]$item.binary_sha256)
        $localSource = if ($found) { $null } else { Find-CompatibleTool $name ([string]$item.binary_sha256) }
        $status = if ($found) { 'Mevcut - dogrulandi' } elseif ($localSource) {
            'Bilgisayarda uyumlu - kopyalanacak'
        } else { 'Eksik veya uyumsuz - indirilecek' }
        $report += [pscustomobject]@{ name=$name; status=$status; source=$localSource }
    }
    if ($ReportPath) {
        ($report | ForEach-Object { "$($_.name): $($_.status)" }) | Set-Content -LiteralPath $ReportPath -Encoding ASCII
    }
    $report | ForEach-Object { Write-Host "$($_.name): $($_.status)" }
    if ($Action -eq 'Scan') { exit 0 }
    if (!$AllowDownload -and @($report | Where-Object {$_.status -ne 'Mevcut - dogrulandi'}).Count -gt 0) {
        Fail 'Runtime download requires explicit user approval'
    }
    $tempDir = Join-Path $env:TEMP ('kapcatch-runtime-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    foreach ($entry in $report) {
        if ($entry.status -eq 'Mevcut - dogrulandi') { continue }
        $name = $entry.name
        $item = $manifest.tools.$name
        if ($entry.source) {
            New-Item -ItemType Directory -Path $install -Force | Out-Null
            Copy-Item -LiteralPath $entry.source -Destination (Join-Path $install ($name + '.exe')) -Force
            if (!(Is-ValidTool (Join-Path $install ($name + '.exe')) $name ([string]$item.binary_sha256))) {
                Fail "Local runtime verification failed: $name"
            }
            continue
        }
        $zipPath = Join-Path $tempDir ($name + '.zip')
        $candidate = Join-Path $tempDir ($name + '.exe')
        # Redirects must not leave the trusted hosts. Suppress cross-host redirects.
        Add-Type -AssemblyName System.Net.Http
        $handler = New-Object System.Net.Http.HttpClientHandler
        $handler.AllowAutoRedirect = $false
        $client = New-Object System.Net.Http.HttpClient($handler)
        try {
            $url = [Uri]$item.url
            for ($i=0;$i -lt 5;$i++) {
                $response = $client.GetAsync($url).GetAwaiter().GetResult()
                if ([int]$response.StatusCode -in @(301,302,303,307,308)) {
                    $location = $response.Headers.Location
                    $next = if ($location.IsAbsoluteUri) {$location} else {[Uri]::new($url,$location)}
                    if ($next.Scheme -ne 'https' -or
                        $next.Host -notin @('github.com','objects.githubusercontent.com','release-assets.githubusercontent.com')) {
                        Fail 'Runtime redirect rejected'
                    }
                    $url = $next
                    $response.Dispose()
                    continue
                }
                if (-not $response.IsSuccessStatusCode) { Fail "Runtime download failed: $name" }
                if ($response.Content.Headers.ContentLength -gt 500MB) { Fail 'Runtime download too large' }
                $stream = $response.Content.ReadAsStreamAsync().GetAwaiter().GetResult()
                $output = [IO.File]::Create($zipPath)
                try {
                    $buffer = New-Object byte[] (1024 * 1024)
                    $total = 0L
                    while (($read = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
                        $total += $read
                        if ($total -gt 500MB) { Fail 'Runtime download too large' }
                        $output.Write($buffer, 0, $read)
                    }
                } finally { $output.Dispose(); $stream.Dispose() }
                $response.Dispose()
                break
            }
            if (!(Test-Path $zipPath)) { Fail "Too many redirects: $name" }
        } finally { $client.Dispose(); $handler.Dispose() }
        if ((Digest $zipPath) -ne ([string]$item.sha256).ToLowerInvariant()) {
            Fail "Downloaded archive SHA-256 mismatch: $name"
        }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $archive = [IO.Compression.ZipFile]::OpenRead($zipPath)
        try {
            $selected = @($archive.Entries | Where-Object { $_.FullName -ceq [string]$item.archive_entry })
            if ($selected.Count -ne 1 -or $selected[0].Length -gt 350MB) {
                Fail "Archive entry missing or oversized: $name"
            }
            $source = $selected[0].Open()
            $output = [IO.File]::Create($candidate)
            try { $source.CopyTo($output) } finally { $source.Dispose(); $output.Dispose() }
        } finally { $archive.Dispose() }
        if ((Digest $candidate) -ne ([string]$item.binary_sha256).ToLowerInvariant()) {
            Fail "Runtime executable SHA-256 mismatch: $name"
        }
        if (!(Is-ValidTool $candidate $name ([string]$item.binary_sha256))) {
            Fail "Downloaded runtime cannot start: $name"
        }
        # Only write into the Kapcatch installation directory.
        New-Item -ItemType Directory -Path $install -Force | Out-Null
        Move-Item -LiteralPath $candidate -Destination (Join-Path $install ($name+'.exe')) -Force
    }
    foreach ($name in $names) {
        if (!(Is-ValidTool (Join-Path $install ($name+'.exe')) $name ([string]$manifest.tools.$name.binary_sha256))) {
            Fail "Runtime final verification failed: $name"
        }
    }
    Write-Host 'Kapcatch runtime dependencies verified.'
    exit 0
} catch {
    [Console]::Error.WriteLine('Kapcatch runtime: ' + $_.Exception.Message)
    exit 1
} finally {
    if ($tempDir -and (Test-Path -LiteralPath $tempDir)) {
        Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
