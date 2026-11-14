; Kapcatch all-in-one Windows installer; compile after build-windows.ps1 using Inno Setup 6.
#define MyAppName "Kapcatch"
#define ThinRuntime (GetEnv("KAPCATCH_INSTALL_MODE") == "online")
#define MyAppVersion GetEnv("KAPCATCH_RELEASE_VERSION")
#if MyAppVersion == ""
  #define MyAppVersion "0.4.0-rc1"
#endif
#define MySetupOutput GetEnv("KAPCATCH_SETUP_BASENAME")
#if MySetupOutput == ""
  #define MySetupOutput "Kapcatch-Setup-0.4.0-RC1"
#endif
#if !FileExists("..\build-windows\motor\prism-native-host.exe")
  #error "prism-native-host.exe missing. Run build-windows.ps1 first."
#endif
#if !FileExists("..\build-windows\motor\prism-motor.exe")
  #error "prism-motor.exe missing. Run build-windows.ps1 first."
#endif
#if !FileExists("..\build-windows\desktop\Kapcatch.exe")
  #error "Kapcatch.exe missing. Run build-windows.ps1 first."
#endif
#if !FileExists("..\build-windows\extension\manifest.json")
  #error "Extension manifest missing. Run build-windows.ps1 first."
#endif
#if !FileExists("..\build-windows\motor\ffmpeg.exe") || !FileExists("..\build-windows\motor\ffprobe.exe") || !FileExists("..\build-windows\motor\deno.exe")
  #error "Media runtime files missing. Run build-windows.ps1 first."
#endif
#if ThinRuntime
  #if !FileExists("..\build-windows\runtime-assets.json")
    #error "Online installer requires pinned runtime-assets.json"
  #endif
#endif
#if !DirExists("..\build-windows\motor\_internal") || !FileExists("..\build-windows\extension\src\popup\index.html")
  #error "Motor runtime or extension popup missing. Run build-windows.ps1 first."
#endif
[Setup]
AppId={{7B3EA4F8-B6B6-45D5-AB29-9DE4F1E26518}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Kapcatch
DefaultDirName={localappdata}\Programs\KLIPIVO
DefaultGroupName=Kapcatch
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename={#MySetupOutput}
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\branding\kapcatch.ico
UninstallDisplayName=Kapcatch
CloseApplications=yes
RestartApplications=no
DisableProgramGroupPage=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Files]
; Preflight runs before copying any DLL. Never install over active transfers.
Source: "upgrade-guard.ps1"; Flags: dontcopy
Source: "verify-installed.ps1"; Flags: dontcopy
Source: "upgrade-rollback.ps1"; Flags: dontcopy
#if ThinRuntime
Source: "resolve-runtime.ps1"; Flags: dontcopy
Source: "..\build-windows\runtime-assets.json"; Flags: dontcopy
#endif
#if ThinRuntime
Source: "..\build-windows\motor\*"; DestDir: "{app}"; Excludes: "ffmpeg.exe,ffprobe.exe,deno.exe"; Flags: recursesubdirs createallsubdirs ignoreversion
#else
Source: "..\build-windows\motor\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
#endif
Source: "..\build-windows\desktop\Kapcatch.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\build-windows\extension\*"; DestDir: "{app}\extension"; Flags: recursesubdirs createallsubdirs ignoreversion

Source: "..\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Tasks]
Name: "desktopicon"; Description: "Masaüstü kısayolu oluştur"; Flags: unchecked
Name: "chrome"; Description: "Chrome eklentisi kurulum ekranını göster"; Flags: checkedonce
Name: "edge"; Description: "Edge eklentisi kurulum ekranını göster"; Flags: unchecked

[Icons]
Name: "{autoprograms}\Kapcatch"; Filename: "{app}\Kapcatch.exe"
Name: "{autodesktop}\Kapcatch"; Filename: "{app}\Kapcatch.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Kapcatch.exe"; Parameters: "{code:BrowserSetupArgs}"; Description: "Kapcatch’i aç"; Flags: nowait postinstall skipifsilent

[Code]
var
  UpgradeInstallSucceeded: Boolean;
  UpgradeInstallStarted: Boolean;
  RuntimeDownloadApproved: Boolean;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
  Parameters: String;
  PowerShellExe: String;
begin
  Result := '';
  ExtractTemporaryFile('upgrade-guard.ps1');
  ExtractTemporaryFile('verify-installed.ps1');
  ExtractTemporaryFile('upgrade-rollback.ps1');
#if ThinRuntime
  ExtractTemporaryFile('resolve-runtime.ps1');
  ExtractTemporaryFile('runtime-assets.json');
  PowerShellExe := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
  Parameters := '-NoProfile -ExecutionPolicy Bypass -File "' +
    ExpandConstant('{tmp}\resolve-runtime.ps1') + '" -Action Scan -InstallDir "' +
    ExpandConstant('{app}') + '" -ManifestPath "' +
    ExpandConstant('{tmp}\runtime-assets.json') + '" -ReportPath "' +
    ExpandConstant('{tmp}\runtime-report.txt') + '"';
  if (not Exec(PowerShellExe, Parameters, '', SW_HIDE,
               ewWaitUntilTerminated, ResultCode)) or (ResultCode <> 0) then
  begin
    Result := 'Bileşen taraması başarısız.';
    Exit;
  end;
  if not LoadStringFromFile(ExpandConstant('{tmp}\runtime-report.txt'), Parameters) then
  begin
    Result := 'Bileşen tarama raporu okunamadı.';
    Exit;
  end;
  if MsgBox('Gerekli bileşenlerin durumu:' + #13#10 + Parameters + #13#10 +
    'Eksik olanların doğrulanarak indirilmesini onaylıyor musunuz?',
    mbConfirmation, MB_YESNO) <> IDYES then
  begin
    Result := 'Bileşen indirme onayı verilmedi.';
    Exit;
  end;
  RuntimeDownloadApproved := True;
#endif
  PowerShellExe := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
  Parameters := '-NoProfile -ExecutionPolicy Bypass -File "' +
    ExpandConstant('{tmp}\upgrade-guard.ps1') + '" -InstallDir "' +
    ExpandConstant('{app}') + '"';
  if not Exec(PowerShellExe, Parameters, '', SW_HIDE,
              ewWaitUntilTerminated, ResultCode) then
    Result := 'Kapcatch güvenlik ön denetimi başlatılamadı. Kurulum iptal edildi.'
  else if ResultCode <> 0 then
    Result := 'Aktif indirme, kilitli süreç veya yedekleme sorunu nedeniyle güncelleme engellendi. ' +
      'Kapcatch indirmelerini tamamlayıp motoru kapatın ve tekrar deneyin.';
end;

function BrowserSetupArgs(Param: String): String;
begin
  Result := '';
  if WizardIsTaskSelected('chrome') then Result := Result + ' --setup-chrome';
  if WizardIsTaskSelected('edge') then Result := Result + ' --setup-edge';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Selection: String;
  Code: Integer;
  VerifyArgs: String;
  PowerShellExe: String;
begin
  if CurStep = ssInstall then
    UpgradeInstallStarted := True;
  if CurStep = ssDone then
    UpgradeInstallSucceeded := True;
  if CurStep = ssPostInstall then
  begin
    PowerShellExe := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
#if ThinRuntime
    if not RuntimeDownloadApproved then
      RaiseException('Bileşenlerin kurulması onaylanmadı.');
    VerifyArgs := '-NoProfile -ExecutionPolicy Bypass -File "' +
      ExpandConstant('{tmp}\resolve-runtime.ps1') + '" -Action Install -AllowDownload -InstallDir "' +
      ExpandConstant('{app}') + '" -ManifestPath "' +
      ExpandConstant('{tmp}\runtime-assets.json') + '"';
    if (not Exec(PowerShellExe, VerifyArgs, '', SW_SHOW,
                 ewWaitUntilTerminated, Code)) or (Code <> 0) then
      RaiseException('Gerekli araçlar kurulamadı veya SHA-256 doğrulanamadı.');
#endif
    VerifyArgs := '-NoProfile -ExecutionPolicy Bypass -File "' +
      ExpandConstant('{tmp}\verify-installed.ps1') + '" -InstallDir "' +
      ExpandConstant('{app}') + '" -ExpectedVersion "{#MyAppVersion}"';
    if (not Exec(PowerShellExe, VerifyArgs, '', SW_HIDE,
                 ewWaitUntilTerminated, Code)) or (Code <> 0) then
      RaiseException('Kapcatch dosya doğrulaması veya motor sağlık testi başarısız. ' +
        'Kurulum iptal edilecek; eski sürüm otomatik geri yüklenmeye çalışılacak.');
    Selection := '';
    if WizardIsTaskSelected('chrome') then Selection := 'Chrome';
    if WizardIsTaskSelected('edge') then
    begin
      if Selection <> '' then Selection := Selection + ', ';
      Selection := Selection + 'Edge';
    end;
    if Selection <> '' then
      MsgBox('Kapcatch kuruldu. Tarayıcılar ekranını açıp '
        + Selection + ' için uzantıyı etkinleştir ve kimliğini bağla.' + #13#10
        + 'Tarayıcı güvenlik onayı otomatik atlanamaz.', mbInformation, MB_OK);
  end;
end;




procedure DeinitializeSetup();
var
  Parameters: String;
  PowerShellExe: String;
  ResultCode: Integer;
begin
  if not FileExists(ExpandConstant('{tmp}\upgrade-rollback.ps1')) then
    Exit;
  PowerShellExe := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
  Parameters := '-NoProfile -ExecutionPolicy Bypass -File "' +
    ExpandConstant('{tmp}\upgrade-rollback.ps1') + '" -InstallDir "' +
    ExpandConstant('{app}') + '"';
  if UpgradeInstallSucceeded or (not UpgradeInstallStarted) then
    Parameters := Parameters + ' -Commit';
  if (not Exec(PowerShellExe, Parameters, '', SW_HIDE,
               ewWaitUntilTerminated, ResultCode)) or (ResultCode <> 0) then
    Log('Kapcatch upgrade backup commit/rollback failed. Restore from upgrade-backups manually.');
end;
