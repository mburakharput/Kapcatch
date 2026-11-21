"""Platform labels and grouping remain independent of the Qt runtime."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from batch_platform_tabs import PLATFORM_ORDER, platform_group, platform_tab_label


def test_known_platforms_from_api():
    assert platform_group({'platform': 'youtube', 'url': 'https://youtu.be/abc'}) == 'youtube'
    assert platform_group({'platform': 'twitter', 'url': 'https://x.com/a/status/1'}) == 'twitter'


def test_host_fallback_and_subdomain():
    assert platform_group({'url': 'https://m.youtube.com/watch?v=test'}) == 'youtube'
    assert platform_group({'url': 'https://www.instagram.com/reel/abc'}) == 'instagram'
    assert platform_group({'url': 'https://x.com/a/status/123'}) == 'twitter'


def test_host_suffix_is_not_forged():
    assert platform_group({'url': 'https://youtube.com.evil.example/a'}) == 'other'
    assert platform_group({'url': 'file:///etc/passwd'}) == 'other'


def test_platform_order_and_labels():
    assert 'youtube' in PLATFORM_ORDER and 'twitter' in PLATFORM_ORDER
    assert 'YouTube' in platform_tab_label('youtube')
    assert 'X' in platform_tab_label('twitter')
    assert 'Tümü' in platform_tab_label('all')
