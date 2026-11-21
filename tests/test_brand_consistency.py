"""Kapcatch branding and cleanup contracts with backwards-compatible runtime IDs."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


class BrandConsistencyTests(unittest.TestCase):
    def test_only_supported_desktop_entrypoint_remains(self):
        self.assertTrue((ROOT / "desktop/kapcatch_qt.py").is_file())
        for obsolete in (
            "desktop/klipivo_desktop.py",
            "desktop/Kapcatch.spec",
            "native-messaging/prism-native-host.spec",
            "branding/windows-version.txt",
            "Kapcatch-0.3.0-GitHub-Kaynak.zip",
            "prism-extension/scripts/generateIcons.mjs",
        ):
            with self.subTest(obsolete=obsolete):
                self.assertFalse((ROOT / obsolete).exists())

    def test_product_descriptions_are_kapcatch(self):
        visible_files = (
            "prism-engine/config.py",
            "prism-engine/main.py",
            "prism-engine/api/server.py",
            "native-messaging/folder_picker.py",
            "prism-extension/src/popup/styles/global.css",
            "prism-engine/requirements.txt",
        )
        for path in visible_files:
            with self.subTest(path=path):
                content = read(path)
                self.assertIn("Kapcatch", content)
                self.assertNotIn("Prism Download Manager", content)

    def test_build_is_versioned_and_packpilot_exclusive(self):
        build = read("installer/build-windows.ps1")
        self.assertIn("[string]$Version = ''", build)
        self.assertIn("Join-Path $root 'dist'", build)
        for forbidden in ("ISCC.exe", "build-setup.ps1", "SHA256SUMS.txt"):
            self.assertNotIn(forbidden, build)
        spec = read("prism-engine/prism-motor.spec")
        self.assertIn("os.environ['KAPCATCH_WINDOWS_VERSION_FILE']", spec)

    def test_docs_show_single_current_flow(self):
        readme = read("README.md")
        self.assertIn("PackPilot", readme)
        self.assertIn("docs/COMPATIBILITY.md", readme)
        self.assertNotIn("feature/kapcatch-04-integrated-media", readme)
        self.assertNotIn("desktop/klipivo_desktop.py", readme)
        self.assertTrue((ROOT / "docs/COMPATIBILITY.md").is_file())

    def test_extension_artifacts_and_fixtures_use_kapcatch_name(self):
        zip_script = read("prism-extension/scripts/zip.mjs")
        self.assertIn("kapcatch-extension.zip", zip_script)
        self.assertNotIn("prism-download-manager-v0.1.0.zip", zip_script)
        popup = read("prism-extension/tests/e2e/popup-ui.cjs")
        self.assertIn("kapcatch.test", popup)
        self.assertNotIn("klipivo.test", popup)
        for name in ("audio", "video", "images", "lazy", "og"):
            with self.subTest(name=name):
                fixture = read(f"prism-extension/tests/fixtures/page-with-{name}.html")
                self.assertIn("Kapcatch Test", fixture)
                self.assertNotIn("Prism Test", fixture)

    def test_media_format_bridge_and_real_progress_contract(self):
        # Retained from the historical test_release_static.py, without its
        # obsolete hardcoded extension version expectation.
        manifest = read("prism-extension/src/manifest.ts")
        self.assertIn("Kapcatch", manifest)
        self.assertIn("KAPCATCH_BUILD_VERSION", manifest)
        self.assertTrue((ROOT / "prism-extension/public/icons/icon128.png").is_file())
        bridge = read("native-messaging/native_host.py")
        self.assertIn("kind == 'formats'", bridge)
        self.assertIn("'output_format': media.get('output_format', 'mp4')", bridge)
        chooser = read("prism-extension/src/popup/components/QualityPicker.tsx")
        self.assertIn("'GET_MEDIA_FORMATS'", chooser)
        self.assertIn("'mp3'", chooser)
        self.assertIn("'m4a'", chooser)
        motor = read("prism-engine/core/media_engine.py")
        self.assertIn("libmp3lame", motor)
        self.assertIn("run_ffmpeg", motor)
        self.assertIn("height={max_height}", motor)
        progress = read("prism-engine/core/process_manager.py")
        self.assertIn("'--progress-template'", progress)
        self.assertIn("'PRISM_PROGRESS:'", progress)
        self.assertIn("progress_callback({'phase':phase", progress)

    def test_legacy_protocol_and_data_preserved(self):
        # These are NOT the product name: do not silently break installed clients.
        self.assertIn("'com.prism.manager'", read("prism-extension/src/background/nativeMessenger.ts"))
        self.assertIn("'X-Prism-Token'", read("native-messaging/native_host.py"))
        self.assertIn("KLIPIVO_HOME", read("prism-engine/config.py"))
        self.assertIn("'prism_downloads'", read("prism-extension/src/background/storageService.ts"))
        self.assertIn("PRISM_PROGRESS:", read("prism-engine/core/process_manager.py"))


if __name__ == "__main__":
    unittest.main()
