# Build from editable source on Windows 10/11. No publication or registration.
param(
    [switch]$UseInstalledDependencies,
    [string]$SignReleaseThumbprint = ''
)
# Signing is opt-in and requires a real, installed code-signing certificate.
# No private key is ever stored in the repository or build output.
if ($SignReleaseThumbprint -and $SignReleaseThumbprint -notmatch '^[A-Fa-f0-9]{40}
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$engine = Join-Path $root 'prism-engine'
$ext = Join-Path $root 'prism-extension'
$target = Join-Path $root 'build-windows'
# Fail before packaging if the complete local source regression is broken.
# No cloud runner or GitHub Actions is required.
$checkArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
               (Join-Path $root 'installer\verify-source.ps1'))
if (!$UseInstalledDependencies) { $checkArgs += '-InstallDependencies' }
& powershell.exe @checkArgs
if ($LASTEXITCODE -ne 0) { throw 'Local source verification failed; Windows package aborted' }
New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach ($name in @('extension','motor')) {
 $item=Join-Path $target $name
 if(Test-Path -LiteralPath $item) {
  $resolved=(Resolve-Path -LiteralPath $item).Path
  if(!$resolved.StartsWith($root+'\',[StringComparison]::OrdinalIgnoreCase)) {throw 'Unsafe output path'}
  Move-Item -LiteralPath $resolved -Destination ($resolved+'.previous-'+[guid]::NewGuid().ToString('N'))
 }
}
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
  Copy-Item (Join-Path $engine 'dist\prism-motor') (Join-Path $target 'motor') -Recurse -Force
} finally { Pop-Location }
Push-Location (Join-Path $root 'native-messaging')
try {
  python -m PyInstaller --noconfirm --clean --onefile --hidden-import video_tools --hidden-import social_video_tools --add-data "..\protocol\bridge-contract.json;protocol" --name prism-native-host --version-file ..\branding\windows-version.txt native_host.py
  if ($LASTEXITCODE -ne 0) { throw 'native host build failed' }
  Copy-Item (Join-Path (Get-Location) 'dist\prism-native-host.exe') (Join-Path $target 'motor\prism-native-host.exe') -Force
} finally { Pop-Location }
foreach ($tool in @('ffmpeg','ffprobe','deno')) {
 $command=Get-Command $tool -ErrorAction Stop
 $file=Get-Item -LiteralPath $command.Source
 $path=if($file.LinkTarget){$file.LinkTarget}else{$file.FullName}
 Copy-Item -LiteralPath $path -Destination (Join-Path $target "motor\$tool.exe") -Force
}
# Embed a trusted signer pin in the desktop EXE at build time, never fetch it
# from a potentially altered GitHub release. Unsigned local RC builds get an
# empty pin and cannot execute downloaded installers.
$signerDir = Join-Path $target 'signing-metadata'
New-Item -ItemType Directory -Path $signerDir -Force | Out-Null
$pinPath = Join-Path $signerDir 'trusted-update-signers.json'
$pins = if ($SignReleaseThumbprint) { @($SignReleaseThumbprint.ToUpperInvariant()) } else { @() }
@{sha1Thumbprints=$pins} | ConvertTo-Json -Depth 3 |
    Set-Content -LiteralPath $pinPath -Encoding UTF8
$releaseMetadata = Get-Content -LiteralPath (Join-Path $root 'RELEASE-INFO.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if (![string]$releaseMetadata.version -or [string]$releaseMetadata.version -notmatch '^\d+\.\d+\.\d+(-rc\d+)?
# Sign executable payloads before computing installed SHA-256 manifests.
foreach ($exe in @('prism-motor.exe','prism-native-host.exe')) {
    Sign-KapcatchPayload (Join-Path $target "motor\$exe")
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
  python -m PyInstaller --noconfirm --clean --onefile --windowed --name Kapcatch --version-file ..\branding\windows-version.txt --icon ..\branding\kapcatch.ico --add-data "..\branding\kapcatch.png:branding" --add-data "${pinPath}:." --add-data "${versionPath}:." kapcatch_qt.py
  if ($LASTEXITCODE -ne 0) {throw 'desktop build failed'}
  New-Item -ItemType Directory -Force -Path (Join-Path $target 'desktop') | Out-Null
  Copy-Item -LiteralPath (Join-Path (Get-Location) 'dist\Kapcatch.exe') -Destination (Join-Path $target 'desktop\Kapcatch.exe') -Force
} finally { Pop-Location }
Sign-KapcatchPayload (Join-Path $target 'desktop\Kapcatch.exe')
# Record component hashes after all payloads exist; the desktop doctor uses
# these for local installation consistency checks (not code-signature trust).
$manifestFiles = [ordered]@{
  'Kapcatch.exe' = (Join-Path $target 'desktop\Kapcatch.exe')
  'prism-motor.exe' = (Join-Path $target 'motor\prism-motor.exe')
  'prism-native-host.exe' = (Join-Path $target 'motor\prism-native-host.exe')
  'ffmpeg.exe' = (Join-Path $target 'motor\ffmpeg.exe')
  'ffprobe.exe' = (Join-Path $target 'motor\ffprobe.exe')
  'deno.exe' = (Join-Path $target 'motor\deno.exe')
  'extension/manifest.json' = (Join-Path $target 'extension\manifest.json')
}
$payloadHashes = [ordered]@{}
foreach ($item in $manifestFiles.GetEnumerator()) {
  if (!(Test-Path -LiteralPath $item.Value -PathType Leaf)) {
    throw "Required build component missing: $($item.Key)"
  }
  $payloadHashes[$item.Key] = (Get-FileHash -LiteralPath $item.Value -Algorithm SHA256).Hash.ToLowerInvariant()
}
$manifest = [ordered]@{ version='0.4.0-rc1'; files=$payloadHashes }
$manifestPath = Join-Path $target 'motor\kapcatch-component-manifest.json'
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath -Encoding utf8
Write-Host "Built outputs in $target" -ForegroundColor Green
# Compile the release installer after all payload checks succeed.
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if(!$compiler) {
  $standard = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "$env:USERPROFILE\AppData\Local\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe")
  $compiler = $standard | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
} else { $compiler = $compiler.Source }
if($compiler) {
  & $compiler (Join-Path $root 'installer\Kapcatch-Windows.iss')
  if ($LASTEXITCODE -ne 0) {throw 'Inno Setup package build failed'}
  Write-Host "Windows installer: $root\release\Kapcatch-Setup-0.4.0-RC1.exe" -ForegroundColor Green
} else {
  throw 'Inno Setup 6 not found. The release installer was not created.'
}

# Sign the final Inno Setup EXE; signing after creating SHA256SUMS would
# invalidate checksums, so do this before release evidence is generated.
Sign-KapcatchPayload (Join-Path $root 'release\Kapcatch-Setup-0.4.0-RC1.exe')
# Local deliverables only. This does not publish a GitHub release.
$releasePath=Join-Path $root 'release'
$setupPath=Join-Path $releasePath 'Kapcatch-Setup-0.4.0-RC1.exe'
if (!(Test-Path -LiteralPath $setupPath -PathType Leaf)) {
  throw 'Setup EXE was not produced; release evidence cannot be created.'
}
$extensionRelease=Join-Path $releasePath 'extension'
if (Test-Path -LiteralPath $extensionRelease) {
  Remove-Item -LiteralPath $extensionRelease -Force -Recurse
}
Copy-Item -LiteralPath (Join-Path $target 'extension') -Destination $extensionRelease -Recurse -Force
$git=Get-Command git.exe -ErrorAction SilentlyContinue
if (!$git) { throw 'Git required for complete tracked source ZIP archive.' }
$sourceZip=Join-Path $releasePath 'Kapcatch-0.4.0-RC1-Source.zip'
Push-Location $root
try {
  & $git.Source archive --format=zip "--output=$sourceZip" HEAD
  if ($LASTEXITCODE -ne 0) { throw 'Source archive generation failed' }
} finally { Pop-Location }
$artifacts=@($setupPath,$sourceZip,(Join-Path $extensionRelease 'manifest.json'))
$shaEntries=@(foreach($item in $artifacts) {
  if (!(Test-Path -LiteralPath $item -PathType Leaf)) {
    throw "Missing release artifact: $item"
  }
  $hash=(Get-FileHash -LiteralPath $item -Algorithm SHA256).Hash.ToLowerInvariant()
  $relative=$item.Substring($releasePath.Length+1).Replace('\','/')
  "$hash  $relative"
})
$shaEntries | Set-Content -LiteralPath (Join-Path $releasePath 'SHA256SUMS.txt') -Encoding ASCII
$info=Get-Content -LiteralPath (Join-Path $root 'RELEASE-INFO.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$info.status='0.4.0-rc1-local-build-awaiting-windows-acceptance'
$info.installer.built=$true
$info.installer.sha256=(Get-FileHash -LiteralPath $setupPath -Algorithm SHA256).Hash.ToLowerInvariant()
$info.installer.bytes=(Get-Item -LiteralPath $setupPath).Length
$info | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $releasePath 'RELEASE-INFO.json') -Encoding UTF8
Write-Host "Local RC1 deliverables and SHA256SUMS.txt: $releasePath" -ForegroundColor Green
Write-Host 'Do not publish until Windows installer, rollback and browser acceptance pass.' -ForegroundColor Yellow

) {
    throw 'Signing certificate thumbprint must be 40 hexadecimal characters'
}
$signTool = $null
if ($SignReleaseThumbprint) {
    $signTool = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if (!$signTool) { throw 'Windows SDK signtool.exe is required for release signing' }
    $certificate = Get-ChildItem Cert:\CurrentUser\My | Where-Object {
        $_.Thumbprint -eq $SignReleaseThumbprint -and $_.HasPrivateKey
    } | Select-Object -First 1
    if (!$certificate) { throw 'Code signing certificate/private key unavailable in CurrentUser certificate store' }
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
$target = Join-Path $root 'build-windows'
# Fail before packaging if the complete local source regression is broken.
# No cloud runner or GitHub Actions is required.
$checkArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
               (Join-Path $root 'installer\verify-source.ps1'))
if (!$UseInstalledDependencies) { $checkArgs += '-InstallDependencies' }
& powershell.exe @checkArgs
if ($LASTEXITCODE -ne 0) { throw 'Local source verification failed; Windows package aborted' }
New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach ($name in @('extension','motor')) {
 $item=Join-Path $target $name
 if(Test-Path -LiteralPath $item) {
  $resolved=(Resolve-Path -LiteralPath $item).Path
  if(!$resolved.StartsWith($root+'\',[StringComparison]::OrdinalIgnoreCase)) {throw 'Unsafe output path'}
  Move-Item -LiteralPath $resolved -Destination ($resolved+'.previous-'+[guid]::NewGuid().ToString('N'))
 }
}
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
  Copy-Item (Join-Path $engine 'dist\prism-motor') (Join-Path $target 'motor') -Recurse -Force
} finally { Pop-Location }
Push-Location (Join-Path $root 'native-messaging')
try {
  python -m PyInstaller --noconfirm --clean --onefile --hidden-import video_tools --hidden-import social_video_tools --add-data "..\protocol\bridge-contract.json;protocol" --name prism-native-host --version-file ..\branding\windows-version.txt native_host.py
  if ($LASTEXITCODE -ne 0) { throw 'native host build failed' }
  Copy-Item (Join-Path (Get-Location) 'dist\prism-native-host.exe') (Join-Path $target 'motor\prism-native-host.exe') -Force
} finally { Pop-Location }
foreach ($tool in @('ffmpeg','ffprobe','deno')) {
 $command=Get-Command $tool -ErrorAction Stop
 $file=Get-Item -LiteralPath $command.Source
 $path=if($file.LinkTarget){$file.LinkTarget}else{$file.FullName}
 Copy-Item -LiteralPath $path -Destination (Join-Path $target "motor\$tool.exe") -Force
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
  python -m PyInstaller --noconfirm --clean --onefile --windowed --name Kapcatch --version-file ..\branding\windows-version.txt --icon ..\branding\kapcatch.ico --add-data "..\branding\kapcatch.png:branding" kapcatch_qt.py
  if ($LASTEXITCODE -ne 0) {throw 'desktop build failed'}
  New-Item -ItemType Directory -Force -Path (Join-Path $target 'desktop') | Out-Null
  Copy-Item -LiteralPath (Join-Path (Get-Location) 'dist\Kapcatch.exe') -Destination (Join-Path $target 'desktop\Kapcatch.exe') -Force
} finally { Pop-Location }
# Record component hashes after all payloads exist; the desktop doctor uses
# these for local installation consistency checks (not code-signature trust).
$manifestFiles = [ordered]@{
  'Kapcatch.exe' = (Join-Path $target 'desktop\Kapcatch.exe')
  'prism-motor.exe' = (Join-Path $target 'motor\prism-motor.exe')
  'prism-native-host.exe' = (Join-Path $target 'motor\prism-native-host.exe')
  'ffmpeg.exe' = (Join-Path $target 'motor\ffmpeg.exe')
  'ffprobe.exe' = (Join-Path $target 'motor\ffprobe.exe')
  'deno.exe' = (Join-Path $target 'motor\deno.exe')
  'extension/manifest.json' = (Join-Path $target 'extension\manifest.json')
}
$payloadHashes = [ordered]@{}
foreach ($item in $manifestFiles.GetEnumerator()) {
  if (!(Test-Path -LiteralPath $item.Value -PathType Leaf)) {
    throw "Required build component missing: $($item.Key)"
  }
  $payloadHashes[$item.Key] = (Get-FileHash -LiteralPath $item.Value -Algorithm SHA256).Hash.ToLowerInvariant()
}
$manifest = [ordered]@{ version='0.4.0-rc1'; files=$payloadHashes }
$manifestPath = Join-Path $target 'motor\kapcatch-component-manifest.json'
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath -Encoding utf8
Write-Host "Built outputs in $target" -ForegroundColor Green
# Compile the release installer after all payload checks succeed.
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if(!$compiler) {
  $standard = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "$env:USERPROFILE\AppData\Local\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe")
  $compiler = $standard | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
} else { $compiler = $compiler.Source }
if($compiler) {
  & $compiler (Join-Path $root 'installer\Kapcatch-Windows.iss')
  if ($LASTEXITCODE -ne 0) {throw 'Inno Setup package build failed'}
  Write-Host "Windows installer: $root\release\Kapcatch-Setup-0.4.0-RC1.exe" -ForegroundColor Green
} else {
  throw 'Inno Setup 6 not found. The release installer was not created.'
}

# Local deliverables only. This does not publish a GitHub release.
$releasePath=Join-Path $root 'release'
$setupPath=Join-Path $releasePath 'Kapcatch-Setup-0.4.0-RC1.exe'
if (!(Test-Path -LiteralPath $setupPath -PathType Leaf)) {
  throw 'Setup EXE was not produced; release evidence cannot be created.'
}
$extensionRelease=Join-Path $releasePath 'extension'
if (Test-Path -LiteralPath $extensionRelease) {
  Remove-Item -LiteralPath $extensionRelease -Force -Recurse
}
Copy-Item -LiteralPath (Join-Path $target 'extension') -Destination $extensionRelease -Recurse -Force
$git=Get-Command git.exe -ErrorAction SilentlyContinue
if (!$git) { throw 'Git required for complete tracked source ZIP archive.' }
$sourceZip=Join-Path $releasePath 'Kapcatch-0.4.0-RC1-Source.zip'
Push-Location $root
try {
  & $git.Source archive --format=zip "--output=$sourceZip" HEAD
  if ($LASTEXITCODE -ne 0) { throw 'Source archive generation failed' }
} finally { Pop-Location }
$artifacts=@($setupPath,$sourceZip,(Join-Path $extensionRelease 'manifest.json'))
$shaEntries=@(foreach($item in $artifacts) {
  if (!(Test-Path -LiteralPath $item -PathType Leaf)) {
    throw "Missing release artifact: $item"
  }
  $hash=(Get-FileHash -LiteralPath $item -Algorithm SHA256).Hash.ToLowerInvariant()
  $relative=$item.Substring($releasePath.Length+1).Replace('\','/')
  "$hash  $relative"
})
$shaEntries | Set-Content -LiteralPath (Join-Path $releasePath 'SHA256SUMS.txt') -Encoding ASCII
$info=Get-Content -LiteralPath (Join-Path $root 'RELEASE-INFO.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$info.status='0.4.0-rc1-local-build-awaiting-windows-acceptance'
$info.installer.built=$true
$info.installer.sha256=(Get-FileHash -LiteralPath $setupPath -Algorithm SHA256).Hash.ToLowerInvariant()
$info.installer.bytes=(Get-Item -LiteralPath $setupPath).Length
$info | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $releasePath 'RELEASE-INFO.json') -Encoding UTF8
Write-Host "Local RC1 deliverables and SHA256SUMS.txt: $releasePath" -ForegroundColor Green
Write-Host 'Do not publish until Windows installer, rollback and browser acceptance pass.' -ForegroundColor Yellow

) {
    throw 'RELEASE-INFO.json has an invalid version'
}
$versionPath = Join-Path $signerDir 'app-version.json'
@{version=[string]$releaseMetadata.version} | ConvertTo-Json -Depth 2 |
    Set-Content -LiteralPath $versionPath -Encoding UTF8
# Sign executable payloads before computing installed SHA-256 manifests.
foreach ($exe in @('prism-motor.exe','prism-native-host.exe')) {
    Sign-KapcatchPayload (Join-Path $target "motor\$exe")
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
  python -m PyInstaller --noconfirm --clean --onefile --windowed --name Kapcatch --version-file ..\branding\windows-version.txt --icon ..\branding\kapcatch.ico --add-data "..\branding\kapcatch.png:branding" --add-data "${pinPath}:." kapcatch_qt.py
  if ($LASTEXITCODE -ne 0) {throw 'desktop build failed'}
  New-Item -ItemType Directory -Force -Path (Join-Path $target 'desktop') | Out-Null
  Copy-Item -LiteralPath (Join-Path (Get-Location) 'dist\Kapcatch.exe') -Destination (Join-Path $target 'desktop\Kapcatch.exe') -Force
} finally { Pop-Location }
Sign-KapcatchPayload (Join-Path $target 'desktop\Kapcatch.exe')
# Record component hashes after all payloads exist; the desktop doctor uses
# these for local installation consistency checks (not code-signature trust).
$manifestFiles = [ordered]@{
  'Kapcatch.exe' = (Join-Path $target 'desktop\Kapcatch.exe')
  'prism-motor.exe' = (Join-Path $target 'motor\prism-motor.exe')
  'prism-native-host.exe' = (Join-Path $target 'motor\prism-native-host.exe')
  'ffmpeg.exe' = (Join-Path $target 'motor\ffmpeg.exe')
  'ffprobe.exe' = (Join-Path $target 'motor\ffprobe.exe')
  'deno.exe' = (Join-Path $target 'motor\deno.exe')
  'extension/manifest.json' = (Join-Path $target 'extension\manifest.json')
}
$payloadHashes = [ordered]@{}
foreach ($item in $manifestFiles.GetEnumerator()) {
  if (!(Test-Path -LiteralPath $item.Value -PathType Leaf)) {
    throw "Required build component missing: $($item.Key)"
  }
  $payloadHashes[$item.Key] = (Get-FileHash -LiteralPath $item.Value -Algorithm SHA256).Hash.ToLowerInvariant()
}
$manifest = [ordered]@{ version='0.4.0-rc1'; files=$payloadHashes }
$manifestPath = Join-Path $target 'motor\kapcatch-component-manifest.json'
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath -Encoding utf8
Write-Host "Built outputs in $target" -ForegroundColor Green
# Compile the release installer after all payload checks succeed.
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if(!$compiler) {
  $standard = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "$env:USERPROFILE\AppData\Local\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe")
  $compiler = $standard | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
} else { $compiler = $compiler.Source }
if($compiler) {
  & $compiler (Join-Path $root 'installer\Kapcatch-Windows.iss')
  if ($LASTEXITCODE -ne 0) {throw 'Inno Setup package build failed'}
  Write-Host "Windows installer: $root\release\Kapcatch-Setup-0.4.0-RC1.exe" -ForegroundColor Green
} else {
  throw 'Inno Setup 6 not found. The release installer was not created.'
}

# Sign the final Inno Setup EXE; signing after creating SHA256SUMS would
# invalidate checksums, so do this before release evidence is generated.
Sign-KapcatchPayload (Join-Path $root 'release\Kapcatch-Setup-0.4.0-RC1.exe')
# Local deliverables only. This does not publish a GitHub release.
$releasePath=Join-Path $root 'release'
$setupPath=Join-Path $releasePath 'Kapcatch-Setup-0.4.0-RC1.exe'
if (!(Test-Path -LiteralPath $setupPath -PathType Leaf)) {
  throw 'Setup EXE was not produced; release evidence cannot be created.'
}
$extensionRelease=Join-Path $releasePath 'extension'
if (Test-Path -LiteralPath $extensionRelease) {
  Remove-Item -LiteralPath $extensionRelease -Force -Recurse
}
Copy-Item -LiteralPath (Join-Path $target 'extension') -Destination $extensionRelease -Recurse -Force
$git=Get-Command git.exe -ErrorAction SilentlyContinue
if (!$git) { throw 'Git required for complete tracked source ZIP archive.' }
$sourceZip=Join-Path $releasePath 'Kapcatch-0.4.0-RC1-Source.zip'
Push-Location $root
try {
  & $git.Source archive --format=zip "--output=$sourceZip" HEAD
  if ($LASTEXITCODE -ne 0) { throw 'Source archive generation failed' }
} finally { Pop-Location }
$artifacts=@($setupPath,$sourceZip,(Join-Path $extensionRelease 'manifest.json'))
$shaEntries=@(foreach($item in $artifacts) {
  if (!(Test-Path -LiteralPath $item -PathType Leaf)) {
    throw "Missing release artifact: $item"
  }
  $hash=(Get-FileHash -LiteralPath $item -Algorithm SHA256).Hash.ToLowerInvariant()
  $relative=$item.Substring($releasePath.Length+1).Replace('\','/')
  "$hash  $relative"
})
$shaEntries | Set-Content -LiteralPath (Join-Path $releasePath 'SHA256SUMS.txt') -Encoding ASCII
$info=Get-Content -LiteralPath (Join-Path $root 'RELEASE-INFO.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$info.status='0.4.0-rc1-local-build-awaiting-windows-acceptance'
$info.installer.built=$true
$info.installer.sha256=(Get-FileHash -LiteralPath $setupPath -Algorithm SHA256).Hash.ToLowerInvariant()
$info.installer.bytes=(Get-Item -LiteralPath $setupPath).Length
$info | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $releasePath 'RELEASE-INFO.json') -Encoding UTF8
Write-Host "Local RC1 deliverables and SHA256SUMS.txt: $releasePath" -ForegroundColor Green
Write-Host 'Do not publish until Windows installer, rollback and browser acceptance pass.' -ForegroundColor Yellow

) {
    throw 'Signing certificate thumbprint must be 40 hexadecimal characters'
}
$signTool = $null
if ($SignReleaseThumbprint) {
    $signTool = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if (!$signTool) { throw 'Windows SDK signtool.exe is required for release signing' }
    $certificate = Get-ChildItem Cert:\CurrentUser\My | Where-Object {
        $_.Thumbprint -eq $SignReleaseThumbprint -and $_.HasPrivateKey
    } | Select-Object -First 1
    if (!$certificate) { throw 'Code signing certificate/private key unavailable in CurrentUser certificate store' }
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
$target = Join-Path $root 'build-windows'
# Fail before packaging if the complete local source regression is broken.
# No cloud runner or GitHub Actions is required.
$checkArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
               (Join-Path $root 'installer\verify-source.ps1'))
if (!$UseInstalledDependencies) { $checkArgs += '-InstallDependencies' }
& powershell.exe @checkArgs
if ($LASTEXITCODE -ne 0) { throw 'Local source verification failed; Windows package aborted' }
New-Item -ItemType Directory -Force -Path $target | Out-Null
foreach ($name in @('extension','motor')) {
 $item=Join-Path $target $name
 if(Test-Path -LiteralPath $item) {
  $resolved=(Resolve-Path -LiteralPath $item).Path
  if(!$resolved.StartsWith($root+'\',[StringComparison]::OrdinalIgnoreCase)) {throw 'Unsafe output path'}
  Move-Item -LiteralPath $resolved -Destination ($resolved+'.previous-'+[guid]::NewGuid().ToString('N'))
 }
}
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
  Copy-Item (Join-Path $engine 'dist\prism-motor') (Join-Path $target 'motor') -Recurse -Force
} finally { Pop-Location }
Push-Location (Join-Path $root 'native-messaging')
try {
  python -m PyInstaller --noconfirm --clean --onefile --hidden-import video_tools --hidden-import social_video_tools --add-data "..\protocol\bridge-contract.json;protocol" --name prism-native-host --version-file ..\branding\windows-version.txt native_host.py
  if ($LASTEXITCODE -ne 0) { throw 'native host build failed' }
  Copy-Item (Join-Path (Get-Location) 'dist\prism-native-host.exe') (Join-Path $target 'motor\prism-native-host.exe') -Force
} finally { Pop-Location }
foreach ($tool in @('ffmpeg','ffprobe','deno')) {
 $command=Get-Command $tool -ErrorAction Stop
 $file=Get-Item -LiteralPath $command.Source
 $path=if($file.LinkTarget){$file.LinkTarget}else{$file.FullName}
 Copy-Item -LiteralPath $path -Destination (Join-Path $target "motor\$tool.exe") -Force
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
  python -m PyInstaller --noconfirm --clean --onefile --windowed --name Kapcatch --version-file ..\branding\windows-version.txt --icon ..\branding\kapcatch.ico --add-data "..\branding\kapcatch.png:branding" kapcatch_qt.py
  if ($LASTEXITCODE -ne 0) {throw 'desktop build failed'}
  New-Item -ItemType Directory -Force -Path (Join-Path $target 'desktop') | Out-Null
  Copy-Item -LiteralPath (Join-Path (Get-Location) 'dist\Kapcatch.exe') -Destination (Join-Path $target 'desktop\Kapcatch.exe') -Force
} finally { Pop-Location }
# Record component hashes after all payloads exist; the desktop doctor uses
# these for local installation consistency checks (not code-signature trust).
$manifestFiles = [ordered]@{
  'Kapcatch.exe' = (Join-Path $target 'desktop\Kapcatch.exe')
  'prism-motor.exe' = (Join-Path $target 'motor\prism-motor.exe')
  'prism-native-host.exe' = (Join-Path $target 'motor\prism-native-host.exe')
  'ffmpeg.exe' = (Join-Path $target 'motor\ffmpeg.exe')
  'ffprobe.exe' = (Join-Path $target 'motor\ffprobe.exe')
  'deno.exe' = (Join-Path $target 'motor\deno.exe')
  'extension/manifest.json' = (Join-Path $target 'extension\manifest.json')
}
$payloadHashes = [ordered]@{}
foreach ($item in $manifestFiles.GetEnumerator()) {
  if (!(Test-Path -LiteralPath $item.Value -PathType Leaf)) {
    throw "Required build component missing: $($item.Key)"
  }
  $payloadHashes[$item.Key] = (Get-FileHash -LiteralPath $item.Value -Algorithm SHA256).Hash.ToLowerInvariant()
}
$manifest = [ordered]@{ version='0.4.0-rc1'; files=$payloadHashes }
$manifestPath = Join-Path $target 'motor\kapcatch-component-manifest.json'
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath -Encoding utf8
Write-Host "Built outputs in $target" -ForegroundColor Green
# Compile the release installer after all payload checks succeed.
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if(!$compiler) {
  $standard = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "$env:USERPROFILE\AppData\Local\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe")
  $compiler = $standard | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
} else { $compiler = $compiler.Source }
if($compiler) {
  & $compiler (Join-Path $root 'installer\Kapcatch-Windows.iss')
  if ($LASTEXITCODE -ne 0) {throw 'Inno Setup package build failed'}
  Write-Host "Windows installer: $root\release\Kapcatch-Setup-0.4.0-RC1.exe" -ForegroundColor Green
} else {
  throw 'Inno Setup 6 not found. The release installer was not created.'
}

# Local deliverables only. This does not publish a GitHub release.
$releasePath=Join-Path $root 'release'
$setupPath=Join-Path $releasePath 'Kapcatch-Setup-0.4.0-RC1.exe'
if (!(Test-Path -LiteralPath $setupPath -PathType Leaf)) {
  throw 'Setup EXE was not produced; release evidence cannot be created.'
}
$extensionRelease=Join-Path $releasePath 'extension'
if (Test-Path -LiteralPath $extensionRelease) {
  Remove-Item -LiteralPath $extensionRelease -Force -Recurse
}
Copy-Item -LiteralPath (Join-Path $target 'extension') -Destination $extensionRelease -Recurse -Force
$git=Get-Command git.exe -ErrorAction SilentlyContinue
if (!$git) { throw 'Git required for complete tracked source ZIP archive.' }
$sourceZip=Join-Path $releasePath 'Kapcatch-0.4.0-RC1-Source.zip'
Push-Location $root
try {
  & $git.Source archive --format=zip "--output=$sourceZip" HEAD
  if ($LASTEXITCODE -ne 0) { throw 'Source archive generation failed' }
} finally { Pop-Location }
$artifacts=@($setupPath,$sourceZip,(Join-Path $extensionRelease 'manifest.json'))
$shaEntries=@(foreach($item in $artifacts) {
  if (!(Test-Path -LiteralPath $item -PathType Leaf)) {
    throw "Missing release artifact: $item"
  }
  $hash=(Get-FileHash -LiteralPath $item -Algorithm SHA256).Hash.ToLowerInvariant()
  $relative=$item.Substring($releasePath.Length+1).Replace('\','/')
  "$hash  $relative"
})
$shaEntries | Set-Content -LiteralPath (Join-Path $releasePath 'SHA256SUMS.txt') -Encoding ASCII
$info=Get-Content -LiteralPath (Join-Path $root 'RELEASE-INFO.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$info.status='0.4.0-rc1-local-build-awaiting-windows-acceptance'
$info.installer.built=$true
$info.installer.sha256=(Get-FileHash -LiteralPath $setupPath -Algorithm SHA256).Hash.ToLowerInvariant()
$info.installer.bytes=(Get-Item -LiteralPath $setupPath).Length
$info | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $releasePath 'RELEASE-INFO.json') -Encoding UTF8
Write-Host "Local RC1 deliverables and SHA256SUMS.txt: $releasePath" -ForegroundColor Green
Write-Host 'Do not publish until Windows installer, rollback and browser acceptance pass.' -ForegroundColor Yellow

