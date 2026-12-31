
#define MyAppName "Smart Attendance Management System"
#define MyAppVersion "1.0.0"
#define MyAppExeName "SmartAttendance.exe"

[Setup]
AppId={{A93D5E71-2C48-4D91-A620-8B7F3C19E542}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={autopf}\SmartAttendance
DefaultGroupName={#MyAppName}
OutputDir=installer_output
OutputBaseFilename=SmartAttendance_Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin

[Files]
Source: "dist\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Smart Attendance"; Filename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Smart Attendance"; Flags: postinstall nowait skipifsilent
