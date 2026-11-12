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

    def test_future_release_signer_and_version_are_embedded(self):
        build=read('installer/build-windows.ps1')
        setup=read('installer/Kapcatch-Windows.iss')
        verify=read('installer/verify-installed.ps1')
        desktop=read('desktop/kapcatch_qt.py')
        self.assertIn('SignReleaseThumbprint',build)
        self.assertIn('Sign-KapcatchPayload',build)
        self.assertIn('trusted-update-signers.json',build)
        self.assertIn('app-version.json',build)
        self.assertIn('--add-data "${pinPath};."',build)
        self.assertIn('--add-data "${versionPath};."',build)
        self.assertIn('releaseVersion',build)
        self.assertIn('KAPCATCH_SETUP_BASENAME',setup)
        self.assertIn('ExpectedVersion',setup)
        self.assertIn('ExpectedVersion',verify)
        self.assertIn('verify_publisher_signature(path)',desktop)
        launch=desktop.split('    def launch_verified_installer(self, path):',1)[1]
        self.assertLess(launch.index('verify_staged_installer(path'),
                        launch.index('verify_publisher_signature(path)'))
        self.assertLess(launch.index('verify_publisher_signature(path)'),
                        launch.index('subprocess.Popen([str(path)]'))
        self.assertIn('QTimer.singleShot(10000, self.check_release)',desktop)
        self.assertEqual(build.count('function Sign-KapcatchPayload'),1)

    def test_build_outputs_are_local_and_not_published(self):
        build=read('installer/build-windows.ps1')
        self.assertIn('git',build.lower())
        self.assertIn('archive --format=zip',build)
        self.assertIn('SHA256SUMS.txt',build)
        self.assertIn('RELEASE-INFO.json',build)
        self.assertNotIn('gh release create',build)
        self.assertNotIn('git push',build)

if __name__=='__main__':
    unittest.main()
