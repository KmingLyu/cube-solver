# Design

## Context

PyInstaller 在 Windows 上解析 DLL 依賴時，搜尋範圍包含 PATH。開發機的 PATH 常有 Anaconda、Git、MiKTeX 等程式的 `bin` 資料夾，裡面帶著同名但版本不同的 DLL（ICU、UCRT、OpenSSL）。這些 DLL 被收進 `_internal` 後，執行時會優先於 Windows 內建版本載入，造成：

- Anaconda 的 `icuuc.dll`（ICU 73，函式名帶版本後綴）取代了系統的 `icuuc.dll`，`Qt6Core.dll` 找不到 `ucnv_open` 等函式，於是 `QtGui` 載入失敗
- MiKTeX 或 Anaconda 的 `ucrtbase.dll` 可能比系統的版本舊

實測：拿掉 Anaconda 後，仍有 Git 的 OpenSSL 與 MiKTeX 的 UCRT 共 44 個 DLL 被收進去，所以只排除 conda 不夠。此外 `powershell -File` 會載入使用者的設定檔，而 `conda init` 會在設定檔裡把 Anaconda 加回 PATH。

## Decisions

### D1：PyInstaller 步驟使用最小 PATH

`build_windows.ps1` 呼叫 PyInstaller 前，把 PATH 暫時設為：

- `%SystemRoot%\System32`、`%SystemRoot%`、`%SystemRoot%\System32\Wbem`
- `uv.exe` 所在資料夾（從目前 PATH 找到 `uv` 後取它的資料夾）

PyInstaller 結束後還原 PATH，之後的自我測試與 Inno Setup 不受影響。由於 PATH 是在腳本內設定的，即使設定檔事先改過 PATH 也沒關係，使用者不必加 `-NoProfile`。

**替代方案**：只移除含 `anaconda`／`conda` 的路徑。實測不足（Git、MiKTeX 也會污染），不採用。

### D2：spec 檢查二進位來源（第二道防線）

即使 PATH 乾淨，日後新套件的 hook 或其他搜尋路徑仍可能帶進外部 DLL。`cube-solver.spec` 在 `Analysis` 之後（只在 Windows 上）檢查 `a.binaries` 每一筆的來源路徑，必須位於以下其中之一：

- `sys.prefix`（專案 `.venv`）
- `sys.base_prefix`（uv 安裝的 Python）
- `%SystemRoot%`

有任何一筆不符合就 `raise SystemExit`，訊息列出檔名與來源。之所以選擇中止而不是自動剔除，是因為剔除可能讓程式少了真正需要的 DLL；中止才能讓人判斷該怎麼處理。

### D3：自動尋找 Inno Setup 6 以上

依序嘗試，取第一個存在的 `ISCC.exe`：

1. PATH 上的 `iscc.exe`
2. 登錄檔 Uninstall 項目中，`DisplayName` 為 `Inno Setup <版本>` 且主版本 ≥ 6 的 `InstallLocation`（查 HKLM、HKLM WOW6432Node、HKCU），版本高者優先
3. `Program Files` 與 `Program Files (x86)` 下的 `Inno Setup 7`、`Inno Setup 6`

找不到時，錯誤訊息列出所有嘗試過的位置。`installer.iss` 已實測可用 Inno Setup 7.1.1 編譯，不需修改。

### D4：自我測試涵蓋介面套件載入

`self_test()` 在求解驗證通過後依序執行：

1. `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")`：不顯示畫面
2. `from cube_solver.gui import app`：載入 PySide6、pyqtgraph 與所有介面模組（這次的 `QtGui` DLL 問題會在這一步失敗）
3. 建立（或取得既有的）`QApplication`，並確認 `app.app_icon()` 不是空圖示，代表資料檔有打包進去

成功時輸出 `self-test OK：… 步，耗時 …s（介面 OK）`。輸出仍以 `self-test OK` 開頭，既有測試不需修改。`build-tables` 依然不載入 Qt，這點由既有測試 `test_build_tables_does_not_load_qt` 保護。

依 AGENTS.md 的架構原則，`__main__.py` 本來就可以 import 介面套件，核心不受影響。打包後的 `PySide6\plugins\platforms` 裡已有 `qoffscreen.dll`。

## Risks / Trade-offs

- **最小 PATH 可能讓 PyInstaller 找不到某些 DLL**：PyInstaller 會先搜尋發出依賴的檔案所在資料夾（例如基底 Python 的 `DLLs`），所以 OpenSSL 會改從 uv 的 Python 取得。萬一仍有缺漏，D2 不會因此誤擋（缺 DLL 屬於另一種警告），自我測試會抓到。
- **Mac 的自我測試也會載入 Qt**：Mac 打包腳本不需修改，但這次無法在 Mac 上實測，列為手動驗收。
- **`offscreen` 與實際使用的平台外掛不同**：`qwindows.dll` 本身的問題不會被自我測試抓到；3D 畫面與實際視窗仍需手動驗收。
