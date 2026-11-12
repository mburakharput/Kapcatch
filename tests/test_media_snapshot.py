"""Offline regression tests for passive browser-to-desktop media metadata."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "prism-engine"))
from core.media_snapshot import MediaSnapshots


class FakeClock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


class MediaSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.store = MediaSnapshots(clock=self.clock)

    def test_roundtrip_and_no_credentials(self):
        self.store.update({
            "pageUrl": "https://x.com/home", "pageTitle": "Ana sayfa",
            "items": [{
                "id": "post-1", "type": "video", "url": "blob:https://x.com/123",
                "pageUrl": "https://x.com/example/status/123",
                "label": "Gönderi başlığı",
                "cookie": "secret", "authorization": "private", "thumbnailUrl": "data:image/png;base64,private",
            }],
        })
        result = self.store.list_items()
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["url"], "https://x.com/example/status/123")
        self.assertEqual(item["title"], "Gönderi başlığı")
        for secret in ("cookie", "authorization"):
            self.assertNotIn(secret, item)
        self.assertEqual(item["thumbnailUrl"], "")

    def test_public_thumbnails_only(self):
        self.store.update({
            "pageUrl": "https://x.com/home",
            "items": [
                {"id": "one", "type": "video", "url": "https://x.com/u/status/1",
                 "thumbnailUrl": "https://pbs.twimg.com/media/photo.jpg"},
                {"id": "two", "type": "video", "url": "https://x.com/u/status/2",
                 "thumbnailUrl": "http://127.0.0.1/secret"},
                {"id": "three", "type": "video", "url": "https://x.com/u/status/3",
                 "thumbnailUrl": "https://pbs.twimg.com.evil.example/secret"},
            ]
        })
        images = {item["id"]: item["thumbnailUrl"] for item in self.store.list_items()["items"]}
        self.assertEqual(images["one"], "https://pbs.twimg.com/media/photo.jpg")
        self.assertFalse(images["two"])
        self.assertFalse(images["three"])

    def test_dedupe_and_empty_viewport_replaces_previous(self):
        page = "https://x.com/home"
        item = {"id": "x:123", "url": "https://x.com/user/status/123", "type": "video"}
        self.store.update({"pageUrl": page, "items": [item, item]})
        self.assertEqual(len(self.store.list_items()["items"]), 1)
        self.store.update({"pageUrl": page, "items": []})
        self.assertEqual(self.store.list_items()["items"], [])

    def test_cross_tab_duplicate_is_displayed_once(self):
        media = [{"id": "post:123", "type": "video",
                  "url": "https://x.com/user/status/123"}]
        self.store.update({"pageUrl": "https://x.com/home", "items": media})
        self.clock.now = 1
        self.store.update({"pageUrl": "https://x.com/user/status/123", "items": media})
        result = self.store.list_items()
        self.assertEqual(result["pages"], 2)
        self.assertEqual(len(result["items"]), 1)

    def test_ttl(self):
        self.store.update({"pageUrl": "https://x.com/home", "items": []})
        self.clock.now = 181
        self.assertEqual(self.store.list_items()["pages"], 0)

    def test_rejects_untrusted_urls_and_unbounded_payloads(self):
        for url in ("file:///etc/passwd", "http://username:secret@x.com/home", "not-a-url"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.store.update({"pageUrl": url, "items": []})
        with self.assertRaises(ValueError):
            self.store.update({"pageUrl": "https://x.com/home", "items": [{}] * 81})


if __name__ == "__main__":
    unittest.main()
