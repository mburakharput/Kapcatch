"""Offline engine sidecar update security checks."""
import hashlib
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1] / "prism-engine"))
from engine_updates import check_yt_dlp_release, install_yt_dlp_sidecar, remove_yt_dlp_sidecar
from verified_updates import UpdateError
from core.yt_dlp_sidecar import sidecar_info


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
        self.position = 0
        self.headers = {"Content-Length": str(len(payload))}
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def read(self, n):
        chunk = self.payload[self.position:self.position+n]
        self.position += len(chunk)
        return chunk


class FakeOpener:
    def __init__(self, payload): self.payload = payload
    def open(self, *args, **kwargs): return FakeResponse(self.payload)


def make_release(payload):
    return {"tag_name":"2026.11.12","prerelease":False,"draft":False,"assets":[{
        "name":"yt-dlp.exe",
        "size":len(payload),
        "digest":"sha256:"+hashlib.sha256(payload).hexdigest(),
        "browser_download_url":"https://github.com/yt-dlp/yt-dlp/releases/download/2026.11.12/yt-dlp.exe"
    }]}


class EngineUpdateTests(unittest.TestCase):
    def test_verified_update_roundtrip_and_rollback(self):
        payload=b"MZ"+b"YT_DLP_EXECUTABLE"
        release=check_yt_dlp_release(make_release(payload))
        with tempfile.TemporaryDirectory() as directory:
            installed=install_yt_dlp_sidecar(release,directory,opener=FakeOpener(payload))
            self.assertEqual(installed["version"],"2026.11.12")
            self.assertTrue(sidecar_info(pathlib.Path(directory))["available"])
            remove_yt_dlp_sidecar(directory)
            self.assertFalse(sidecar_info(pathlib.Path(directory))["available"])

    def test_rejects_bad_hash_and_leaves_no_trusted_update(self):
        payload=b"MZexpected"
        release=check_yt_dlp_release(make_release(payload))
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(UpdateError):
                install_yt_dlp_sidecar(release,directory,opener=FakeOpener(b"MZtampered"))
            self.assertFalse(sidecar_info(pathlib.Path(directory))["available"])

    def test_disallows_untrusted_github_repository(self):
        data=make_release(b"MZgood")
        data["assets"][0]["browser_download_url"]="https://github.com/untrusted/yt-dlp/releases/download/2026.11.12/yt-dlp.exe"
        with self.assertRaises(UpdateError):
            check_yt_dlp_release(data)


if __name__=="__main__":
    unittest.main()
