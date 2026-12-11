; Sunting for Windows as an installer: Sunting-Setup.exe puts the packed program (Sunting.exe with Python inside)
; where a user's own programs go, with a Start menu entry, a desktop icon and an entry under "Installed apps".
; No administrator rights are asked for. Built by scripts/setup_windows.py, which passes the three values below.
;
;   ISCC /DAppVersion=0.12.0 /DSource=<folder with Sunting.exe> /DOut=<folder for Sunting-Setup.exe> Sunting.iss

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef Source
  #define Source "..\..\dist\Sunting"
#endif
#ifndef Out
  #define Out "..\..\dist"
#endif

[Setup]
; The AppId stays the same for every version: a newer Setup then replaces the older program in place.
AppId={{18341F8C-FD69-4F63-8370-CAEC81D5424D}
AppName=Sunting
AppVersion={#AppVersion}
AppVerName=Sunting {#AppVersion}
AppPublisher=juw12
AppPublisherURL=https://github.com/juw12/sunting
AppSupportURL=https://github.com/juw12/sunting/issues
AppUpdatesURL=https://github.com/juw12/sunting/releases/latest
VersionInfoVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Sunting
DefaultGroupName=Sunting
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#Out}
OutputBaseFilename=Sunting-Setup
SetupIconFile=..\..\Sunting.ico
UninstallDisplayIcon={app}\Sunting.exe
UninstallDisplayName=Sunting
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; A newer version does not keep files that only the older one had.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Sunting"; Filename: "{app}\Sunting.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Sunting"; Filename: "{app}\Sunting.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Sunting.exe"; Description: "{cm:LaunchProgram,Sunting}"; Flags: nowait postinstall skipifsilent
