; Inno Setup script: one-click, per-user Sidekick installer (no admin prompt).
; Build: set SIDEKICK_VERSION / SIDEKICK_NUMERIC, then ISCC packaging\windows\sidekick.iss
#define AppVersion GetEnv("SIDEKICK_VERSION")
#define AppNumeric GetEnv("SIDEKICK_NUMERIC")

[Setup]
AppId={{8C2F1E6B-5D4A-4B7E-9C31-2A6F0E4D7B19}
AppName=Sidekick
AppVersion={#AppVersion}
AppVerName=Sidekick {#AppVersion}
VersionInfoVersion={#AppNumeric}
AppPublisher=LemonSPY
AppPublisherURL=https://github.com/LemonSPY/yoshis-island-coop-online
DefaultDirName={localappdata}\Programs\Sidekick
DefaultGroupName=Sidekick
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=Sidekick-Setup-{#AppVersion}-windows-x64
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\Sidekick.exe
UninstallDisplayName=Sidekick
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

[Registry]
; The 0.2.x launcher registered its own "Sidekick" uninstall entry pointing at this folder.
; This installer's entry replaces it; drop the stale one so Windows lists SplitSync once.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Uninstall\Sidekick"; Flags: deletekey dontcreatekey noerror

[Files]
Source: "..\..\dist\Sidekick\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Sidekick"; Filename: "{app}\Sidekick.exe"
Name: "{autodesktop}\Sidekick"; Filename: "{app}\Sidekick.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Sidekick.exe"; Description: "Launch Sidekick"; Flags: nowait postinstall skipifsilent
; In-app updates run the installer silently; reopen the launcher afterwards.
Filename: "{app}\Sidekick.exe"; Flags: nowait skipifnotsilent
