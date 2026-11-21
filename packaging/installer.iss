; Inno Setup 安裝精靈設定（由 packaging\build_windows.ps1 呼叫）
; 把 PyInstaller 產出的 dist\CubeSolver 資料夾裝到 Program Files，並建立開始選單捷徑。
; 表與設定不放安裝目錄，而是放在 %LOCALAPPDATA%\CubeSolver（第一次啟動時建立）。

#define AppName "CubeSolver"
#define AppDisplayName "魔術方塊求解器"
#define AppVersion "0.1.0"

[Setup]
AppId={{6D3B2E1A-7C4F-4B8E-9A55-2F1C0D7E8B91}
AppName={#AppDisplayName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppDisplayName}
OutputDir=..\dist
OutputBaseFilename={#AppName}-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; 不需要系統管理員權限也能安裝（裝到使用者自己的 Program Files）
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\{#AppName}.exe
; 安裝精靈本身的圖示（由 packaging/make_icons.py 產生）
SetupIconFile=icon.ico

[Languages]
; 繁體中文不一定隨 Inno Setup 安裝；有的話才加入，沒有就只用英文，避免打包失敗
#if FileExists(AddBackslash(CompilerPath) + "Languages\ChineseTraditional.isl")
Name: "chinesetraditional"; MessagesFile: "compiler:Languages\ChineseTraditional.isl"
#endif
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppDisplayName}"; Filename: "{app}\{#AppName}.exe"
Name: "{group}\{cm:UninstallProgram,{#AppDisplayName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppDisplayName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "{cm:LaunchProgram,{#AppDisplayName}}"; Flags: nowait postinstall skipifsilent
