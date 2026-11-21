"""Qt live tab/selection regression; run with QT_QPA_PLATFORM=offscreen if headless."""
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))

from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QTabBar, QPlainTextEdit
from batch_cards import BatchCard
from batch_platform_tabs import platform_group, platform_tab_label, PLATFORM_ORDER


def test_tabs_keep_selection_across_platform_changes(tmp_path):
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    layout = QVBoxLayout(parent)
    cards = [BatchCard({'url': 'https://youtu.be/abc', 'platform': 'youtube', 'title': 'A'}, str(tmp_path)),
             BatchCard({'url': 'https://x.com/user/status/123', 'platform': 'twitter', 'title': 'B'}, str(tmp_path))]
    for card in cards:
        layout.addWidget(card)
    parent.show()
    cards[0].check.setChecked(False)
    for card in cards:
        card.setVisible(platform_group(card.item) == 'twitter')
    assert not cards[0].isVisible()
    assert cards[1].isVisible()
    for card in cards:
        card.setVisible(True)
    assert cards[0].check.isChecked() is False
    assert cards[1].check.isChecked() is True
    parent.close()


def test_tab_names():
    assert platform_tab_label('youtube').endswith('YouTube')


def test_shared_folder_for_selected_cards(tmp_path):
    from PySide6.QtWidgets import QLineEdit
    app = QApplication.instance() or QApplication([])
    first = BatchCard({'url': 'https://youtu.be/one', 'platform': 'youtube'}, str(tmp_path))
    second = BatchCard({'url': 'https://x.com/a/status/123', 'platform': 'twitter'}, str(tmp_path))
    assert first.findChildren(QLineEdit) == []
    assert second.findChildren(QLineEdit) == []
    assert first.payload(str(tmp_path))['output_dir'] == str(tmp_path)
    assert second.payload(str(tmp_path))['output_dir'] == str(tmp_path)
    assert first.findChildren(__import__('PySide6.QtWidgets', fromlist=['QLabel']).QLabel)


def test_platform_icons_are_renderable():
    from platform_icons import platform_icon
    app = QApplication.instance() or QApplication([])
    for platform in ('all', 'youtube', 'twitter', 'instagram', 'tiktok', 'other'):
        assert not platform_icon(platform).isNull()
