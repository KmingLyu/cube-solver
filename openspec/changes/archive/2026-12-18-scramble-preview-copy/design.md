# Design

## Context

- 展開預覽目前是 `PreparePage.scramble_expansion` 這一個 `QLabel`，由 `MainWindow._show_expansion()` 設定成「展開（N 步）：…」並控制顯示、隱藏。準備頁的事件過濾器監看它的 Show／Hide／Resize，重新計算輸入區高度（prepare-ui-polish 的修正）。
- 測試透過 `window.scramble_expansion` 取得文字、可見性與 `role` 屬性。

## Goals / Non-Goals

**Goals:**
- 標題與轉法分成兩個元件，複製時只拿到轉法。
- 版面高度貼合的機制照常運作（換行、顯示、隱藏都不殘留空白）。

**Non-Goals:**
- 不改展開的內容、截斷規則與步數算法。

## Decisions

### 1. `scramble_expansion` 改成容器

`scramble_expansion` 改成一個 `QWidget`，裡面是垂直排列的兩個標籤：
- `scramble_expansion_title`：`caption` 角色，顯示「展開（N 步）」，不可選取。
- `scramble_expansion_moves`：`caption` 角色、會換行，滑鼠與鍵盤都可以選取，`ClickFocus`。

`MainWindow` 照舊只對容器呼叫 `show()` 和 `hide()`，所以「有錯誤時只顯示錯誤」的邏輯不用改。事件過濾器改為監看容器，加上會換行的轉法標籤：換行時是轉法標籤在改變大小，容器的 Resize 事件不一定會先發生。

- 兩行之間的間距用 `SPACE_XS`，讓兩行看起來是同一組（親密性），和下方的「隨機打亂」明顯分開。
- 考慮過的替代做法：保留單一標籤，用 rich text 把前綴設成不可選取。`QLabel` 做不到部分文字不可選取，所以不採用。

### 2. 點一下全選：在 `widgets.py` 新增 `SelectAllLabel`

`SelectAllLabel(QLabel)` 在 `mouseReleaseEvent` 先交給 `QLabel` 處理；如果放開時沒有選取任何文字，代表這是單純的點擊（不是拖曳），就呼叫 `setSelection(0, len(text))` 全選。拖曳選取一段時已經有選取，不會被改成全選。

- 放在 `widgets.py`，因為這是通用元件，和準備頁無關，日後其他地方也能用。
- 考慮過的替代做法：在 `mousePressEvent` 就全選。這樣會破壞拖曳選取，不採用。

## Risks / Trade-offs

- [雙擊在 `QLabel` 中是選取一個字；釋放時已有選取，不會變成全選] → 符合一般文字元件的習慣，可以接受。
- [截斷時複製到的轉法包含「…」，而且不完整] → 已列為不在範圍內；如果需要，之後另開 change 處理「複製完整展開」。
