"""Regression tests for both native and PackPilot-produced Kapcatch stages."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("accept_build", ROOT / "installer/accept-build.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class DualBuildAcceptanceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "source"
        self.stage = Path(tmp.name) / "package"
        self.root.mkdir()
        self.stage.mkdir()
        self.cfg = {
            "version": "0.4.0-rc1",
            "repository": "mburakharput/uygulama-guncellemeleri",
            "asset_prefix": "Kapcatch",
            "tag_prefix": "Kapcatch-v",
            "signing_public_key": "",
            "install_scope": "user",
        }
        self.write_cfg()
        (self.root / "RELEASE-INFO.json").write_text(
            json.dumps({"version": self.cfg["version"]}), encoding="utf-8"
        )
        for name, alternatives in gate.REQUIRED.items():
            path = self.stage / alternatives[0]
            path.parent.mkdir(parents=True, exist_ok=True)
            if name == "extension/manifest.json":
                path.write_text(json.dumps({"name": "Kapcatch", "version": "0.4.0"}), encoding="utf-8")
            else:
                path.write_bytes(b"fake binary only for isolated test")

    def write_cfg(self):
        (self.root / "release-config.json").write_text(json.dumps(self.cfg), encoding="utf-8")

    def test_source_accepts_key_not_yet_generated(self):
        self.assertEqual(gate.check_source(self.root)["version"], "0.4.0-rc1")

    def test_final_release_requires_actual_public_key(self):
        with self.assertRaisesRegex(ValueError, "public key"):
            gate.check_source(self.root, require_public_key=True)

    def test_invalid_public_key_rejected(self):
        self.cfg["signing_public_key"] = "not-a-key"
        self.write_cfg()
        with self.assertRaisesRegex(ValueError, "Ed25519"):
            gate.check_source(self.root)

    def test_release_metadata_must_match(self):
        (self.root / "RELEASE-INFO.json").write_text('{"version":"9.0.0"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "version mismatch"):
            gate.check_source(self.root)

    def test_stage_accepts_native_layout(self):
        self.assertEqual(gate.check_stage(self.stage, self.root)["version"], "0.4.0-rc1")

    def test_stage_accepts_flat_packpilot_layout(self):
        for name, alternatives in gate.REQUIRED.items():
            if len(alternatives) == 2:
                source = self.stage / alternatives[0]
                source.rename(self.stage / alternatives[1])
        self.assertEqual(gate.check_stage(self.stage, self.root)["version"], "0.4.0-rc1")

    def test_stage_rejects_missing_component(self):
        (self.stage / "motor/ffmpeg.exe").unlink()
        with self.assertRaisesRegex(ValueError, "ffmpeg.exe"):
            gate.check_stage(self.stage, self.root)

    def test_stage_rejects_wrong_extension_version(self):
        (self.stage / "extension/manifest.json").write_text(
            '{"name":"Kapcatch","version":"0.3.0"}', encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "Extension version mismatch"):
            gate.check_stage(self.stage, self.root)

    def test_stage_rejects_mismatched_component_manifest(self):
        target = self.stage / "motor/kapcatch-component-manifest.json"
        target.write_text(json.dumps({"version": "0.4.0-rc1", "files": {}}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "component hashes"):
            gate.check_stage(self.stage, self.root)

    def test_stage_rejects_zero_length_component(self):
        (self.stage / "motor/ffprobe.exe").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "Empty"):
            gate.check_stage(self.stage, self.root)


if __name__ == "__main__":
    unittest.main()
