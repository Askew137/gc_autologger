; Inno Setup script for the GC Autologger Windows installer.
; Built in CI:  ISCC.exe /DAppVersion=1.7.3 installer\gc_autologger.iss   (expects dist\GC_Autologger.exe)
; Installs per user by default (no admin rights, so the in-app updater can replace the exe);
; the dialog still lets the user pick "for all users" (C:\Program Files; user data then lives in %APPDATA%).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6B0E8C52-3D5A-4F0B-9C7E-2A4F1D8E7B31}
AppName=GC Autologger
AppVersion={#AppVersion}
AppVerName=GC Autologger {#AppVersion}
AppPublisher=GC Autologger
AppPublisherURL=https://github.com/Askew137/gc_autologger
AppSupportURL=https://github.com/Askew137/gc_autologger/issues
AppUpdatesURL=https://github.com/Askew137/gc_autologger/releases
DefaultDirName={autopf}\GC Autologger
DefaultGroupName=GC Autologger
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=..\LICENSE
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\GC_Autologger.exe
OutputDir=..\dist
OutputBaseFilename=GC_Autologger_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\GC_Autologger.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\config.example.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\GC Autologger"; Filename: "{app}\GC_Autologger.exe"
Name: "{autodesktop}\GC Autologger"; Filename: "{app}\GC_Autologger.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\GC_Autologger.exe"; Description: "Launch GC Autologger"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; leftovers of the in-app updater and the saved login session; config.json and the runs\ folder are kept on purpose
Type: files; Name: "{app}\GC_Autologger.new.exe"
Type: files; Name: "{app}\GC_Autologger.old.exe"
Type: files; Name: "{app}\GC_Autologger.exe.old"
Type: files; Name: "{app}\session_cookies.json"
