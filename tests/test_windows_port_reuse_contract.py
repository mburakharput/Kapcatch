"""Source launcher must only reuse its own authenticated engine."""
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1] / 'installer' / 'test-windows.ps1').read_text(encoding='utf-8-sig')


def test_reuse_requires_process_identity_and_authenticated_health():
    assert 'Get-CimInstance Win32_Process' in SCRIPT
    assert '[regex]::Escape($ScriptPath)' in SCRIPT
    assert 'Get-Content -LiteralPath $tokenFile' in SCRIPT
    assert 'X-Prism-Token' in SCRIPT
    assert '/api/health' in SCRIPT
    assert '$health.status -eq \'ok\'' in SCRIPT
    assert '$health.version -eq \'0.4.0\'' in SCRIPT
    assert 'Test-SameSourceEngine -ProcessIds $owners' in SCRIPT


def test_unrelated_listener_is_not_killed_or_reused():
    block = SCRIPT.split('if ($otherListeners.Count -gt 0) {', 1)[1].split('if (!$SkipSourceTests)', 1)[0]
    assert 'if (!$reuseExistingEngine)' in block
    assert '$Port = Get-AvailableLoopbackPort' in block
    assert '$env:KLIPIVO_PORT = "$Port"' in block
    assert 'Stop-Process' not in block
    assert '$reuseExistingEngine = ' in block


def test_only_new_motor_is_eligible_for_cleanup():
    assert 'if (!$reuseExistingEngine) {' in SCRIPT
    assert '$engineProcess = Start-Process' in SCRIPT
    assert 'if ($engineProcess -and !$engineProcess.HasExited)' in SCRIPT
    assert "'pending','downloading','processing'" in SCRIPT
    assert '$env:KLIPIVO_PORT = $previousPort' in SCRIPT
    assert '$env:KLIPIVO_HOME = $previousHome' in SCRIPT


def test_launcher_preserves_private_test_profile_and_port():
    assert "'.kapcatch-test-data'" in SCRIPT
    assert '$env:KLIPIVO_PORT = "$Port"' in SCRIPT
    assert 'Get-NetTCPConnection -LocalPort $Port -State Listen' in SCRIPT


def test_conflicting_port_falls_back_to_a_free_loopback_port_without_killing_owner():
    assert '[System.Net.IPAddress]::Loopback, 0' in SCRIPT
    assert '$oldPort = $Port' in SCRIPT
    assert '$Port = Get-AvailableLoopbackPort' in SCRIPT
    assert 'isleme dokunulmadi' in SCRIPT
    assert "'.kapcatch-test-data-' + $Port" in SCRIPT


def test_port_status_message_only_reports_reuse_for_authenticated_engine():
    block = SCRIPT.split('if ($otherListeners.Count -gt 0) {', 1)[1].split('if (!$SkipSourceTests)', 1)[0]
    assert 'else {\n            Write-Host "Port ${Port}: bu kaynak klasorune ait calisan Kapcatch motoru yeniden kullanilacak."' in block
    assert 'Write-Host "Port $Port:' not in SCRIPT


def test_powershell_interpolations_do_not_attach_colon_to_variable_name():
    import re
    # PowerShell requires ${name}: or $($name): when immediately followed by a colon.
    assert not re.search(r'\$[A-Za-z_][A-Za-z_0-9]*:(?![A-Za-z_])', SCRIPT)


# Startup preflight ordering (previously in a separate port-contract file).
def test_port_preflight_catches_non_kapcatch_services_before_long_tests():
    preflight = SCRIPT.index('Get-NetTCPConnection -LocalPort $Port -State Listen')
    source_tests = SCRIPT.index('if (!$SkipSourceTests)')
    start_engine = SCRIPT.index('$engineProcess = Start-Process')
    assert preflight < source_tests < start_engine
    assert 'Stop-Process' in SCRIPT.split('finally {')[-1]
