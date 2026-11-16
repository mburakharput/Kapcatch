"""Offline, no-download regression contract for full and thin installer variants."""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8-sig")


class OptionalRuntimeInstallerContract(unittest.TestCase):
    def test_default_full_installer_keeps_local_dependencies(self):
        iss = read("installer/Kapcatch-Windows.iss")
        self.assertIn('GetEnv("KAPCATCH_INSTALL_MODE") == "online"', iss)
        # Check effective payload membership rather than the order of Excludes.
        rows = [line for line in iss.splitlines()
                if line.startswith('Source: "..') and
                'dist' in line and '*";' in line]
        self.assertEqual(len(rows), 2)
        online, offline = rows

        def excluded(line):
            if 'Excludes: "' not in line:
                return set()
            return {part.strip().lower() for part in
                    line.split('Excludes: "', 1)[1].split('"', 1)[0].split(',')}

        runtime = {"ffmpeg.exe", "ffprobe.exe", "deno.exe"}
        self.assertTrue(runtime.issubset(excluded(online)))
        self.assertTrue(runtime.isdisjoint(excluded(offline)))
        self.assertIn("runtime-assets.json", excluded(online))
        self.assertIn("runtime-assets.json", excluded(offline))
        self.assertTrue(any('runtime-assets.json"; Flags: dontcopy' in line
                            and 'dist' in line for line in iss.splitlines()))

    def test_online_setup_never_runs_without_pinned_manifest(self):
        iss = read("installer/Kapcatch-Windows.iss")
        self.assertIn('runtime-assets.json', iss)
        self.assertIn('FileExists("..\\dist\\runtime-assets.json")', iss)
        self.assertIn('Source: "resolve-runtime.ps1"; Flags: dontcopy', iss)
        self.assertIn("-Action Scan", iss)
        self.assertIn("-Action Install -AllowDownload", iss)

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



class RuntimeScriptSmokeTests(unittest.TestCase):
    """On Windows, exercise the actual PowerShell parser and fail-closed paths."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.install = self.root / "installed"
        self.install.mkdir()
        self.manifest = self.root / "runtime-assets.json"
        self.data = {
            "schema": 1,
            "tools": {
                name: {
                    "url": "https://github.com/example/project/releases/download/v1/" + name + ".zip",
                    "sha256": "a" * 64,
                    "binary_sha256": "b" * 64,
                    "archive_entry": name + ".exe",
                } for name in ("ffmpeg", "ffprobe", "deno")
            },
        }
        self.write_manifest()

    def write_manifest(self):
        self.manifest.write_text(json.dumps(self.data), encoding="utf-8")

    def run_script(self, *flags):
        return subprocess.run([
            "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(ROOT / "installer/resolve-runtime.ps1"),
            "-InstallDir", str(self.install),
            "-ManifestPath", str(self.manifest),
            *flags,
        ], capture_output=True, text=True, timeout=30)

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell required")
    def test_scan_reports_missing_but_does_not_download(self):
        report = self.root / "scan.txt"
        result = self.run_script("-Action", "Scan", "-ReportPath", str(report))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(report.exists())
        self.assertIn("ffmpeg", report.read_text(encoding="ascii").lower())
        self.assertFalse((self.install / "ffmpeg.exe").exists())

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell required")
    def test_install_denied_without_consent(self):
        result = self.run_script("-Action", "Install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("approval", result.stderr.lower())
        self.assertFalse((self.install / "deno.exe").exists())

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell required")
    def test_invalid_sha_rejected_before_network(self):
        self.data["tools"]["ffmpeg"]["sha256"] = "oops"
        self.write_manifest()
        result = self.run_script("-Action", "Scan")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sha-256", result.stderr.lower())


if __name__ == "__main__":
    unittest.main()
, iss, re.M)
        self.assertEqual(len(file_rows), 2)
        online, offline = file_rows
        def excludes(row):
            found = re.search(r'Excludes:\\s*"([^"]+)"', row)
            return {name.strip().lower() for name in found.group(1).split(",")} if found else set()
        self.assertGreaterEqual(excludes(online), {"ffmpeg.exe", "ffprobe.exe", "deno.exe"})
        self.assertFalse({"ffmpeg.exe", "ffprobe.exe", "deno.exe"} & excludes(offline))
        # The metadata is consumed by the installer but is not installed as an app file.
        self.assertIn("runtime-assets.json", excludes(online))
        self.assertIn("runtime-assets.json", excludes(offline))
        self.assertIn('Source: "..\\\\dist\\\\runtime-assets.json"; Flags: dontcopy', iss)

    def test_online_setup_never_runs_without_pinned_manifest(self):
        iss = read("installer/Kapcatch-Windows.iss")
        self.assertIn('runtime-assets.json', iss)
        self.assertIn('FileExists("..\\dist\\runtime-assets.json")', iss)
        self.assertIn('Source: "resolve-runtime.ps1"; Flags: dontcopy', iss)
        self.assertIn("-Action Scan", iss)
        self.assertIn("-Action Install -AllowDownload", iss)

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



class RuntimeScriptSmokeTests(unittest.TestCase):
    """On Windows, exercise the actual PowerShell parser and fail-closed paths."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.install = self.root / "installed"
        self.install.mkdir()
        self.manifest = self.root / "runtime-assets.json"
        self.data = {
            "schema": 1,
            "tools": {
                name: {
                    "url": "https://github.com/example/project/releases/download/v1/" + name + ".zip",
                    "sha256": "a" * 64,
                    "binary_sha256": "b" * 64,
                    "archive_entry": name + ".exe",
                } for name in ("ffmpeg", "ffprobe", "deno")
            },
        }
        self.write_manifest()

    def write_manifest(self):
        self.manifest.write_text(json.dumps(self.data), encoding="utf-8")

    def run_script(self, *flags):
        return subprocess.run([
            "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(ROOT / "installer/resolve-runtime.ps1"),
            "-InstallDir", str(self.install),
            "-ManifestPath", str(self.manifest),
            *flags,
        ], capture_output=True, text=True, timeout=30)

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell required")
    def test_scan_reports_missing_but_does_not_download(self):
        report = self.root / "scan.txt"
        result = self.run_script("-Action", "Scan", "-ReportPath", str(report))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(report.exists())
        self.assertIn("ffmpeg", report.read_text(encoding="ascii").lower())
        self.assertFalse((self.install / "ffmpeg.exe").exists())

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell required")
    def test_install_denied_without_consent(self):
        result = self.run_script("-Action", "Install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("approval", result.stderr.lower())
        self.assertFalse((self.install / "deno.exe").exists())

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell required")
    def test_invalid_sha_rejected_before_network(self):
        self.data["tools"]["ffmpeg"]["sha256"] = "oops"
        self.write_manifest()
        result = self.run_script("-Action", "Scan")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sha-256", result.stderr.lower())


if __name__ == "__main__":
    unittest.main()
