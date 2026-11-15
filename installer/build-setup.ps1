# Installer and publication artifacts are separate from application compilation.
param(
  [Parameter(Mandatory=$true)][string]$Version,
  [ValidateSet('offline','online','both')][string]$Mode = 'offline',
  [string]$RuntimeManifestPath = '',
  [string]$SignReleaseThumbprint = ''
)
$ErrorActionPreference = 'Stop'
if ($Version -notmatch '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-rc[1-9][0-9]*)?$') {
  throw 'Invalid or missing -Version'
}
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$target = Join-Path $root 'dist'
$metadata = Join-Path $target 'build-info.json'
if (!(Test-Path -LiteralPath $metadata -PathType Leaf)) { throw 'Run build-windows.ps1 -Version first' }
$built = Get-Content -LiteralPath $metadata -Raw -Encoding UTF8 | ConvertFrom-Json
if ([string]$built.version -ne $Version) { throw 'Setup version differs from built application version' }
python (Join-Path $root 'installer\accept-build.py') --mode stage --stage $target --root $root --version $Version
if ($LASTEXITCODE -ne 0) { throw 'Dist acceptance failed' }
$releaseVersion = $Version
$setupBase = 'Kapcatch-Setup-' + ($Version -replace '-rc([0-9]+)$','-RC$1')
$sourceBase = 'Kapcatch-' + ($Version -replace '-rc([0-9]+)$','-RC$1') + '-Source.zip'
if (($Mode -ne 'offline') -and !$RuntimeManifestPath) { throw 'Online Setup requires pinned -RuntimeManifestPath' }
if ($RuntimeManifestPath) {
  $runtimeConfig = [IO.Path]::GetFullPath($RuntimeManifestPath)
  if (!(Test-Path -LiteralPath $runtimeConfig -PathType Leaf)) { throw 'Pinned runtime manifest missing' }
  $pinned = Get-Content -LiteralPath $runtimeConfig -Raw -Encoding UTF8 | ConvertFrom-Json
  if ($pinned.schema -ne 1 -or !$pinned.tools) { throw 'Pinned runtime manifest invalid' }
  foreach ($name in @('ffmpeg','ffprobe','deno')) {
    $record = $pinned.tools.$name
    $binary = Join-Path $target "$name.exe"
    if (!$record -or [string]$record.binary_sha256 -notmatch '^[0-9a-fA-F]{64}$' -or
        (Get-FileHash -LiteralPath $binary -Algorithm SHA256).Hash -ne [string]$record.binary_sha256) {
      throw "Pinned binary SHA-256 mismatch: $name"
    }
  }
  Copy-Item -LiteralPath $runtimeConfig -Destination (Join-Path $target 'runtime-assets.json') -Force
  powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'installer\resolve-runtime.ps1') -Action Scan -InstallDir $target -ManifestPath (Join-Path $target 'runtime-assets.json')
  if ($LASTEXITCODE -ne 0) { throw 'Pinned runtime metadata rejected' }
}
if ($SignReleaseThumbprint -and $SignReleaseThumbprint -notmatch '^[A-Fa-f0-9]{40}$') {
  throw 'Invalid Authenticode thumbprint'
}
function Sign-KapcatchPayload([string]$File) {
  if (!$SignReleaseThumbprint) { return }
  $signTool=Get-Command signtool.exe -ErrorAction Stop
  & $signTool.Source sign /sha1 $SignReleaseThumbprint /fd SHA256 /tr https://timestamp.digicert.com /td SHA256 $File
  if ($LASTEXITCODE -ne 0) { throw "Authenticode signing failed: $File" }
  $result=Get-AuthenticodeSignature -LiteralPath $File
  if ($result.Status -ne 'Valid' -or $result.SignerCertificate.Thumbprint -ne $SignReleaseThumbprint) {
    throw "Authenticode verification failed: $File"
  }
}

# Compile the release installer after all payload checks succeed.
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if(!$compiler) {
  $standard = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "$env:USERPROFILE\AppData\Local\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe")
  $compiler = $standard | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
} else { $compiler = $compiler.Source }
if($compiler) {
  $previousVersion=$env:KAPCATCH_RELEASE_VERSION
  $previousBase=$env:KAPCATCH_SETUP_BASENAME
  $originalInstallMode=$env:KAPCATCH_INSTALL_MODE
  try {
    $env:KAPCATCH_RELEASE_VERSION=$releaseVersion
    $env:KAPCATCH_SETUP_BASENAME=$setupBase
    $env:KAPCATCH_INSTALL_MODE='offline'
    if ($Mode -ne 'online') { & $compiler (Join-Path $root 'installer\Kapcatch-Windows.iss') }
    if ($Mode -ne 'online' -and $LASTEXITCODE -ne 0) {throw 'Inno Setup package build failed'}
  } finally {
    $env:KAPCATCH_RELEASE_VERSION=$previousVersion
    $env:KAPCATCH_SETUP_BASENAME=$previousBase
    $env:KAPCATCH_INSTALL_MODE=$originalInstallMode
  }
  if ($Mode -ne 'online') { Write-Host "Offline installer: $root\release\$setupBase.exe" -ForegroundColor Green }
  if ($Mode -ne 'offline') {
    $onlineBase = $setupBase + '-Online'
    $previousMode = $env:KAPCATCH_INSTALL_MODE
    try {
      $env:KAPCATCH_RELEASE_VERSION = $releaseVersion
      $env:KAPCATCH_INSTALL_MODE = 'online'
      $env:KAPCATCH_SETUP_BASENAME = $onlineBase
      & $compiler (Join-Path $root 'installer\Kapcatch-Windows.iss')
      if ($LASTEXITCODE -ne 0) { throw 'Online Inno Setup build failed' }
    } finally {
      $env:KAPCATCH_INSTALL_MODE = $previousMode
      $env:KAPCATCH_SETUP_BASENAME = $previousBase
      $env:KAPCATCH_RELEASE_VERSION = $previousVersion
    }
    Write-Host "Online installer: $root\release\$onlineBase.exe" -ForegroundColor Green
  }
} else {
  throw 'Inno Setup 6 not found. The release installer was not created.'
}

# Sign the final installer before calculating release SHA-256 sums.
if ($Mode -ne 'online') { Sign-KapcatchPayload (Join-Path $root "release\$setupBase.exe") }
if ($Mode -ne 'offline') {
  Sign-KapcatchPayload (Join-Path $root "release\$onlineBase.exe")
}

# PackPilot owns Ed25519 signing and publication. Record local evidence only.
$releasePath = Join-Path $root 'release'
New-Item -ItemType Directory -Path $releasePath -Force | Out-Null
$artifacts = @()
if ($Mode -ne 'online') { $artifacts += (Join-Path $releasePath "$setupBase.exe") }
if ($Mode -ne 'offline') { $artifacts += (Join-Path $releasePath "$onlineBase.exe") }
$shaEntries = @(foreach ($item in $artifacts) {
  if (!(Test-Path -LiteralPath $item -PathType Leaf)) { throw "Missing Setup: $item" }
  $hash = (Get-FileHash -LiteralPath $item -Algorithm SHA256).Hash.ToLowerInvariant()
  "$hash  $(Split-Path $item -Leaf)"
})
$shaEntries | Set-Content -LiteralPath (Join-Path $releasePath 'SHA256SUMS.txt') -Encoding ASCII
Write-Host "Kapcatch $Version setup package(s) built in $releasePath" -ForegroundColor Green
Write-Host 'Do not publish until install, rollback and browser acceptance pass.' -ForegroundColor Yellow
