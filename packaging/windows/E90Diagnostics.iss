#define AppName "E90 Diagnostics"
#define AppVersion "0.4.1"
#define AppExeName "E90Diagnostics.exe"

[Setup]
AppId={{A7A15C2B-5D99-46D6-8C25-2C63C177C248}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=E90 Diagnostics
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExeName}
PrivilegesRequired=lowest
WizardStyle=modern
DisableWelcomePage=no
WizardImageFile=..\..\assets\installer-car.bmp
WizardSmallImageFile=..\..\assets\installer-small.bmp
SetupIconFile=..\..\assets\e90-diagnostics.ico
OutputDir=..\..\dist\windows-installer
OutputBaseFilename=E90Diagnostics-Setup-0.4.1
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
VersionInfoVersion=0.4.1.0
VersionInfoCompany=E90 Diagnostics
VersionInfoDescription=Installer for E90 Diagnostics
VersionInfoProductName=E90 Diagnostics
VersionInfoProductVersion=0.4.1

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительные ярлыки:"; Flags: unchecked

[Files]
Source: "..\..\README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\dist\windows\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\README.md"; DestDir: "{app}"; Flags: ignoreversion

Source: "..\..\PyDIABAS-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\{#AppExeName}"; Tasks: desktopicon

Name: "{autoprograms}\{#AppName} — Инструкция"; Filename: "{app}\README.txt"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Запустить E90 Diagnostics"; Flags: nowait postinstall skipifsilent
