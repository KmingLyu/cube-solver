# Proposal

## Why

在 Windows 上實際打包時發現三個問題，導致產出的安裝檔裝好後無法開啟：

1. **PATH 上的 DLL 被打包進去**：PyInstaller 解析 DLL 依賴時會搜尋 PATH，因此把 Anaconda（ICU 73、UCRT、OpenSSL）、Git（OpenSSL）、MiKTeX（UCRT）等其他程式的 DLL 收進了 `_internal`。其中 Anaconda 的 `icuuc.dll` 取代了 Qt 6.12 需要的 Windows 內建 ICU，開啟視窗時 `import PySide6.QtGui` 失敗（`DLL load failed … 找不到指定的程序`）。結果產物內容取決於打包機器裝了哪些軟體。
2. **自我測試沒涵蓋介面**：`--self-test` 只測演算法、不載入 Qt。上述問題在打包時兩次自我測試都通過，直到使用者開啟程式才發現。
3. **只認 Inno Setup 6**：打包腳本只找 PATH 與 Inno Setup 6 的預設位置，只裝了 Inno Setup 7 時會失敗。

## What Changes

- `build_windows.ps1` 執行 PyInstaller 時只用最小的 PATH（Windows 系統資料夾與 uv 所在資料夾），不受使用者 PATH 與 PowerShell 設定檔（如 `conda init`）影響
- `cube-solver.spec` 在 Windows 上檢查每個收進來的二進位檔的來源：只允許專案 `.venv`、其基底 Python 與 Windows 系統資料夾，有其他來源就中止打包並列出這些檔案
- 打包腳本自動尋找 Inno Setup 6 以上的版本（依序找 PATH、登錄檔記錄的安裝位置、6 與 7 的預設位置）
- `--self-test` 在求解驗證後，以不顯示畫面的方式（Qt `offscreen`）載入介面模組並建立 `QApplication`；介面套件載入失敗時自我測試即失敗。Mac 與 Windows 的打包腳本都會因此涵蓋介面
- 更新 README 的 Windows 打包說明：需 Inno Setup 6 以上、不必手動調整 PATH

**不在範圍內**：
- 自我測試不建立主視窗、不測 OpenGL 繪圖（`offscreen` 下 OpenGL 不一定可用；3D 畫面仍為手動驗收）
- Mac 打包的二進位來源檢查（目前未發現問題）
- 程式碼簽章、安裝檔版本號自動化、PyInstaller 其餘警告（`MSVCR90.dll`、`tbb12.dll`、`jupyter_rfb`）
- 不需要新套件

## Capabilities

### New Capabilities

### Modified Capabilities
- `desktop-packaging`：修改「Windows 打包」（Inno Setup 版本、二進位來源隔離）與「自我測試」（涵蓋介面套件載入）

## Impact

- 修改：`packaging/build_windows.ps1`、`packaging/cube-solver.spec`、`src/cube_solver/__main__.py`、`tests/test_main.py`（新增測試，不改既有測試）、`README.md`
- 只改介面入口與打包，屬介面類 change：測試跑 `uv run pytest -m "not slow"`
