"""Guardrails for optional Windows egress experiment, not a sandbox acceptance."""
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1] / 'installer' / 'network-isolation.ps1').read_text(encoding='utf-8')


def test_never_targets_shared_python_or_engine_executable():
    assert "'yt-dlp.exe', 'gallery-dl.exe', 'ffmpeg.exe', 'deno.exe'" in SCRIPT
    assert 'Never firewall-block' in SCRIPT
    assert 'isolation-tools' in SCRIPT
    assert 'Resolve-PrivateToolPath' in SCRIPT


def test_rules_opt_in_with_status_default_and_admin_approval():
    assert "[string]$Action = 'Status'" in SCRIPT
    assert "if (-not (Test-Admin))" in SCRIPT
    assert "'Install', 'Remove'" in SCRIPT
    assert 'New-NetFirewallRule' in SCRIPT
    assert '-Direction Outbound -Action Block' in SCRIPT


def test_refuses_partial_install_and_can_reverse_only_its_rules():
    assert 'Validate ALL required dedicated binaries before making ANY firewall changes.' in SCRIPT
    assert 'Get-NetFirewallRule -Name ($rulePrefix + $name)' in SCRIPT
    assert 'Remove-NetFirewallRule' in SCRIPT
    assert 'ReparsePoint' in SCRIPT
    assert 'No rules changed' in SCRIPT


def test_experiment_not_claimed_as_total_isolation():
    assert 'NOT a process-tree sandbox' in SCRIPT
    assert 'Live direct-connect AND local proxy canaries are still mandatory.' in SCRIPT
