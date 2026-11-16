"""Versioned binary-only build and separate Setup regression checks."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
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

    def test_packpilot_owns_setup_and_existing_safety_files_remain(self):
        build = read("installer/build-windows.ps1")
        iss = read("installer/Kapcatch-Windows.iss")
        self.assertNotIn("build-setup.ps1", build)
        self.assertNotIn("ISCC.exe", build)
        self.assertFalse((ROOT / "installer/build-setup.ps1").exists())
        for safety in ("upgrade-guard.ps1", "upgrade-rollback.ps1",
                       "verify-installed.ps1"):
            self.assertIn('Source: "' + safety + '"', iss)
        self.assertIn("PrepareToInstall", iss)
        self.assertIn("DeinitializeSetup", iss)
        self.assertIn("CurStepChanged", iss)
        self.assertIn("Kapcatch dosya doğrulaması", iss)

    def test_packpilot_metadata_is_embedded_before_exe_creation(self):
        # ASCII-only test source: preserve the Turkish capital dotted I via
        # a Unicode escape, independent of Windows console code pages.
        description = "Medya \\u0130ndirme Merkezi"
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            GEN.write_resources("2.3.4", output,
                                publisher="mburakharput",
                                product_name="Kapcatch",
                                file_description=description)
            text = (output / "windows-version.txt").read_text(encoding="utf-8")
            metadata = json.loads((output / "build-info.json").read_text(encoding="utf-8"))
            self.assertIn("StringStruct('CompanyName', 'mburakharput')", text)
            self.assertIn(description, text)
            self.assertEqual(metadata["file_description"], description)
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

    def test_selected_version_is_written_to_built_extension_manifest(self):
        npm = shutil.which("npm.cmd") or shutil.which("npm")
        if not npm or not (ROOT / "prism-extension/node_modules").is_dir():
            self.skipTest("Node/npm dependencies required for real MV3 build")
        with tempfile.TemporaryDirectory() as folder:
            expected = "2.7.9-rc3"
            env = os.environ.copy()
            env["KAPCATCH_BUILD_VERSION"] = expected
            process = subprocess.run(
                [npm, "run", "build", "--", "--outDir", str(Path(folder) / "extension")],
                cwd=ROOT / "prism-extension", env=env,
                capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(process.returncode, 0,
                             process.stdout[-2000:] + process.stderr[-2000:])
            generated = json.loads((Path(folder) / "extension/manifest.json").read_text(
                encoding="utf-8-sig"
            ))
            self.assertEqual(generated["version"], "2.7.9")
            self.assertEqual(generated["name"], "Kapcatch")

    def test_component_manifest_records_stage_sha256_not_setup_checksums(self):
        build = read("installer/build-windows.ps1")
        self.assertIn("Get-FileHash", build)
        self.assertIn("kapcatch-component-manifest.json", build)
        self.assertIn("SHA256", build)
        self.assertNotIn("SHA256SUMS.txt", build)
        self.assertNotIn("ISCC.exe", build)

    def test_extension_and_engine_receive_build_version(self):
        extension = read("prism-extension/src/manifest.ts")
        spec = read("prism-engine/prism-motor.spec")
        self.assertIn("KAPCATCH_BUILD_VERSION", extension)
        self.assertIn("KAPCATCH_WINDOWS_VERSION_FILE", spec)


if __name__ == "__main__":
    unittest.main()
