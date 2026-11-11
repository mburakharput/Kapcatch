"""Offline regression: browser titles survive the task API and persistence contract."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "prism-engine"))
from core.task_manager import Task


class TaskTitleTests(unittest.TestCase):
    def test_human_title_serialized_and_bounded(self):
        task = Task("task_test", "https://x.com/user/status/123", "video",
                    title="Örnek gerçek gönderi başlığı")
        self.assertEqual(task.to_dict()["title"], "Örnek gerçek gönderi başlığı")
        self.assertEqual(len(Task("two", "https://x.com", "video", title="X" * 999).title), 240)

    def test_api_defines_and_returns_title(self):
        server = (ROOT / "prism-engine/api/server.py").read_text(encoding="utf-8")
        self.assertIn("title=req.title", server)
        self.assertIn("title=task.title", server)
        self.assertIn("title=task_dict.get('title')", server)


if __name__ == "__main__":
    unittest.main()
