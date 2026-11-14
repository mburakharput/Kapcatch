"""Offline, no-download regression contract for full and thin installer variants."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8-sig")


class OptionalRuntimeInstallerContract(unittest.TestCase):
    def test_default_full_installer_keeps_local_dependencies(self):
        iss = read("installer/Kapcatch-Windows.iss")
        self.assertIn('GetEnv("KAPCATCH_INSTALL_MODE") == "online"', iss)
        self.assertIn('#else\nSource: "..\\build-windows\\motor\\*"', iss)
        self.assertIn('Excludes: "ffmpeg.exe,ffprobe.exe,deno.exe"', iss)

    def test_online_setup_never_runs_without_pinned_manifest(self):
        iss = read("installer/Kapcatch-Windows.iss")
        build = read("installer/build-windows.ps1")
        self.assertIn('runtime-assets.json', iss)
        self.assertIn("RuntimeManifestPath", build)
        self.assertIn("runtime asset manifest missing", build)
        self.assertIn("binary SHA-256 mismatch", build)
        self.assertIn("resolve-runtime.ps1", build)

    def test_consent_and_scan_precede_install(self):
        iss = read("installer/Kapcatch-Windows.iss")
        self.assertIn('-Action Scan', iss)
        self.assertIn("MB_YESNO", iss)
        self.assertIn("RuntimeDownloadApproved := True", iss)
        self.assertIn("-Action Install -AllowDownload", iss)
        self.assertLess(iss.index("-Action Install -AllowDownload"),
                        iss.index("verify-installed.ps1') + '"))
        self.assertIn("RaiseException", iss)

    def test_hashes_and_redirects_are_checked(self):
        script = read("installer/resolve-runtime.ps1")
        for token in ("sha256", "binary_sha256", "Get-FileHash", "AllowAutoRedirect = $false",
                      "Archive entry", "500MB", "AllowDownload", "Move-Item", "Is-ValidTool"):
            self.assertIn(token, script)
        self.assertNotIn("SetEnvironmentVariable('PATH'", script)
        self.assertNotIn("winget install", script)
        self.assertNotIn("Invoke-Expression", script)

    def test_packpilot_still_owns_signing(self):
        script = read("installer/resolve-runtime.ps1")
        self.assertNotIn("Ed25519PrivateKey", script)
        self.assertNotIn("git push", script)
        self.assertNotIn("gh release create", script)


if __name__ == "__main__":
    unittest.main()
