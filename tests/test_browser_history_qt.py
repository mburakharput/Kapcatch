"""Live Qt acceptance for browser selector and History action states (Windows/offscreen)."""
import os
import sys
from pathlib import Path
import pytest

pytest.importorskip('PySide6')
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QListWidgetItem

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
import kapcatch_qt


@pytest.fixture(scope='module')
def qapp():
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(kapcatch_qt, 'settings_read', lambda: {'theme': 'light', 'output_dir': str(tmp_path)})
    monkeypatch.setattr(kapcatch_qt, 'settings_save', lambda _: None)
    monkeypatch.setattr(kapcatch_qt.Kapcatch, 'start_motor', lambda _: None)
    monkeypatch.setattr(kapcatch_qt.Kapcatch, 'refresh', lambda _: None)
    w = kapcatch_qt.Kapcatch()
    w.timer.stop()
    yield w
    w.close()


def test_browser_selector_exposes_all_supported_choices(window):
    select = window.extra_browser_select
    assert [select.itemData(i) for i in range(1, select.count())] == ['Brave', 'Vivaldi', 'Opera', 'Opera GX']
    assert 'Chrome' in window.browser_entries
    assert 'Edge' in window.browser_entries
    assert all(widget.isHidden() for widget in window.extra_browser_row_widgets)
    select.setCurrentIndex(1)
    assert all(not widget.isHidden() for widget in window.extra_browser_row_widgets)
    assert window.extra_browser_name.text() == 'Brave'
    assert window.extra_browser_entry.placeholderText() == 'Brave eklenti kimliği (32 karakter)'
    assert window.extra_browser_connect.text() == 'Brave bağla'
    assert window.extra_browser_open.isEnabled() == bool(kapcatch_qt.browser_executable('Brave'))



def test_extra_browser_row_reuses_chrome_edge_grid_columns(window):
    """The selected browser appears BELOW the picker, at identical columns."""
    window.show()
    QApplication.processEvents()
    grid = window.extra_browser_entry.parentWidget().layout()  # browser row lives in the card layout
    # The shared QGridLayout owns Chrome, Edge and the selected browser row.
    from PySide6.QtWidgets import QGridLayout
    browser_grid = next(item.layout() for item in
                        (grid.itemAt(i) for i in range(grid.count()))
                        if isinstance(item.layout(), QGridLayout))
    window.extra_browser_select.setCurrentIndex(1)
    QApplication.processEvents()
    for column, widget in enumerate(window.extra_browser_row_widgets):
        assert browser_grid.itemAtPosition(5, column).widget() is widget
        upper = browser_grid.itemAtPosition(0, column).widget()
        assert abs(widget.geometry().x() - upper.geometry().x()) <= 1
        assert abs(widget.width() - upper.width()) <= 1
    window.extra_browser_select.setCurrentIndex(0)
    assert all(widget.isHidden() for widget in window.extra_browser_row_widgets)

def test_history_action_availability(window, tmp_path):
    record = {'id': 'test', 'status': 'failed', 'output_dir': str(tmp_path)}
    item = QListWidgetItem('failed')
    item.setData(Qt.ItemDataRole.UserRole, record)
    window.history_list.addItem(item)
    window.history_list.setCurrentItem(item)
    assert window.history_retry.isEnabled()
    assert window.history_folder.isEnabled()
    assert not window.history_file.isEnabled()
    output = tmp_path / 'sample.mp4'
    output.write_bytes(b'fake test file')
    record = {'id': 'test', 'status': 'completed', 'output_file': str(output)}
    item.setData(Qt.ItemDataRole.UserRole, record)
    window.update_history_actions()
    assert not window.history_retry.isEnabled()
    assert window.history_file.isEnabled()
    assert window.history_folder.isEnabled()
    window.history_list.clearSelection()
    window.history_list.setCurrentRow(-1)
    window.update_history_actions()
    assert not window.history_retry.isEnabled()
    assert not window.history_file.isEnabled()


def test_retry_declined_does_not_create_new_download(window, monkeypatch, tmp_path):
    """A history row is not consent to create another download."""
    record = {'id': 'failed-1', 'status': 'failed', 'url': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
              'media_type': 'video', 'output_dir': str(tmp_path)}
    item = QListWidgetItem('failed')
    item.setData(Qt.ItemDataRole.UserRole, record)
    window.history_list.addItem(item)
    window.history_list.setCurrentItem(item)
    monkeypatch.setattr(kapcatch_qt.QMessageBox, 'question', lambda *args, **kwargs:
                        kapcatch_qt.QMessageBox.StandardButton.No)
    dispatched = []
    monkeypatch.setattr(window, 'work', lambda *args, **kwargs: dispatched.append(args))
    window.retry_task()
    assert dispatched == []
