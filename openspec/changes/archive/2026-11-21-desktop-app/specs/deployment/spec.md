# Spec Delta

## REMOVED Requirements

### Requirement: 環境變數
**Reason**: 不再有 server；`HOST`、`PORT`、`OPEN_BROWSER` 失去意義。
**Migration**: `DATA_DIR` 保留，預設改為使用者資料夾（見 `desktop-packaging`）。

### Requirement: uv 一鍵啟動
**Reason**: 一般使用者改用安裝檔；`start.bat` 移除。
**Migration**: 使用者見 `desktop-packaging`；開發者用 `uv run cube-solver`（見 `desktop-ui` 的「開發啟動」）。

### Requirement: Docker image
**Reason**: 桌面程式不在容器中執行。
**Migration**: 改用 Mac／Windows 安裝檔（見 `desktop-packaging`）。

### Requirement: Docker Compose 啟動
**Reason**: 同上，`compose.yaml`、`compose.dev.yaml` 移除。
**Migration**: 改用 Mac／Windows 安裝檔（見 `desktop-packaging`）。
