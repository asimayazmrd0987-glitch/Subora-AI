[Setup]
AppName=Subora AI
AppVersion=1.0-beta
DefaultDirName={localappdata}\Programs\Subora
PrivilegesRequired=lowest
OutputBaseFilename=Subora-Setup
SetupIconFile=subora.ico
Compression=lzma2/fast
SolidCompression=yes
ArchitecturesAllowed=x64compatible
[Files]
Source: "runtime\*"; DestDir: "{app}\runtime"; Flags: recursesubdirs
Source: "notices\*"; DestDir: "{app}\notices"; Flags: recursesubdirs
Source: "models\*"; DestDir: "{app}\models"; Flags: recursesubdirs
Source: "*.py"; DestDir: "{app}"
Source: "*.txt"; DestDir: "{app}"
Source: "*.md"; DestDir: "{app}"
Source: "*.ttf"; DestDir: "{app}"
Source: "Subora.exe"; DestDir: "{app}"
Source: "Check.bat"; DestDir: "{app}"
Source: "Start.bat"; DestDir: "{app}"
[Icons]
Name: "{userprograms}\Subora AI"; Filename: "{app}\Subora.exe"
Name: "{userdesktop}\Subora AI"; Filename: "{app}\Subora.exe"
