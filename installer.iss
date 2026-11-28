; Masri Format - Inno Setup script
[Setup]
AppId={{B7C1E2A4-5D3F-4B8A-9E61-3F2A7D4C9A10}
AppName=Masri Format
AppVersion=1.0
DefaultDirName={autopf}\MasriFormat
DefaultGroupName=Masri Format
OutputDir=installer_output
OutputBaseFilename=MasriFormat_Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=Masri Format
; SetupIconFile=icon.ico   (remove the semicolon after adding an icon file)

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\MasriFormat\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Masri Format"; Filename: "{app}\MasriFormat.exe"
Name: "{group}\Uninstall Masri Format"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Masri Format"; Filename: "{app}\MasriFormat.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MasriFormat.exe"; Description: "Launch Masri Format"; Flags: nowait postinstall skipifsilent
