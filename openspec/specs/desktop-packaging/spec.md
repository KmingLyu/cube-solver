# desktop-packaging Specification

## Purpose
把桌面程式打包成 Mac 與 Windows 可直接安裝、雙擊啟動的應用程式，並定義安裝後的資料存放位置與自我測試。

## Requirements

### Requirement: 免安裝 Python 即可執行
打包後的程式 SHALL 內含執行所需的 Python 與套件，使用者電腦不需預先安裝 Python 或 uv；啟動時不開終端機視窗。

#### Scenario: 在乾淨的電腦上啟動
- **WHEN** 在未安裝 Python 的 Mac 或 Windows 上安裝並雙擊程式
- **THEN** 開啟主視窗（手動驗收）

### Requirement: 使用者資料位置
表、數值編譯快取與設定 SHALL 存放在使用者資料夾（Mac：`~/Library/Application Support/CubeSolver`；Windows：`%LOCALAPPDATA%\CubeSolver`），不寫入安裝目錄。環境變數 `DATA_DIR` 可覆寫表的位置。

#### Scenario: 預設資料位置
- **WHEN** 未設定 `DATA_DIR` 時查詢資料位置
- **THEN** 為該作業系統的使用者資料夾（pytest）

#### Scenario: 以環境變數覆寫
- **WHEN** 設定 `DATA_DIR=./data`
- **THEN** 表從 `./data` 讀寫（pytest）

### Requirement: 重新啟動不重新編譯
打包後的程式 SHALL 把數值編譯快取寫到使用者資料夾，第二次啟動起不再重新編譯，也不重新建表。

#### Scenario: 第二次啟動
- **WHEN** 第一次啟動完成後關閉，再次啟動打包後的程式
- **THEN** 不顯示建表進度，主視窗在數秒內可求解（手動驗收）

### Requirement: Mac 打包
Mac 上執行打包腳本 SHALL 產出 `CubeSolver.app` 與可拖曳安裝的 `CubeSolver.dmg`，目標為執行打包的機器的晶片架構。

#### Scenario: 產生 Mac 安裝檔
- **WHEN** 在 Mac 上執行打包腳本
- **THEN** `dist/` 中有 `CubeSolver.app` 與 `CubeSolver.dmg`（手動驗收）

### Requirement: Windows 打包
Windows 上執行打包腳本 SHALL 產出 `CubeSolver.exe` 所在資料夾，並以 Inno Setup 產生安裝精靈 `CubeSolver-Setup.exe`（建立開始選單捷徑）。

#### Scenario: 產生 Windows 安裝檔
- **WHEN** 在已安裝 Inno Setup 的 Windows 上執行打包腳本
- **THEN** 產出 `CubeSolver-Setup.exe`，安裝後可從開始選單啟動（手動驗收）

### Requirement: 自我測試
程式 SHALL 支援 `--self-test`：不開視窗，確認表就緒後求解一組固定打亂並驗證能復原，成功時結束碼為 0，失敗時非 0 並印出原因。

#### Scenario: 開發環境自我測試
- **WHEN** 執行 `cube-solver --self-test`
- **THEN** 結束碼為 0（pytest）

#### Scenario: 打包後自我測試
- **WHEN** 打包完成後執行打包產物的 `--self-test`
- **THEN** 結束碼為 0（打包腳本自動執行）
