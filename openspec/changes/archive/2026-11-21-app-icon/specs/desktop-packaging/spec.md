# Spec Delta

## ADDED Requirements

### Requirement: App 圖示
打包後的 App（Mac 的 `.app`／`.dmg`、Windows 的 `.exe` 與安裝精靈）與執行中的視窗 SHALL 使用專案的魔術方塊圖示；圖示圓角外為透明，不出現黑色背景。圖示由 `packaging/icon-source.png` 以腳本產生，換圖時重新執行腳本即可。

#### Scenario: 視窗圖示
- **WHEN** 開啟桌面程式
- **THEN** 視窗（與 Mac 的 Dock）顯示魔術方塊圖示（pytest：圖示檔存在、可載入且有透明度）

#### Scenario: 打包後的 App 圖示
- **WHEN** 在 Mac 上打包
- **THEN** `CubeSolver.app` 的 `Info.plist` 指向打包進去的 `.icns`，Finder 中顯示魔術方塊圖示（打包腳本產出後檢查；Finder 外觀為手動驗收）

#### Scenario: 圓角外透明
- **WHEN** 檢查產生的圖示四個角落的像素
- **THEN** 為完全透明（pytest）
