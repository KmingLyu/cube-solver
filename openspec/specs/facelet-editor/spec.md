# facelet-editor Specification

## Purpose
顏色編輯器：用十字展開圖與色票，以滑鼠或鍵盤把實體方塊的樣子填進程式，取代手打 54 字元的 facelet 字串，並即時檢查是否合法。

## Requirements

### Requirement: 展開圖
顏色編輯器 SHALL 以十字展開圖顯示 54 格：U 面在上，L、F、R、B 面由左到右一排，D 面在下；每面 3×3、由左上到右下，與 facelet 字串的格子順序相同。中心格固定為該面的顏色，MUST NOT 可以修改。

#### Scenario: 中心格不能改
- **WHEN** 選了紅色後點 U 面的中心格
- **THEN** U 面中心格仍是 U 面的顏色（pytest-qt）

#### Scenario: 格子與 facelet 順序對應
- **WHEN** 載入 facelet 字串後讀取展開圖上 F 面左上角那一格
- **THEN** 為字串第 19 個字元（F 面的第 1 格）代表的顏色（pytest-qt）

### Requirement: 色票與選色
編輯器 SHALL 顯示 6 種顏色的色票，依目前顏色配置排列與上色，並顯示每種顏色已用的格數（例如 `7/9`）。點色票或按數字鍵 1～6 選色，目前選中的顏色要明顯標示。

#### Scenario: 按數字鍵選色
- **WHEN** 焦點在編輯器時按 3
- **THEN** 選中第 3 個色票（pytest-qt）

#### Scenario: 色票顯示用量
- **WHEN** 重設為復原
- **THEN** 6 個色票都顯示 `9/9`（pytest-qt）

### Requirement: 上色操作
點一下格子 SHALL 填入選中的顏色；按住左鍵拖過多個格子時，經過的格子都填入選中的顏色；在格子上按右鍵 SHALL 清除該格（變回未填）。

#### Scenario: 點一下上色
- **WHEN** 選紅色後點 F 面左上角
- **THEN** 該格為紅色（pytest-qt）

#### Scenario: 拖曳連續上色
- **WHEN** 選綠色後按住左鍵從 U 面左上角拖到右上角
- **THEN** U 面第一排 3 格都是綠色（pytest-qt）

#### Scenario: 右鍵清除
- **WHEN** 在已上色的格子上按右鍵
- **THEN** 該格變回未填（pytest-qt）

### Requirement: 初始狀態與重設
編輯器一開始 SHALL 只有 6 個中心格有顏色，其餘為未填。「清除全部」回到這個狀態；「重設為復原」把每面填成該面的顏色。

#### Scenario: 一開始只有中心格
- **WHEN** 開啟主視窗後切到顏色編輯
- **THEN** 48 格未填、6 個中心格有顏色（pytest-qt）

#### Scenario: 重設為復原
- **WHEN** 按「重設為復原」
- **THEN** 編輯器的狀態為復原狀態且合法（pytest-qt）

### Requirement: 即時檢查
編輯器 SHALL 隨每次修改即時說明狀態：有未填的格子時提示還差幾格（提示樣式，不算錯誤）；某種顏色超過 9 格時以錯誤樣式指出是哪個顏色；54 格填滿後檢查合法性，不合法時以錯誤樣式說明原因（沿用核心的訊息，例如角塊顏色組合不存在、扭轉、翻轉、奇偶）；合法時說明可以求解。

#### Scenario: 未填格數
- **WHEN** 從只有中心格的狀態填了 2 格
- **THEN** 提示還差 46 格，不是錯誤樣式（pytest-qt）

#### Scenario: 顏色超過 9 格
- **WHEN** 把第 10 格填成紅色
- **THEN** 以錯誤樣式指出紅色超過 9 格（pytest-qt）

#### Scenario: 填滿但不合法
- **WHEN** 從復原狀態只把兩個角塊互換位置（顏色數量都對）
- **THEN** 以錯誤樣式說明不合法的原因（pytest-qt）

#### Scenario: 合法
- **WHEN** 填入任一合法狀態
- **THEN** 說明可以求解，沒有錯誤（pytest-qt）

### Requirement: 從打亂載入
「從打亂載入」SHALL 把目前打亂序列套用後的狀態填進編輯器，讓使用者在它的基礎上修改；打亂序列不合法時說明原因、編輯器不變。

#### Scenario: 載入打亂
- **WHEN** 打亂欄位為 `R U` 時在顏色編輯按「從打亂載入」
- **THEN** 編輯器的狀態等於套用 `R U` 後的狀態（pytest-qt）

### Requirement: 復原與重做
編輯器的每次修改（上色、拖曳一次、清除、重設、載入、貼上）SHALL 可以用「編輯 → 復原」（Ctrl+Z，macOS 為 ⌘Z）復原、「重做」（Ctrl+Shift+Z）重做；拖曳一次算一步。

#### Scenario: 復原拖曳
- **WHEN** 拖曳上色 3 格後執行復原
- **THEN** 3 格都回到拖曳前的狀態（pytest-qt）

#### Scenario: 重做
- **WHEN** 復原後執行重做
- **THEN** 回到復原前的狀態（pytest-qt）

### Requirement: 複製與貼上 facelet
「編輯 → 複製 facelet」SHALL 在編輯器填滿且合法時，把狀態以 54 字元 URFDLB 字串放到剪貼簿，否則停用。「編輯 → 貼上 facelet」讀取剪貼簿：需為 54 個字元、可用任意 6 種符號（依中心格對應到各面）；合法時切到顏色編輯並填入，不合法時說明原因、編輯器不變。

#### Scenario: 複製
- **WHEN** 編輯器為某合法狀態時執行複製 facelet
- **THEN** 剪貼簿為該狀態的 54 字元 URFDLB 字串（pytest-qt）

#### Scenario: 未填滿時不能複製
- **WHEN** 編輯器有未填的格子
- **THEN** 「複製 facelet」停用（pytest-qt）

#### Scenario: 貼上任意符號
- **WHEN** 剪貼簿為用 W、R、G、Y、O、B 表示顏色的合法 54 字元字串時執行貼上
- **THEN** 切到顏色編輯，狀態與對應的 URFDLB 字串相同（pytest-qt）

#### Scenario: 貼上不合法
- **WHEN** 剪貼簿為 54 個 `U` 時執行貼上
- **THEN** 說明不合法的原因（中心格），編輯器不變（pytest-qt）

### Requirement: 依顏色配置顯示
展開圖與色票 SHALL 用目前顏色配置的顏色顯示；切換顏色配置時立即重新上色，編輯中的狀態不變。

#### Scenario: 切換配置重新上色
- **WHEN** 編輯中切換到「白底綠前」
- **THEN** U 面中心格顯示黃色，已填的格子與未填格數不變（pytest-qt）
