# Tasks

## 1. 圖示檔

- [x] 1.1 新增 `packaging/make_icons.py`，由 `packaging/icon-source.png` 產生 `.icns`、`.ico` 與 `gui/assets/icon.png`；執行後三個檔案都存在，並以淺色與深色背景合成檢查圓角邊緣沒有黑邊

## 2. 套用圖示

- [x] 2.1 先寫 `tests/test_gui_icon.py`：視窗圖示檔存在、可載入、四個角落完全透明；`app_icon()` 回傳非空的圖示；再在 `gui/app.py` 設定視窗圖示，測試通過
- [x] 2.2 PyInstaller 設定加上 `icon`（Mac 用 `.icns`、Windows 用 `.ico`）並收進 `gui/assets/*.png`；`installer.iss` 加上 `SetupIconFile`；執行 `bash packaging/build_macos.sh`，確認自我測試通過、`Info.plist` 的 `CFBundleIconFile` 指向打包進去的 `.icns`
- [x] 2.3 更新 `README.md`（圖示來源與重新產生的指令），`.gitignore` 加上 `.DS_Store`

## 3. 整體驗證

- [x] 3.1 `uv run pytest`、`uv run ruff check .`、`openspec validate --all --strict` 全部通過

## Workflow follow-up

- 使用者確認後執行 `/opsx:archive`，並 commit（訊息以 `app-icon:` 開頭）
