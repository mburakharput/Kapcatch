"""Offline PackPilot Ed25519 updater tests (no network or installer execution)."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))
from app_version import installed_version
from verified_updates import (
    UpdateError, check_update, safe_release_url, stage_installer,
    verify_staged_installer, CheckedRedirects, load_channel
)

PRIVATE_KEY = Ed25519PrivateKey.generate()
PUBLIC_KEY = PRIVATE_KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
CHANNEL = {
    "repository": "mburakharput/uygulama-guncellemeleri",
    "asset_prefix": "Kapcatch",
    "tag_prefix": "Kapcatch-v",
    "signing_public_key": PUBLIC_KEY
}


class Response:
    def __init__(self, payload):
        self.data = payload
        self.cursor = 0
        self.headers = {"Content-Length": str(len(payload))}
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit=-1):
        if limit < 0: limit = len(self.data)
        chunk = self.data[self.cursor:self.cursor + limit]
        self.cursor += len(chunk)
        return chunk


class FakeTransport:
    def __init__(self, url_data):
        self.data = url_data
    def open(self, request, timeout=None):
        url = getattr(request, "full_url", request)
        if url not in self.data:
            raise AssertionError(f"Unexpected external request: {url}")
        return Response(self.data[url])


def fixture_release(payload=b"example-setup", version="0.5.0",
                    setup_name="Kapcatch-Setup-x64.exe"):
    tag = "Kapcatch-v" + version
    base = f"https://github.com/{CHANNEL['repository']}/releases/download/{tag}/"
    manifest = {
        "app": "Kapcatch", "version": version, "tag": tag,
        "name": setup_name, "size": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest()
    }
    raw = json.dumps(manifest, separators=(",", ":")).encode("utf-8")
    signature = PRIVATE_KEY.sign(raw).hex().encode("ascii")
    def asset(name, data):
        return {"name": name, "size": len(data),
                "browser_download_url": base + name,
                "digest": "sha256:" + hashlib.sha256(data).hexdigest()}
    release = {
        "tag_name": tag, "draft": False, "prerelease": False,
        "assets": [
            asset("Kapcatch-manifest.json", raw),
            asset("Kapcatch-manifest.json.sig", signature),
            asset(setup_name, payload)
        ],
    }
    transport = FakeTransport({
        base + "Kapcatch-manifest.json": raw,
        base + "Kapcatch-manifest.json.sig": signature,
        base + setup_name: payload
    })
    return release, transport, manifest


class PackPilotUpdatesTests(unittest.TestCase):
    def test_newer_stable_signed_release_only(self):
        release, transport, _ = fixture_release()
        self.assertTrue(check_update("0.4.0", [release], channel=CHANNEL,
                                     transport=transport)["update_available"])
        self.assertTrue(check_update("0.5.0-rc1", release, channel=CHANNEL,
                                     transport=transport)["update_available"])
        self.assertFalse(check_update("0.5.0", [release], channel=CHANNEL,
                                      transport=transport)["update_available"])
        self.assertFalse(check_update("0.4.0", [dict(release, draft=True)],
                                      channel=CHANNEL)["update_available"])
        self.assertFalse(check_update("0.4.0", [dict(release, prerelease=True)],
                                      channel=CHANNEL)["update_available"])
        other = dict(release, tag_name="MediAsist-v9.0.0")
        self.assertFalse(check_update("0.4.0", [other], channel=CHANNEL)
                         ["update_available"])

    def test_two_distinct_signed_setup_names_select_exact_assets_and_stage(self):
        # Same version, different publication names: the signature decides.
        payload = b"identical verified installer bytes"
        filenames = ("Kapcatch-Windows-Installer.exe", "MyCustomRelease_2026.exe")
        for expected in filenames:
            with self.subTest(name=expected), tempfile.TemporaryDirectory() as folder:
                release, transport, manifest = fixture_release(
                    payload=payload, version="0.5.0", setup_name=expected
                )
                # A second plausible Setup must not override the signed name.
                base = (f"https://github.com/{CHANNEL['repository']}/releases/"
                        "download/Kapcatch-v0.5.0/")
                other = next(name for name in filenames if name != expected)
                release["assets"].append({
                    "name": other, "size": len(payload),
                    "browser_download_url": base + other,
                })
                result = check_update("0.4.0", release, channel=CHANNEL,
                                      transport=transport)
                self.assertTrue(result["signature_verified"])
                self.assertEqual(result["filename"], manifest["name"])
                self.assertEqual(result["url"], base + expected)
                saved = stage_installer(result, folder, opener=transport)
                self.assertEqual(saved.name, expected)
                self.assertEqual(saved.read_bytes(), payload)
                verify_staged_installer(saved, result)

    def test_signed_manifest_rejects_path_url_and_unsafe_exe_names(self):
        forbidden = (
            "../Kapcatch-Setup.exe", "subdir/Kapcatch-Setup.exe",
            r"subdir\\Kapcatch-Setup.exe", "https://example.com/a.exe",
            "Kapcatch..Setup.exe", "Kapcatch-Setup.exe?download=1",
            "Kapcatch-Setup.exe.bat", "CON.exe", "Kapcatch:Setup.exe",
        )
        for name in forbidden:
            with self.subTest(name=name):
                release, transport, _ = fixture_release(setup_name=name)
                with self.assertRaisesRegex(UpdateError, "adı geçersiz"):
                    check_update("0.4.0", release, channel=CHANNEL,
                                 transport=transport)

    def test_duplicate_exact_asset_name_is_rejected(self):
        release, transport, _ = fixture_release(setup_name="Bespoke-Setup.exe")
        duplicated = dict(release["assets"][-1])
        release["assets"].append(duplicated)
        with self.assertRaisesRegex(UpdateError, "yinelenmiş"):
            check_update("0.4.0", release, channel=CHANNEL, transport=transport)

    def test_signed_custom_name_rejects_bad_signature_and_bad_sha256(self):
        release, transport, _ = fixture_release(
            payload=b"valid-bytes", setup_name="OneOffSetup.exe")
        sig_url = release["assets"][1]["browser_download_url"]
        broken_signature = FakeTransport({
            **transport.data, sig_url: b"0" * 128,
        })
        with self.assertRaisesRegex(UpdateError, "Ed25519"):
            check_update("0.4.0", release, channel=CHANNEL,
                         transport=broken_signature)

        update = check_update("0.4.0", release, channel=CHANNEL,
                              transport=transport)
        corrupted = FakeTransport({
            **transport.data, update["url"]: b"other-bytes",
        })
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(UpdateError):
                stage_installer(update, folder, opener=corrupted)
            self.assertEqual(list(pathlib.Path(folder).iterdir()), [])

    def test_signed_online_setup_name_is_supported(self):
        for setup_name in ("Kapcatch-Setup-0.5.0-Online.exe",
                           "Kapcatch-Setup-x64-Online.exe"):
            with self.subTest(setup_name=setup_name):
                release, transport, _ = fixture_release(setup_name=setup_name)
                result = check_update("0.4.0", release, channel=CHANNEL,
                                      transport=transport)
                self.assertTrue(result["update_available"])
                self.assertEqual(result["filename"], setup_name)

    def test_signed_online_setup_rejects_unexpected_filename(self):
        release, transport, _ = fixture_release(
            setup_name="Kapcatch-Setup-0.5.0-Online.exe.bat")
        with self.assertRaisesRegex(UpdateError, "adı geçersiz"):
            check_update("0.4.0", release, channel=CHANNEL,
                         transport=transport)

    def test_tampered_manifest_or_signature_rejected(self):
        release, transport, _ = fixture_release()
        manifest_url = release["assets"][0]["browser_download_url"]
        signature_url = release["assets"][1]["browser_download_url"]
        cases = [
            {manifest_url: transport.data[manifest_url] + b" "},
            {signature_url: (b"0" if transport.data[signature_url][0:1] != b"0" else b"1")
             + transport.data[signature_url][1:]},
            {signature_url: b"invalid"},
        ]
        for changed in cases:
            with self.subTest(change=list(changed)):
                fake = FakeTransport(dict(transport.data, **changed))
                with self.assertRaisesRegex(UpdateError, "Ed25519"):
                    check_update("0.4.0", release, channel=CHANNEL, transport=fake)

    def test_wrong_ed25519_public_key_rejects_valid_packpilot_signature(self):
        release, transport, _ = fixture_release()
        wrong_key = dict(CHANNEL, signing_public_key="0" * 64)
        with self.assertRaisesRegex(UpdateError, "Ed25519"):
            check_update("0.4.0", release, channel=wrong_key, transport=transport)

    def test_missing_signature_or_wrong_publisher_or_wrong_size_rejected(self):
        release, transport, _ = fixture_release()
        for altered in (
            [release["assets"][0], release["assets"][2]],
            [dict(asset, size=asset["size"] + 1)
             if asset["name"].endswith(".exe") else asset
             for asset in release["assets"]],
            [dict(asset, browser_download_url="https://evil.test/installer.exe")
             if asset["name"].endswith(".exe") else asset
             for asset in release["assets"]],
        ):
            with self.subTest(assets=altered):
                with self.assertRaises(UpdateError):
                    check_update("0.4.0", dict(release, assets=altered),
                                 channel=CHANNEL, transport=transport)

    def test_manifest_cross_app_or_version_refused(self):
        release, transport, manifest = fixture_release()
        url = release["assets"][0]["browser_download_url"]
        sig_url = release["assets"][1]["browser_download_url"]
        for key, value in (("app", "MediAsist"), ("version", "0.6.0"),
                           ("tag", "Kapcatch-v0.6.0")):
            with self.subTest(key=key):
                modified = dict(manifest, **{key: value})
                raw = json.dumps(modified, separators=(",", ":")).encode("utf-8")
                fake = FakeTransport(dict(transport.data, **{
                    url: raw, sig_url: PRIVATE_KEY.sign(raw).hex().encode("ascii")
                }))
                with self.assertRaisesRegex(UpdateError, "eşleşmesi"):
                    check_update("0.4.0", release, channel=CHANNEL, transport=fake)

    def test_stage_and_recheck_hash_without_executing(self):
        payload = b"Kapcatch setup bytes"
        release, transport, _ = fixture_release(payload)
        update = check_update("0.4.0", release, channel=CHANNEL, transport=transport)
        with tempfile.TemporaryDirectory() as root:
            with patch("verified_updates.os.system",
                       side_effect=AssertionError("unexpected execution"), create=True):
                file = stage_installer(update, root, opener=transport)
            self.assertEqual(file.read_bytes(), payload)
            verify_staged_installer(file, update)
            file.write_bytes(b"changed")
            with self.assertRaises(UpdateError):
                verify_staged_installer(file, update)
            self.assertEqual(list(pathlib.Path(root).glob("*.part")), [])

    def test_unverified_data_cannot_stage(self):
        release, transport, _ = fixture_release()
        update = check_update("0.4.0", release, channel=CHANNEL, transport=transport)
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(UpdateError):
                stage_installer(dict(update, signature_verified=False), root,
                                opener=transport)
            self.assertEqual(list(pathlib.Path(root).iterdir()), [])

    def test_bad_payload_leaves_no_installer(self):
        release, transport, _ = fixture_release(b"expected")
        update = check_update("0.4.0", release, channel=CHANNEL, transport=transport)
        wrong = FakeTransport(dict(transport.data, **{update["url"]: b"mismatch"}))
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(UpdateError):
                stage_installer(update, root, opener=wrong)
            self.assertEqual(list(pathlib.Path(root).iterdir()), [])

    def test_unconfigured_public_key_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            file = pathlib.Path(root) / "update-channel.json"
            file.write_text(json.dumps(dict(CHANNEL, signing_public_key="")),
                            encoding="utf-8")
            with self.assertRaisesRegex(UpdateError, "açık anahtarı tanımlı değil"):
                load_channel(file)

    def test_embedded_version_and_redirect_security(self):
        release, transport, _ = fixture_release()
        with tempfile.TemporaryDirectory() as root:
            file = pathlib.Path(root) / "app-version.json"
            file.write_text('{"version":"0.7.1"}', encoding="utf-8")
            self.assertEqual(installed_version(file), "0.7.1")
            self.assertFalse(check_update(installed_version(file), release,
                                          channel=CHANNEL)["update_available"])
            file.write_text('{"version":"invalid"}', encoding="utf-8")
            self.assertEqual(installed_version(file), "0.4.0-rc1")
        self.assertFalse(safe_release_url("https://github.com.evil.test/file"))
        with self.assertRaises(UpdateError):
            CheckedRedirects().redirect_request(
                None, None, 302, "moved", {}, "https://localhost/fake.exe")


if __name__ == "__main__":
    unittest.main()
