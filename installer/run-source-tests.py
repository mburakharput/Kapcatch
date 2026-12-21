"""Stream all Kapcatch checks and write a local machine-readable acceptance report.

Uses each project's existing test runner: pytest/pytest-qt and npm/Vitest.
Never packages, publishes, or triggers a GitHub workflow.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.kapcatch-test-cache' / 'reports'


def junit_summary(path: Path) -> dict:
    if not path.is_file():
        return {}
    tree = ET.parse(path)
    root = tree.getroot()
    suites = [root] if root.tag == 'testsuite' else list(root.iter('testsuite'))
    result = {key: sum(int(s.get(key, '0')) for s in suites) for key in ('tests', 'failures', 'errors', 'skipped')}
    result['passed'] = result['tests'] - result['failures'] - result['errors'] - result['skipped']
    return result


def run_stage(name: str, command: list[str], *, cwd: Path = ROOT, env: dict | None = None, junit: str | None = None, position: int = 0, total: int = 0) -> dict:
    progress = f'[{position}/{total} | {round(100 * (position - 1) / total)}% tamamlandi] ' if total else ''
    print(f'\n===== {progress}{name} =====', flush=True)
    start = time.monotonic()
    try:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
                                   bufsize=1)
        assert process.stdout is not None
        for line in process.stdout:
            print(line, end='', flush=True)
        code = process.wait()
    except (OSError, ValueError) as exc:
        print(f'[HATA] {exc}', flush=True)
        code = 1
    duration = round(time.monotonic() - start, 2)
    result = {'stage': name, 'status': 'passed' if code == 0 else 'failed', 'exit_code': code, 'seconds': duration}
    if junit:
        result.update(junit_summary(CACHE / junit))
    print(f'===== {name}: {result["status"]} ({duration:.2f} s) =====', flush=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--skip-audio-conversion', action='store_true')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    # Every run replaces the previous report and XML files, never reports stale results.
    for name in ('desktop.xml', 'engine.xml'):
        (CACHE / name).unlink(missing_ok=True)
    results: list[dict] = []
    started = datetime.now(timezone.utc).isoformat()
    success = True
    try:
        env = os.environ.copy()
        env['QT_QPA_PLATFORM'] = 'offscreen'
        env['PYTHONUNBUFFERED'] = '1'
        stages = [
            ('Source acceptance', [sys.executable, str(ROOT / 'installer' / 'accept-build.py'), '--mode', 'source', '--root', str(ROOT)], ROOT, env, None),
            ('Python syntax', [sys.executable, '-m', 'compileall', '-q', str(ROOT / 'desktop'), str(ROOT / 'prism-engine'), str(ROOT / 'native-messaging'), str(ROOT / 'installer')], ROOT, env, None),
            ('Desktop / security / installer pytest', [sys.executable, '-m', 'pytest', '-v', '--junitxml=' + str(CACHE / 'desktop.xml'), str(ROOT / 'tests')], ROOT, env, 'desktop.xml'),
        ]
        if not args.skip_audio_conversion:
            stages.append(('FFmpeg availability', ['ffmpeg', '-version'], ROOT, env, None))
        engine = [sys.executable, '-m', 'pytest', '-v', '--junitxml=' + str(CACHE / 'engine.xml'), 'tests']
        if args.skip_audio_conversion:
            engine.append('--ignore=tests/test_processing.py')
        stages += [
            ('Engine pytest', engine, ROOT / 'prism-engine', env, 'engine.xml'),
            ('Extension TypeScript', ['npm.cmd', 'run', 'typecheck'], ROOT / 'prism-extension', env, None),
            ('Extension Vitest', ['npm.cmd', 'test'], ROOT / 'prism-extension', env, None),
            ('Extension Vite build', ['npm.cmd', 'run', 'build'], ROOT / 'prism-extension', env, None),
        ]
        for step, (stage_name, cmd, cwd, stage_env, xml) in enumerate(stages, 1):
            result = run_stage(stage_name, cmd, cwd=cwd, env=stage_env, junit=xml, position=step, total=len(stages))
            results.append(result)
            if result['status'] != 'passed':
                success = False
                break
    except (Exception, KeyboardInterrupt) as exc:
        success = False
        print(f'Kaynak dogrulamasi kesildi: {exc}', file=sys.stderr, flush=True)
    finally:
        totals = {key: sum(s.get(key, 0) for s in results) for key in ('tests', 'passed', 'failures', 'errors', 'skipped')}
        report = {'started_utc': started, 'completed_utc': datetime.now(timezone.utc).isoformat(),
                  'status': 'passed' if success else 'failed', 'python': sys.executable,
                  'stages': results, 'pytest_totals': totals,
                  'note': 'Pytest percentages are displayed live; Vitest uses its own progress output. Subtests are included only if the reporter counts them.'}
        target = CACHE / 'last-run.json'
        tmp = target.with_suffix('.tmp')
        tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        tmp.replace(target)
        print(f'\nTest raporu: {target}', flush=True)
        print(f'Pytest sonuc: {totals["passed"]}/{totals["tests"]} test, {totals["skipped"]} atlanan; genel durum: {report["status"]}', flush=True)
    return 0 if success else 1


if __name__ == '__main__':
    raise SystemExit(main())
