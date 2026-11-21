# Spec Delta

## MODIFIED Requirements

### Requirement: 允許集合
`moveset.py` SHALL 解析 `"<R,U>"` 或白名單成 `MoveSet`。實際允許集合 = stage 的轉法 ∩ 使用者指定的轉法；交集為空 MUST 回報錯誤（介面顯示原因）。解法中 MUST NOT 出現任何不允許的轉法。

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
- **THEN** 在 1 秒內回報不可解（介面顯示原因）
