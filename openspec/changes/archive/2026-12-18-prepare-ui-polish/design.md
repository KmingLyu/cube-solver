# Design

## Context

- `PreparePage._fit_current_page()` 讓頁面堆疊（`QStackedWidget`）只取目前那一頁的高度：先把沒顯示的頁設為 `Ignored`，再對每一頁與堆疊呼叫 `adjustSize()`，最後由 `_cap_height()` 以 `layout.totalHeightForWidth(self.width())` 設定堆疊的高度上限。訊息行顯示、隱藏或改變大小時，事件過濾器會重新呼叫這個流程。
- 離線（offscreen）重現結果：`adjustSize()` 把頁面縮成建議寬度（打亂欄位約 256px）。堆疊本身的大小沒變，`QStackedLayout` 不會重新排版，頁面就一直停在窄的寬度。這時高度上限是用左欄實際寬度算的，比窄頁面實際需要的高度小，換行的展開預覽就被擠到和打亂欄位重疊。窄化與重疊是同一個原因。
- 既有測試 `test_input_spacing_stable_after_messages`、`test_prepare_page_fits_current_input` 只比較高度與間距，沒有檢查寬度，所以沒抓到這個問題。
- 展開預覽目前用 `muted` 角色（`text_muted`），錯誤訊息用 `error` 角色且沒有設定文字互動旗標。
- 播放列的速度滑桿固定 120px，步數標籤沒有最小寬度；右欄最小寬度是 `RIGHT_MIN_WIDTH = 360`，扣掉邊距後放不下整條播放列，版面只好壓縮步數標籤。

## Goals / Non-Goals

**Goals:**
- 保留「堆疊只取目前這一頁高度」與「依實際寬度限制高度」這兩個既有行為，只換掉造成窄化的做法。
- 修正後由測試直接檢查寬度與重疊，避免再發生。

**Non-Goals:**
- 不重寫準備頁的版面結構（不改用 `QStackedLayout` 以外的切換方式）。
- 不調整主題色票本身，只改展開預覽使用的角色。

## Decisions

### 1. 不再呼叫 `adjustSize()`，改為讓版面失效後重新計算

`_fit_current_page()` 只設定各頁的 size policy 並呼叫 `updateGeometry()`，不再對頁面與堆疊呼叫 `adjustSize()`。`_cap_height()` 在呼叫 `totalHeightForWidth()` 之前先 `invalidate()` 目前頁面的版面，避免用到剛隱藏或剛顯示的訊息行的舊大小提示。

- 已用離線腳本驗證：寬度 540 與 1000 下，打亂欄位都維持全寬；依序輸入 `R U`、`(R U)2`、`R Q`、`(R U`、長打亂、`R Q`、`R U`，「隨機打亂」到「下一步」的間距都是 66px。只拿掉 `adjustSize()` 而不加 `invalidate()` 時，從展開預覽換成錯誤訊息後，間距會變成 89～104px。
- 考慮過的替代做法：在事件過濾器裡用 `QTimer.singleShot(0, …)` 延後重算。這是非同步做法，測試要多等一輪事件迴圈，而且不能單獨解決舊大小提示的問題，所以不採用。

### 2. 訊息行的文字互動

錯誤訊息與展開預覽都設為 `TextSelectableByMouse | TextSelectableByKeyboard`，焦點政策明確設為 `ClickFocus`。預設行為會變成 `StrongFocus`，Tab 鍵就會在兩行訊息之間跳來跳去，所以不採用。右鍵選單使用 `QLabel` 內建的「複製／全選」。

### 3. 展開預覽改用 `caption` 角色

`caption` 角色使用 `text_secondary`，和規格「以次要文字顯示」一致。對比：深色 7.12（canvas）／6.46（sidebar），淺色 6.63／6.04。字級與 `muted` 相同，版面高度不變。

### 4. 播放列與右欄最小寬度

- 步數標籤的最小寬度設為字型量測「999 / 999」的寬度。
- 速度滑桿從固定 120px 改成最小 64px、最大 120px，空間不夠時由滑桿先縮短。
- 右欄最小寬度取 `RIGHT_MIN_WIDTH` 和「播放列最小寬度＋右欄左右邊距」兩者的較大值，在建立版面時計算，避免日後調整播放列又出現截斷。
- 考慮過的替代做法：空間不夠時把速度控制換到第二行。這種做法要處理兩種版面，比較複雜，目前的寬度範圍內用不到，所以不採用。

## Risks / Trade-offs

- [訊息行取得焦點時，視窗層級的快捷鍵（←、→、Home、End、Space）可能被觸發] → 這些快捷鍵只作用在求解頁的播放，準備頁沒有作用對象。實作時加一個測試，確認訊息行有焦點時按 ← 不會改變任何狀態。
- [右欄最小寬度變大，視窗可以縮到的最小寬度跟著變大] → 實作時量測實際數值並記在 tasks。預估增加幅度在 60px 以內；如果超過 100px，回頭和使用者確認。
- [`invalidate()` 每次訊息變化都會重算版面] → 只發生在打字時、只算一頁，成本可以忽略。
