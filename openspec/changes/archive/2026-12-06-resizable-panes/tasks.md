# Tasks

> 每組完成時 `uv run pytest tests/test_gui_*.py` 的既有測試都必須**不修改**就通過。本 change 沒有移除任何需求，不需要改寫既有測試。

## 1. 捲軸樣式

- [x] 1.1 先在 `tests/test_gui_theme.py` 新增測試：淺色與深色主題的 QSS 都含 `QScrollBar:vertical`、`QScrollBar:horizontal` 的規則，`add-line`／`sub-line` 的寬高為 0，滑塊顏色為該主題的 `control_hover`；再在 `theme.stylesheet()` 加上捲軸樣式，測試通過

## 2. 分隔線元件

- [x] 2.1 先在 `tests/test_gui_widgets.py` 新增測試：`PaneSplitter` 的 handle 寬度為 8；送 `QEnterEvent` 後 handle 的 `highlighted` 為 True、送 Leave 後為 False；游標為 `Qt.SplitHCursor`；雙擊 handle 發出 `handleDoubleClicked`；`drag_handle(x)` 後第一欄寬度改變；再在 `gui/widgets.py` 實作 `PaneSplitter`／`PaneHandle`（中央畫 2px 強調色線，平常不畫），測試通過

## 3. 調整左欄寬度

- [x] 3.1 先在 `tests/test_gui_window.py` 新增測試：主視窗的 splitter 是 `PaneSplitter`；用真實滑鼠事件把分隔線往右拖 100px，左欄變寬約 100px（容許 ±8px）、3D 變窄；拖曳後雙擊分隔線，左欄回到 `DEFAULT_LEFT_WIDTH`；把左欄調寬後關閉再開啟，寬度相同；再在 `MainWindow` 換成 `PaneSplitter` 並接上雙擊回預設，測試通過

## 4. 收起左欄

- [x] 4.1 先寫測試：「檢視」選單含「顯示左欄」（可勾選、預設勾選、快捷鍵 `Ctrl+\`）；取消勾選後左欄寬度為 0，再勾選回到收起前的寬度；`drag_handle(0)` 把分隔線拖到最左邊時左欄收起且 action 取消勾選；左欄收起時點導覽的「準備方塊」→ 左欄重新顯示；收起後關閉再開啟仍收起、action 未勾選，再打開回到收起前的寬度；再實作 `toggle_left_panel()`、`splitterMoved` 同步、`set_page()` 自動顯示，並在 `UiSettings` 新增 `left_width`，測試通過

## 5. 摺疊求解設定

- [x] 5.1 先寫測試：選 CFOP、IDA*、只勾 R 與 U 後按「收起」→ 解法選單隱藏、`summary_button` 顯示且文字含「CFOP」「IDA*」「<U,R>」、「開始求解」仍顯示；摺疊時切到 LBL，摘要立即含「LBL」；摺疊後解法結果區（`panel`）的上緣比摺疊前高；點摘要即展開；摺疊後關閉再開啟仍摺疊；再在 `SolveBar` 實作摺疊、摘要與 `collapsedChanged`，在 `UiSettings` 新增 `solve_settings_collapsed` 並由主視窗保存與還原，測試通過

## 6. 截圖與手動驗收

- [x] 6.1 在真的 macOS 視窗截圖檢查淺色與深色：分隔線平常看不到、滑過時是細的強調色線；左欄收起時 3D 佔滿寬度；設定摺疊後摘要清楚、解法列表變高；捲軸是細的圓角樣式；把結果記在本任務下方，並請使用者在 Mac 上實際拖拉、⌘\、摺疊確認

  **2026-12-06 檢查紀錄（Claude，真的 macOS 視窗截圖）**
  - 分隔線 ✓：平常看不到；滑過時中央一條 2px 強調色細線，從上緣到底
  - 調寬 ✓：左欄拉到 560px 後每列可放 12 個步驟，LBL 的列數明顯變少
  - 摺疊設定 ✓：收成「LBL・IDA*・不限定」一行，「開始求解」仍在，解法列表上移約 150px
  - 收起左欄 ✓：3D 佔滿寬度，播放控制與時間軸跟著變寬
  - 捲軸 ✓：細的圓角樣式，沒有箭頭
  - 使用者已在 Mac 上實際操作確認（2026-12-06）：拖拉與雙擊分隔線、⌘\、收起左欄、摺疊與展開設定

## 7. 整體驗證

- [x] 7.1 `uv run pytest` 全綠
- [x] 7.2 `uv run ruff check .` 與 `uv run ruff format --check .` 通過
- [x] 7.3 更新 `README.md` 的「使用方式」：拖拉左欄寬度、雙擊回預設、收起左欄（⌘\）、摺疊求解設定；快捷鍵表加上 ⌘\
- [x] 7.4 `openspec validate --all --strict` 通過

## Workflow follow-up

- 使用者確認後執行 `/opsx:archive`，把差異併回 `openspec/specs/`
- 一個 change 一個 commit，訊息以 `resizable-panes:` 開頭
