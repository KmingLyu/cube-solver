# solve-api

## Purpose

`api.py` 是 `cube_solver` 核心唯一的對外入口；任何介面（HTTP、CLI、Jupyter）都只透過它使用演算法。

## Requirements

### Requirement: solve() 介面
系統 SHALL 提供：

`solve(state, method, notation="standard", allowed_moves=None, allow_rotations=False, strategy="ida", timeout_s=60, use_hold=True) -> Solution`

- `state` 可以是 `CubieCube`、54 字元 facelet 字串或打亂序列；打亂可用自訂代號與 x/y/z
- `method` 是 preset 名稱（對應 `methods/presets/*.yaml`）
- `strategy` 為 `ida`（預設）或 `kociemba`，後者只用於 `solve: all` 的階段
- 預設時限為 60 秒（`api.DEFAULT_TIMEOUT_S`）
- `use_hold`：是否套用解法 preset 的 `hold`（預設套用）；`False` 時以使用者目前的拿法直接求解
- 效能優化 MUST NOT 改變 `solve()` 的介面

#### Scenario: 以打亂序列求解
- **WHEN** 呼叫 `solve("R U R' F2 D", "cfop")`
- **THEN** 回傳 `Solution`，套用所有階段的 `moves_standard` 後方塊復原

### Requirement: Solution 結構
`Solution` SHALL 包含 `method`、`stages: list[StageResult]`、`total_length`、`rotations`、`elapsed_ms`、`optimal: bool`、`complete: bool`、`scramble_standard: str | None`；`StageResult` 包含 `name`、`moves`（使用者記號）、`moves_standard`、`length`。

- `length` 與 `total_length` 只算面轉（HTM）；`rotations` 是整顆轉動次數
- `optimal`：整個解保證為整體最佳（只有單一 `solve: all` 階段且完整搜尋時為 true）
- `complete`：是否完成所有階段；超時時可能只完成前幾段
- `scramble_standard`：打亂換算成標準記號（含 x/y/z），作為播放起點；facelet 輸入時為 null

#### Scenario: Facelet 輸入
- **WHEN** 以 facelet 字串求解
- **THEN** `scramble_standard` 為 null

### Requirement: 求解可中斷
所有搜尋 MUST 接受 timeout，不得卡住呼叫端。超時但有部分結果時回傳部分結果（`optimal: false`，必要時 `complete: false`）；超時且沒有任何解時丟出超時錯誤。

#### Scenario: 超時有部分結果
- **WHEN** 分階段求解在時限內只完成前幾段
- **THEN** 回傳已完成的段，`complete: false`

### Requirement: 介面用的查詢函式
`api.py` SHALL 提供介面所需的查詢：`method_infos()`（解法 id、名稱、各段名稱）、`optimal_method_ids()`、`notation_names()`、`notation_aliases()`、`tables_ready()`，以及 18 種標準面轉的清單。

#### Scenario: 列出記號
- **WHEN** 呼叫 `notation_names()`
- **THEN** 第一個是 `standard`，其後是 `notation/presets/` 中各 YAML 的檔名

#### Scenario: 列出解法
- **WHEN** 呼叫 `method_infos()`
- **THEN** 含 `{"id": "lbl", "name": "LBL", "stages": [...]}`，順序依 `display_order`

#### Scenario: 面轉清單
- **WHEN** 取得標準面轉清單
- **THEN** 共 18 個，前三個為 `U`、`U2`、`U'`

### Requirement: 隨機狀態打亂
`api.py` SHALL 提供隨機狀態打亂：均勻抽樣一個合法狀態，以 Kociemba 求解後取反序，回傳標準記號的打亂序列。可傳入亂數產生器以便重現。

#### Scenario: 打亂可重現且合法
- **WHEN** 以相同種子呼叫兩次
- **THEN** 得到相同的打亂；套用後的狀態合法、不是復原狀態，且與抽樣的狀態相同

#### Scenario: 打亂長度
- **WHEN** 產生隨機打亂
- **THEN** 步數 ≤ 24，且不含同面連續轉動

### Requirement: 不套用 hold 求解
`use_hold=False` 時，系統 SHALL 忽略解法的 `hold`：不在解法開頭加入整顆轉動，各段目標以使用者目前的拿法解讀（例如 CFOP 的十字做在目前的 D 面）。對沒有 `hold` 的解法，結果與 `use_hold=True` 相同。

#### Scenario: CFOP 不以 z2 開頭且能復原
- **WHEN** 呼叫 `solve("R U F' D2 L B'", "cfop", use_hold=False)`
- **THEN** 第一段不以 `z2` 開頭，十字完成時 D 面的 4 個邊塊已歸位，套用整個解法後方塊復原（pytest）

#### Scenario: 沒有 hold 的解法不受影響
- **WHEN** 以 optimal、Kociemba 策略分別用 `use_hold=True` 與 `False` 求解同一個打亂
- **THEN** 兩者的解法相同（pytest）

### Requirement: 查詢解法是否有 hold
`api.py` SHALL 提供 `method_has_hold(method_id) -> bool`，讓介面判斷切換顏色配置時是否需要清除既有解法。

#### Scenario: 內建解法的 hold
- **WHEN** 查詢 cfop 與 optimal
- **THEN** cfop 為 `True`，optimal 為 `False`（pytest）
