"""Static UI regressions that run without Qt in source CI."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'desktop'


def test_shared_folder_is_owned_by_batch_page():
    page = (ROOT / 'kapcatch_qt.py').read_text(encoding='utf-8')
    card = (ROOT / 'batch_cards.py').read_text(encoding='utf-8')
    assert "self.batch_folder = QLineEdit(self.folder.text())" in page
    assert "widget.payload(self.batch_folder.text().strip())" in page
    assert 'self.folder = QLineEdit' not in card
    assert "'output_dir': folder" in card


def test_platform_labels_are_tabs_only():
    page = (ROOT / 'kapcatch_qt.py').read_text(encoding='utf-8')
    card = (ROOT / 'batch_cards.py').read_text(encoding='utf-8')
    assert "self.batch_tabs.addTab(platform_icon(key)" in page
    assert "platform = QLabel" not in card


def test_paste_ends_with_newline_when_url_present():
    source = (ROOT / 'url_paste.py').read_text(encoding='utf-8')
    assert "pasted.rstrip('\\r\\n') + '\\n'" in source
    assert 'self.setTextCursor(cursor)' in source


def test_playlist_checkbox_reserves_the_complete_label_in_batch_toolbar():
    page = (ROOT / 'kapcatch_qt.py').read_text(encoding='utf-8')
    checkbox = (ROOT / 'visible_checkbox.py').read_text(encoding='utf-8')
    assert 'self.batch_playlist.require_full_label()' in page
    assert 'def require_full_label(self):' in checkbox
    assert 'self.setMinimumWidth(label_x + self.fontMetrics().horizontalAdvance(self.text()) + 4)' in checkbox
