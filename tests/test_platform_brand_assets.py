"""Offline acceptance of bundled platform brand art shared by two pages."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop'))
from platform_catalog import PLATFORM_HOMES
from batch_platform_tabs import PLATFORM_ORDER, LABELS, platform_group


def test_every_supported_platform_has_its_own_brand_art():
    images = ROOT / 'desktop/assets/platforms'
    assert set(p.stem for p in images.glob('*.png')) == set(PLATFORM_HOMES)
    for key in PLATFORM_HOMES:
        data = (images / (key + '.png')).read_bytes()
        assert data.startswith(b'\x89PNG\r\n\x1a\n')
        assert len(data) > 200


def test_preview_uses_same_keys_as_catalogue():
    assert set(PLATFORM_HOMES) <= set(PLATFORM_ORDER)
    assert set(PLATFORM_HOMES) <= set(LABELS)
    assert platform_group({'url': 'https://rumble.com/vabc'}) == 'rumble'
    assert platform_group({'url': 'https://kick.com/example'}) == 'kick'
    assert platform_group({'url': 'https://vk.com/video-1'}) == 'vk'
    assert platform_group({'url': 'https://kick.com.evil.example/video'}) == 'other'


def test_compiled_application_bundles_brand_art():
    script = (ROOT / 'installer/build-windows.ps1').read_text(encoding='utf-8')
    assert '--add-data "assets\\platforms;assets\\platforms"' in script
    source = (ROOT / 'desktop/platform_icons.py').read_text(encoding='utf-8')
    assert "ARTWORK / (key + '.png')" in source
    assert 'QIcon(str(image_path))' in source
