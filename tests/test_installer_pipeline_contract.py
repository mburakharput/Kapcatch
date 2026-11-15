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
        setup_build=read('installer/build-setup.ps1')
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
        self.assertIn('KAPCATCH_SETUP_BASENAME',setup_build)
        self.assertIn('write-build-version.py',build)
        self.assertIn('[Parameter(Mandatory=$true)][string]$Version',build)
        self.assertIn("Join-Path $root 'dist'",build)
        self.assertIn('ExpectedVersion',setup)
        self.assertIn('ExpectedVersion',verify)
        launch=desktop.split('    def launch_verified_installer(self, path):',1)[1]
        self.assertLess(launch.index('verify_staged_installer(path'),
                        launch.index('subprocess.Popen([str(path)]'))
        self.assertNotIn('verify_publisher_signature(path)',desktop)
        self.assertIn('QTimer.singleShot(10000, self.check_release)',desktop)
        self.assertEqual(build.count('function Sign-KapcatchPayload'),1)
        self.assertEqual(build.count('$manifestFiles ='),1)
        self.assertEqual(build.count('ISCC.exe'),0)
        self.assertNotIn('Kapcatch-Windows.iss',build)
        self.assertEqual(build.count('python -m PyInstaller'),3)

    def test_build_outputs_are_local_and_installer_is_separate(self):
        build=read('installer/build-windows.ps1')
        installer=read('installer/build-setup.ps1')
        iss=read('installer/Kapcatch-Windows.iss')
        self.assertIn("Join-Path $root 'dist'",build)
        self.assertIn("Kapcatch.exe",build)
        self.assertIn("kapcatch-component-manifest.json",build)
        self.assertNotIn("ISCC.exe",build)
        self.assertNotIn("SHA256SUMS.txt",build)
        self.assertIn("ISCC.exe",installer)
        self.assertIn("SHA256SUMS.txt",installer)
        self.assertIn("upgrade-guard.ps1",iss)
        self.assertIn("upgrade-rollback.ps1",iss)
        self.assertIn("verify-installed.ps1",iss)
        self.assertNotIn("gh release create",installer)
        self.assertNotIn("git push",installer)

if __name__=='__main__':
    unittest.main()
