"""Local-only task card formatting tests; no engine/download required."""
import os
import pathlib
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))
from PySide6.QtWidgets import QApplication
from task_cards import TaskCard, task_display


class TaskCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_progress_is_bounded(self):
        self.assertEqual(task_display({"progress": 200})["percent"], 100)
        self.assertEqual(task_display({"progress": -13})["percent"], 0)
        self.assertEqual(task_display({"progress": None})["percent"], 0)

    def test_transfer_metadata(self):
        result = task_display({
            "status": "downloading", "url": "https://x.com/example/status/12",
            "progress": 23.4, "bytes_received": 1024 * 1024,
            "total_bytes": 2 * 1024 * 1024, "speed": "1 MiB/s", "eta": "2s",
        })
        self.assertEqual(result["percent"], 23)
        self.assertIn("1.0 MiB / 2.0 MiB", result["detail"])
        self.assertIn("İndiriliyor", result["status"])

    def test_card_constructs_without_starting_download(self):
        card = TaskCard({"url": "https://x.com/a/status/1", "progress": 35})
        self.assertGreaterEqual(card.minimumHeight(), 90)
        card.close()


if __name__ == "__main__":
    unittest.main()
