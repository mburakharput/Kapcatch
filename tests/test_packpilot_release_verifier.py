"""Independent PackPilot manifest/Setup acceptance tests (no network)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "verify_packpilot_release", ROOT / "installer/verify_packpilot_release.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

KEY = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
PUBLIC = KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


class PackPilotReleaseVerifierTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.config = root / "release-config.json"
        self.manifest = root / "Kapcatch-manifest.json"
        self.sig = root / "Kapcatch-manifest.json.sig"
        self.setup = root / "Kapcatch-Setup-x64.exe"
        self.payload = b"Sample EXE content for offline integrity test"
        self.setup.write_bytes(self.payload)
        self.config.write_text(json.dumps({
            "version": "0.5.0", "repository": "mburakharput/uygulama-guncellemeleri",
            "asset_prefix": "Kapcatch", "tag_prefix": "Kapcatch-v",
            "signing_public_key": PUBLIC,
        }), encoding="utf-8")
        self.manifest_data = {
            "app": "Kapcatch", "version": "0.5.0", "tag": "Kapcatch-v0.5.0",
            "name": self.setup.name, "size": len(self.payload),
            "sha256": hashlib.sha256(self.payload).hexdigest(),
        }
        self.write_signed_manifest()

    def write_signed_manifest(self):
        raw = json.dumps(self.manifest_data, ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
        self.manifest.write_bytes(raw)
        self.sig.write_text(KEY.sign(raw).hex(), encoding="ascii")

    def run_check(self):
        return MODULE.verify(self.manifest, self.sig, self.setup, self.config)

    def test_accepts_real_raw_ed25519_signature_and_checksum(self):
        self.assertEqual(self.run_check()["version"], "0.5.0")

    def test_rejects_tampered_executable(self):
        self.setup.write_bytes(self.payload + b"changed")
        with self.assertRaisesRegex(ValueError, "boyutu"):
            self.run_check()

    def test_rejects_tampered_signature(self):
        self.sig.write_text("0" * 128, encoding="ascii")
        with self.assertRaisesRegex(ValueError, "Ed25519"):
            self.run_check()

    def test_rejects_mismatched_app_and_version(self):
        for change in ({"app": "MediAsist"}, {"version": "0.6.0"},
                       {"tag": "MediAsist-v0.5.0"}):
            with self.subTest(change=change):
                original=dict(self.manifest_data)
                self.manifest_data.update(change)
                self.write_signed_manifest()
                with self.assertRaisesRegex(ValueError, "kimliği"):
                    self.run_check()
                self.manifest_data=original
                self.write_signed_manifest()

    def test_missing_public_key_is_fail_closed(self):
        cfg=json.loads(self.config.read_text(encoding="utf-8"))
        cfg["signing_public_key"]=""
        self.config.write_text(json.dumps(cfg), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "açık anahtar"):
            self.run_check()


if __name__ == "__main__":
    unittest.main()
