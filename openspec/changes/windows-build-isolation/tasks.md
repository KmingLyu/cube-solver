# Tasks

## 1. 自我測試涵蓋介面

- [x] 1.1 先在 `tests/test_main.py` 新增測試（不改既有測試）：
  - `--self-test` 成功時，輸出含「介面 OK」
  - 在子行程讓 `cube_solver.gui.app` 無法 import（例如在 `sys.modules` 放入 `None`）後呼叫 `self_test()`，結束碼非 0，且輸出含錯誤原因
  - 確認新測試在實作前會失敗
- [x] 1.2 在 `src/cube_solver/__main__.py` 的 `self_test()` 加上介面載入檢查（設定 `offscreen`、import `cube_solver.gui.app`、建立 `QApplication`、確認圖示非空），並更新模組 docstring 與 `--self-test` 的說明；測試通過

## 2. Windows 打包隔離

- [x] 2.1 `packaging/cube-solver.spec`：在 Windows 上檢查 `a.binaries` 的來源，只能位於 `sys.prefix`、`sys.base_prefix` 或 `%SystemRoot%` 之下，否則中止並列出。先保留使用者 PATH 打包一次，確認會中止並列出 Anaconda、Git、MiKTeX 的 DLL
- [x] 2.2 `packaging/build_windows.ps1`：PyInstaller 步驟改用最小 PATH（系統資料夾與 uv 所在資料夾），結束後還原
- [x] 2.3 `packaging/build_windows.ps1`：自動尋找 Inno Setup 6 以上（依序找 PATH、登錄檔、6／7 預設位置），找不到時列出所有嘗試過的位置
- [x] 2.4 不調整 PATH、也不加 `-NoProfile`，直接執行 `powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1`。確認：
  - 來源檢查通過
  - 兩次自我測試都通過，且輸出含「介面 OK」
  - 產出安裝精靈
  - 直接執行 `dist\CubeSolver\CubeSolver.exe` 能開啟主視窗

## 3. 整體驗證

- [ ] 3.1 `uv run pytest -m "not slow"`、`uv run ruff check .` 通過
- [x] 3.2 更新 `README.md`：Windows 打包需要 Inno Setup 6 以上、腳本會自動隔離 PATH、來源檢查失敗時訊息的意義
- [ ] 3.3 `openspec validate --all --strict` 通過
- [ ] 3.4 手動驗收（由使用者進行）：
  - 安裝 `CubeSolver-Setup.exe` 後從開始選單開啟，3D 方塊正常顯示
  - 有 Mac 時執行 `bash packaging/build_macos.sh`，確認含介面檢查的自我測試仍通過

## Workflow follow-up

- 使用者確認後執行 `/opsx:archive`，並 commit（訊息以 `windows-build-isolation:` 開頭）
