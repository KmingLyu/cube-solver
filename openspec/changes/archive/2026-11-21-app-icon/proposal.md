# Proposal

## Why

打包後的 App 與執行中的視窗目前用的是 PyInstaller／Qt 的預設圖示，使用者提供了一張魔術方塊圖示，要設定成 App 的圖示。

## What Changes

- 原始圖示放在 `packaging/icon-source.png`；新增 `packaging/make_icons.py`，由它產生：
  - `packaging/icon.icns`（Mac，依 Apple 格線四周留白）
  - `packaging/icon.ico`（Windows，16～256 px）
  - `src/cube_solver/gui/assets/icon.png`（執行時的視窗／Dock 圖示）
- 原圖圓角外是黑色背景，產生時改成透明，邊緣去除黑邊
- PyInstaller 設定與 Inno Setup 安裝精靈使用這些圖示；啟動程式時設定視窗圖示

**不在範圍內**：重新設計圖示、多種主題（深色模式）圖示、不需要新套件

## Capabilities

### New Capabilities

### Modified Capabilities
- `desktop-packaging`：新增「App 圖示」需求

## Impact

- 新增：`packaging/make_icons.py`、`packaging/icon-source.png`、`packaging/icon.icns`、`packaging/icon.ico`、`src/cube_solver/gui/assets/icon.png`
- 修改：`packaging/cube-solver.spec`、`packaging/installer.iss`、`src/cube_solver/gui/app.py`、`README.md`、`.gitignore`（忽略 `.DS_Store`）
