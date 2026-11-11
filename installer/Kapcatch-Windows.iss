; Kapcatch all-in-one Windows installer; compile after build-windows.ps1 using Inno Setup 6.
#define MyAppName "Kapcatch"
#define MyAppVersion "0.4.0 RC1"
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
OutputBaseFilename=Kapcatch-Setup-0.4.0-RC1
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
Source: "..\build-windows\motor\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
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
function BrowserSetupArgs(Param: String): String;
begin
  Result := '';
  if WizardIsTaskSelected('chrome') then Result := Result + ' --setup-chrome';
  if WizardIsTaskSelected('edge') then Result := Result + ' --setup-edge';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Selection: String;
begin
  if CurStep = ssPostInstall then
  begin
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



