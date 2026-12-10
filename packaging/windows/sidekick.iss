; Inno Setup script: one-click, per-user SplitSync installer (no admin prompt).
; Build: set SIDEKICK_VERSION / SIDEKICK_NUMERIC, then ISCC packaging\windows\sidekick.iss
#define AppVersion GetEnv("SIDEKICK_VERSION")
#define AppNumeric GetEnv("SIDEKICK_NUMERIC")

[Setup]
AppId={{8C2F1E6B-5D4A-4B7E-9C31-2A6F0E4D7B19}
AppName=SplitSync
AppVersion={#AppVersion}
AppVerName=SplitSync {#AppVersion}
VersionInfoVersion={#AppNumeric}
AppPublisher=LemonSPY
AppPublisherURL=https://github.com/LemonSPY/yoshis-island-coop-online
; Existing installs keep their folder (Programs\Sidekick): Inno reuses the previous directory for this AppId.
DefaultDirName={localappdata}\Programs\SplitSync
DefaultGroupName=SplitSync
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=SplitSync-Setup-{#AppVersion}-windows-x64
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\SplitSync.exe
UninstallDisplayName=SplitSync
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"

[InstallDelete]
; Upgrades replace the bundled runtime cleanly. User data lives in %LOCALAPPDATA%\Sidekick and is untouched.
Type: filesandordirs; Name: "{app}\_internal"
; Leftovers of the pre-installer launcher (0.2.x), which updated itself in place.
Type: files; Name: "{app}\Sidekick.previous.exe"
Type: files; Name: "{app}\client-update-error.txt"
Type: filesandordirs; Name: "{app}\.client-updates"
; Before 0.3.0-preview.14 the program and its shortcuts were called Sidekick.
Type: files; Name: "{app}\Sidekick.exe"
Type: files; Name: "{autoprograms}\Sidekick.lnk"
Type: files; Name: "{autodesktop}\Sidekick.lnk"

[Registry]
; The 0.2.x launcher registered its own "Sidekick" uninstall entry pointing at this folder.
; This installer's entry replaces it; drop the stale one so Windows lists SplitSync once.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Uninstall\Sidekick"; Flags: deletekey dontcreatekey noerror

[Files]
Source: "..\..\dist\SplitSync\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\SplitSync"; Filename: "{app}\SplitSync.exe"
Name: "{autodesktop}\SplitSync"; Filename: "{app}\SplitSync.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SplitSync.exe"; Description: "Launch SplitSync"; Flags: nowait postinstall skipifsilent
; In-app updates run the installer silently; reopen the launcher afterwards.
Filename: "{app}\SplitSync.exe"; Flags: nowait skipifnotsilent
