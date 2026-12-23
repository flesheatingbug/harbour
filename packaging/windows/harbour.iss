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
Name: "makedefault"; Description: "Use Harbour instead of File Explorer (Win+E and opening folders)"; GroupDescription: "Default file manager:"; Flags: unchecked

[Files]
Source: "..\..\dist\Harbour\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; the ID is APP_USER_MODEL_ID in harbour.py: with it, an icon pinned from here lists the recent folders too
Name: "{userprograms}\Harbour"; Filename: "{app}\Harbour.exe"; AppUserModelID: "flesheatingbug.harbour"
Name: "{userdesktop}\Harbour"; Filename: "{app}\Harbour.exe"; Tasks: desktopicon; AppUserModelID: "flesheatingbug.harbour"

[Run]
; make Harbour the default — only when chosen in the installer window, never during a quiet
; in-app update (so turning it off in Settings stays off)
Filename: "{app}\Harbour.exe"; Parameters: "--set-default"; Tasks: makedefault; Check: not WizardSilent; Flags: runhidden waituntilterminated
; also runs after a quiet in-app update, so Harbour comes straight back
Filename: "{app}\Harbour.exe"; Description: "Start Harbour"; Flags: nowait postinstall

[UninstallRun]
; give Win+E and folders back to File Explorer
Filename: "{app}\Harbour.exe"; Parameters: "--reset-default"; Flags: runhidden waituntilterminated; RunOnceId: "ResetDefault"
