"""PackPilot release contract checks; static, offline, no private key required."""
import json
import pathlib
import re
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT/path).read_text(encoding="utf-8-sig")


class PackPilotContract(unittest.TestCase):
    def test_release_metadata_matches_packpilot_profile(self):
        cfg=json.loads(read("release-config.json"))
        release=json.loads(read("RELEASE-INFO.json"))
        self.assertEqual(cfg["version"],release["version"])
        self.assertEqual(cfg["asset_prefix"],"Kapcatch")
        self.assertEqual(cfg["tag_prefix"],"Kapcatch-v")
        self.assertRegex(cfg["repository"],r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
        self.assertIn(cfg.get("install_scope"),("user","machine"))
        self.assertRegex(cfg["signing_public_key"] or "",
                         r"^(?:[0-9a-fA-F]{64})?$")

    def test_no_secret_key_is_bundled(self):
        build=read("installer/build-windows.ps1")
        update=read("desktop/verified_updates.py")
        self.assertIn("release-config.json",build)
        self.assertIn("update-channel.json",build)
        self.assertNotIn("--add-data \"release.key",build)
        self.assertNotIn("signing_private_key",update)
        self.assertNotIn("release.key",update)

    def test_ed25519_must_verify_before_installation(self):
        updater=read("desktop/verified_updates.py")
        desktop=read("desktop/kapcatch_qt.py")
        self.assertIn("Ed25519PublicKey.from_public_bytes",updater)
        self.assertIn("key.verify(bytes.fromhex(signature_hex), raw)",updater)
        self.assertIn('manifest.get("app")',updater)
        self.assertIn('manifest.get("tag")',updater)
        self.assertIn('manifest.get("sha256")',updater)
        self.assertIn('signature_verified',updater)
        self.assertIn("verify_staged_installer(path, self.available_update",desktop)
        self.assertLess(desktop.index("verify_staged_installer(path, self.available_update"),
                        desktop.index("subprocess.Popen([str(path)]"))
        self.assertNotIn("verify_publisher_signature(path)",desktop)

    def test_shared_release_repo_does_not_use_latest(self):
        updater=read("desktop/verified_updates.py")
        listing=updater.split("def _json_get_releases",1)[1].split("def _asset",1)[0]
        self.assertIn('f"?per_page=100&page={page}"',listing)
        self.assertIn('for page in range(1, 6):',listing)
        self.assertIn('tag.startswith(cfg["tag_prefix"])',updater)
        self.assertIn('if not isinstance(releases, list):',updater)
        self.assertIn('release.get("draft") or release.get("prerelease")',updater)

    def test_sources_exclude_release_and_private_key_from_git(self):
        build=read("installer/build-windows.ps1")
        self.assertIn("verify-source.ps1",build)
        # App build records component integrity; PackPilot owns release checksums.
        self.assertIn("kapcatch-component-manifest.json",build)
        self.assertIn("Get-FileHash",build)
        self.assertIn("SHA256",build)
        self.assertNotIn("SHA256SUMS.txt",build)
        self.assertNotIn("ISCC.exe",build)
        self.assertNotIn("gh release create",build)
        self.assertNotIn("git push",build)


if __name__=="__main__":
    unittest.main()
