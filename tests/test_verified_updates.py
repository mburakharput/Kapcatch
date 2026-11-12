"""Offline tests for verified update preparation (no network, no GitHub Actions)."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))
from app_version import installed_version
from verified_updates import (
    UpdateError, check_update, safe_release_url, stage_installer, verify_staged_installer,
    verify_publisher_signature, CheckedRedirects
)


def fixture_release(payload=b"installer-content"):
    checksum = hashlib.sha256(payload).hexdigest()
    return {
        "tag_name": "v0.5.0",
        "draft": False,
        "prerelease": False,
        "assets": [{
            "name": "Kapcatch-Setup-0.5.0.exe",
            "size": len(payload),
            "digest": "sha256:" + checksum,
            "browser_download_url":
                "https://github.com/mburakharput/Kapcatch/releases/download/v0.5.0/Kapcatch-Setup-0.5.0.exe"
        }]
    }


class Response:
    def __init__(self, payload):
        self.payload = payload
        self.position = 0
        self.headers = {"Content-Length": str(len(payload))}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self, limit=-1):
        if limit == -1:
            limit = len(self.payload)
        part = self.payload[self.position:self.position + limit]
        self.position += len(part)
        return part


class Opener:
    def __init__(self, payload):
        self.payload = payload

    def open(self, _request, timeout=None):
        return Response(self.payload)


class VerifiedReleaseTests(unittest.TestCase):
    def test_only_newer_stable_release_is_available(self):
        release = fixture_release()
        self.assertTrue(check_update("0.4.0", release)["update_available"])
        self.assertTrue(check_update("0.5.0-rc1", release)["update_available"])
        self.assertFalse(check_update("0.5.0", release)["update_available"])
        with self.assertRaises(UpdateError):
            check_update("0.4.0", dict(release, prerelease=True))

    def test_rejects_untrusted_or_unsigned_asset(self):
        base = fixture_release()
        for change in (
            {"digest": ""},
            {"digest": "sha256:invalid"},
            {"browser_download_url": "http://github.com/bad"},
            {"browser_download_url": "https://github.com.evil.test/file.exe"},
            {"browser_download_url": "https://github.com/other/repo/releases/download/v0.5.0/fake.exe"},
            {"size": 0},
        ):
            with self.subTest(change=change):
                release = dict(base, assets=[dict(base["assets"][0], **change)])
                with self.assertRaises(UpdateError):
                    check_update("0.4.0", release)

    def test_staging_is_atomic_verified_and_never_executes(self):
        payload = b"Kapcatch setup"
        update = check_update("0.4.0", fixture_release(payload))
        with tempfile.TemporaryDirectory() as root:
            with patch("verified_updates.os.system", side_effect=AssertionError("unexpected execution"),
                       create=True):
                path = stage_installer(update, root, opener=Opener(payload))
            self.assertEqual(path.read_bytes(), payload)
            verify_staged_installer(path, update)
            path.write_bytes(b"tampered data")
            with self.assertRaises(UpdateError):
                verify_staged_installer(path, update)
            self.assertEqual(len(list(pathlib.Path(root).glob("*.part"))), 0)

    def test_failed_checksum_leaves_no_installable_file(self):
        update = check_update("0.4.0", fixture_release(b"expected"))
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(UpdateError):
                stage_installer(update, root, opener=Opener(b"mismatch"))
            self.assertEqual(list(pathlib.Path(root).iterdir()), [])

    def test_embedded_version_is_used_and_bad_metadata_falls_back(self):
        with tempfile.TemporaryDirectory() as root:
            file=pathlib.Path(root)/"app-version.json"
            file.write_text('{"version":"0.7.1"}',encoding="utf-8")
            self.assertEqual(installed_version(file),"0.7.1")
            self.assertFalse(check_update(installed_version(file),fixture_release())["update_available"])
            file.write_text('{"version":"invalid"}',encoding="utf-8")
            self.assertEqual(installed_version(file),"0.4.0-rc1")

    def test_authenticode_requires_valid_signature_from_pinned_publisher(self):
        pin="0123456789abcdef0123456789abcdef01234567"
        stranger="ffffffffffffffffffffffffffffffffffffffff"
        with tempfile.TemporaryDirectory() as root:
            file=pathlib.Path(root)/"trusted-update-signers.json"
            setup=pathlib.Path(root)/"Kapcatch-Setup-0.5.0.exe"
            setup.write_bytes(b"fake payload - never execute")
            def mock_run(status,thumb):
                return lambda *args,**kwargs: SimpleNamespace(
                    returncode=0,stdout=json.dumps({
                        "status":status,"thumbprint":thumb}))
            with patch('verified_updates.sys.platform','win32'):
                file.write_text('{"sha1Thumbprints":[]}',encoding='utf-8')
                with self.assertRaisesRegex(UpdateError,'sertifikası tanımlı değil'):
                    verify_publisher_signature(setup,pin_file=file,runner=mock_run('Valid',pin))
                file.write_text(json.dumps({"sha1Thumbprints":[pin]}),encoding='utf-8')
                self.assertEqual(verify_publisher_signature(
                    setup,pin_file=file,runner=mock_run('Valid',pin)),pin.upper())
                with self.assertRaisesRegex(UpdateError,'geçersiz veya eksik'):
                    verify_publisher_signature(
                        setup,pin_file=file,runner=mock_run('NotSigned',pin))
                with self.assertRaisesRegex(UpdateError,'güvenilen Kapcatch yayıncısıyla'):
                    verify_publisher_signature(
                        setup,pin_file=file,runner=mock_run('Valid',stranger))

    def test_redirect_restricts_hosts(self):
        handler = CheckedRedirects()
        self.assertFalse(safe_release_url("https://github.com.evil.test/file"))
        with self.assertRaises(UpdateError):
            handler.redirect_request(None, None, 302, "moved", {}, "https://localhost/installer.exe")


if __name__ == "__main__":
    unittest.main()
