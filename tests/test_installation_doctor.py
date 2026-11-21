"""Offline installation-doctor tests; no Windows install or network needed."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "desktop"))
from installation_doctor import COMPONENTS, installation_report


class DoctorTests(unittest.TestCase):
    @staticmethod
    def make_installation(root):
        hashes = {}
        for relative in COMPONENTS:
            file = root / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            value = ("contents-" + relative).encode("ascii")
            file.write_bytes(value)
            hashes[relative] = hashlib.sha256(value).hexdigest()
        (root / "kapcatch-component-manifest.json").write_text(
            json.dumps({"version": "0.4.0-rc1", "files": hashes}), encoding="utf-8"
        )
        return hashes

    def test_good_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            self.make_installation(root)
            self.assertEqual(installation_report(root)["issues"], [])
            self.assertEqual(installation_report(root)["version"], "0.4.0-rc1")

    def test_tampered_file_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            self.make_installation(root)
            (root / "prism-motor.exe").write_bytes(b"different")
            report = installation_report(root)
            self.assertFalse(report["ok"])
            self.assertTrue(any("prism-motor.exe" in issue for issue in report["issues"]))

    def test_missing_manifest_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            self.make_installation(root)
            (root / "kapcatch-component-manifest.json").unlink()
            self.assertFalse(installation_report(root)["ok"])

    def test_missing_component_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            self.make_installation(root)
            (root / "extension/manifest.json").unlink()
            result = installation_report(root)
            self.assertTrue(any("extension/manifest.json" in i for i in result["issues"]))


if __name__ == "__main__":
    unittest.main()
