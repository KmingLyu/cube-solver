# move-restriction

## Purpose

限定轉法（FR-5，核心）：求解時只允許部分轉法，例如 `<R,U>` 或白名單 `["R","U2","F"]`（`search/moveset.py`、`search/reachability.py`、`notation/frame.py`）。

## Requirements

### Requirement: 允許集合
`moveset.py` SHALL 解析 `"<R,U>"` 或白名單成 `MoveSet`。實際允許集合 = stage 的轉法 ∩ 使用者指定的轉法；交集為空 MUST 回報錯誤（HTTP 層回 422）。解法中 MUST NOT 出現任何不允許的轉法。

#### Scenario: 限定 R、U
- **WHEN** 限定 `<R,U>` 求解
- **THEN** 解法只含 R/U

#### Scenario: 交集為空
- **WHEN** 使用者指定的轉法與 stage 的轉法沒有交集
- **THEN** 回報錯誤並說明原因

### Requirement: 嚴格模式
`allow_rotations: false`（預設）時，系統 SHALL 只用允許的面轉搜尋；搜尋前先以 sympy Schreier-Sims 判斷狀態是否在該 MoveSet 生成的群內，不可解就回報錯誤並說明原因。

#### Scenario: 不可解狀態快速回報
- **WHEN** 狀態不在允許轉法生成的群內
- **THEN** 在 1 秒內回報不可解（HTTP 層回 422）

### Requirement: 整顆轉動模式
`allow_rotations: true` 時，系統 SHALL 用 x/y/z 把被禁止的面轉到允許的位置（例如禁用 B 時，B 改寫成 `y2` 加 F）：

- 搜尋時不限制面，只套用角度限制（例如只用 90°），求出面轉步數最少的解
- 再以 `with_rotations(moves, allowed_faces)` 動態規劃改寫：狀態是 24 種視角，成本是整顆轉動次數，找出插入最少整顆轉動的寫法
- 只要允許至少一個面，改寫一定成功，不需要可解性檢查
- 面轉步數保持最佳；整顆轉動另外計數（`rotations`），不保證「面轉 + 整顆轉動」合計最少

#### Scenario: 禁用 B、D 並允許整顆轉動
- **WHEN** 禁用 B、D 且 `allow_rotations: true`
- **THEN** 解法不含 B、D，且照著解法（含整顆轉動）播放後方塊復原
