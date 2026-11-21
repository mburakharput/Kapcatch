"""Offline public-thumbnail bounds and native card tests."""
import io
import pathlib
import sys
import unittest
from email.message import Message
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))
from media_cards import MediaCard, fetch_thumbnail, safe_thumbnail_url


class Response(io.BytesIO):
    def __init__(self, payload, mime="image/png"):
        super().__init__(payload)
        self.headers = Message()
        self.headers["Content-Type"] = mime


class ThumbTests(unittest.TestCase):
    def test_allowed_and_forbidden_sources(self):
        self.assertEqual(safe_thumbnail_url("https://pbs.twimg.com/media/img.jpg"),
                         "https://pbs.twimg.com/media/img.jpg")
        for url in ("file:///c:/secret", "http://pbs.twimg.com/a",
                    "https://127.0.0.1/p", "https://pbs.twimg.com.evil.test/a",
                    "https://user:pass@pbs.twimg.com/media/a",
                    "https://pbs.twimg.com:8443/a", "data:image/png;base64,abc"):
            self.assertFalse(safe_thumbnail_url(url), url)

    def test_image_type_and_size(self):
        class Opener:
            def __init__(self, payload, mime="image/png"):
                self.payload = payload
                self.mime = mime

            def open(self, *args, **kwargs):
                return Response(self.payload, self.mime)

        with patch("media_cards.validate_thumbnail_target"), patch("media_cards.build_opener", return_value=Opener(b"small")):
            self.assertEqual(fetch_thumbnail("https://i.ytimg.com/vi/id/default.jpg"), b"small")
        with patch("media_cards.validate_thumbnail_target"), patch("media_cards.build_opener", return_value=Opener(b"<html>", "text/html")):
            with self.assertRaises(ValueError):
                fetch_thumbnail("https://pbs.twimg.com/media/a")
        with patch("media_cards.validate_thumbnail_target"), patch("media_cards.build_opener", return_value=Opener(b"x" * (2 * 1024 * 1024 + 1))):
            with self.assertRaises(ValueError):
                fetch_thumbnail("https://pbs.twimg.com/media/a")


if __name__ == "__main__":
    unittest.main()
