# Offline source verification for Kapcatch. No GitHub Actions,
# no EXE build, no installer, no publication.
param(
  [switch]$InstallDependencies,
  [switch]$SkipAudioConversion
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
  # Check every PackPilot/installer PowerShell script for syntax before
  # building anything; catches duplicate pasted blocks and stray tokens.
  $powerShellScripts = @(
    Get-ChildItem -Path (Join-Path $root 'installer') -Filter '*.ps1' -File
    Get-ChildItem -Path (Join-Path $root 'native-messaging') -Filter '*.ps1' -File
  )
  foreach ($sourceScript in $powerShellScripts) {
    $tokens=$null
    $parseErrors=$null
    [System.Management.Automation.Language.Parser]::ParseFile(
        $sourceScript.FullName,[ref]$tokens,[ref]$parseErrors) | Out-Null
    if ($parseErrors.Count -gt 0) {
      $details = ($parseErrors | ForEach-Object { $_.Message }) -join '; '
      throw "PowerShell syntax failed: $($sourceScript.Name) - $details"
    }
  }
  if ($InstallDependencies) {
    python -m pip install -r .\prism-engine\requirements.txt "PySide6>=6.8,<7"
    if ($LASTEXITCODE -ne 0) { throw 'Python dependencies installation failed' }
  }

  # A clean source checkout does not contain ignored node_modules. Install
  # locked local tools before ANY Python regression tests (which may exercise
  # the real extension build) rather than failing later with 'tsc not recognized'.
  $extensionRoot = Join-Path $root 'prism-extension'
  $extensionBin = Join-Path $extensionRoot 'node_modules\.bin'
  $requiredNodeTools = @('tsc.cmd', 'vite.cmd', 'vitest.cmd')
  $missingNodeTools = @($requiredNodeTools | Where-Object {
    !(Test-Path -LiteralPath (Join-Path $extensionBin $_) -PathType Leaf)
  })
  if ($InstallDependencies -or $missingNodeTools.Count -gt 0) {
    if (!(Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
      throw 'Node.js/npm is required for extension verification; install Node.js LTS.'
    }
    if (!(Test-Path -LiteralPath (Join-Path $extensionRoot 'package-lock.json') -PathType Leaf)) {
      throw 'Extension package-lock.json is required for deterministic npm ci.'
    }
    Push-Location $extensionRoot
    try {
      npm.cmd ci --no-audit --no-fund
      if ($LASTEXITCODE -ne 0) { throw 'Extension npm ci failed; check npm output above' }
    } finally { Pop-Location }
  }

  # Source acceptance must work before the real PackPilot key is generated.
  python (Join-Path $root 'installer\accept-build.py') --mode source --root $root
  if ($LASTEXITCODE -ne 0) { throw 'Shared Kapcatch/PackPilot source acceptance failed' }

  $pythonFiles = @(
    '.\desktop\kapcatch_qt.py',
    '.\desktop\media_cards.py',
    '.\desktop\thumbnail_security.py',
    '.\desktop\task_cards.py',
    '.\desktop\verified_updates.py',
    '.\installer\verify_packpilot_release.py',
    '.\desktop\app_version.py',
    '.\desktop\installation_doctor.py',
    '.\desktop\engine_updates.py',
    '.\prism-engine\core\yt_dlp_sidecar.py',
    '.\prism-engine\api\server.py',
    '.\prism-engine\core\media_snapshot.py',
    '.\prism-engine\core\image_download.py',
    '.\prism-engine\core\media_engine.py',
    '.\prism-engine\core\http_download.py',
    '.\prism-engine\core\safe_logging.py',
    '.\prism-engine\core\task_manager.py',
    '.\native-messaging\native_host.py',
    '.\native-messaging\bridge_contract.py',
    '.\native-messaging\video_tools.py',
    '.\native-messaging\social_video_tools.py'
  )
  python -m py_compile @pythonFiles
  if ($LASTEXITCODE -ne 0) { throw 'Python syntax check failed' }

  # Run the entire test directory instead of a manually maintained list.
  # New Qt, batch, browser and theme tests must never silently fall outside
  # the release gate. PySide6 + pytest are required on the Windows runner.
  $env:QT_QPA_PLATFORM = 'offscreen'
  try {
    python -m pytest -q (Join-Path $root 'tests')
    if ($LASTEXITCODE -ne 0) { throw 'Desktop, security, or installer regressions failed' }
  } finally {
    Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
  }

  if (!$SkipAudioConversion) {
    ffmpeg -version | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'FFmpeg missing; use -SkipAudioConversion only for source smoke tests' }
  }
  Push-Location .\prism-engine
  try {
    if ($SkipAudioConversion) {
      # Explicitly exclude only the FFmpeg integration suite when opted out.
      python -m pytest -q tests --ignore=tests/test_processing.py
    } else {
      python -m pytest -q tests
    }
    if ($LASTEXITCODE -ne 0) { throw 'Engine regressions failed' }
  } finally { Pop-Location }

  Push-Location .\prism-extension
  try {
    npm.cmd run typecheck
    if ($LASTEXITCODE -ne 0) { throw 'TypeScript typecheck failed' }
    npm.cmd test
    if ($LASTEXITCODE -ne 0) { throw 'Extension tests failed' }
    npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Extension build check failed' }
  } finally { Pop-Location }
  Write-Host 'Kapcatch source verified; no Windows EXE has been built.' -ForegroundColor Green
} finally { Pop-Location }
