"""Windows PySide6 acceptance for all-button feedback and browser dropdown."""
import os
import sys
import unittest
from pathlib import Path

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, 'PySide6 runtime unavailable')
class ClickFeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop'))
        cls.app = QApplication.instance() or QApplication([])

    def test_click_acknowledgement_fades_without_changing_handler(self):
        from kapcatch_qt import FeedbackButton
        button = FeedbackButton('Test')
        called = []
        button.clicked.connect(lambda: called.append(1))
        try:
            button.click()
            self.assertEqual(called, [1])
            self.assertTrue(button.property('clickFeedback'))
            self.assertTrue(button._feedback_timer.isSingleShot())
            self.assertTrue(button._feedback_timer.isActive())
            self.assertEqual(button._feedback_timer.interval(), 240)

            # Avoid nested Qt event-loop waits (QTest.qWait), which can hang
            # on some Windows Qt platforms. Exercise the same timeout handler
            # deterministically, without starting a media task or waiting.
            button._feedback_timer.stop()
            button._feedback_timer.timeout.emit()
            self.assertFalse(button.property('clickFeedback'))
            self.assertEqual(called, [1])
        finally:
            button.close()

    def test_disabled_button_never_signals_click(self):
        from kapcatch_qt import FeedbackButton
        button = FeedbackButton('Test')
        called = []
        button.clicked.connect(lambda: called.append(1))
        button.setEnabled(False)
        button.click()
        self.assertFalse(called)
        self.assertFalse(bool(button.property('clickFeedback')))

    def test_browser_dropdown_is_custom_arrow_picker(self):
        from kapcatch_qt import SoftComboBox
        widget = SoftComboBox()
        widget.addItem('Tarayıcı seçin', '')
        widget.addItem('Brave', 'Brave')
        widget.setMinimumWidth(285)
        widget.show()
        self.assertEqual(widget.currentData(), '')
        self.assertGreaterEqual(widget.minimumWidth(), 285)
        widget.setCurrentIndex(1)
        self.assertEqual(widget.currentData(), 'Brave')
        widget.close()
