# Kapcatch source verification: private reusable .venv, npm lock cache,
# live pytest/Vitest output and JSON/JUnit acceptance reports.
# No EXE installer, signing, publication, or GitHub workflow trigger.
param(
  [switch]$InstallDependencies, # Backwards-compatible: force dependency refresh inside .venv only.
  [switch]$ForceEnvironment,
  [switch]$SkipAudioConversion
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
try {
  # All PowerShell sources must parse before any installation or execution.
  $powerShellScripts = @(
    Get-ChildItem -Path (Join-Path $root 'installer') -Filter '*.ps1' -File
    Get-ChildItem -Path (Join-Path $root 'native-messaging') -Filter '*.ps1' -File
  )
  foreach ($sourceScript in $powerShellScripts) {
    $tokens = $null
    $parseErrors = $null
    [System.Management.Automation.Language.Parser]::ParseFile(
        $sourceScript.FullName, [ref]$tokens, [ref]$parseErrors) | Out-Null
    if ($parseErrors.Count -gt 0) {
      $details = ($parseErrors | ForEach-Object { $_.Message }) -join '; '
      throw "PowerShell syntax failed: $($sourceScript.Name) - $details"
    }
  }
  . (Join-Path $PSScriptRoot 'test-environment.ps1')
  $force = [bool]($ForceEnvironment -or $InstallDependencies)
  $python = Initialize-KapcatchPythonEnvironment -Root $root -Force:$force
  Initialize-KapcatchNodeEnvironment -Root $root -Force:$force
  $runner = Join-Path $PSScriptRoot 'run-source-tests.py'
  $arguments = @($runner)
  if ($SkipAudioConversion) { $arguments += '--skip-audio-conversion' }
  & $python @arguments
  if ($LASTEXITCODE -ne 0) { throw 'Kapcatch source verification failed; see .kapcatch-test-cache/reports/last-run.json' }
  Write-Host 'Kapcatch source verified; no Windows EXE has been built.' -ForegroundColor Green
} finally {
  Pop-Location
}
