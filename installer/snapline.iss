; Snapline installer. Built with Inno Setup 6:
;   ISCC.exe installer\snapline.iss /DVersion=1.6.2-windows.1 /DSource=dist\portable
; Packages the self-contained build, so nothing else needs installing.

#ifndef Version
  #define Version "0.0.0"
#endif
#ifndef Source
  #define Source "..\dist\portable"
#endif

#ifdef Preview
  #define Edition "Snapline (Windows Preview)"
  #define InstanceName "SnaplineWindowsPreview"
  #define InstalledExe "SnaplinePreview.exe"
#else
  #define Edition "Snapline (Windows Edition)"
  #define InstanceName "SnaplineWindows"
  #define InstalledExe "Snapline.exe"
#endif

[Setup]
#ifdef Preview
AppId={{EF8B4FE6-8091-4B9A-BEBF-B73662307D9B}
DefaultDirName={autopf}\Snapline Windows Preview
DisableDirPage=yes
UsePreviousAppDir=no
#else
AppId={{A18943D2-808C-47D6-8F51-299925DCE31C}
DefaultDirName={autopf}\Snapline Windows
#endif
AppMutex=Local\{#InstanceName}.SingleInstance
AppName={#Edition}
AppVersion={#Version}
AppVerName={#Edition} {#Version}
AppPublisher=pasariga
AppPublisherURL=https://github.com/pasariga/snapline
AppSupportURL=https://github.com/pasariga/snapline/issues
AppUpdatesURL=https://github.com/pasariga/snapline/releases
DefaultGroupName={#Edition}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Snapline-{#Version}-win-x64-Setup
SetupIconFile=..\src\Snapline\Assets\Snapline.ico
UninstallDisplayIcon={app}\{#InstalledExe}
UninstallDisplayName={#Edition}
WizardStyle=modern
WizardSmallImageFile=wizard-small.bmp
WizardImageFile=wizard.bmp
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
CloseApplications=no
RestartApplications=no
LicenseFile=..\LICENSE
MinVersion=10.0.17763

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl";

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startup"; Description: "Start Snapline when I sign in"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "{#Source}\Snapline.exe"; DestDir: "{app}"; DestName: "{#InstalledExe}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\src\Snapline\Assets\Fonts\OFL.txt"; DestDir: "{app}"; DestName: "Manrope-OFL.txt"; Flags: ignoreversion

[Icons]
Name: "{group}\{#Edition}"; Filename: "{app}\{#InstalledExe}"
Name: "{group}\Uninstall {#Edition}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#Edition}"; Filename: "{app}\{#InstalledExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#InstanceName}"; ValueData: """{app}\{#InstalledExe}"""; Tasks: startup

[Run]
Filename: "{app}\{#InstalledExe}"; Description: "{cm:LaunchProgram,Snapline}"; Flags: nowait postinstall skipifsilent

[Code]
#ifdef Preview
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  { Reject a command-line /DIR override pointing at a stable installation.
    Do not infer the channel from a user-editable display name. }
  if (CompareText(RemoveBackslashUnlessRoot(ExpandConstant('{app}')),
                  ExpandConstant('{autopf}\Snapline Windows Preview')) <> 0) or
     FileExists(ExpandConstant('{app}\Snapline.exe')) then
    Result := 'Install Preview only in its separate default directory.';
end;
#endif

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  RunKey, CurrentCommand: String;
begin
  if CurUninstallStep <> usPostUninstall then
    Exit;
  RunKey := 'Software\Microsoft\Windows\CurrentVersion\Run';
  if RegQueryStringValue(HKCU, RunKey, '{#InstanceName}', CurrentCommand) and
     (CompareText(CurrentCommand, '"' + ExpandConstant('{app}\{#InstalledExe}') + '"') = 0) then
    RegDeleteValue(HKCU, RunKey, '{#InstanceName}');
end;
