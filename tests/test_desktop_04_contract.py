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
        download = next(n for n in self.window.body if isinstance(n, ast.FunctionDef) and n.name == "download")
        marked = [n for n in ast.walk(self.tree) if isinstance(n, ast.Dict)
                  and any(isinstance(key, ast.Constant) and key.value == "user_confirmed"
                          for key in n.keys if key is not None)]
        self.assertEqual(len(marked), 1)
        self.assertIn(marked[0], list(ast.walk(download)))

    def test_builder_packages_modern_desktop(self):
        builder = (ROOT / "installer/build-windows.ps1").read_text(encoding="utf-8")
        self.assertIn("kapcatch_qt.py", builder)
        self.assertIn("PySide6", builder)
        self.assertNotIn("klipivo_desktop.py", builder)


if __name__ == "__main__":
    unittest.main()
