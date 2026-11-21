"""Qt worker lifecycle regression: closing with active jobs must not crash."""
from __future__ import annotations

import os
import sys
import time
import pathlib
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication
from kapcatch_qt import Kapcatch


class QtShutdownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def new_window(self):
        with patch.object(Kapcatch, "start_motor"), patch.object(Kapcatch, "refresh"):
            return Kapcatch()

    def test_completion_delivery_runs_on_gui_thread(self):
        window = self.new_window()
        received = []
        window.work(lambda: "done", lambda value: received.append(
            (value, QThread.currentThread() == self.app.thread())))
        deadline = time.monotonic() + 5
        while (not received or window._jobs) and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertEqual(received, [("done", True)])
        window.close()

    def test_close_during_background_requests_does_not_destroy_qt_workers(self):
        window = self.new_window()
        window.show()
        received = []
        for number in range(8):
            def operation(value=number):
                time.sleep(0.08)
                return value
            window.work(operation, received.append)
        self.assertTrue(window._jobs)
        window.close()
        self.assertTrue(window._closing)
        self.assertFalse(window.isVisible())
        deadline = time.monotonic() + 8
        while (window._jobs or window.pool.activeThreadCount()) and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertFalse(window._jobs)
        self.assertEqual(received, [])  # Results must not touch widgets after close.
        self.assertEqual(window.pool.activeThreadCount(), 0)


if __name__ == "__main__":
    unittest.main()
