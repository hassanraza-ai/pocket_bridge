[Setup]
AppId=ai.hassanraza.PocketBridge.Alpha
AppName=PocketBridge Studio
AppVersion=0.8.0-alpha
DefaultDirName={localappdata}\Programs\PocketBridgeAlpha
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\packages
OutputBaseFilename=PocketBridge-0.8.0-alpha-windows-x64-setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\PocketBridge.exe
WizardStyle=modern

[Files]
Source: "..\work\bundle\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\PocketBridge Studio"; Filename: "{app}\PocketBridge.exe"

Name: "{userprograms}\PocketBridge Compatibility"; Filename: "{app}\Compatibility\PocketBridge.exe"
