# Design

## Context

動機見 proposal.md 的 Why，需求見 `specs/desktop-ui/spec.md`。

現況（`ui-redesign` 之後）：

- `MainWindow` 用一個水平 `QSplitter` 分成左欄與右欄（3D ＋ 播放控制），`setHandleWidth(1)`、QSS 把 handle 設成透明，`setChildrenCollapsible(False)`；左欄最小寬度 340。
- 關閉時把 `splitter.saveState()` 存進 `UiSettings.splitter`，開啟時還原。
- 求解頁左欄 = `SolveBar`（解法、策略、限定轉法的表單 ＋ 開始求解）＋ `SolutionPanel`（結果，內含 `QScrollArea`）。
- 主題的 QSS 沒有捲軸樣式，所以 Fusion 畫出預設的捲軸（含箭頭按鈕）。

## Goals / Non-Goals

**Goals**

- 分隔線「看不到但好抓」：符合「少用線條」的原則，又有清楚的互動回饋。
- 收起左欄與摺疊設定都可逆、會記住。
- 既有測試不修改就能通過（`test_menu_bar` 只檢查「檢視」選單的前兩項與是否包含某些項目，新增一項不影響）。

**Non-Goals**

- 不做通用的停駐面板（dock）系統；只有這一條分隔線與一個可摺疊的區塊。

## Decisions

### 1. 自訂分隔線：`PaneSplitter` ＋ `PaneHandle`

- `PaneSplitter(QSplitter)` 覆寫 `createHandle()` 回傳 `PaneHandle(QSplitterHandle)`；`setHandleWidth(8)` 讓可抓範圍夠寬。
- `PaneHandle` 自己畫：平常什麼都不畫（背景透明），`enterEvent`／`leaveEvent` 與按下拖曳期間設 `highlighted = True`，`paintEvent` 在中央畫 2px 的強調色線（顏色取 `theme.current().accent`）。游標用 `Qt.SplitHCursor`。
- `mouseDoubleClickEvent` 發出 `PaneSplitter.handleDoubleClicked`，由主視窗把左欄設回預設寬度（`DEFAULT_LEFT_WIDTH = 440`）。
- 不用 QSS 的 `QSplitter::handle:hover`：它只能把整個 8px 填色，變成一條粗帶；自己畫才能維持細線。
- 提供 `PaneSplitter.drag_handle(position)`（包裝受保護的 `moveSplitter`），讓測試與「雙擊回預設」都不必模擬像素級的滑鼠拖曳；另外仍有一個用真實滑鼠事件拖曳的測試，確認一般使用者的操作有效。

### 2. 收起左欄

- `setCollapsible(0, True)`、`setCollapsible(1, False)`：左欄可收、3D 不可收。Qt 內建行為是拖到小於最小寬度的一半就收起，正好對應「拖到最左邊」。左欄最小寬度改為 300。
- `toggle_left_panel()`：左欄寬度 > 0 時記下目前寬度（`_left_width`）並 `setSizes([0, 全寬])`；否則設回 `_left_width`（沒有時用預設）。
- 「檢視 → 顯示左欄」是可勾選的 action，快捷鍵 `Ctrl+\`（macOS 自動對應 ⌘\）。`splitterMoved` 時依左欄寬度同步勾選狀態（拖到最左邊收起時也會取消勾選）。
- `set_page()` 開頭：左欄收起就先顯示，因為選頁面就是要看那一頁的操作。
- 記住：不再用 `saveState()`。它在視窗顯示前還原時，Qt 會依當時的總寬度按比例重新分配，寬度不精確。改存 `UiSettings.left_width`（收起前的寬度）與 `left_collapsed`，第一次 `showEvent` 時 splitter 已有實際寬度，再用 `setSizes([寬度, 其餘])` 精確套用。從沒顯示過的視窗關閉時不覆寫這兩個值。

### 3. 摺疊求解設定

- `SolveBar` 上方加一列：區塊標題「求解設定」＋ 右側文字按鈕「收起」／「展開」（`role="ghost"`）。
- 表單（三列）放在一個 container；摺疊時隱藏它，顯示 `summary_button`（`role="ghost"`、文字靠左的扁平按鈕，點了就展開），文字為「解法・策略・限定轉法」，例如「CFOP・IDA*・不限定」。策略只取選項文字「（」之前的部分。
- 解法、策略選單與 `restrictionChanged` 變動時更新摘要。
- 「開始求解」在 container 之外，所以永遠顯示。
- `collapsedChanged(bool)` signal → `UiSettings.solve_settings_collapsed`；開啟時還原。

### 4. 捲軸樣式

在 `theme.stylesheet()` 加上：

```css
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: <control_hover>; border-radius: 3px; min-height: 32px; margin: 2px; }
QScrollBar::handle:vertical:hover { background: <text_muted>; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
```

水平捲軸對稱處理。

## Risks / Trade-offs

- [offscreen 測試中滑鼠事件與 hover 不一定和真的視窗一樣] → hover 用直接送 `QEnterEvent`／`QEvent.Leave` 測 `highlighted` 與重繪；真正的觀感用截圖與手動驗收。
- [視窗顯示前 splitter 沒有實際寬度，`setSizes` 會被按比例縮放] → 延到第一次 `showEvent` 才套用；測試鎖住「重新開啟後寬度相同」「重新開啟後仍收起」。
- [摺疊後使用者忘了目前的設定] → 摘要一律顯示三項設定，點一下就展開。

## Migration Plan

- `settings.ini` 新增 `left_width`、`left_collapsed`、`solve_settings_collapsed` 三個 key，不再寫入 `splitter`（舊檔裡的值會被忽略）；沒有時用預設（展開、寬度 440），舊設定照常讀取。

## Open Questions

（無）
