# staged-solving

## Purpose

分階段求解（FR-3，核心）：解法是資料，不是程式。`engine/` 只認得「階段」這個通用概念，`methods/presets/*.yaml` 描述各解法要依序達成哪些狀態。

## Requirements

### Requirement: 解法以 YAML preset 描述
每個解法 SHALL 是一份 YAML preset（`methods/presets/*.yaml`），內含依序的 stage 清單。程式 MUST NOT 知道自己在跑哪一種解法：層先法、CFOP、Roux、自訂的任意中間狀態都是同一種格式。新增或修改解法只改 YAML，不改任何程式碼。

#### Scenario: 只新增 YAML 就能加入解法
- **WHEN** 在 `methods/presets/` 新增一份合法的 YAML
- **THEN** 該解法出現在解法清單且可求解，不需修改任何程式碼

#### Scenario: 引擎不含解法名稱
- **WHEN** 檢查 `engine/`、`search/`、`core/` 的原始碼
- **THEN** 不出現任何解法名稱（如 cfop、roux），也沒有針對特定解法的分支

### Requirement: Preset 欄位
Preset SHALL 支援下列欄位。

解法層級欄位（與 `stages` 同層）：

| 欄位 | 說明 |
| --- | --- |
| `name` | 解法名稱，顯示用 |
| `hold` | 開始解之前的整顆轉動，例如 `z2`（白色朝下、綠色在前）；以下各段的遮罩與 `moves` 都以轉完後的拿法解讀。只能用不改變上下、前後軸的 `x2`、`y2`、`z2`，否則 `*`（方向）的意義會變。輸出的解法第一段以這個轉動開頭 |
| `display_order` | 選單排序，小的在前 |

Stage 欄位：

| 欄位 | 說明 |
| --- | --- |
| `name` | 階段名稱，顯示用 |
| `target` | 本段要到達的狀態：貼紙遮罩（見 `target-mask`） |
| `target_moves` | 代替 `target`：用轉法序列產生完整的遮罩 |
| `moves` | 該段允許的轉法，選填，預設全部 |

`target` 與 `target_moves` 必須剛好有一個；不再支援 `solve`、`orient` 欄位。

```yaml
name: 範例
stages:
  - name: 底層十字
    target: |
          ???
          ???
          ???
      ??? ??? ??? ???
      ??? ?F? ?R? ???
      ?L? ?F? ?R? ?B?
          ?D?
          DDD
          ?D?
  - name: 棋盤格
    target_moves: "U2 D2 F2 B2 L2 R2"
```

#### Scenario: hold 轉動
- **WHEN** 解法設定 `hold: z2`
- **THEN** 輸出解法的第一段以 `z2` 開頭，各段遮罩以轉完後的拿法解讀

#### Scenario: 舊欄位不再接受
- **WHEN** stage 使用 `solve` 或 `orient` 欄位
- **THEN** 回報錯誤，說明改用 `target` 或 `target_moves`（pytest）

### Requirement: 內建解法
系統 SHALL 內建 `optimal`、`lbl`、`cfop`、`roux` 四份 preset，選單順序為最佳解、LBL、CFOP、Roux。各段目標以遮罩描述，且因為不累積，每段遮罩都包含前面已完成的部分。LBL、CFOP、Roux 都以白色為底（`hold: z2`），且最後一段為完整復原。Roux 在支援 M 轉之前，LSE 不設 `moves` 限制。

#### Scenario: 內建解法都能解開
- **WHEN** 以 lbl、cfop、roux 各求解 100 個隨機打亂
- **THEN** 全部解開，且每段結束時該段的遮罩成立

#### Scenario: 每段遮罩包含前面的成果
- **WHEN** 檢查 lbl、cfop、roux 各段的遮罩
- **THEN** 符合某段遮罩的狀態，一定也符合前一段的遮罩（pytest）

### Requirement: 整段一次搜尋
每一段 SHALL 是一個搜尋目標：一次搜出達成整段目標的最短轉法，MUST NOT 把一段再拆成小步分別搜尋（各小步最短、接起來不是整段最短，交界還會出現 `R R'` 這類互相抵銷的轉法）。

#### Scenario: 單段為該段最佳
- **WHEN** 以只含 Cross 的測試 preset（`tests/presets/`，不出現在產品解法清單）求解隨機打亂
- **THEN** Cross 解 ≤ 8 步，且為該段最佳

### Requirement: 自動產生座標與 PDB
引擎 SHALL 依遮罩自動產生座標、move table 與 PDB：

- 遮罩先轉成「每個位置允許哪些塊、哪些方向」
- 要求某顆塊歸位的位置，沿用逐塊追蹤的座標；某種塊（角或邊）全部只要求方向時，沿用「所有位置的方向」（full 模式）
- 其他位置要求（順序不拘、花樣、部分指定）由「位置限制」component 表達：追蹤所有可能滿足這些位置的塊，PDB 從所有符合的狀態同時出發做 BFS
- 以定義內容的 hash 當快取 key；只用逐塊追蹤的 component 與現有快取相容。塊太多時自動拆成多組 PDB（每組 ≤ 600 萬狀態），heuristic 取最大值；每個位置的要求完整落在某一組內，所以「全部為 0 ⇔ 目標成立」
- 預建的大型 PDB（Korf 的角塊表與兩張 6 邊表）只要其目標被本段目標蘊含，也一併用於 heuristic（通用規則，與解法無關）
- 載入後所有 PDB 放在同一塊連續記憶體（arena），搜尋時只傳 offset，避免多執行緒下的參考計數競爭

#### Scenario: 相同定義共用快取
- **WHEN** 兩個 stage 的遮罩內容相同
- **THEN** 使用同一份以 hash 為 key 的 PDB 快取，不重複建表

#### Scenario: 位置限制的最短解
- **WHEN** 以「頂層 4 個邊塊在頂層、順序方向不拘」的遮罩求解隨機打亂
- **THEN** 結果符合遮罩，且步數等於以 BFS 驗證的最短步數（pytest）

#### Scenario: 既有的表不需重建
- **WHEN** 改版後以 cfop 的十字遮罩求解
- **THEN** 沿用改版前建好的同一張表（hash 相同）（pytest）

### Requirement: 平行 IDA*
IDA* SHALL 每一輪依開頭兩步把搜尋樹切成子樹，以 numba `nogil` 函式在執行緒池中並行搜尋；同一輪找到的解都是最佳解。通用 `ida_star(start, goal, moves, h, timeout)` 的剪枝規則：同面不連續、對面只允許一種順序。目標為完整復原（或完整指定狀態）的階段，可改用預建的 Korf 大型 PDB（`strategy: ida`）或 Kociemba（`strategy: kociemba`）。

#### Scenario: 解法不含冗餘轉法
- **WHEN** 任一段求出解
- **THEN** 解中不會出現同面連續轉動

### Requirement: hold 可由呼叫端停用
解法 preset 的 `hold` 是預設拿法；呼叫端 SHALL 可以選擇不套用它（見 `solve-api` 的 `use_hold`）。不套用時，各段的遮罩與 `moves` 以呼叫端目前的拿法解讀，引擎本身不需要知道顏色。

#### Scenario: 停用 hold 時各段目標仍成立
- **WHEN** 以 lbl、cfop、roux 各用 `use_hold=False` 求解 20 個隨機打亂
- **THEN** 全部解開，且每段結束時該段的遮罩在目前的拿法下成立（pytest）

### Requirement: 各段目標獨立
`engine/runner.py` SHALL 依序執行各段；每段的搜尋目標只有本段的遮罩，不自動加入前面各段的目標。要保留前面完成的部分，由 preset 把它寫進本段的遮罩。

#### Scenario: 不累積
- **WHEN** 第 1 段遮罩為「轉成棋盤格」，第 2 段為完全復原
- **THEN** 兩段都能解出，第 1 段結束時為棋盤格，第 2 段結束時復原（pytest）

### Requirement: 完整指定狀態的目標
遮罩 54 格全部指定、但不是復原狀態時（例如棋盤格），系統 SHALL 把「到達狀態 X」換算成「解開 X⁻¹·目前狀態」，沿用整顆復原的搜尋（Korf 或 Kociemba），因此與一般求解一樣快。

#### Scenario: 從打亂到棋盤格
- **WHEN** 以只有一段 `target_moves: "U2 D2 F2 B2 L2 R2"` 的解法求解隨機打亂
- **THEN** 結束時為棋盤格；`strategy: kociemba` 時在 1 秒內回傳（pytest）
