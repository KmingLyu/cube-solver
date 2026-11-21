# Design

## Context

- 演算法核心（`core/`、`notation/`、`tables/`、`search/`、`engine/`、`methods/`）已完成，只透過 `api.py` 對外；本 change 不改演算法。
- 現有介面是 FastAPI（`server/`）＋瀏覽器（`web/`，cubing.js 負責 3D 與隨機狀態打亂）。動機見 proposal.md「Why」。
- 實測（2026-11-21，本機 Apple Silicon）：`import api` 約 0.3～0.5 秒；numba 無快取時第一次 Kociemba 求解約 2 秒、CFOP 約 6 秒，有快取時 Kociemba 0.08 秒、CFOP 約 3 秒。表約 113 MB（`./data`）。
- 核心只認 18 種面轉，沒有整顆轉動與「視角」概念；但播放需要顯示 x/y/z（解法的 `hold: z2`、打亂中的整顆轉動）。

## Goals / Non-Goals

**Goals:**
- 介面行為與現有網頁版對齊（`desktop-ui` spec），只是改成 Python 桌面視窗
- 播放邏輯與 3D 顯示模型是純 Python，不開視窗就能用 pytest 測試
- 打包後首次啟動只建一次表、只編譯一次 numba

**Non-Goals:**
- 不改 `solve()` 的簽章與搜尋演算法
- 不做 GPU 以外的軟體算圖備援；沒有 OpenGL 的環境不支援
- 不支援多個求解同時進行（一次一個）

## Decisions

### D1. 介面：PySide6 ＋ pyqtgraph（OpenGL）
- **選擇**：PySide6 做視窗與控制項（依賴 `pyside6-essentials`：只含 Core／Gui／Widgets／OpenGL 等基本模組，不含 WebEngine 等大型附加模組），pyqtgraph 的 `GLViewWidget` 嵌入 3D 方塊。
- **理由**：兩者都是純 Python API；`GLViewWidget` 內建滑鼠旋轉視角；26 個小方塊的繪製量很小。PySide6 為 LGPL。
- **替代方案**：Ursina／VPython（3D 容易，但表單控制項弱、打包較麻煩）；Qt Quick 3D（要寫 QML，不是純 Python）；NiceGUI（仍是瀏覽器）。

### D2. 模組配置
```
src/cube_solver/
├── paths.py            # 資料位置（DATA_DIR 或使用者資料夾）、numba 快取位置；不依賴 Qt
├── gui/
│   ├── cube_model.py   # 3D 顯示用的方塊模型（純 Python）
│   ├── player.py       # 播放狀態機（純 Python）
│   ├── cube_view.py    # pyqtgraph 繪圖與轉層動畫
│   ├── solve_worker.py # 背景求解（QThread）
│   ├── startup.py      # 建表／暖身的進度視窗
│   ├── settings.py     # 使用者設定（記號、顯示方式）
│   ├── main_window.py  # 主視窗與控制項
│   └── app.py          # 建立 QApplication、啟動流程
└── __main__.py         # 指令入口：GUI、build-tables、--self-test
```
`gui/` 只 import `api`、`notation` 與 `core` 的資料型別（`architecture` spec）。`paths.py` 不屬於演算法核心，但也不依賴 Qt，讓 `build-tables` 與 `--self-test` 不必載入 Qt。

### D3. 3D 顯示模型獨立於 CubieCube
- **選擇**：`gui/cube_model.py` 以「26 顆小方塊的整數座標（-1/0/1）＋各貼紙的法向量與顏色」表示方塊。任何轉動（18 種面轉與 x/y/z）都是對受影響小方塊的座標與法向量做 90° 整數旋轉。
- **理由**：核心不知道視角，也不該為了顯示加入 x/y/z；貼紙模型天然支援整顆轉動，facelet 輸入只要把 54 個顏色填到對應的貼紙。動畫需要知道「哪幾顆小方塊、繞哪個軸、轉幾度」，這個模型直接提供。
- **驗證**：對同一串面轉，模型的貼紙顏色與 `core.facelet.from_cubie()` 的結果一致（交叉測試）；`R x` 與等價寫法結果相同。
- **替代方案**：每一步都用核心算出 CubieCube 再轉成 facelet——做不到 x/y/z，也無法提供動畫需要的層資訊。

### D4. 播放與動畫
- `gui/player.py`：保存起點（打亂序列或 facelet）、解法 token 清單、各段的起始 index、目前 index、是否播放中、速度。提供 `step_forward/back`、`jump_to_stage`、`to_start/to_end`，每次回傳「要動畫的轉動」或「直接跳到的狀態」。不依賴 Qt。
- `gui/cube_view.py`：每顆小方塊一個 `GLMeshItem`（外側六面上色、內側黑色）。動畫由 `QTimer`（約 60 fps）推進：只對該層小方塊套用旋轉矩陣，角度依時間內插；轉完後把轉動寫回 `CubeModel` 並重設各小方塊的 transform。每步基準時間 0.3 秒 ÷ 速度。
- 跳段、回到開頭／結尾不播動畫，直接重算狀態。

### D5. 背景求解：QThread
- **選擇**：用一個 `QThread` 執行 `api.solve()`，結果與例外以 signal 傳回主執行緒；求解中停用求解按鈕。
- **理由**：搜尋的熱點是 numba `nogil` 函式，會釋放 GIL，主執行緒的事件迴圈與動畫可以繼續；表已載入記憶體，不必在子行程重新載入。
- **替代方案**：`multiprocessing`——每次要重新載入表（約 100 MB）與 numba 快取，延遲較大；保留為風險對策（見下方）。

### D6. 啟動流程
1. `__main__`：`paths.configure()`（決定資料位置；打包環境下在 import numba 前設定 `NUMBA_CACHE_DIR`）。
2. 建立 `QApplication`，顯示啟動視窗，在 `QThread` 中執行 `api.ensure_tables(progress)` 與 `api.warm_up()`，把進度訊息顯示在視窗上。表已存在時只顯示「載入中」。
3. 完成後開啟主視窗；失敗時顯示錯誤並結束。

### D7. 資料與設定位置
- 表：`DATA_DIR` 環境變數，否則 `platformdirs.user_data_dir("CubeSolver", appauthor=False)`。
- numba 快取：只在打包環境（`sys.frozen`）且使用者沒設 `NUMBA_CACHE_DIR` 時，設為 `<資料夾>/numba-cache`；開發環境維持 numba 預設（`__pycache__`），不改現有行為。
- 設定：`QSettings` 的 INI 格式，存成 `<資料夾>/settings.ini`，讓所有使用者資料都在同一個資料夾。

### D8. 隨機狀態打亂放在 api.py
- 均勻抽樣：角塊與邊塊排列各自隨機、強制奇偶一致；角塊方向前 7 個隨機、第 8 個補足總和；邊塊方向同理。
- 以 Kociemba 求解，把解法反序後回傳標準記號；接受 `random.Random` 以便測試重現。
- **理由**：原本由 cubing.js 提供；放在核心可以重用 Kociemba 與 `CubieCube`，也能單獨測試。

### D9. 記號互轉放在 notation 層
把 `web/notation.js` 的 `translateNotation`（展開 → 最長匹配 → 驗證還原）搬到 `notation/mapping.py`，介面只呼叫它。核心規則只寫一份，不再有 Python 與 JS 兩套。

### D10. 指令入口
- `cube-solver`：開視窗。
- `cube-solver build-tables`：只建表與暖身，不載入 Qt。
- `cube-solver --self-test`：不載入 Qt；建表／暖身後以 Kociemba 求解固定打亂並驗證復原，結束碼 0／1。
- 移除 `--dev` 與 `vendor`。

### D11. 打包
- `packaging/cube-solver.spec`（PyInstaller）：onedir、windowed、名稱 `CubeSolver`；收進 `methods/presets/*.yaml` 與 `notation/presets/*.yaml`；排除 tkinter、QtWebEngine 等用不到的 Qt 模組以縮小體積。
- numba 的 `cache=True` 需要找得到原始碼檔，因此對 `cube_solver` 套件使用 PyInstaller 的 `module_collection_mode` 把 `.py` 一起收進去，快取再由 `NUMBA_CACHE_DIR` 導到使用者資料夾。
- `packaging/build_macos.sh`：PyInstaller → 執行 `.app` 內的 `--self-test` → 用系統內建的 `hdiutil` 產生 `.dmg`（不需額外工具）。
- `packaging/build_windows.ps1` ＋ `packaging/installer.iss`：PyInstaller → `--self-test` → Inno Setup（`iscc`，需使用者自行安裝）產生 `CubeSolver-Setup.exe`。
- 打包入口 `packaging/launcher.py` 只呼叫 `cube_solver.__main__.main()`。

### D12. 測試策略
- 純 Python：`cube_model`、`player`、`paths`、`api.random_scramble`、`mapping.translate` 用一般 pytest。
- 介面：pytest-qt，`QT_QPA_PLATFORM=offscreen`。`MainWindow` 接受注入的 view（測試用不需要 OpenGL 的假 view），避免無頭環境建立 OpenGL context 失敗。
- 求解相關的介面測試沿用 `tests/presets/` 的 `cross` 解法，維持測試速度。

## Risks / Trade-offs

- [求解時 Python 部分持有 GIL，動畫可能短暫停頓] → 先量測；若 CFOP 求解期間明顯卡頓，改成常駐的求解子行程（啟動時載入一次表），介面不變。
  - 量測結果（2026-11-21，Apple Silicon）：隨機狀態打亂的 CFOP 求解 2.84 秒，期間事件迴圈最長間隔 33 ms（約 2 格畫面），不需要改成子行程。
- [打包後 numba 找不到原始碼而無法快取，或每次啟動重新編譯] → D11 的 `module_collection_mode` ＋ `NUMBA_CACHE_DIR`；打包腳本執行兩次 `--self-test`，第二次需明顯較快，並記錄耗時。
- [Windows 的 windowed exe 沒有 stdout，`--self-test` 看不到訊息] → 以結束碼判斷；失敗原因另寫到 `<資料夾>/self-test.log`。
- [Mac 的 OpenGL 已被標示為過時] → 目前仍可用（Apple Silicon 經由 Metal 轉譯）；若未來失效再評估 Qt Quick 3D。
- [安裝檔約 150～200 MB、首次啟動要建表約 1 分鐘] → 已由使用者接受；進度視窗說明只有第一次需要。
- [Windows 安裝檔無法在本 change 中於本機驗證] → 打包腳本與 `.iss` 先寫好，標為手動驗收，於 Windows 上執行時再確認。
- [刪除已通過的測試] → 只刪除需求被移除者，並在 tasks 中逐項寫明對應的等價測試；`test_architecture.py` 改為檢查 GUI 套件。

## Migration Plan

1. 先加新套件與 `paths.py`、`api.random_scramble`、`mapping.translate`（不影響現有網頁版）。
2. 完成 `gui/` 與新的 `__main__`，確認桌面版功能齊全。
3. 再刪除 `server/`、`web/`、Docker、`start.bat` 與 web 套件，並改寫對應測試。
4. 加入打包設定，在 Mac 上實際打包與驗收。
5. 回復方式：此 change 在 `desktop-app` 分支上，以 `git revert` 或切回 `main` 即可回到網頁版。

開發時若要沿用既有的表：`DATA_DIR=./data uv run cube-solver`。
