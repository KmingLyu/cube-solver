# Tasks

> 每組完成時 `uv run pytest tests/test_gui_window.py` 的既有 41 個測試都必須**不修改**就通過（設計靠保留同名屬性做到）。本 change 沒有移除任何需求，所以不需要改寫既有測試。

## 1. 主題與共用元件

- [x] 1.1 先寫 `tests/test_gui_theme.py`：淺色與深色 `Tokens` 的一般文字、次要文字對畫布與側欄底色的對比度都 ≥ 4.5:1（`contrast_ratio`）；以深色套用主題後 `QPalette.Window` 為深色、`WindowText` 為淺色；產生的 QSS 含 `role="primary"`、`role="ghost"`、`role="section"`、`role="error"` 的規則；再實作 `src/cube_solver/gui/theme.py`，測試通過
- [x] 1.2 先寫 `tests/test_gui_widgets.py`：`SegmentedControl` 一次只選一段、`setCurrentIndex` 與點選都發出變更 signal；`FlowLayout` 寬度不夠時換行（offscreen 下檢查子元件座標）；再實作 `src/cube_solver/gui/widgets.py`，測試通過
- [x] 1.3 先寫測試：`icons.icon("play", color)` 回傳非空 `QIcon`，且 1×、2× 都有 pixmap；所有圖示名稱都有對應的 SVG 檔；再畫 `gui/assets/icons/*.svg`（播放、暫停、上一步、下一步、到開頭、到結尾、重設視角、複製）並實作 `gui/icons.py`，測試通過
- [x] 1.4 `app.py` 設定 Fusion style、套用主題，並監聽 `colorSchemeChanged` 重新套用；`CubeView` 在 `PaletteChange` 時依 palette 換背景色（先為換背景色的純函式寫測試）；`uv run pytest` 通過，`uv run cube-solver` 手動確認可正常開啟

## 2. 純邏輯：解法文字與跳轉

- [x] 2.1 先寫 `tests/test_gui_stage_text.py`：標準記號每個 token 一項、`count` 為 1；自訂代號 `右上 = R U` 時 `右上` 的 `count` 為 2、`start` 正確；兩者並列時兩列相同只留一列；`stage_texts()` 需要的文字格式與現行相同（第一行「段名（N 步）」）；再實作 `src/cube_solver/gui/stage_text.py`，並讓 `MainWindow.stage_texts()` 改用它，既有 GUI 測試照常通過
- [x] 2.2 先在 `tests/test_gui_player.py` 新增測試：`seek(4)` 後 `index == 4`、方塊等於套用前 4 步的狀態、`playing` 為 False；`seek` 超出範圍時夾在 0 與總步數之間；再把 `Player._seek` 公開為 `seek` 並加 docstring，測試通過

## 3. 偏好設定視窗與設定保存

- [x] 3.1 先寫測試：從選單 action 開啟偏好設定，視窗含顏色配置、轉動記號、解法顯示方式；在偏好設定切換顏色配置，不需確定就呼叫 view 的 `set_colors`；再實作 `src/cube_solver/gui/preferences.py`，把三項設定從主畫面移過去，`MainWindow` 在 `_expose_widgets()` 保留 `color_combo`、`color_message`、`notation_combo`、`notation_message`、`display_buttons` 同名屬性，新測試與既有測試都通過
- [x] 3.2 先寫測試：把視窗調成 1000×700 後關閉，用同一份 `UiSettings` 再開主視窗為 1000×700；沒有保存值時為預設大小；再在 `UiSettings` 新增 `geometry`、`splitter`，並在關閉時保存、啟動時還原，測試通過

## 4. 外殼：兩頁與固定的 3D

- [x] 4.1 先寫測試：啟動時頁面為「準備方塊」；「下一步：求解」切到「求解」頁且 `is_solving()` 為 False；切頁前後 `window.view` 是同一個物件、parent 不變、方塊狀態與播放位置不變；再實作頂部列、左右 splitter、三個同步切換的 stacked widget 與 `set_page()`，測試通過
- [x] 4.2 先寫測試：預設輸入為打亂序列，`input_tabs.setCurrentIndex(1)` 後分段按鈕也切到 facelet、`input_mode()` 為 `facelets`；再實作 `src/cube_solver/gui/prepare_page.py`（打亂欄位、隨機打亂、facelet 欄位、輸入錯誤提示）與分段按鈕的雙向同步，測試通過
- [x] 4.3 先寫測試：限定轉法按鈕在全部勾選時顯示「不限定」，只勾 R、U 時顯示 `<U,R>`，輸入文字時顯示該文字；再實作 `src/cube_solver/gui/solve_bar.py`（解法、策略、限定轉法彈出面板、開始求解），保留 `method_combo`、`strategy_combo`、`face_checks`、`allowed_edit`、`rotations_check`、`solve_button` 同名屬性，測試通過
- [x] 4.4 實作 `src/cube_solver/gui/playback_bar.py`：時間軸改成扁平的分段（仍為 `timeline_buttons`、文字為段名）、圖示播放鍵（`toolTip`／`accessibleName` 為播放、暫停、上一步…）、步數、速度滑桿；3D 角落放「重設視角」圖示按鈕；既有播放、時間軸、速度、重設視角的測試不修改即通過
- [x] 4.5 先寫測試：在「求解」頁從選單執行「隨機打亂」→ 切到「準備方塊」頁的打亂序列，欄位填入新打亂；再實作，測試通過

## 5. 選單與快捷鍵

- [x] 5.1 先寫測試：選單列依序為檔案、方塊、播放、檢視、說明，各含規格列出的項目；各 action 的快捷鍵為 Preferences 標準鍵、Ctrl+R、Ctrl+Return、Ctrl+1、Ctrl+2、Space、←、→、Home、End；沒有解法時「播放」選單的項目停用，求解後啟用；再實作所有 QAction 與選單（macOS 的偏好設定、結束、關於設定對應的 MenuRole），測試通過
- [x] 5.2 先寫測試：「重設為復原」清空打亂、3D 為復原狀態、解法清除；「檢視 → 重設視角」呼叫 view 的 `reset_camera`，狀態與步數不變；「檢視 → 標準記號」改變解法顯示，偏好設定中也選取「標準記號」；再實作，測試通過
- [x] 5.3 先寫測試：在「準備方塊」頁觸發 Ctrl+Return → 切到「求解」頁並開始求解；求解後焦點在打亂欄位按空白鍵與 → 時，欄位收到輸入、播放位置不變；再實作（必要時加 event filter），測試通過

## 6. 即時預覽與清除過期的解法

- [x] 6.1 先寫測試：輸入 `R U` 不求解，3D 即為套用後的狀態；輸入 `R Q` 時輸入欄位下方的提示含 `Q`，3D 維持 `R` 的狀態；facelet 欄位輸入合法字串時 3D 為該狀態，未滿 54 字只顯示「還差 N 個字元」；再實作預覽（`tokenize` ＋ `mapping.expand` ＋ `CubeModel`；facelet 用 `api.parse_state` 驗證），測試通過
- [x] 6.2 先寫測試：求解後在打亂欄位再加一步 → 解法清空、3D 顯示新狀態；求解後切換轉動記號 → 解法與播放位置保留；再實作起點比對與清除，測試通過

## 7. 解法面板與求解秒數

- [x] 7.1 先寫測試：cfop 求解後 `total_label` 顯示總步數且字級大於 `summary_label`；`summary_label` 仍以「CFOP：共」開頭；再實作 `src/cube_solver/gui/solution_panel.py` 的總步數、摘要、最短說明與各段區塊（段名、步數、`FlowLayout` 步驟小方塊），取代 `QListWidget`，新測試與既有解法列表測試都通過
- [x] 7.2 先寫測試：點第 5 步 → `player.index == 4`、方塊為對應狀態、第 5 步被標示且 `playing` 為 False；按兩次下一步 → 第 3 步被標示；播到結尾時沒有標示；自訂代號 `右上` 被點選時跳到它的第一步、播放位置在它範圍內時標示它；再實作，測試通過
- [x] 7.3 先寫測試：顯示方式為標準記號時按「複製解法」，剪貼簿 4 行依序以 `Cross：`、`F2L：`、`OLL：`、`PLL：` 開頭；兩者並列時用自訂代號；再實作，測試通過
- [x] 7.4 先寫測試（monkeypatch `SolveRequest.run` 睡 1.5 秒）：求解中 `message_label` 出現「求解中… 1 秒」，完成後計時停止；再實作 `QElapsedTimer` ＋ 每秒更新，測試通過

## 8. 視覺一致性與手動驗收

- [x] 8.1 先寫測試：主視窗與偏好設定視窗中沒有 `QGroupBox`，也沒有 `frameShape` 為 HLine／VLine 的 `QFrame`；「準備方塊」頁 `role="primary"` 的按鈕只有「下一步：求解」，「求解」頁只有「開始求解」；各模組原始碼除 `theme.py` 外不含 `setStyleSheet` 的顏色字面值（以 grep 型測試檢查 `#` 色碼與 `color:`）；再清理所有違規處，測試通過
- [x] 8.2 以 `uv run cube-solver` 在淺色與深色模式逐頁手動檢查，並把結果記在本任務下方：
  - 對比：每頁只有一個主要按鈕最醒目；總步數、段名、內文、說明字級層次清楚；目前步驟一眼看得出來；錯誤與提醒顏色可辨識
  - 重複：按鈕只有主要／次要／文字三種樣式；區塊標題樣式一致；時間軸與步驟標示用同一個強調色；兩頁的頂部列結構一致
  - 對齊：左右兩欄上緣對齊；欄內元素左緣對齊；步數、秒數靠右對齊；頂部列左右兩端對齊
  - 親密性：組內 8px、組間 24px、大區塊 32px；標籤緊貼控制項；求解設定、播放控制、解法摘要各自成組
  - 沒有框線：看不到群組外框、分隔線、splitter 線；輸入框只有取得焦點時才有外圈
  - 系統切換淺／深色時介面立即改變；Mac 的選單位於系統選單列，偏好設定在 App 選單；⌘,、⌘R、⌘↩、⌘1、⌘2、空白鍵、←、→ 都能用

  **2026-12-06 檢查紀錄（Claude，以截圖檢查；真的 macOS 視窗含 3D，另以 offscreen 截淺色與深色）**
  - 對比 ✓：每頁只有一顆深色實心主要按鈕；總步數 28px > 段名 15px > 內文 13px > 說明 12px；目前步驟與時間軸目前段用同一個強調色實心底；成功時不再重複顯示「完成：N 步」
  - 重複 ✓：按鈕只有主要／次要（淺灰底）／文字（無底）三種；區塊標題同一樣式；兩頁頂部列都是「左：頁面切換、右：這一頁的動作」
  - 對齊 ✓：左右兩欄上緣對齊；各段步數靠右，複製按鈕與步數右緣對齊；「下一步：求解」與 3D 區右緣對齊
  - 親密性 ✓：標籤與控制項 8px、設定之間 16px、段與段 24px、大區塊 32px
  - 沒有框線 ✓：看不到群組外框、分隔線或 splitter 線；輸入框只有取得焦點時出現強調色外圈
  - 版面層級（9.2 修正後，淺色與深色）✓：頂部列只剩「① 準備方塊 › ② 求解」步驟導覽（編號圓點＋底線，與分段按鈕明顯不同）；準備頁左欄由上到下為輸入方式 → 輸入 → 下一步；求解頁左欄為解法／策略／限定轉法 → 開始求解 → 結果；三個欄位外觀一致（同樣的箭頭與文字邊距）
  - 使用者已在 Mac 上實際操作確認（2026-12-06）：系統切換淺／深色、系統選單列與 App 選單裡的偏好設定、快捷鍵
- [x] 8.3 執行 `bash packaging/build_macos.sh`，確認打包成功、`--self-test` 通過，且 `.app` 內含 `gui/assets/icons/*.svg`（必要時更新 PyInstaller 設定的 datas）

## 9. 版面層級修正（使用者回饋）

- [x] 9.1 先寫測試：頂部列只含步驟導覽（沒有輸入方式、求解設定與其他按鈕）；導覽按鈕的 `role` 為 `steptab`、文字標示 1、2，與分段按鈕的 `segment` 不同；準備頁左欄由上到下為輸入方式、打亂欄位、「下一步：求解」；求解頁左欄由上到下為解法、策略、限定轉法、「開始求解」、總步數；再實作 `StepTabs`（與 `SegmentedControl` 共用基底）、頂部列只放導覽、準備頁與求解頁的控制移進左欄，新測試與既有測試都通過
- [x] 9.2 以截圖檢查淺色與深色的兩頁：導覽與頁面選項一眼可分、左欄由上往下讀就是操作順序；把結果補進 8.2 的紀錄

## 10. 文件

- [x] 10.1 更新 `docs/architecture.md`：架構圖與目錄結構的 `gui/` 模組清單、change 歷史加上 `ui-redesign`、第 4 節待辦加上「求解中取消（需要搜尋迴圈支援中斷）」

## 11. 整體驗證

- [x] 11.1 `uv run pytest` 全綠
- [x] 11.2 `uv run ruff check .` 與 `uv run ruff format --check .` 通過
- [x] 11.3 更新 `README.md` 的「使用方式」：兩個頁面、偏好設定、選單與快捷鍵、即時預覽、點選步驟跳轉、複製解法
- [x] 11.4 `openspec validate --all --strict` 通過

## Workflow follow-up

- 先 archive `sticker-mask-targets`（已實作並 commit，但還沒 archive；它修改了 `desktop-ui` 的「求解設定」），再 archive 本 change
- 使用者確認後執行 `/opsx:archive`，把差異併回 `openspec/specs/`
- 一個 change 一個 commit，訊息以 `ui-redesign:` 開頭
- 下一個 change：`facelet-editor`（滑鼠上色的 facelet 編輯器，取代 facelet 字串欄；加入「編輯 → 複製／貼上 facelet」）
