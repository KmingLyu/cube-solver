# Proposal

## Why

目前每一段的目標只能寫成「哪些塊要歸位（`solve`）」或「哪些塊方向要對（`orient`）」，而且各段目標會自動累積。這離使用者原本的構想有差距：使用者想用**同一種方式**描述任何想到達的狀態（順序不拘、花樣、指定狀態），每一段就是「從現在的狀態走到這個狀態的最短路徑」，要保留什麼由自己寫進目標，而不是由程式自動累積。

## What Changes

- 新增「貼紙遮罩」作為每一段目標的**唯一**寫法：54 格（版面與 facelet 相同），每格一個符號
  - `U R F D L B`：這一格必須是該面中心的顏色
  - `u r f d l b`：這一格所在的那顆塊必須**含有**該顏色（方向不拘）
  - `*`：這一格必須是該塊的「第一色」（方向基準色），也就是方向正確
  - `?`：不管
- 遮罩可寫成一行 54 字元（URFDLB 順序），或照方塊展開圖排成 9 行
- `target_moves`：用轉法序列描述目標（例如棋盤格 `U2 D2 F2 B2 L2 R2`），程式把它轉成完整的遮罩；這是產生遮罩的捷徑，不是另一種目標語意
- **BREAKING** 移除 stage 的 `solve`、`orient` 欄位；每段改用 `target`（遮罩）或 `target_moves` 其中之一
- **BREAKING** 各段目標**不再累積**：每一段只檢查自己的遮罩；要保留前面完成的部分，就把它寫進這一段的遮罩
- 載入時檢查遮罩：符號、中心格、每一格是否有塊能滿足、各格的要求能否同時成立（同一顆塊不能同時被兩格要求）；不合法時指出是哪一格、什麼原因
- 引擎把遮罩轉成「每個位置允許哪些塊、哪些方向」：
  - 要求某顆塊歸位的格子 → 沿用現有的高效率座標與預建 Korf 大表
  - 所有角（或邊）都只要求方向 → 沿用現有的 full 方向模式
  - 其他（順序不拘、花樣、部分指定）→ 新的「位置限制」座標，PDB 從所有符合的狀態同時出發
  - 完整指定、但不是復原的狀態（例如棋盤格）→ 換算成「解另一個打亂」，沿用整顆復原的 Korf／Kociemba
- 內建 LBL、CFOP、Roux、optimal 改寫成遮罩（不累積，所以每段遮罩包含前面已完成的部分）；行為與步數維持與現在相同

**不在範圍內**：

- 介面上直接輸入目的地（起點＝打亂、終點＝指定狀態）：之後另開 change
- 選到新解法時自動建表（不需重新啟動）：之後另開 change
- 遮罩表達不出的目標：「指定某幾顆塊方向正確、但不管它們在哪裡」（例如這 4 個中層邊塊在任何位置方向都要對）
- 在介面上編輯遮罩、匯入 preset
- 搜尋效能優化（維持 `docs/architecture.md` 第 4 節的延後決定）
- 不需要新套件

## Capabilities

### New Capabilities
- `target-mask`：貼紙遮罩的語法、各符號的意思、`target_moves`、合法性檢查與錯誤訊息

### Modified Capabilities
- `staged-solving`：stage 欄位改為 `target`／`target_moves`；移除「累積目標」，改為各段獨立；內建解法改寫；座標與 PDB 需求擴充到位置限制與多目標狀態；「整顆復原」與 hold 的說法改用遮罩
- `optimal-solving`：「單一 `solve: all` 階段」改為「單一完整復原遮罩的階段」
- `kociemba-solving`：同上，適用範圍改為完整復原（或完整指定狀態）的階段
- `solve-api`：`solve()` 介面與 `Solution` 說明中的 `solve: all` 改為完整復原的階段

## Impact

- **修改**：`engine/stage.py`（解析 `target`／`target_moves`，移除 `solve`／`orient`）、新增 `engine/mask.py`（遮罩解析、檢查與轉換）、`engine/coord_builder.py`（位置限制的 component 與目標判斷）、`engine/runner.py`（不累積、完整指定狀態的換算）、`tables/pdb.py`（目標判斷沿用，不需改 BFS）、`methods/presets/*.yaml`、`tests/presets/cross.yaml`、`README.md`、`docs/architecture.md`
- **快取**：沿用現有 component 的表（hash 不變）；新的位置限制 component 第一次用到時建表
- **測試**：與 `solve`／`orient` 寫法或累積語意綁定的既有測試，依 tasks 逐項改寫成等價的遮罩測試（見 tasks 中的對照）；引擎內部 API（`partition`、`Component`、`target_met`）的測試維持不動
- **使用者**：自訂的 YAML 解法要改成遮罩寫法（README 提供改寫範例）
