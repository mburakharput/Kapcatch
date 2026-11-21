"""Run on Windows with PySide6 installed: pytest -q tests/test_settings_tabs_qt.py"""
import os
import sys
from pathlib import Path
import pytest

pytest.importorskip('PySide6')
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
from kapcatch_qt import Kapcatch


@pytest.fixture(scope='module')
def app():
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    instance = QApplication.instance() or QApplication([])
    yield instance


@pytest.fixture
def window(app, monkeypatch, tmp_path):
    # Neither start the engine nor mutate the user's persisted settings.
    import kapcatch_qt
    monkeypatch.setattr(kapcatch_qt, 'settings_read', lambda: {'theme':'light', 'workers':4,
                                                               'output_dir':str(tmp_path)})
    monkeypatch.setattr(kapcatch_qt, 'settings_save', lambda _settings: None)
    monkeypatch.setattr(Kapcatch, 'start_motor', lambda self: None)
    monkeypatch.setattr(Kapcatch, 'refresh', lambda self: None)
    w = Kapcatch()
    w.timer.stop()
    yield w
    w.close()


def test_settings_tabs_show_only_chosen_panel(window):
    window.show_page(window.names.index('Ayarlar'))
    assert window.settings_tabs.count() == 5
    for index, title in enumerate(window.settings_tab_names):
        window.settings_tabs.setCurrentIndex(index)
        assert window.settings_panels.currentIndex() == index
        assert window.settings_tabs.tabIcon(index).isNull() is False
        assert window.settings_panels.currentWidget().isVisibleTo(window.settings_panels)
        for other in range(5):
            if other != index:
                assert not window.settings_panels.widget(other).isVisibleTo(window.settings_panels)


def test_light_dark_switch_recolors_tabs_and_keeps_selection(window):
    window.show_page(window.names.index('Ayarlar'))
    window.settings_tabs.setCurrentIndex(3)
    window.set_theme(0)
    assert window.settings_panels.currentIndex() == 3
    assert window.settings.get('theme') == 'dark'
    window.set_theme(1)
    assert window.settings_panels.currentIndex() == 3
    assert window.settings.get('theme') == 'light'


def test_default_folder_remains_in_sync(window, tmp_path):
    assert window.settings_folder.text() == window.folder.text()
    assert window.settings_folder.isReadOnly()
