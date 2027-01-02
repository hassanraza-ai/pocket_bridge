[Setup]
AppId=ai.hassanraza.PocketBridge.Alpha
AppName=PocketBridge Alpha
AppVersion=0.5.0-alpha
DefaultDirName={localappdata}\Programs\PocketBridgeAlpha
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\packages
OutputBaseFilename=PocketBridge-0.5.0-alpha-windows-x64-setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\PocketBridge.exe
WizardStyle=modern

[Files]
Source: "..\dist\PocketBridge.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\work\THIRD-PARTY.txt"; DestDir: "{app}"
Source: "..\SECURITY.md"; DestDir: "{app}"

[Icons]
Name: "{userprograms}\PocketBridge Alpha"; Filename: "{app}\PocketBridge.exe"
