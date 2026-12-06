# Design

## Context

動機見 proposal.md 的 Why，需求見 `specs/desktop-ui/spec.md`。

現況：

- `gui/main_window.py`（732 行）一個類別包辦版面、狀態與邏輯：三欄 `QHBoxLayout`（設定／3D／解法），三個 `QGroupBox`，解法用 `QListWidget` 一段一個項目。
- 3D view 由外部注入（正式為 `CubeView`，是 pyqtgraph 的 `GLViewWidget`，也就是 `QOpenGLWidget`；測試為不需要 OpenGL 的 `FakeView`）。
- `tests/test_gui_window.py` 有 41 個測試，直接存取 `window.notation_combo`、`color_combo`、`display_buttons`、`input_tabs`、`scramble_edit`、`facelet_edit`、`solve_button`、`timeline_buttons`、`speed_slider`、`reset_view_button`、`stage_texts()`、`summary_label` 等屬性。AGENTS.md 規定不得修改已通過的測試，所以新版面要保留這些屬性與行為。
- PySide6 6.12（有 `QStyleHints.colorScheme()` 與 `colorSchemeChanged`，也有 QtSvg）。

## Goals / Non-Goals

**Goals**

- 版面、元件樣式與主題分開：版面在各頁的 widget，樣式全部在 `theme.py`。
- 狀態與邏輯仍集中在 `MainWindow`，各頁只負責顯示並發出 signal，讓測試可以繼續只透過 `window.*` 驗證。
- 既有 41 個 GUI 測試不修改就能通過。

**Non-Goals**

- 不做通用的元件庫；只做這個 App 需要的幾個元件（分段按鈕、步驟小方塊、流式排版）。
- 不改 `CubeView` 的繪圖方式，只讓它的背景跟著主題。

## Decisions

### 1. 版面：頂部只有導覽；左欄依操作順序；3D 固定在右邊

```text
┌ 頂部列（只有導覽）──────────────────────────────────────────┐
│ ① 準備方塊 › ② 求解                                          │
├ 左欄（stacked，依操作順序由上到下）┬ 右欄 ─────────────────────┤
│ 準備頁：輸入方式 → 輸入 → 下一步     │ 3D view（固定）       [⟲] │
│ 求解頁：解法／策略／限定 → 開始求解   │ ─ 下方（stacked）──────── │
│         → 結果（總步數、各段）       │ 準備頁：空白（高度相同）   │
│                                    │ 求解頁：時間軸＋播放控制   │
└────────────────────────────────────┴──────────────────────────┘
```

- 頂部列只放步驟導覽（`StepTabs`）。頁面專屬的控制放在它控制的內容旁邊（親密性），左欄由上到下就是操作順序，視線不必在畫面兩端來回跳。
- 只作用於 3D 的控制（播放、時間軸、重設視角）放在 3D 旁邊。準備頁的 3D 下方是同高度的空白，讓 3D 在兩頁的大小和位置完全一樣。
- 一個頁面 = 兩個 stacked widget（左欄、3D 下方）同時切到同一個 index，由 `MainWindow.set_page()` 統一切換。
- 左右用 `QSplitter`，handle 設成看不見的寬度（拖得動、但不畫線），比例存進設定。

**為什麼這樣分層（使用者回饋後的修正）**：第一版把導覽和頁面的選項都做成分段按鈕、一起放在頂部列，違反了幾個原則——
對比（不同層級長得一樣）、共同區域（頂部列裡的東西會被看成全域）、親密性（輸入方式的開關離輸入框大半個螢幕），
閱讀順序也要左右來回跳。改成導覽用另一種樣式並獨占頂部列，頁面操作集中在左欄。

**為什麼**：兩頁都要顯示 3D 方塊。替代方案一是每頁各放一個 view → 兩個 OpenGL context，狀態要同步，記憶體加倍；替代方案二是切頁時把 view 移到另一頁 → `QOpenGLWidget` 換 parent 會重建 GL context，pyqtgraph 的物件要重新初始化，容易出錯。3D 固定不動也符合「對齊」與「重複」：主角永遠在同一個位置。

### 2. 模組拆分

| 檔案 | 內容 |
| --- | --- |
| `gui/main_window.py` | 外殼：頂部列、splitter、選單與 QAction、頁面切換；求解、播放、記號、配色的狀態與邏輯（沿用現有方法） |
| `gui/prepare_page.py` | 準備頁左欄：輸入方式、打亂欄位、隨機打亂、facelet 欄位、輸入錯誤說明、下一步 |
| `gui/solve_bar.py` | 求解頁左欄上方的設定表單：解法、策略、限定轉法彈出面板、開始求解 |
| `gui/solution_panel.py` | 解法面板：總步數、摘要、最短說明、各段步驟小方塊、複製解法 |
| `gui/playback_bar.py` | 時間軸、播放鍵、步數、速度 |
| `gui/preferences.py` | 偏好設定視窗 |
| `gui/theme.py` | 設計 token（間距、字級、顏色、圓角）、QPalette、QSS、對比度計算 |
| `gui/widgets.py` | 共用小元件：步驟導覽（`StepTabs`）、分段按鈕、流式排版（`FlowLayout`）、標籤 |
| `gui/icons.py` ＋ `gui/assets/icons/*.svg` | 依目前主題著色的圖示 |
| `gui/stage_text.py` | 純函式：解法 → 每段的顯示文字與步驟項目（含自訂代號涵蓋的範圍），不依賴 widget，方便測試 |

`MainWindow` 建立子元件後，把測試用到的控制項設成同名屬性（例如 `self.notation_combo = self.preferences.notation_combo`、`self.solve_button = self.solve_bar.solve_button`），這樣既有測試不必改。

### 3. 主題：Fusion style ＋ token ＋ 單一 QSS

- `app.py` 設定 `QApplication.setStyle("Fusion")`，再由 `theme.apply(app, scheme)` 設定 `QPalette` 與 QSS。
- `theme.py` 用 frozen dataclass `Tokens` 定義淺色與深色兩組值：
  - 間距：4／8／16／24／32（組內 8、組間 24、大區塊 32）
  - 字級：說明 11、內文 13、區塊標題 13（粗一級、淡色）、總步數 28
  - 顏色：畫布、側欄底色、文字、次要文字、提示文字、強調色、錯誤、警告、控制項底色
  - 圓角：控制項 6、卡片 10
- QSS 由 token 產生，所有元件只靠 objectName 或 dynamic property 套樣式，例如主要按鈕設 `role="primary"`、文字按鈕設 `role="ghost"`、區塊標題設 `role="section"`。各模組不寫任何顏色或像素值，這是「重複」原則在程式上的保證。
- 監聽 `QGuiApplication.styleHints().colorSchemeChanged`，系統切換時重新呼叫 `theme.apply`，圖示一起重新著色。
- `CubeView` 在 `changeEvent(PaletteChange)` 裡依 palette 換背景色，不改 `CubeViewLike` 介面（`FakeView` 不受影響）。
- `theme.contrast_ratio(fg, bg)` 用 WCAG 的相對亮度公式，測試檢查兩組主題的文字對比度。

**為什麼用 Fusion，不用原生 macOS style**：原生 style 會忽略大部分 QSS（按鈕圓角、底色、分段按鈕），而且 Mac 和 Windows 看起來不一樣；Fusion 可以完整套用 QSS，兩個平台一致。代價是在 Mac 上沒那麼「原生」，用系統字型、圓角和柔和的底色來彌補。

**分組不用框線**：側欄用比畫布深一階的底色；區塊之間用 24px 間距加上區塊標題；輸入框用淡底色、沒有外框，取得焦點時才出現強調色外圈；splitter handle 不畫線。

### 4. 步驟導覽、分段按鈕與輸入切換

- `StepTabs`（頁面導覽）：一排可勾選的 `QToolButton`（`role="steptab"`），文字前有編號圓點圖示（目前頁為強調色實心），目前頁的下方有強調色底線，分頁之間放一個淡色的「›」表示先後。樣式刻意與分段按鈕不同：導覽是「去哪一頁」，分段按鈕是「這一頁的選項」。
- `SegmentedControl` 與 `StepTabs` 共用同一個互斥按鈕的基底類別（`currentIndex`、`setCurrentIndex`、`currentChanged`）。

- `SegmentedControl`：一排可勾選的 `QToolButton`，放在 exclusive `QButtonGroup` 裡，外層是淡色軌道，選中的那段是白底（深色模式為較亮的灰）。
- `input_tabs` 改成 `QStackedWidget`（仍有 `setCurrentIndex`／`currentIndex`），與分段按鈕雙向同步（`currentChanged` ↔ `idToggled`）。既有測試呼叫 `window.input_tabs.setCurrentIndex(1)` 照常可用。

### 5. 選單與快捷鍵

- 每個指令一個 `QAction`，建立一次，選單和按鈕共用同一個 slot。
- macOS：偏好設定、結束、關於分別設 `PreferencesRole`、`QuitRole`、`AboutRole`，Qt 會自動移到 App 選單。
- 快捷鍵用 `QKeySequence.StandardKey.Preferences` 等標準鍵，`Ctrl` 在 Mac 上會自動對應到 ⌘。
- 空白鍵、方向鍵、Home、End 也掛在 QAction 上（`Qt.WindowShortcut`）。焦點在 `QLineEdit`／`QPlainTextEdit` 時，這些元件會在 `ShortcutOverride` 事件裡把按鍵留給自己，所以不會觸發播放；用測試確認這個行為，必要時再加 event filter。
- 「播放」選單的項目跟播放鍵同時啟用／停用（沿用 `_update_playback_enabled`）。

### 6. 即時預覽與清除過期的解法

- 打亂欄位 `textChanged` → `notation.standard.tokenize` ＋ `mapping.expand`（目前記號）→ `CubeModel().apply_all(tokens)`；facelet 欄位 → `api.parse_state(text)` 驗證，合法才用 `CubeModel(text)` 顯示。只用到 `api` 與 `notation`，符合架構規則。
- 計算很快（幾十步內），不加 debounce，測試也能同步驗證。
- 不合法時保留上一個合法的預覽，錯誤寫在輸入欄位下方的提示（`role="error"` 的小字），代號錯誤沿用 `_format_error` 帶出 token。
- 記住目前解法的起點 facelets（`Player` 的起始狀態）。預覽狀態跟它不同 → `_clear_solution()`；相同（例如切換記號只改了文字）→ 保留。
- 沒有解法時 3D 顯示預覽；有解法時顯示播放器的狀態（沿用現行）。

### 7. 解法面板與步驟跳轉

- `stage_text.build(solution, notes, mode)` 回傳每段的 `StageView(name, length, rows)`，`rows` 是一或兩列 `StepItem(label, start, count)`：
  - 標準記號：每個 token 一項，`count = 1`。
  - 自訂代號：`mapping.collapse` 後，每個代號的 `count = len(mapping.expand([代號], notes))`，代表它涵蓋幾步標準轉動。
  - 兩者並列：自訂一列加標準一列；兩列相同時只留一列（與現行規則一致）。
- `stage_texts()` 改由這個純函式產生，輸出格式與現在相同（第一行「段名（N 步）」，其後每列轉法以空白連接），既有測試不變。
- 面板用 `QScrollArea` ＋ 每段一個區塊（段名粗體、右側淡色步數、`FlowLayout` 排步驟小方塊）。小方塊是 flat、可勾選的 `QToolButton`，選中時用強調色實心底。
- 標示規則：播放位置 `index` 是「下一個要執行的轉動」；`start <= index < start + count` 的項目被標示，播到結尾時都不標示。
- `Player` 新增公開的 `seek(index)`（現有的 `_seek` 改名公開並加 docstring），點小方塊時呼叫並暫停；`test_gui_player.py` 加測試。
- 總步數用 `total_label`（28px）；`summary_label` 維持原本的句子「CFOP：共 N 步（HTM…），耗時…」改成次要文字的小字，既有測試 `startswith("CFOP：共")` 不受影響。
- 複製解法：`QGuiApplication.clipboard().setText()`，每段一行「段名：轉法」。

### 8. 背景求解的秒數

- 開始求解時啟動 `QElapsedTimer` 和每秒觸發的 `QTimer`，更新 `message_label` 為「求解中… N 秒」；結束時停止。
- 測試用 monkeypatch 讓 `SolveRequest.run` 睡 1.5 秒，等到訊息出現「1 秒」。

### 9. 偏好設定視窗

- 非模態 `QDialog`，在 `MainWindow` 初始化時建立一次（不顯示），由選單打開；關掉只是隱藏。
- 內容：顏色配置下拉、轉動記號下拉、解法顯示方式（三個選項的分段按鈕；`display_buttons` 仍是 `QButtonGroup`，保留 `property("mode")`）。
- 錯誤訊息（`color_message`、`notation_message`）放在對應設定的下方。
- 「檢視 → 解法顯示方式」是三個互斥的勾選 action，和 `display_buttons` 雙向同步。

### 10. 視窗大小

- `UiSettings` 新增 `geometry`（`QByteArray`）與 `splitter`（`QByteArray`），關閉時保存，啟動時 `restoreGeometry`；失敗或沒有值時 `resize(1280, 760)`。

### 11. 圖示

- 自己畫的簡單 SVG（播放、暫停、上一步、下一步、到開頭、到結尾、重設視角、複製），筆畫用 `currentColor`。
- `icons.icon(name, color)` 讀檔、把 `currentColor` 換成主題色、用 `QSvgRenderer` 畫成 1×／2× pixmap 組成 `QIcon`；主題切換時重新產生。
- 圖示按鈕都設 `toolTip` 與 `accessibleName`（例如「播放」），測試也可以用它找按鈕。

## Risks / Trade-offs

- [Fusion 在 Mac 上不如原生] → 用系統字型、柔和底色與圓角；手動驗收時在 Mac 與 Windows 各看一次。
- [QSS 越寫越大、難以維護] → QSS 只由 `theme.py` 從 token 產生，元件只設 property；新增樣式時先找現有的 role。
- [快捷鍵與文字欄位衝突] → 依賴 Qt 的 ShortcutOverride，並用測試鎖住；有問題時改用 event filter 只在非文字焦點時處理。
- [保留舊屬性名讓 `MainWindow` 看起來有很多別名] → 在類別 docstring 說明這些屬性是對外（測試）介面，集中在 `_expose_widgets()` 一處設定。
- [即時預覽在 facelet 欄位打到一半時一直報錯] → 字數未滿 54 時只顯示「還差 N 個字元」的提示，不當成錯誤顏色。
- [OpenGL view 在 offscreen 測試中無法建立] → 沿用 `FakeView`；`CubeView` 的背景跟隨主題用手動驗收，加上換背景的純函式測試。

## Migration Plan

- 使用者設定檔 `settings.ini` 只新增 `geometry`、`splitter` 兩個 key，舊設定照常讀取，不需轉換。
- 沒有資料或 API 變更；回復只要退回這個 commit。
- archive 順序：先 archive `sticker-mask-targets`（它修改了「求解設定」），再 archive 本 change。

## Open Questions

- 「說明 → 關於」顯示的內容（目前打算：App 名稱、版本、一行說明），可以在實作時決定，不影響規格。
