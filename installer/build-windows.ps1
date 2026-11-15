# Kapcatch: build application binaries only. Setup is handled by build-setup.ps1.
param(
    [string]$Version = '',
    [string]$Publisher = 'Kapcatch',
    [string]$ProductName = 'Kapcatch',
    [string]$FileDescription = 'Kapcatch',
    [string]$IconPath = '',
    [switch]$UseInstalledDependencies,
    [switch]$AllowUnsignedLocalBuild,
    [string]$SignReleaseThumbprint = ''
)
if ($Version -notmatch '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-rc[1-9][0-9]*)?$') {
  throw 'Invalid or missing -Version; expected MAJOR.MINOR.PATCH[-rcN]'
}
foreach ($part in (($Version -replace '-rc','.') -split '\.')) {
  if ([int64]::Parse($part) -gt 65535) { throw 'Windows version fields must be <= 65535' }
}
if ($SignReleaseThumbprint -and $SignReleaseThumbprint -notmatch '^[A-Fa-f0-9]{40}$') {
  throw 'Signing certificate thumbprint must be 40 hexadecimal characters'
}
$signTool = $null
if ($SignReleaseThumbprint) {
  $signTool = Get-Command signtool.exe -ErrorAction SilentlyContinue
  if (!$signTool) { throw 'Windows SDK signtool.exe is required for code signing' }
  $certificate = Get-ChildItem Cert:\CurrentUser\My | Where-Object {
    $_.Thumbprint -eq $SignReleaseThumbprint -and $_.HasPrivateKey
  } | Select-Object -First 1
  if (!$certificate) { throw 'Code signing certificate/private key unavailable' }
}
function Sign-KapcatchPayload([string]$File) {
  if (!$SignReleaseThumbprint) { return }
  & $signTool.Source sign /sha1 $SignReleaseThumbprint /fd SHA256 /tr https://timestamp.digicert.com /td SHA256 $File
  if ($LASTEXITCODE -ne 0) { throw "Signing failed: $File" }
  $result = Get-AuthenticodeSignature -LiteralPath $File
  if ($result.Status -ne 'Valid' -or $result.SignerCertificate.Thumbprint -ne $SignReleaseThumbprint) {
    throw "Authenticode validation failed: $File"
  }
}

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$engine = Join-Path $root 'prism-engine'
$ext = Join-Path $root 'prism-extension'
$target = Join-Path $root 'dist'
$metadataDir = Join-Path $root 'build-metadata'
# Mandatory -Version must fail BEFORE dependencies, tests or any output change.
# PackPilot can customize Windows Properties before any PyInstaller execution.
$resourceArgs = @((Join-Path $root 'installer\write-build-version.py'),
  '--version', $Version, '--output', $metadataDir,
  '--publisher', $Publisher, '--product-name', $ProductName,
  '--file-description', $FileDescription)
python @resourceArgs
if ($LASTEXITCODE -ne 0) { throw 'Invalid -Version; build cancelled before dependency installation' }
$resolvedIcon = Join-Path $root 'branding\kapcatch.ico'
if ($IconPath) {
  $resolvedIcon = [IO.Path]::GetFullPath($IconPath)
  if (!(Test-Path -LiteralPath $resolvedIcon -PathType Leaf) -or
      [IO.Path]::GetExtension($resolvedIcon) -ne '.ico') {
    throw 'Invalid -IconPath: an existing .ico file is required before build'
  }
}
# Keep the dynamically generated extension metadata limited to the build process.
$env:KAPCATCH_BUILD_VERSION = $Version
$env:KAPCATCH_WINDOWS_VERSION_FILE = Join-Path $metadataDir 'windows-version.txt'
# Fail before packaging if the complete local source regression is broken.
# No cloud runner or GitHub Actions is required.
$checkArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
               (Join-Path $root 'installer\verify-source.ps1'))
if (!$UseInstalledDependencies) { $checkArgs += '-InstallDependencies' }
& powershell.exe @checkArgs
if ($LASTEXITCODE -ne 0) { throw 'Local source verification failed; Windows package aborted' }
# A clean dist prevents stale DLLs/EXEs and previous extensions being packaged.
# Preserve any previous build alongside dist; never copy it into a new Setup.
if (Test-Path -LiteralPath $target) {
  $existing = Get-Item -LiteralPath $target -Force
  if ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw 'Refusing to replace a reparse-linked dist directory'
  }
  if (!$existing.PSIsContainer) { throw 'dist output path is not a directory' }
  $backup = Join-Path ([IO.Path]::GetTempPath()) ('Kapcatch-dist-previous-' + [guid]::NewGuid().ToString('N'))
  Move-Item -LiteralPath $target -Destination $backup
}
New-Item -ItemType Directory -Force -Path $target | Out-Null
Push-Location $ext
try {
  if (!$UseInstalledDependencies) { npm.cmd ci; if ($LASTEXITCODE -ne 0) { throw 'npm ci failed' } }
  npm.cmd run typecheck
  if ($LASTEXITCODE -ne 0) { throw 'typecheck failed' }
  npm.cmd test
  if ($LASTEXITCODE -ne 0) { throw 'tests failed' }
  npm.cmd run build
  if ($LASTEXITCODE -ne 0) { throw 'build failed' }
  Copy-Item (Join-Path $ext 'dist') (Join-Path $target 'extension') -Recurse -Force
} finally { Pop-Location }
Push-Location $engine
try {
  if (!$UseInstalledDependencies) { python -m pip install -r requirements.txt pyinstaller; if ($LASTEXITCODE -ne 0) { throw 'Python dependencies failed' } }
  python -m unittest tests.test_persistence_regression tests.test_ytdlp_command_fix tests.test_consent tests.test_processing tests.test_x_formats -v
  if ($LASTEXITCODE -ne 0) {throw 'Engine tests failed'}
  python -m PyInstaller --noconfirm --clean prism-motor.spec
  if ($LASTEXITCODE -ne 0) { throw 'motor build failed' }
  $sourceVersion = python -m yt_dlp --version
  if ($LASTEXITCODE -ne 0) { throw 'Cannot determine source yt-dlp version' }
  $bundledVersion = & '.\dist\prism-motor\prism-motor.exe' --yt-dlp-cli --version
  if ($LASTEXITCODE -ne 0 -or "$bundledVersion" -ne "$sourceVersion") { throw 'Bundled yt-dlp version mismatch' }
  $impersonateTargets = & '.\dist\prism-motor\prism-motor.exe' --yt-dlp-cli --list-impersonate-targets
  if ($LASTEXITCODE -ne 0 -or !($impersonateTargets | Select-String 'curl_cffi')) {
    throw 'Bundled curl_cffi is missing'
  }
  Write-Host "Bundled yt-dlp: $bundledVersion"
  Copy-Item -Path (Join-Path $engine 'dist\prism-motor\*') -Destination $target -Recurse -Force
} finally { Pop-Location }
Push-Location (Join-Path $root 'native-messaging')
try {
  python -m PyInstaller --noconfirm --clean --onefile --hidden-import video_tools --hidden-import social_video_tools --add-data "..\protocol\bridge-contract.json;protocol" --name prism-native-host --version-file "$env:KAPCATCH_WINDOWS_VERSION_FILE" native_host.py
  if ($LASTEXITCODE -ne 0) { throw 'native host build failed' }
  Copy-Item (Join-Path (Get-Location) 'dist\prism-native-host.exe') (Join-Path $target 'prism-native-host.exe') -Force
} finally { Pop-Location }
foreach ($tool in @('ffmpeg','ffprobe','deno')) {
 $command=Get-Command $tool -ErrorAction Stop
 $file=Get-Item -LiteralPath $command.Source
 $path=if($file.LinkTarget){$file.LinkTarget}else{$file.FullName}
 Copy-Item -LiteralPath $path -Destination (Join-Path $target "$tool.exe") -Force
}
# Only PackPilot's PUBLIC Ed25519 key is embedded, never its private key.
$pilotConfig = Get-Content -LiteralPath (Join-Path $root 'release-config.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ([string]$pilotConfig.signing_public_key -and [string]$pilotConfig.signing_public_key -notmatch '^[0-9A-Fa-f]{64}$') {
  throw 'PackPilot Ed25519 signing_public_key must be 64 hex characters'
}
if (-not [string]$pilotConfig.signing_public_key -and -not $AllowUnsignedLocalBuild) {
  throw 'PackPilot Ed25519 açık anahtarı tanımlı değil. Önce release-config.json signing_public_key alanını gerçek PackPilot açık anahtarıyla eşleştirin. Yalnız yerel imzasız deneme için -AllowUnsignedLocalBuild kullanın.'
}
# PackPilot consumes the build-specific metadata, not the tracked default version.
$buildRelease = $pilotConfig | ConvertTo-Json -Depth 8 | ConvertFrom-Json
$buildRelease.version = $Version
$buildRelease | ConvertTo-Json -Depth 8 |
  Set-Content -LiteralPath (Join-Path $target 'release-config.json') -Encoding UTF8
$signerDir = $metadataDir
$channelPath = Join-Path $signerDir 'update-channel.json'
@{repository=[string]$pilotConfig.repository;
  asset_prefix=[string]$pilotConfig.asset_prefix;
  tag_prefix=[string]$pilotConfig.tag_prefix;
  signing_public_key=[string]$pilotConfig.signing_public_key} |
    ConvertTo-Json -Depth 3 | Set-Content -LiteralPath $channelPath -Encoding UTF8
$releaseVersion = $Version
$versionPath = Join-Path $metadataDir 'app-version.json'
foreach ($exe in @('prism-motor.exe','prism-native-host.exe')) {
    Sign-KapcatchPayload (Join-Path $target "$exe")
}
# Modern PySide6 desktop, shipped alongside the existing motor.
if (!$UseInstalledDependencies) {
  python -m pip install "PySide6>=6.8,<7"
  if ($LASTEXITCODE -ne 0) { throw 'PySide6 dependency installation failed' }
}
python -c "import PySide6"
if ($LASTEXITCODE -ne 0) { throw 'PySide6 is missing; rerun without -UseInstalledDependencies' }
Push-Location (Join-Path $root 'desktop')
try {
  python -m PyInstaller --noconfirm --clean --onefile --windowed --name Kapcatch --version-file "$env:KAPCATCH_WINDOWS_VERSION_FILE" --icon "$resolvedIcon" --add-data "..\branding\kapcatch.png;branding" --add-data "${channelPath};." --add-data "${versionPath};." kapcatch_qt.py
  if ($LASTEXITCODE -ne 0) {throw 'desktop build failed'}
  Copy-Item -LiteralPath (Join-Path (Get-Location) 'dist\Kapcatch.exe') -Destination (Join-Path $target 'Kapcatch.exe') -Force
} finally { Pop-Location }
Sign-KapcatchPayload (Join-Path $target 'Kapcatch.exe')
# Record component hashes after all payloads exist; the desktop doctor uses
# these for local installation consistency checks (not code-signature trust).
$manifestFiles = [ordered]@{
  'Kapcatch.exe' = (Join-Path $target 'Kapcatch.exe')
  'prism-motor.exe' = (Join-Path $target 'prism-motor.exe')
  'prism-native-host.exe' = (Join-Path $target 'prism-native-host.exe')
  'ffmpeg.exe' = (Join-Path $target 'ffmpeg.exe')
  'ffprobe.exe' = (Join-Path $target 'ffprobe.exe')
  'deno.exe' = (Join-Path $target 'deno.exe')
  'extension/manifest.json' = (Join-Path $target 'extension\manifest.json')
}
$payloadHashes = [ordered]@{}
foreach ($item in $manifestFiles.GetEnumerator()) {
  if (!(Test-Path -LiteralPath $item.Value -PathType Leaf)) {
    throw "Required build component missing: $($item.Key)"
  }
  $payloadHashes[$item.Key] = (Get-FileHash -LiteralPath $item.Value -Algorithm SHA256).Hash.ToLowerInvariant()
}
$manifest = [ordered]@{ version=$releaseVersion; files=$payloadHashes }
$manifestPath = Join-Path $target 'kapcatch-component-manifest.json'
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath -Encoding utf8
# Copy runtime resources into the flat, directly runnable dist directory.
New-Item -ItemType Directory -Force -Path (Join-Path $target 'licenses') | Out-Null
Copy-Item -Path (Join-Path $root 'licenses\*') -Destination (Join-Path $target 'licenses') -Force
Copy-Item -LiteralPath (Join-Path $metadataDir 'build-info.json') -Destination (Join-Path $target 'build-info.json') -Force
# The source accepts its tracked release metadata; staged acceptance uses the
# requested build version rather than a hard-coded release-config version.
python (Join-Path $root 'installer\accept-build.py') --mode stage --stage $target --root $root --version $Version
if ($LASTEXITCODE -ne 0) { throw 'Shared Kapcatch/PackPilot stage acceptance failed' }
Write-Host "Kapcatch $Version executable and runtime: $target" -ForegroundColor Green
Write-Host 'Setup creation is separate: installer\build-setup.ps1' -ForegroundColor Yellow
