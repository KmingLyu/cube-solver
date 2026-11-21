# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
