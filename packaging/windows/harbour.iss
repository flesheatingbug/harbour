; Inno Setup script for Harbour on Windows.
; Built by .github/workflows/release.yml:  iscc /DAppVersion=1.2.3 packaging\windows\harbour.iss
; Installs per user (no admin prompt) into %LOCALAPPDATA%\Programs\Harbour.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6B0F5C2E-3E1A-4C55-9C1B-5A8E2D4F7A11}
AppName=Harbour
AppVersion={#AppVersion}
AppVerName=Harbour {#AppVersion}
AppPublisher=flesheatingbug
AppPublisherURL=https://github.com/flesheatingbug/harbour
AppSupportURL=https://github.com/flesheatingbug/harbour/issues
AppUpdatesURL=https://github.com/flesheatingbug/harbour/releases
DefaultDirName={localappdata}\Programs\Harbour
DefaultGroupName=Harbour
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=Harbour-Setup
SetupIconFile=harbour.ico
UninstallDisplayIcon={app}\Harbour.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\..\dist\Harbour\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Harbour"; Filename: "{app}\Harbour.exe"
Name: "{userdesktop}\Harbour"; Filename: "{app}\Harbour.exe"; Tasks: desktopicon

[Run]
; also runs after a quiet in-app update, so Harbour comes straight back
Filename: "{app}\Harbour.exe"; Description: "Start Harbour"; Flags: nowait postinstall
