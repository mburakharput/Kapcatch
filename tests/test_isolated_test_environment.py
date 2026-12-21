"""Source contracts for isolated, cached and observable Windows verification."""
from pathlib import Path
import ast
import json
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding='utf-8-sig')


def test_gate_uses_private_interpreter_and_never_installs_globally():
    script = read('installer/verify-source.ps1')
    environment = read('installer/test-environment.ps1')
    assert 'Initialize-KapcatchPythonEnvironment' in script
    assert 'Initialize-KapcatchNodeEnvironment' in script
    assert '& $python @arguments' in script
    assert "'.venv'" in environment
    assert "Scripts\\python.exe" in environment
    assert '& $venvPython -m pip install' in environment
    assert 'python -m pip install' not in script
    assert 'python -m pip install' not in environment
    assert 'Get-FileHash' in environment
    assert 'Get-Content $marker' in environment
    assert 'package-lock.json' in environment
    assert 'npm ci' in environment


def test_test_runner_reports_live_progress_and_failures():
    source = read('installer/run-source-tests.py')
    ast.parse(source)
    assert "'-m', 'pytest', '-v'" in source
    assert 'for line in process.stdout:' in source
    assert "'seconds': duration" in source
    assert "'status': 'passed' if success else 'failed'" in source
    assert "last-run.json" in source
    assert 'junit_summary' in source
    assert "if result['status'] != 'passed':" in source


def test_launch_uses_venv_after_source_validation():
    launch = read('installer/test-windows.ps1')
    assert 'Scripts\\python.exe' in launch
    assert 'if (Test-Path $isolatedPython) { $python = $isolatedPython }' in launch


def test_git_ignores_env_and_report_cache():
    ignored = read('.gitignore')
    for value in ('.venv/', '.venv-kapcatch-backup/', '.kapcatch-test-cache/'):
        assert value in ignored


def test_manual_actions_uses_same_isolated_gate():
    yaml = read('.github/workflows/manual-source-tests.yml')
    assert 'workflow_dispatch:' in yaml
    assert './installer/verify-source.ps1 -SkipAudioConversion' in yaml
    assert 'python -m pip install' not in yaml


def test_junit_summary_counts_results_without_relying_on_output_text():
    import importlib.util
    spec = importlib.util.spec_from_file_location('kapcatch_source_runner', ROOT / 'installer/run-source-tests.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / 'suite.xml'
        path.write_text('<testsuites><testsuite tests="5" failures="1" errors="0" skipped="1"/></testsuites>', encoding='utf-8')
        assert module.junit_summary(path) == {'tests': 5, 'failures': 1, 'errors': 0, 'skipped': 1, 'passed': 3}
