# Spec Delta

## MODIFIED Requirements

### Requirement: solve() 介面
系統 SHALL 提供：

`solve(state, method, notation="standard", allowed_moves=None, allow_rotations=False, strategy="ida", timeout_s=60, use_hold=True) -> Solution`

- `state` 可以是 `CubieCube`、54 字元 facelet 字串或打亂序列；打亂可用自訂代號與 x/y/z
- `method` 是 preset 名稱（對應 `methods/presets/*.yaml`）
- `strategy` 為 `ida`（預設）或 `kociemba`，後者只用於遮罩為完整指定的階段
- 預設時限為 60 秒（`api.DEFAULT_TIMEOUT_S`）
- `use_hold`：是否套用解法 preset 的 `hold`（預設套用）；`False` 時以使用者目前的拿法直接求解
- 效能優化 MUST NOT 改變 `solve()` 的介面

#### Scenario: 以打亂序列求解
- **WHEN** 呼叫 `solve("R U R' F2 D", "cfop")`
- **THEN** 回傳 `Solution`，套用所有階段的 `moves_standard` 後方塊復原

### Requirement: Solution 結構
`Solution` SHALL 包含 `method`、`stages: list[StageResult]`、`total_length`、`rotations`、`elapsed_ms`、`optimal: bool`、`complete: bool`、`scramble_standard: str | None`；`StageResult` 包含 `name`、`moves`（使用者記號）、`moves_standard`、`length`。

- `length` 與 `total_length` 只算面轉（HTM）；`rotations` 是整顆轉動次數
- `optimal`：整個解保證為整體最佳（只有單一階段、遮罩為完整指定，且完整搜尋時為 true）
- `complete`：是否完成所有階段；超時時可能只完成前幾段
- `scramble_standard`：打亂換算成標準記號（含 x/y/z），作為播放起點；facelet 輸入時為 null

#### Scenario: Facelet 輸入
- **WHEN** 以 facelet 字串求解
- **THEN** `scramble_standard` 為 null
