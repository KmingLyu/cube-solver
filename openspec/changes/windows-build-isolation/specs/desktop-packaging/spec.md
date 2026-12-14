# Spec Delta

## MODIFIED Requirements

### Requirement: Windows 打包
Windows 上執行打包腳本 SHALL 產出 `CubeSolver.exe` 所在資料夾，並以 Inno Setup（6 以上版本，自動尋找安裝位置）產生安裝精靈 `CubeSolver-Setup.exe`（建立開始選單捷徑）。打包結果 SHALL 不受打包機器的 PATH 影響：收進來的 DLL 只能來自專案的虛擬環境、其基底 Python 與 Windows 系統資料夾；出現其他來源時，打包 MUST 中止並列出這些檔案。

#### Scenario: 產生 Windows 安裝檔
- **WHEN** 在已安裝 Inno Setup 的 Windows 上執行打包腳本
- **THEN** 產出 `CubeSolver-Setup.exe`，安裝後可從開始選單啟動（手動驗收）

#### Scenario: 使用 Inno Setup 7
- **WHEN** 只安裝了 Inno Setup 7，且 `ISCC.exe` 不在 PATH 上
- **THEN** 打包腳本找到 Inno Setup 7 並產出安裝精靈（手動驗收）

#### Scenario: PATH 上有其他程式的 DLL
- **WHEN** PATH 含有 Anaconda、Git 等帶有 DLL 的資料夾時執行打包腳本
- **THEN** 打包產物中沒有來自這些資料夾的檔案，安裝後可開啟主視窗（來源由打包腳本自動檢查；開啟視窗為手動驗收）

### Requirement: 自我測試
程式 SHALL 支援 `--self-test`：不開視窗，確認表就緒後求解一組固定打亂並驗證能復原，再以不顯示畫面的方式載入介面套件與介面模組；全部成功時結束碼為 0，任一步驟失敗時結束碼非 0 並印出原因。

#### Scenario: 開發環境自我測試
- **WHEN** 執行 `cube-solver --self-test`
- **THEN** 結束碼為 0（pytest）

#### Scenario: 自我測試涵蓋介面
- **WHEN** 執行 `cube-solver --self-test`
- **THEN** 介面套件與介面模組已載入，輸出標示介面檢查通過（pytest）

#### Scenario: 介面載入失敗
- **WHEN** 執行 `--self-test` 時介面模組無法載入
- **THEN** 結束碼非 0，並印出失敗原因（pytest）

#### Scenario: 打包後自我測試
- **WHEN** 打包完成後執行打包產物的 `--self-test`
- **THEN** 結束碼為 0（打包腳本自動執行）
