; Instalador da Calculadora da Reforma (Inno Setup 6)
#define AppName   "Calculadora da Reforma"
#define AppExe    "CalculadoraDaReforma.exe"
#define AppGuid   "7659F3D9-194F-4B8D-99E0-87BA324F336C"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef AppPublisher
  #define AppPublisher "Lohan Lilson S. Lopes"
#endif
#ifndef AppEmail
  #define AppEmail ""
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\CalculadoraDaReforma"
#endif

[Setup]
AppId={{{#AppGuid}}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppContact={#AppEmail}
AppSupportURL=https://github.com/lohanlilson/calculadora-da-reforma
AppPublisherURL=https://github.com/lohanlilson/calculadora-da-reforma
AppCopyright=© 2026 {#AppPublisher}
VersionInfoCompany={#AppPublisher}
VersionInfoCopyright=© 2026 {#AppPublisher}
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
SetupIconFile=..\assets\reforma.ico
WizardImageFile=..\assets\wizard.bmp
WizardSmallImageFile=..\assets\wizard_small.bmp
OutputDir=..\Saida
OutputBaseFilename=Calculadora-da-Reforma-Setup-{#AppVersion}
Compression=lzma2/max
LZMAUseSeparateProcess=yes
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
CloseApplications=force
RestartApplications=no
MinVersion=10.0.17763
SetupLogging=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos:"

[InstallDelete]
; versões antigas dos motores não podem sobrar misturadas com as novas
Type: filesandordirs; Name: "{app}\motores"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir a {#AppName}"; Flags: nowait postinstall skipifsilent
; atualização feita pelo próprio programa (/VERYSILENT /RELANCAR=1): reabre a versão nova sozinho
Filename: "{app}\{#AppExe}"; Flags: nowait runasoriginaluser; Check: Relancar

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /F /T /IM {#AppExe}"; Flags: runhidden; RunOnceId: "FecharCalculadora da Reforma"

[Code]
function Relancar: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:RELANCAR|0}') = '1');
end;
