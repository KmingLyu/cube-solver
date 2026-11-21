# Tasks

## 1. 套件與資料位置

- [x] 1.1 `uv add pyside6 pyqtgraph PyOpenGL platformdirs` 與 `uv add --dev pyinstaller pytest-qt`，確認 `uv sync` 成功且 `uv run python -c "import PySide6, pyqtgraph.opengl"` 不報錯
- [x] 1.2 先寫 `tests/test_paths.py`（未設 `DATA_DIR` 時為使用者資料夾、設定後為該路徑、打包環境才設定 `NUMBA_CACHE_DIR`），再實作 `src/cube_solver/paths.py`，測試通過

## 2. 核心新增：隨機打亂與記號互轉

- [x] 2.1 先寫 `tests/test_api.py` 的隨機打亂測試（同種子可重現、套用後等於抽樣狀態且合法、非復原、≤ 24 步、無同面連續），再實作 `api.random_scramble()`，測試通過
- [x] 2.2 先把 `test_server.py` 中 `/meta` 相關的驗收改寫成 `tests/test_api.py` 的等價測試：`method_infos()` 含 LBL 及其 7 段名稱、`notation_names()[0] == "standard"`、`tables_ready()`、18 種面轉清單、`optimal_method_ids() == ["optimal"]`、`notation_aliases()`（`mine` 的 `Sx`、排除 `Mx`、修改 YAML 後重新讀取）、`solve()` 預設時限 60 秒；並新增面轉清單的公開常數，測試通過
- [x] 2.3 先寫 `tests/test_notation.py` 的記號互轉測試（`R U F2` ↔ `右上 F2`、代號與標準記號衝突時報錯、未定義代號指出 token），再在 `notation/mapping.py` 實作 `translate()`，測試通過

## 3. 3D 顯示模型與播放邏輯（純 Python）

- [x] 3.1 先寫 `tests/test_gui_model.py`：任意面轉序列後的貼紙顏色等於 `core.facelet.from_cubie()`；每種轉動轉 4 次回原狀；`x`/`y`/`z` 與等價面轉組合一致；由 facelet 字串建立的模型與該狀態一致；再實作 `gui/cube_model.py`，測試通過
- [x] 3.2 先寫 `tests/test_gui_player.py`：下一步再上一步回到原狀、播放到最後為復原、`jump_to_stage` 到 F2L 時 Cross 已完成、回到開頭為打亂狀態、facelet 起點正確、速度範圍 0.25～4；再實作 `gui/player.py`，測試通過

## 4. 桌面介面

- [x] 4.1 在 `tests/conftest.py` 設定 `QT_QPA_PLATFORM=offscreen`，並準備不需 OpenGL 的假 view fixture；`uv run pytest tests/test_gui_window.py` 能建立空白 `QApplication`
- [x] 4.2 實作 `gui/cube_view.py`（每顆小方塊一個 mesh、`QTimer` 轉層動畫、滑鼠旋轉視角），以 `uv run cube-solver` 手動確認畫面能顯示並拖曳旋轉
- [x] 4.3 先寫 `tests/test_gui_window.py`：解法選單順序、沒有時限控制項、表未就緒時求解按鈕停用、輸入分頁切換、限定轉法文字優先於勾選；再實作 `gui/main_window.py` 的版面與控制項，測試通過
- [x] 4.4 先寫背景求解與錯誤顯示的 pytest-qt 測試（取代 `test_server.py` 的 `test_solve_cross_endpoint` 與 `test_solve_errors`）：以 `cross` 解法求解 `R U F D2 L B2` 後顯示 Cross 段且 ≤ 8 步、`R Q` 指出 token `Q`、54 個 `U` 顯示不合法原因、求解中按鈕停用；再實作 `gui/solve_worker.py` 並接上主視窗，測試通過
- [x] 4.5 先寫結果顯示測試：cfop 各段名稱與步數、總步數等於各段之和、最佳解＋Kociemba 顯示「不保證最短」、超時標示；再實作解法列表與最短解說明，測試通過
- [x] 4.6 先寫記號相關測試：切換轉動記號會轉換打亂與解法文字且不重新求解、無法轉換時保留原文字與原選擇、顯示方式三種切換、兩者相同時只顯示一行、隨機打亂以所選記號顯示；再實作，測試通過
- [x] 4.7 先寫設定保存測試（記號與顯示方式關閉後重新開啟還原、保存的記號不存在時改用標準記號），再實作 `gui/settings.py`（INI 存在資料夾），測試通過
- [x] 4.8 接上播放控制與分段時間軸（播放、暫停、上一步、下一步、開頭、結尾、速度、點段跳轉），以 pytest-qt 驗證按鈕會呼叫 player 對應動作，並以 `uv run cube-solver` 手動確認 CFOP 解法可完整播放且最後復原
- [x] 4.9 實作 `gui/startup.py` 與 `gui/app.py`（背景建表／暖身與進度視窗），以 `DATA_DIR=$(mktemp -d) uv run cube-solver` 手動確認第一次啟動會顯示建表進度、完成後可求解
- [x] 4.10 量測 CFOP 求解期間動畫與視窗是否卡頓，結果記錄在 design.md 的 Risks；若明顯卡頓，依 design 的對策改為常駐求解子行程並重跑 4.4 測試

## 5. 指令入口

- [x] 5.1 先寫 `tests/test_main.py` 的新測試（取代既有的 `Settings`／`find_free_port` 測試，因 `HOST`、`PORT`、`OPEN_BROWSER` 需求移除）：`build-tables` 不載入 PySide6、`--self-test` 成功時結束碼 0、不再接受 `vendor` 與 `--dev`；再改寫 `__main__.py`，測試通過

## 6. 移除網頁版與 Docker

- [x] 6.1 刪除 `src/cube_solver/server/`、`src/cube_solver/web/`、`Dockerfile`、`compose.yaml`、`compose.dev.yaml`、`.dockerignore`、`start.bat`，並從 `.gitignore` 移除 `web/vendor/`；`git status` 確認只刪除這些
- [x] 6.2 刪除 `tests/test_server.py`；其中各測試的去向：`/meta`、時限、代號對照 → 2.2；求解與錯誤 → 4.4；首頁 twisty-player → 4.3（主視窗含 3D view）；靜態檔、cubing.js 版本鎖定、import map 順序、vendor、no-cache 標頭 → 需求隨 `web-ui` 一併移除，無等價測試
- [x] 6.3 `uv remove fastapi uvicorn` 與 `uv remove --dev httpx`；把 `tests/test_architecture.py` 的禁止清單改為 web 套件＋PySide6／pyqtgraph／OpenGL，允許位置改為 `gui/` 與 `__main__.py`，並新增「`gui/` 不直接 import `search`、`engine`、`tables`」測試；`uv run pytest tests/test_architecture.py` 通過

## 7. 打包

- [x] 7.1 新增 `packaging/launcher.py` 與 `packaging/cube-solver.spec`（onedir、windowed、收進 YAML preset、`cube_solver` 以原始碼收集），在 Mac 執行 `uv run pyinstaller packaging/cube-solver.spec --noconfirm` 產出 `dist/CubeSolver.app`
- [x] 7.2 新增 `packaging/build_macos.sh`（打包 → 執行兩次 `--self-test` 並印出耗時 → `hdiutil` 產生 `dist/CubeSolver.dmg`），在 Mac 上執行成功，第二次 self-test 明顯較快，記錄 `.app` 與 `.dmg` 大小
- [ ] 7.3 手動驗收打包後的 `.app`：雙擊開啟、首次建表進度、求解並播放、關閉後再開不重建表且記號設定保留
- [x] 7.4 新增 `packaging/build_windows.ps1` 與 `packaging/installer.iss`（開始選單捷徑、`--self-test` 失敗寫入 `self-test.log`）；標為需在 Windows 上手動驗收

## 8. 文件與整體驗證

- [x] 8.1 更新 `README.md`（安裝與啟動、開發指令、`DATA_DIR`、打包方式、移除 API 章節）、`AGENTS.md` 常用指令、`docs/architecture.md`（架構圖、目錄結構、決定事項），內容與實際指令一致
- [x] 8.2 `uv run pytest` 全綠
- [x] 8.3 `uv run ruff check .` 與 `uv run ruff format --check .` 通過
- [x] 8.4 `openspec validate --all --strict` 通過

## Workflow follow-up

- 在 Windows 上執行 `packaging/build_windows.ps1` 並完成 7.4 的手動驗收
- 使用者確認後執行 `/opsx:archive`，把差異併回 `openspec/specs/`
- 一個 change 一個 commit，訊息以 `desktop-app:` 開頭
