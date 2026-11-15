"""Versioned binary-only build and separate Setup regression checks."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "write_build_version", ROOT / "installer/write-build-version.py"
)
GEN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GEN)


def read(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


class VersionedBuildTests(unittest.TestCase):
    def test_stable_version_generates_matching_resources(self):
        with tempfile.TemporaryDirectory() as tmp:
            location = Path(tmp)
            GEN.write_resources("1.2.3", location)
            data = json.loads((location / "app-version.json").read_text())
            win = (location / "windows-version.txt").read_text()
            self.assertEqual(data["version"], "1.2.3")
            self.assertIn("filevers=(1, 2, 3, 0)", win)
            self.assertIn("StringStruct('ProductVersion', '1.2.3')", win)

    def test_rc_version_generates_matching_resources(self):
        with tempfile.TemporaryDirectory() as tmp:
            location = Path(tmp)
            GEN.write_resources("0.4.0-rc7", location)
            self.assertEqual(json.loads(
                (location / "build-info.json").read_text()
            )["windows_version"], [0, 4, 0, 7])
            self.assertIn("StringStruct('FileVersion', '0.4.0-rc7')",
                          (location / "windows-version.txt").read_text())

    def test_missing_invalid_and_overflow_version_fail_without_files(self):
        for version in ("", "x", "1.2", "1.2.3.4", "1.2.3-dev", "1.2.3-rc0",
                        "999999.1.2", "01.2.3", "1.2.3.exe"):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "not-created"
                with self.assertRaises(ValueError):
                    GEN.write_resources(version, output)
                self.assertFalse(output.exists())

    def test_build_requires_version_and_never_builds_setup(self):
        build = read("installer/build-windows.ps1")
        self.assertIn("[string]$Version = ''", build)
        self.assertLess(build.index("Invalid or missing -Version"),
                        build.index("verify-source.ps1"))
        self.assertIn("write-build-version.py", build)
        self.assertIn("KAPCATCH_WINDOWS_VERSION_FILE", build)
        self.assertIn("--add-data \"${versionPath};.\"", build)
        self.assertIn("Join-Path $root 'dist'", build)
        self.assertIn("accept-build.py", build)
        self.assertNotIn("ISCC.exe", build)
        self.assertNotIn("SHA256SUMS.txt", build)

    def test_separate_setup_keeps_upgrades_and_health(self):
        build = read("installer/build-setup.ps1")
        iss = read("installer/Kapcatch-Windows.iss")
        self.assertIn("build-info.json", build)
        self.assertIn("Setup version differs from built application version", build)
        self.assertIn("ISCC.exe", build)
        self.assertIn("RuntimeManifestPath", build)
        self.assertIn("KAPCATCH_RELEASE_VERSION", build)
        self.assertIn("SHA256SUMS.txt", build)
        self.assertIn('Source: "upgrade-guard.ps1"', iss)
        self.assertIn('Source: "upgrade-rollback.ps1"', iss)
        self.assertIn('Source: "verify-installed.ps1"', iss)
        self.assertIn("PrepareToInstall", iss)
        self.assertIn("DeinitializeSetup", iss)
        self.assertIn("CurStepChanged", iss)
        self.assertIn("Kapcatch dosya doğrulaması", iss)

    def test_packpilot_metadata_is_embedded_before_exe_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            GEN.write_resources("2.3.4", output,
                                publisher="mburakharput",
                                product_name="Kapcatch",
                                file_description="Medya İndirme Merkezi")
            text = (output / "windows-version.txt").read_text()
            metadata = json.loads((output / "build-info.json").read_text())
            self.assertIn("StringStruct('CompanyName', 'mburakharput')", text)
            self.assertIn("Medya İndirme Merkezi", text)
            self.assertEqual(metadata["publisher"], "mburakharput")

    def test_invalid_metadata_is_rejected_without_writing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "missing"
            with self.assertRaisesRegex(ValueError, "publisher"):
                GEN.write_resources("2.3.4", output, publisher="")
            self.assertFalse(output.exists())

    def test_custom_icon_and_branding_are_build_inputs(self):
        script = read("installer/build-windows.ps1")
        for field in ("Publisher", "ProductName", "FileDescription", "IconPath"):
            self.assertIn("$" + field, script)
        self.assertIn('"$resolvedIcon"', script)
        self.assertLess(script.index("'--publisher'"), script.index("python -m PyInstaller"))

    def test_extension_and_engine_receive_build_version(self):
        extension = read("prism-extension/src/manifest.ts")
        spec = read("prism-engine/prism-motor.spec")
        self.assertIn("KAPCATCH_BUILD_VERSION", extension)
        self.assertIn("KAPCATCH_WINDOWS_VERSION_FILE", spec)


if __name__ == "__main__":
    unittest.main()
