"""Static installer safety contracts; full Inno Setup acceptance requires Windows."""
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]

def read(name):
    return (ROOT/name).read_text(encoding='utf-8-sig')

class InstallerPipelineContract(unittest.TestCase):
    def test_preflight_checks_active_downloads_before_touching_dlls(self):
        guard=read('installer/upgrade-guard.ps1')
        setup=read('installer/Kapcatch-Windows.iss')
        self.assertLess(guard.index('$active ='),guard.index('Stop-Process'))
        self.assertLess(guard.index('Copy-Item'),guard.index('pending-upgrade.json'))
        self.assertIn("if ($active.Count -gt 0)",guard)
        self.assertIn("Source: \"upgrade-guard.ps1\"; Flags: dontcopy",setup)
        self.assertIn("function PrepareToInstall",setup)

    def test_postinstall_sha_and_health_gate_before_success(self):
        check=read('installer/verify-installed.ps1')
        setup=read('installer/Kapcatch-Windows.iss')
        self.assertIn('Get-FileHash',check)
        self.assertIn('/api/health',check)
        self.assertIn('127.0.0.1',check)
        # The health-test motor must never load the real user's queue.
        self.assertIn('kapcatch-install-health-',check)
        self.assertIn('$env:KLIPIVO_HOME=$isolatedHome',check)
        self.assertIn("Join-Path $isolatedHome 'engine-token'",check)
        self.assertIn('$env:KLIPIVO_HOME=$previousHome',check)
        self.assertIn("RaiseException(",setup)
        self.assertIn("VerifyArgs",setup)

    def test_rollback_only_from_verified_local_backup(self):
        script=read('installer/upgrade-rollback.ps1')
        self.assertIn('backup_dir',script)
        self.assertIn('pending-upgrade.json',script)
        self.assertIn('StartsWith($parent',script)
        self.assertIn('Get-FileHash',script)
        self.assertIn('Move-Item',script)
        self.assertNotIn('Remove-Item -LiteralPath $HOME',script)

    def test_packpilot_public_key_and_version_are_embedded(self):
        build=read('installer/build-windows.ps1')
        setup=read('installer/Kapcatch-Windows.iss')
        verify=read('installer/verify-installed.ps1')
        desktop=read('desktop/kapcatch_qt.py')
        config=read('release-config.json')
        updater=read('desktop/verified_updates.py')
        self.assertIn('release-config.json',build)
        self.assertIn('signing_public_key',config)
        self.assertIn('AllowUnsignedLocalBuild',build)
        self.assertIn('PackPilot Ed25519 açık anahtarı tanımlı değil',build)
        self.assertIn('Ed25519PublicKey',updater)
        self.assertIn('update-channel.json',build)
        self.assertIn('--add-data "${channelPath};."',build)
        self.assertIn('--add-data "${versionPath};."',build)
        self.assertIn('app-version.json',build)
        self.assertIn('releaseVersion',build)
        self.assertIn('KAPCATCH_SETUP_BASENAME',setup)
        self.assertIn('write-build-version.py',build)
        self.assertIn("[string]$Version = ''",build)
        self.assertIn("Join-Path $root 'dist'",build)
        self.assertIn('ExpectedVersion',setup)
        self.assertIn('ExpectedVersion',verify)
        launch=desktop.split('    def launch_verified_installer(self, path):',1)[1]
        self.assertLess(launch.index('verify_staged_installer(path'),
                        launch.index('subprocess.Popen([str(path)]'))
        self.assertNotIn('verify_publisher_signature(path)',desktop)
        self.assertIn('QTimer.singleShot(10000, self.check_release)',desktop)
        self.assertEqual(build.count('function Sign-KapcatchPayload'),0)
        self.assertEqual(build.count('$manifestFiles ='),1)
        self.assertEqual(build.count('ISCC.exe'),0)
        self.assertNotIn('Kapcatch-Windows.iss',build)
        self.assertEqual(build.count('python -m PyInstaller'),3)

    def test_packpilot_exclusively_packages_and_signs(self):
        build=read('installer/build-windows.ps1')
        setup=read('installer/Kapcatch-Windows.iss')
        self.assertIn("Join-Path $root 'dist'",build)
        self.assertIn("kapcatch-component-manifest.json",build)
        for forbidden in ("ISCC.exe", "SHA256SUMS.txt",
                          "Sign-KapcatchPayload", "SignReleaseThumbprint",
                          "build-setup.ps1", "git push", "gh release create"):
            self.assertNotIn(forbidden,build)
        self.assertFalse((ROOT/'installer/build-setup.ps1').exists())
        for safety in ("upgrade-guard.ps1", "upgrade-rollback.ps1",
                       "verify-installed.ps1"):
            self.assertIn(safety,setup)

if __name__=='__main__':
    unittest.main()


# Release gate discovery/validation (kept beside installer safety contracts).

def test_root_and_engine_suites_are_discovered_in_full():
    gate = read('installer/verify-source.ps1')
    runner = read('installer/run-source-tests.py')
    assert 'run-source-tests.py' in gate
    assert "str(ROOT / 'tests')" in runner
    assert "ROOT / 'prism-engine'" in runner
    assert "'pytest', '-v'" in runner
    assert 'test_*.py' not in gate


def test_qt_offscreen_and_extension_validation_are_mandatory():
    runner = read('installer/run-source-tests.py')
    assert "env['QT_QPA_PLATFORM'] = 'offscreen'" in runner
    for action in ("'typecheck'", "'test'", "'build'"):
        assert action in runner
    assert "'--junitxml='" in runner


def test_source_gate_does_not_build_or_publish_installers():
    assert 'installer\\build-windows.ps1 -' not in read('installer/verify-source.ps1')
    assert 'Publish-Release' not in read('installer/verify-source.ps1')
