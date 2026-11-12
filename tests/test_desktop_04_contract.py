"""Static desktop integration checks; no Qt or Windows required."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop/kapcatch_qt.py"


class DesktopContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = DESKTOP.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)
        cls.window = next(n for n in cls.tree.body if isinstance(n, ast.ClassDef) and n.name == "Kapcatch")

    def test_six_pages(self):
        for page in ("Ana Sayfa", "Medyalar", "İndirmeler", "Geçmiş", "Tarayıcılar", "Ayarlar"):
            self.assertIn(page, self.source)

    def test_media_sync_is_read_only(self):
        self.assertIn("api('/api/media')", self.source)
        self.assertIn("api('/api/formats'", self.source)

    def test_confirmation_requires_click_handler(self):
        # Multiple explicit user actions now send consent: media download,
        # HTTP file download, queue reordering and concurrency settings.
        # Count only the consent-bearing payload in each approved handler.
        for name in ("download", "download_http_file",
                     "move_pending", "save_worker_count",
                     "resume_interrupted", "retry_task"):
            with self.subTest(handler=name):
                handler = next(n for n in self.window.body
                               if isinstance(n, ast.FunctionDef) and n.name == name)
                consent = [node for node in ast.walk(handler)
                           if isinstance(node, ast.Dict)
                           and any(isinstance(key, ast.Constant)
                                   and key.value == "user_confirmed"
                                   and isinstance(value, ast.Constant)
                                   and value.value is True
                                   for key, value in zip(node.keys, node.values)
                                   if key is not None)]
                # resume_interrupted and retry_task use dict(...) rather than
                # literal dictionaries; preserve and verify those contracts.
                if name in ("resume_interrupted", "retry_task"):
                    self.assertTrue("user_confirmed=True" in ast.unparse(handler))
                else:
                    self.assertGreaterEqual(len(consent), 1,
                        f"{name} must explicitly send user_confirmed=True")

        # Downloads are still initiated only by connected button handlers.
        for method in ("download", "download_http_file"):
            self.assertIn(f"self.{method}", self.source)

    def test_builder_packages_modern_desktop(self):
        builder = (ROOT / "installer/build-windows.ps1").read_text(encoding="utf-8")
        self.assertIn("kapcatch_qt.py", builder)
        self.assertIn("PySide6", builder)
        self.assertNotIn("klipivo_desktop.py", builder)


if __name__ == "__main__":
    unittest.main()
