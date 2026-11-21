# Spec Delta

## MODIFIED Requirements

### Requirement: 合法性檢查
`validate()` SHALL 檢查排列奇偶一致、`sum(co) % 3 == 0`、`sum(eo) % 2 == 0`；facelet 輸入另檢查顏色數量。失敗時 MUST 丟出具名例外，指出是哪一項不合法。

#### Scenario: 不合法狀態
- **WHEN** 輸入奇偶不一致、方向和不對或顏色數量錯誤的狀態
- **THEN** 丟出具名例外並說明是哪一項不合法（介面顯示該原因）
