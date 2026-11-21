"""No repository Actions workflow may run automatically on PR/push/schedule."""
from pathlib import Path
import re

WORKFLOW_DIR = Path(__file__).resolve().parents[1] / '.github' / 'workflows'


def test_github_actions_only_start_manually():
    files = sorted([*WORKFLOW_DIR.glob('*.yml'), *WORKFLOW_DIR.glob('*.yaml')])
    assert files, 'Manual GitHub Actions workflow should exist in the delivered source'
    for path in files:
        contents = path.read_text(encoding='utf-8')
        # Top-level event block only; "on" cannot accidentally gain automatic triggers.
        match = re.search(r'(?m)^on:\s*\n((?:^[ \t]+.*(?:\n|$)|^\s*$)*)', contents)
        assert match, f'Expected an explicit on: event block: {path}'
        events = re.findall(r'(?m)^  ([a-z][a-z0-9_]*)\s*:', match.group(1))
        assert events == ['workflow_dispatch'], f'{path} has non-manual events: {events}'


def test_manual_workflow_does_not_publish_or_build_installer():
    path = WORKFLOW_DIR / 'manual-source-tests.yml'
    contents = path.read_text(encoding='utf-8')
    assert './installer/verify-source.ps1 -SkipAudioConversion' in contents
    assert 'actions/checkout@' in contents
    assert 'actions/setup-python@' in contents
    assert 'actions/setup-node@' in contents
    assert 'permissions:\n  contents: read' in contents
