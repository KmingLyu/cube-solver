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
| `hold` | 開始解之前的整顆轉動，例如 `z2`（白色朝下、綠色在前）；以下各段的塊名與 `moves` 都以轉完後的拿法稱呼。只能用不改變上下、前後軸的 `x2`、`y2`、`z2`，否則 `orient` 的意義會變。輸出的解法第一段以這個轉動開頭 |
| `display_order` | 選單排序，小的在前 |

Stage 欄位：

| 欄位 | 說明 |
| --- | --- |
| `name` | 階段名稱，顯示用 |
| `solve` | 塊清單或 `all`：位置與方向都要對 |
| `orient` | 塊清單或層名：只要方向對 |
| `moves` | 該段允許的轉法，選填，預設全部 |

塊名用位置表示：角塊 `UFR`、`DFR`…，邊塊 `UF`、`FR`…；`U-layer` 這類層名是塊清單的簡寫。

```yaml
name: CFOP
stages:
  - name: Cross
    solve: [DF, DR, DB, DL]
  - name: F2L
    solve: [DFR, FR, DRB, BR, DBL, BL, DLF, FL]
  - name: OLL
    orient: [U-layer]
  - name: PLL
    solve: all
```

#### Scenario: hold 轉動
- **WHEN** 解法設定 `hold: z2`
- **THEN** 輸出解法的第一段以 `z2` 開頭，各段塊名以轉完後的拿法解讀

### Requirement: 內建解法
系統 SHALL 內建 `optimal`、`lbl`、`cfop`、`roux` 四份 preset，選單順序為最佳解、LBL、CFOP、Roux。LBL、CFOP、Roux 都以白色為底（`hold: z2`），且最後一段為 `solve: all`。Roux 在支援 M 轉之前，LSE 不設 `moves` 限制。

#### Scenario: 內建解法都能解開
- **WHEN** 以 lbl、cfop、roux 各求解 100 個隨機打亂
- **THEN** 全部解開，且每段結束時該段與前段目標都成立

### Requirement: 整段一次搜尋
每一段 SHALL 是一個搜尋目標：一次搜出達成整段目標的最短轉法，MUST NOT 把一段再拆成小步分別搜尋（各小步最短、接起來不是整段最短，交界還會出現 `R R'` 這類互相抵銷的轉法）。

#### Scenario: 單段為該段最佳
- **WHEN** 以只含 Cross 的測試 preset（`tests/presets/`，不出現在產品解法清單）求解隨機打亂
- **THEN** Cross 解 ≤ 8 步，且為該段最佳

### Requirement: 累積目標
`engine/runner.py` SHALL 依序執行各段；每段的搜尋目標 = 本段 + 前面所有段的目標。

#### Scenario: 每段結束時前段目標仍成立
- **WHEN** 任一段搜尋完成
- **THEN** 該段及前面所有段的目標都成立

### Requirement: 自動產生座標與 PDB
引擎 SHALL 依塊清單自動產生座標、move table 與 PDB：

- `engine/coord_builder.py`：依塊清單自動產生座標與 move table
- `engine/pdb_builder.py`：以定義內容的 hash 當快取 key；塊太多時自動拆成多組 PDB（每組 ≤ 600 萬狀態），heuristic 取最大值
- 某種塊（角或邊）全部在目標中時，改用「所有位置的方向」（角 3^7、邊 2^11）加上 solve 塊的位置（full 模式）
- 預建的大型 PDB（Korf 的角塊表與兩張 6 邊表）只要其目標被本段目標蘊含，也一併用於 heuristic（通用規則，與解法無關）
- 載入後所有 PDB 放在同一塊連續記憶體（arena），搜尋時只傳 offset，避免多執行緒下的參考計數競爭

#### Scenario: 相同定義共用快取
- **WHEN** 兩個 stage 的目標定義內容相同
- **THEN** 使用同一份以 hash 為 key 的 PDB 快取，不重複建表

### Requirement: 平行 IDA*
IDA* SHALL 每一輪依開頭兩步把搜尋樹切成子樹，以 numba `nogil` 函式在執行緒池中並行搜尋；同一輪找到的解都是最佳解。通用 `ida_star(start, goal, moves, h, timeout)` 的剪枝規則：同面不連續、對面只允許一種順序。`solve: all` 的階段可改用預建的 Korf 大型 PDB（`strategy: ida`）或 Kociemba（`strategy: kociemba`）。

#### Scenario: 解法不含冗餘轉法
- **WHEN** 任一段求出解
- **THEN** 解中不會出現同面連續轉動

### Requirement: hold 可由呼叫端停用
解法 preset 的 `hold` 是預設拿法；呼叫端 SHALL 可以選擇不套用它（見 `solve-api` 的 `use_hold`）。不套用時，各段的塊名與 `moves` 以呼叫端目前的拿法解讀，引擎本身不需要知道顏色。

#### Scenario: 停用 hold 時各段目標仍成立
- **WHEN** 以 lbl、cfop、roux 各用 `use_hold=False` 求解 20 個隨機打亂
- **THEN** 全部解開，且每段結束時該段與前段目標在目前的拿法下成立（pytest）
