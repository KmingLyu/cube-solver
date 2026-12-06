# Proposal

## Why

目前的主視窗把所有東西擠在三欄裡：很少改的設定（顏色配置、轉動記號、解法顯示）跟常用的「打亂 → 求解 → 看結果」混在一起，到處都是 `QGroupBox` 外框和灰字說明；「求解」按鈕和時間軸長得一樣，看不出哪個是主要動作；3D 方塊只佔一小塊，解法區大半空白。使用者覺得難看又不好用，希望改成符合一般桌面程式習慣、也符合設計四大原則（對比、重複、對齊、親密性）的介面。

## What Changes

- 新增**選單列**（檔案、編輯、方塊、播放、檢視、說明），所有指令都能從選單和快捷鍵執行；macOS 上自動放到系統選單列。
- 新增**偏好設定視窗**（⌘, ／ Ctrl+,）：顏色配置、轉動記號、解法顯示方式從主畫面移到這裡，改了立即生效。
- 主畫面分成兩頁，用頂部的分段按鈕自由切換：
  - **準備方塊**：打亂序列或 facelet 字串二選一（facelet 編輯器留給下一個 change），3D 方塊即時預覽輸入的狀態，主要按鈕「下一步：求解」。
  - **求解**：頂部一列放解法、策略、限定轉法（收在彈出面板）和唯一的主要按鈕「開始求解」；下方左邊是解法面板，右邊是 3D 方塊和播放控制。
- 3D 方塊固定在畫面右側，兩頁共用同一個 view，切頁時不移動。
- 解法面板改版：總步數大字顯示；各段的每一步做成可點的小方塊，播放到哪一步就標示哪一步，點一下跳到那一步；新增「複製解法」。
- 求解中顯示已經過的秒數。
- 輸入改變、使起始狀態不同時，清除已求出的解法（播放起點已經對不上）。
- 新增 `gui/theme.py`：間距、字級、顏色（淺色／深色兩組）、按鈕樣式集中定義；介面跟隨系統淺色／深色模式；改用 Fusion style 讓 Mac 與 Windows 外觀一致。
- 視覺規則：主視窗不使用 `QGroupBox` 外框與分隔線，改用留白、底色深淺與字級分組；每頁只有一顆主要按鈕。
- 記住視窗大小與位置。
- 播放鍵改用 SVG 圖示（放在 `gui/assets/icons/`，依淺色／深色著色），不新增套件。

## 不在範圍內

- 可以用滑鼠上色的 facelet 編輯器，以及「複製／貼上 facelet」選單項目（下一個 change `facelet-editor`）。這個 change 保留現有的 facelet 字串輸入。
- 求解中取消：目前背景求解無法中斷，要做必須改搜尋迴圈，牽動核心。記到 `docs/architecture.md` 第 4 節待辦。
- 「不完整求解」（有格子沒上色也能求解）。
- 自訂 toolbar、多視窗、多語系。
- 演算法、`api.solve()` 介面與表的任何改動。

## Capabilities

### New Capabilities

（無）

### Modified Capabilities

- `desktop-ui`：輸入方式、隨機打亂、求解設定、背景求解、解法列表、轉動記號設定、解法顯示方式、顏色配置選單、重設視角的位置與呈現改變；新增選單列與快捷鍵、偏好設定視窗、頁面切換、即時預覽、點選步驟跳轉、複製解法、外觀跟隨系統、視覺一致性、記住視窗大小等需求。

## Impact

- **程式**：`src/cube_solver/gui/` 大幅改寫——`main_window.py` 拆成主視窗、準備頁、求解頁、解法面板；新增 `preferences.py`、`theme.py`、`assets/icons/*.svg`；`player.py` 新增跳到任一步的公開方法；`settings.py` 新增視窗大小；`app.py` 套用 Fusion style 與主題。
- **核心**：不改。介面只用既有的 `api`、`notation`（即時預覽用 `mapping.expand`、`standard.tokenize`）。
- **測試**：`tests/test_gui_window.py` 既有測試盡量不動——移到偏好設定視窗的控制項，主視窗保留同名屬性指向它們（`color_combo`、`notation_combo`、`display_buttons` 等）。新增選單、偏好設定、頁面切換、即時預覽、步驟跳轉、主題與視覺規則的測試。
- **套件**：不新增（QtSvg 已包含在 `pyside6-essentials`）。
- **相依的 change**：`sticker-mask-targets` 已實作並 commit，但還沒 archive；它也修改了 `desktop-ui` 的「求解設定」。本 change 的差異規格以它的版本為基準，所以**必須先 archive `sticker-mask-targets`，再 archive 本 change**。
- **文件**：`README.md` 的「使用方式」改寫成新介面；`docs/architecture.md` 的目錄結構與待辦。
