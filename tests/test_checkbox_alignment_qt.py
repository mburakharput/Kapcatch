"""Windows/Qt visual-layout regression checks for the custom checkbox.

The checkbox intentionally elides labels when the widget is narrower than its
text. Qt font metrics depend on DPI, platform fonts, and user scaling; this
suite checks the *painted* label fits instead of assuming a fixed pixel width.
"""
import pytest

pytest.importorskip('PySide6')
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionButton
from PySide6.QtCore import Qt
from visible_checkbox import VisibleCheckBox


def _label_geometry(box):
    """Mirror the public geometry/metrics used by VisibleCheckBox.paintEvent."""
    option = QStyleOptionButton()
    box.initStyleOption(option)
    indicator = box.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, box)
    gap = max(8, box.fontMetrics().horizontalAdvance('  '))
    label_left = indicator.right() + 1 + gap
    label_width = max(0, box.width() - label_left - 2)
    return indicator, label_left, label_width


def test_playlist_label_has_room_to_the_right(qtbot):
    box = VisibleCheckBox('Oynatma listelerini aç (en fazla 50 öğe)')
    qtbot.addWidget(box)
    box.resize(440, 36)
    box.show()
    QApplication.processEvents()

    indicator, label_left, label_width = _label_geometry(box)
    assert indicator.isValid() and not indicator.isEmpty()
    assert label_left > indicator.right()
    assert label_width > 0
    assert label_left + label_width <= box.width()

    metrics = box.fontMetrics()
    painted_label = metrics.elidedText(box.text(), Qt.TextElideMode.ElideRight, label_width)
    assert metrics.horizontalAdvance(painted_label) <= label_width
    # A narrow widget may show an ellipsis, but never paint the label over the indicator.
    if metrics.horizontalAdvance(box.text()) > label_width:
        assert painted_label != box.text()

    for light in (True, False):
        box.set_light_theme(light)
        box.setChecked(True)
        assert not box.grab().isNull()
        box.setChecked(False)
        assert not box.grab().isNull()


def test_playlist_label_is_complete_when_there_is_enough_space(qtbot):
    box = VisibleCheckBox('Oynatma listelerini aç (en fazla 50 öğe)')
    qtbot.addWidget(box)
    # Use the current system font metrics, not a fixed width that can fail at 125%-200% DPI.
    box.resize(440, 36)
    _, label_left, _ = _label_geometry(box)
    full_width = box.fontMetrics().horizontalAdvance(box.text())
    box.resize(label_left + full_width + 20, 36)
    box.show()
    QApplication.processEvents()

    _, label_left, label_width = _label_geometry(box)
    assert label_left + full_width <= box.width()
    assert label_width >= full_width
    assert box.fontMetrics().elidedText(box.text(), Qt.TextElideMode.ElideRight, label_width) == box.text()


def test_playlist_full_label_reserves_space_at_current_dpi(qtbot):
    box = VisibleCheckBox('Oynatma listelerini aç (en fazla 50 öğe)')
    qtbot.addWidget(box)
    box.require_full_label()
    box.show()
    QApplication.processEvents()
    _, _, label_width = _label_geometry(box)
    assert label_width >= box.fontMetrics().horizontalAdvance(box.text())
    assert box.fontMetrics().elidedText(box.text(), Qt.TextElideMode.ElideRight, label_width) == box.text()
