# Proposal

## Why

目前的介面要啟動本機 server、再開瀏覽器，並依賴 JavaScript／HTML／CSS 與 cubing.js。使用者希望整個程式只用 Python 實作，做成 Windows 與 Mac 都能直接安裝、雙擊啟動的桌面應用程式，因此 HTTP API 與網頁前端一起移除。

## What Changes

- 新增 PySide6 桌面視窗，取代瀏覽器介面：打亂／facelet 輸入、隨機打亂、解法與策略選擇、限定轉法、記號設定、解法列表，功能與現有網頁版相同
- 新增以 pyqtgraph（OpenGL）繪製的 3D 方塊與轉層動畫：播放、暫停、上一步、下一步、回到開頭／結尾、速度、依階段分段的時間軸、滑鼠旋轉視角
- 求解在背景執行緒進行，求解期間視窗與動畫保持可操作
- 第一次啟動時在背景建表並顯示進度視窗；表與設定存放在使用者資料夾（platformdirs），可用環境變數 `DATA_DIR` 覆寫
- 隨機打亂改由核心產生「隨機狀態打亂」（隨機合法狀態 → Kociemba 求解 → 反序），不再依賴 cubing.js
- 新增 PyInstaller 打包設定與本機打包腳本：Mac 產出 `.app` 與 `.dmg`，Windows 產出 `.exe` 資料夾與 Inno Setup 安裝檔；打包後的程式支援 `--self-test`
- **BREAKING** 移除 HTTP API（`GET /meta`、`POST /solve`）與 `server/`
- **BREAKING** 移除網頁前端 `web/`（含 cubing.js、`notation.js`、`vendor` 指令）
- **BREAKING** 移除 Docker（`Dockerfile`、`compose.yaml`、`compose.dev.yaml`、`.dockerignore`）與 `start.bat`；`HOST`、`PORT`、`OPEN_BROWSER` 環境變數不再使用

**新增套件**（使用者已同意）：

| 套件 | 用途 |
| --- | --- |
| `pyside6` | 桌面視窗與控制項（LGPL，打包發布不需公開原始碼） |
| `pyqtgraph` | 嵌入 Qt 的 3D 繪圖（`GLViewWidget`），內建滑鼠旋轉視角 |
| `PyOpenGL` | pyqtgraph 的 3D 模組所需 |
| `platformdirs` | 取得各作業系統的使用者資料夾 |
| `pyinstaller`（開發） | 打包成 `.app`／`.exe` |
| `pytest-qt`（開發） | 介面互動測試 |

**移除套件**：`fastapi`、`uvicorn`、`httpx`（開發）。

**不在範圍內**：

- 程式碼簽章、Apple 公證、Windows 程式碼簽章憑證
- GitHub Actions 或其他 CI 自動打包；Windows 安裝檔需在 Windows 上手動執行打包腳本
- 自動更新、解除安裝時清除使用者資料
- 搜尋演算法的效能優化（維持 `docs/architecture.md` 第 4 節的延後決定）
- 中間層（M/E/S）與寬層轉
- 應用程式圖示的設計（先用預設圖示）

## Capabilities

### New Capabilities
- `desktop-ui`：桌面視窗的輸入、設定、求解流程、3D 動畫播放與記號切換
- `desktop-packaging`：開發啟動方式、PyInstaller 打包、Mac／Windows 安裝檔與打包後的自我測試

### Modified Capabilities
- `web-ui`：全部需求移除（由 `desktop-ui` 取代）
- `http-api`：全部需求移除
- `deployment`：全部需求移除（由 `desktop-packaging` 取代）
- `architecture`：核心改為不得 import GUI 套件；套件清單改為桌面版的套件
- `pruning-tables`：預設存放位置改為使用者資料夾；表未就緒時改由介面阻擋求解，不再提 HTTP 503
- `solve-api`：新增隨機狀態打亂函式；入口說明不再提 HTTP
- `cube-model`、`custom-notation`、`move-restriction`：錯誤回報不再提「HTTP 層回 422」，改為由介面顯示原因

## Impact

- **刪除**：`src/cube_solver/server/`、`src/cube_solver/web/`、`Dockerfile`、`compose.yaml`、`compose.dev.yaml`、`.dockerignore`、`start.bat`
- **新增**：`src/cube_solver/gui/`、`packaging/`
- **改寫**：`src/cube_solver/__main__.py`（開視窗、`build-tables`、`--self-test`）、`src/cube_solver/api.py`（隨機打亂）、`notation/mapping.py`（記號互轉，取代 `web/notation.js`）、`pyproject.toml`、`README.md`、`AGENTS.md` 常用指令、`docs/architecture.md`、`.gitignore`
- **測試**：`tests/test_server.py` 與 `tests/test_main.py` 隨需求移除而失去對象，依 tasks 改寫成等價的 `api`／GUI 測試；`tests/test_architecture.py` 的禁止清單由 web 套件改為 GUI 套件
- **使用者**：既有的 `./data` 表不會自動沿用；開發時可設 `DATA_DIR=./data` 沿用
