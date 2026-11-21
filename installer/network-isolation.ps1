# Kapcatch Windows outbound rule audit and optional dedicated-helper rules.
# IMPORTANT: NOT a process-tree sandbox. Do not present firewall rules as full SSRF isolation.
[CmdletBinding()]
param(
    [ValidateSet('Status', 'Install', 'Remove')][string]$Action = 'Status',
    [string]$ToolsDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'isolation-tools')
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$rulePrefix = 'Kapcatch-Experimental-Egress-'
$toolNames = @('yt-dlp.exe', 'gallery-dl.exe', 'ffmpeg.exe', 'deno.exe')

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($id)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Resolve-PrivateToolPath([string]$fileName) {
    $root = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path.TrimEnd('\')
    $folder = [IO.Path]::GetFullPath($ToolsDir).TrimEnd('\')
    # Only app-private dedicated executables are eligible. Never firewall-block
    # a system-wide python.exe, packaged prism-motor.exe or a shared Deno/FFmpeg.
    if ($folder -ne (Join-Path $root 'isolation-tools')) {
        throw 'ToolsDir must be the app-private isolation-tools directory.'
    }
    $path = Join-Path $folder $fileName
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Dedicated tool missing: $fileName. No rules changed."
    }
    $item = Get-Item -LiteralPath $path -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "Reparse-point executable is not trusted: $fileName"
    }
    return $item.FullName
}

if ($Action -eq 'Status') {
    foreach ($name in $toolNames) {
        $rule = Get-NetFirewallRule -Name ($rulePrefix + $name) -ErrorAction SilentlyContinue
        if ($null -eq $rule) {
            Write-Host "$name : no Kapcatch firewall rule"
            continue
        }
        $app = $rule | Get-NetFirewallApplicationFilter
        Write-Host "$name : $($rule.Action) / $($rule.Enabled) / $($app.Program)"
    }
    Write-Warning 'Firewall rule status alone is NOT proof of enforced child-process isolation.'
    exit 0
}
if (-not (Test-Admin)) { throw 'Administrator privileges required; no rules changed.' }

if ($Action -eq 'Remove') {
    foreach ($name in $toolNames) {
        Get-NetFirewallRule -Name ($rulePrefix + $name) -ErrorAction SilentlyContinue |
            Remove-NetFirewallRule -ErrorAction Stop
    }
    Write-Host 'Kapcatch experimental rules removed. Other programs and rules untouched.'
    exit 0
}

# Validate ALL required dedicated binaries before making ANY firewall changes.
$paths = @{}
foreach ($name in $toolNames) { $paths[$name] = Resolve-PrivateToolPath $name }
foreach ($name in $toolNames) {
    $ruleName = $rulePrefix + $name
    $existing = Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue
    if ($null -ne $existing) { throw "Rule already exists ($ruleName). Remove explicitly before replacing." }
}
$created = New-Object System.Collections.Generic.List[string]
try {
    foreach ($name in $toolNames) {
        $ruleName = $rulePrefix + $name
        New-NetFirewallRule -Name $ruleName -DisplayName "Kapcatch experimental outbound deny: $name" `
            -Direction Outbound -Action Block -Enabled True -Profile Any -Program $paths[$name] `
            -Description 'App-private tool only; experimental and not a full process-tree sandbox.' | Out-Null
        $created.Add($ruleName)
    }
} catch {
    foreach ($ruleName in $created) {
        Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue |
            Remove-NetFirewallRule -ErrorAction SilentlyContinue
    }
    throw
}
Write-Warning 'Experimental outbound blocks installed. Live direct-connect AND local proxy canaries are still mandatory.'
