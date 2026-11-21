# Tasks

## 1. 顏色配置（純 Python）

- [x] 1.1 先寫 `tests/test_colors.py`：讀取配置得到 6 個面的顏色、中英文顏色寫法相同、缺少面時指出該面、顏色重複時指出該顏色、不認得的顏色時列出可用顏色、標準配置為 U 白 R 紅 F 綠 D 黃 L 橘 B 藍、清單含範例「白底綠前」且合法、修改 YAML 後重新讀取得到新內容；再實作 `src/cube_solver/colors/scheme.py` 與 `colors/presets/white-bottom.yaml`，`uv run pytest tests/test_colors.py` 通過
- [x] 1.2 把 RGBA 對照從 `gui/cube_view.py` 移到 `colors/scheme.py`，`cube_view.py` 改用它；`uv run pytest tests/test_gui_window.py tests/test_gui_model.py` 仍全數通過

## 2. 核心：不套用 hold 求解

- [x] 2.1 先在 `tests/test_api.py` 新增測試：`use_hold=False` 時 CFOP 第一段不以 `z2` 開頭、Cross 結束時 D 面 4 個邊塊歸位、整個解法套用後復原；optimal＋Kociemba 在 `use_hold=True`／`False` 下解法相同；`method_has_hold("cfop")` 為 True、`method_has_hold("optimal")` 為 False；再在 `api.solve()` 加上 `use_hold` 參數並實作 `method_has_hold()`，測試通過
- [x] 2.2 先在 `tests/test_methods.py` 新增測試：lbl、cfop、roux 各用 `use_hold=False` 求解 20 個隨機打亂，全部解開且每段結束時該段與前段目標成立（標記 `slow`）；`uv run pytest tests/test_methods.py` 通過

## 3. 3D view：配色與重設視角

- [x] 3.1 先寫測試：`CubeView` 在 offscreen 下可建立時，驗證 `set_colors()` 後各面顏色依配置、`reset_camera()` 把 distance／elevation／azimuth／center 設回 `DEFAULT_CAMERA`；若 offscreen 無法建立 OpenGL view，改為測試顏色計算函式與相機常數，並以 `uv run cube-solver` 手動確認；再實作 `set_colors()`、`reset_camera()`，測試通過

## 4. 主視窗

- [x] 4.1 先在 `tests/test_gui_window.py` 新增測試（`FakeView` 加上 `set_colors` 與 `reset_camera` 的記錄）：顏色配置選單第一項為「標準」且含「白底綠前」；切換配置會呼叫 `set_colors` 且不重新求解；不合法配置時顯示錯誤並保留原選擇；再實作下拉選單，測試通過
- [x] 4.2 先寫測試：選「白底綠前」以 cfop 求解，第一段不以 `z2` 開頭且播放到最後復原；選「標準」時第一段以 `z2` 開頭；再讓求解依配置傳入 `use_hold`，測試通過
- [x] 4.3 先寫測試：以「標準」求出 cfop 後切到「白底綠前」→ 解法清空並提示重新求解；以「標準」求出 optimal 後切換 → 解法保留；再實作切換處理，測試通過
- [x] 4.4 先寫測試：選擇「白底綠前」後重新開啟視窗仍為「白底綠前」；保存的配置不存在或不合法時改用「標準」；再在 `UiSettings` 加上 `color_scheme` 並接上主視窗，測試通過
- [x] 4.5 先寫測試：按「重設視角」呼叫 view 的 `reset_camera()`，播放位置與方塊狀態不變；再加上按鈕，測試通過；以 `uv run cube-solver` 手動確認拖曳後按鈕能回到預設視角

## 5. 打包與文件

- [x] 5.1 執行 `bash packaging/build_macos.sh`，確認打包成功、自我測試通過，且 `dist/CubeSolver.app` 內含 `colors/presets/white-bottom.yaml`
- [x] 5.2 更新 `README.md`：顏色配置的格式與位置、可用顏色、自訂配置會停用解法的 `hold`、自訂配置下的打亂套用在自己的拿法上、「重設視角」按鈕；必要時更新 `docs/architecture.md` 的目錄結構

## 6. 整體驗證

- [x] 6.1 `uv run pytest` 全綠
- [x] 6.2 `uv run ruff check .` 與 `uv run ruff format --check .` 通過
- [x] 6.3 `openspec validate --all --strict` 通過

## Workflow follow-up

- 使用者確認後執行 `/opsx:archive`，把差異併回 `openspec/specs/`
- 一個 change 一個 commit，訊息以 `custom-colors-and-reset-view:` 開頭
