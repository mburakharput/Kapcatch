# Build from editable source on Windows 10/11. No publication or registration.
param([switch]$UseInstalledDependencies)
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
