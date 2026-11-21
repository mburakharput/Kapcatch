"""Windows folder dialog; no user-controlled command text is executed."""
import subprocess
from folder_policy import validate_folder

def pick_folder():
    script = '''Add-Type -AssemblyName System.Windows.Forms
$d = New-Object System.Windows.Forms.FolderBrowserDialog
$d.Description = 'Kapcatch kayıt klasörü'
$d.ShowNewFolderButton = $true
if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
 [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
 [Console]::Write($d.SelectedPath)
}
$d.Dispose()
'''
    result = subprocess.run(['powershell.exe', '-NoProfile', '-STA', '-Command', script],
                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
                            timeout=300, check=True)
    value = result.stdout.decode('utf-8-sig').strip()
    return validate_folder(value) if value else None
