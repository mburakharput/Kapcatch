"""Windows/PySide6 acceptance: platform catalogue navigation and official links."""
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip('PySide6')
from PySide6.QtWidgets import QApplication, QPushButton

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
import kapcatch_qt


def test_catalogue_buttons_open_only_approved_homepages(monkeypatch, tmp_path):
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(kapcatch_qt, 'settings_read', lambda: {'theme': 'light', 'output_dir': str(tmp_path)})
    monkeypatch.setattr(kapcatch_qt, 'settings_save', lambda *_: None)
    monkeypatch.setattr(kapcatch_qt.Kapcatch, 'start_motor', lambda *_: None)
    monkeypatch.setattr(kapcatch_qt.Kapcatch, 'refresh', lambda *_: None)
    opened = []
    monkeypatch.setattr(kapcatch_qt.QDesktopServices, 'openUrl', lambda url: opened.append(url.toString()) or True)
    window = kapcatch_qt.Kapcatch()
    try:
        window.timer.stop()
        index = window.names.index('Platformlar')
        window.show_page(index)
        assert window.stack.currentIndex() == index
        page = window.stack.currentWidget()
        buttons = [b for b in page.findChildren(QPushButton) if b.objectName() == 'platformLink']
        assert len(buttons) == 20
        youtube = next(b for b in buttons if b.text() == 'YouTube')
        youtube.click()
        assert opened == ['https://www.youtube.com/']
    finally:
        window.close()
