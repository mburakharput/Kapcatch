"""PySide6 smoke tests. Runs offscreen; no motor, browser or download is started."""
import os
import sys
import pathlib
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))

from PySide6.QtWidgets import QApplication
from kapcatch_qt import Kapcatch


class DesktopSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        with patch.object(Kapcatch, "start_motor"), patch.object(Kapcatch, "refresh"):
            self.window = Kapcatch()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()

    def test_navigation_and_controls(self):
        self.assertEqual(self.window.stack.count(), 6)
        self.assertFalse(self.window.download_btn.isEnabled())
        for index in range(6):
            self.window.show_page(index)
            self.assertEqual(self.window.stack.currentIndex(), index)

    def test_media_view_filters_without_downloading(self):
        self.window.media = [
            {"id": "one", "title": "Video", "type": "video", "platform": "x.com"},
            {"id": "two", "title": "Fotoğraf", "type": "image", "platform": "instagram.com"},
        ]
        self.window.draw_media()
        self.assertEqual(self.window.media_list.count(), 2)
        self.window.media_filter.setCurrentIndex(2)
        self.assertEqual(self.window.media_list.count(), 1)
        self.assertEqual(self.window.media_list.item(0).data(256)["id"], "two")


if __name__ == "__main__":
    unittest.main()
