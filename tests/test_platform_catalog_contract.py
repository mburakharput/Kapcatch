"""Explicit supported-platform catalogue and navigation contracts."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop'))
from platform_catalog import PLATFORM_GROUPS, PLATFORM_HOMES, official_platform_url


def test_catalogue_covers_engine_platforms_only():
    tree = ast.parse((ROOT / 'prism-engine/core/platforms.py').read_text(encoding='utf-8'))
    engine_hosts = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == 'PLATFORM_HOSTS' for t in n.targets))
    assert set(PLATFORM_HOMES) == set(engine_hosts)
    assert len(PLATFORM_HOMES) == 20
    assert sum(len(entries) for _, entries in PLATFORM_GROUPS) == 20


def test_catalogue_links_are_fixed_https_urls():
    from urllib.parse import urlsplit
    for key, url in PLATFORM_HOMES.items():
        parsed = urlsplit(url)
        assert parsed.scheme == 'https' and parsed.hostname and not parsed.username
        assert parsed.path in ('', '/')
        assert official_platform_url(key) == url
    import pytest
    with pytest.raises(KeyError):
        official_platform_url('http://127.0.0.1')


def test_navigation_and_clicks_use_catalogue_allowlist():
    ui = (ROOT / 'desktop/kapcatch_qt.py').read_text(encoding='utf-8')
    nav = (ROOT / 'desktop/navigation_icons.py').read_text(encoding='utf-8')
    assert "'Tarayıcılar', 'Platformlar', 'Ayarlar'" in ui
    assert 'self.make_platforms()' in ui
    assert 'QDesktopServices.openUrl(QUrl(url))' in ui
    assert 'official_platform_url(platform)' in ui
    assert "'Platformlar'" in nav
