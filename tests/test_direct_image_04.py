"""Image CDN security and atomic output regression tests."""
import email.message
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "prism-engine"))
from core import image_download as mod


class FakeResponse:
    def __init__(self, kind="image/jpeg", chunks=None):
        self.headers = email.message.Message()
        self.headers["Content-Type"] = kind
        self.chunks = iter(chunks if chunks is not None else [b"image-content", b""])

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self, _):
        return next(self.chunks, b"")


class ImageSecurityTests(unittest.TestCase):
    def test_rejects_unapproved_hosts(self):
        self.assertTrue(mod.is_media_image_url("https://pbs.twimg.com/media/abc"))
        for value in ("https://127.0.0.1/private", "file:///etc/passwd",
                      "https://pbs.twimg.com.evil.example/a", "http://pbs.twimg.com/a",
                      "https://user:password@pbs.twimg.com/a"):
            self.assertFalse(mod.is_media_image_url(value), value)

    def test_atomic_download_and_name_collision(self):
        class Opener:
            def open(self, *args, **kwargs):
                return FakeResponse()
        with tempfile.TemporaryDirectory() as root, patch.object(mod, "build_opener", return_value=Opener()):
            a = pathlib.Path(mod.download_image("https://pbs.twimg.com/media/abc", root))
            b = pathlib.Path(mod.download_image("https://pbs.twimg.com/media/abc", root))
            self.assertEqual(a.read_bytes(), b"image-content")
            self.assertTrue(b.is_file())
            self.assertNotEqual(a, b)

    def test_rejects_html_and_cleans_temp_files(self):
        class Opener:
            def open(self, *args, **kwargs):
                return FakeResponse("text/html")
        with tempfile.TemporaryDirectory() as root, patch.object(mod, "build_opener", return_value=Opener()):
            with self.assertRaises(ValueError):
                mod.download_image("https://pbs.twimg.com/media/abc", root)
            self.assertEqual(list(pathlib.Path(root).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
