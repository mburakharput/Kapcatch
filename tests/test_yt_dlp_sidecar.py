"""Offline yt-dlp sidecar verification and bundled fallback tests."""
from __future__ import annotations
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1] / "prism-engine"))
from core.yt_dlp_sidecar import command_for_engine, sidecar_info


class SidecarTests(unittest.TestCase):
    def test_missing_uses_bundled(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(command_for_engine(True, "C:/Kapcatch/prism-motor.exe", pathlib.Path(directory)),
                             ["C:/Kapcatch/prism-motor.exe", "--yt-dlp-cli"])
            self.assertFalse(sidecar_info(pathlib.Path(directory))["available"])

    def test_verified_sidecar_and_invalidated_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            tools = pathlib.Path(directory) / "tools"
            tools.mkdir()
            payload = b"MZ" + b"yt-dlp sample"
            (tools / "yt-dlp.exe").write_bytes(payload)
            (tools / "yt-dlp-manifest.json").write_text(json.dumps({
                "version":"2026.11.12", "size":len(payload),
                "sha256":hashlib.sha256(payload).hexdigest()
            }), encoding="utf-8")
            self.assertTrue(sidecar_info(pathlib.Path(directory))["available"])
            self.assertEqual(command_for_engine(True, "engine.exe", pathlib.Path(directory)),
                             [str(tools / "yt-dlp.exe")])
            (tools / "yt-dlp.exe").write_bytes(payload + b"tampered")
            self.assertFalse(sidecar_info(pathlib.Path(directory))["available"])
            self.assertEqual(command_for_engine(True, "engine.exe", pathlib.Path(directory)),
                             ["engine.exe", "--yt-dlp-cli"])

    def test_source_does_not_use_sidecar(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(command_for_engine(False, "python.exe", pathlib.Path(directory)),
                             ["python.exe", "-m", "yt_dlp"])


if __name__ == "__main__":
    unittest.main()
