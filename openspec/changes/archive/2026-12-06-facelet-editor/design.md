# Design

## Context

動機見 proposal.md 的 Why，需求見 `specs/facelet-editor/spec.md` 與 `specs/desktop-ui/spec.md`。

現況：

- 準備頁的 facelet 輸入是 `QPlainTextEdit`（`prepare.facelet_edit`），`MainWindow._parse_facelets()` 做即時檢查與預覽，`solve()` 用 `api.parse_state()` 把任意符號換成 URFDLB。
- `CubeModel(facelets)` 建構時會呼叫 `normalize_colors()`，要求 54 格、6 色各 9 格，所以無法表示「有格子沒填」的狀態。
- `CubeView` 依 `face_rgba(scheme)`（面代號 → RGBA）上色。
- 顏色配置 `ColorScheme.faces` 是「面 → 顏色」，`COLOR_NAMES` 是顏色的中文名稱。
- 主視窗沒有「編輯」選單；選單順序是檔案、方塊、播放、檢視、說明（`resizable-panes` 會在「檢視」加「顯示左欄」）。

## Goals / Non-Goals

**Goals**

- 編輯邏輯（狀態、檢查、復原堆疊）是不依賴 widget 的純 Python，方便測試。
- 拖曳上色流暢：整張展開圖是一個自己畫的 widget，不是 54 個按鈕。
- 合法性檢查只透過 `api`，不違反架構規則。

**Non-Goals**

- 不在 3D 上點選上色；不做相機辨識。

## Decisions

### 1. 狀態與檢查：`EditorState`（純 Python）

- `gui/facelet_editor.py` 的 `EditorState` 存 54 個字元：面代號 `URFDLB` 或 `.`（未填），中心格固定。
- 方法：`set(i, face)`、`clear(i)`（中心格忽略）、`counts()`、`missing()`、`facelets()`（填滿時回傳字串，否則 None）、`check()`。
- `check()` 回傳 `Check(kind, message)`，`kind` 為 `incomplete`（提示）、`over`（錯誤：哪個顏色超過 9 格）、`invalid`（錯誤：`api.parse_state()` 丟出的 `CubeSolverError` 訊息）、`ok`。顏色名稱由呼叫端傳入的「面 → 顏色名稱」對照產生，所以會跟著顏色配置變。
- 復原堆疊：存「修改前的 54 字元快照」。一次點擊、一次拖曳（按下到放開）、清除全部、重設、載入、貼上各是一步。比 `QUndoStack` 簡單，而且不依賴 Qt。

### 2. 展開圖：自己畫的 `NetView`

- 一個 widget 用 `QPainter` 畫 54 格，格子大小依可用寬度計算（介於 18～34px），格與格之間留 3px 間距、面與面之間多留一點，不畫外框。
- 未填的格子畫成控制項底色；中心格畫上一個小圓點，表示固定不能改，滑過時游標為禁止符號。
- 滑鼠：左鍵按下記快照並填色，移動時把經過的格子都填色，放開時把快照推進復原堆疊（拖曳算一步）；右鍵清除。命中判斷用預先算好的 54 個矩形。
- 為什麼不用 54 個 `QPushButton`：按鈕在拖曳時收不到滑鼠移動事件（被按下的那顆會抓住滑鼠），要自己做命中判斷才能連續上色。

### 3. 色票

- 6 個可勾選的 `QToolButton`（`role="swatch"`，互斥），圖示是該顏色的圓角方塊，文字是「白 7/9」。依 U R F D L B 的順序，顏色取自目前顏色配置。
- 數字鍵 1～6 用 `QShortcut`（context 為 `Qt.WidgetWithChildrenShortcut`），只在焦點位於編輯器時有效，不會影響打亂欄位打字。

### 4. 3D 預覽支援未填的格子

- `CubeModel.partial(text)`：不經過 `normalize_colors()`，直接建立含 `.` 的狀態；`apply`、`facelets` 都能照常運作。
- `CubeView` 上色時找不到面代號（`.`）就用 `UNFILLED` 灰色。
- `MainWindow` 收到編輯器的 `changed` signal 就更新預覽；起始狀態改變時沿用「清除過期的解法」的規則。

### 5. 求解與「編輯」選單

- `solve()` 在顏色編輯模式下先看 `check()`：不是 `ok` 就顯示該訊息（錯誤樣式）並停止，不送出求解。合法時用 `EditorState.facelets()`（本來就是 URFDLB，不必再轉）。
- 「編輯」選單：
  - 復原／重做：`QKeySequence.StandardKey.Undo`／`Redo`（macOS 為 ⌘Z／⇧⌘Z）。焦點在文字欄位時，文字欄位會在 ShortcutOverride 時把這兩個鍵留給自己，所以打亂欄位的復原照常是文字的復原。只有在顏色編輯且堆疊非空時啟用。
  - 複製 facelet：只在 `check().kind == "ok"` 時啟用；不設快捷鍵，避免和文字的 ⌘C 衝突。
  - 貼上 facelet：讀剪貼簿，用 `api.parse_state()` 驗證並換成 URFDLB；成功就切到顏色編輯並填入（算一步，可復原），失敗就在編輯器的檢查訊息處說明原因。
- 「方塊 → 重設為復原」：清空打亂欄位，顏色編輯設為復原狀態。

### 6. 依顏色配置顯示

- `FaceletEditor.set_scheme(scheme)`：更新面 → RGB、面 → 顏色名稱，重畫展開圖與色票。主視窗在載入與切換配置時呼叫，編輯中的狀態不變。

### 7. 測試的改寫（需求修改所致）

下列既有測試直接操作已移除的 `facelet_edit`，依新需求改寫成等價測試（驗證同一件事，只是改用編輯器的介面）：

| 原測試 | 改寫後 |
| --- | --- |
| `test_invalid_facelets_error`（54 個 U 求解 → 錯誤含「中心」） | 貼上 54 個 U → 檢查訊息含「中心」、編輯器不變 |
| `test_facelet_input_starts_from_state`（facelet 求解，播放起點為該狀態、播完復原） | 用 `facelet_editor.load(text)` 填入同一個隨機狀態後求解，驗證相同 |
| `test_facelets_not_translated`（切換記號不影響 facelet） | 編輯器填入狀態後切換記號，編輯器狀態不變 |
| `test_facelet_live_preview`（未滿 54 字只提示、合法即預覽） | 編輯器填 50 格 → 提示還差 4 格；填滿合法狀態 → 3D 為該狀態 |
| `test_menu_bar`（選單清單） | 加上「編輯」及其項目，其他內容不變 |
| `test_toggle_left_panel_action`（用位置 `actions()[3]` 取「檢視」） | 改成依標題取「檢視」選單，其他斷言不變 |

## Risks / Trade-offs

- [左欄很窄時展開圖太小] → 格子大小依寬度計算，最小 18px；左欄最小寬度 300px 時約 22px，仍可點。
- [⌘Z 在文字欄位與編輯器之間衝突] → 依賴 Qt 的 ShortcutOverride，並用測試鎖住「打亂欄位裡 ⌘Z 是文字的復原」。
- [`CubeModel.partial` 讓不合法的狀態流進播放器] → 只用在預覽；求解前一定經過 `check()`，播放器的起點只來自合法狀態。

## Migration Plan

- 沒有資料或設定變更。回復只要退回這個 commit。
- archive 順序：先 archive `resizable-panes`（它修改了「選單列」），再 archive 本 change。

## Open Questions

（無）
