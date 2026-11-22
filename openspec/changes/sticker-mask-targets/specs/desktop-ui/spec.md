# Spec Delta

## MODIFIED Requirements

### Requirement: 求解設定
主視窗 SHALL 提供解法選單（依 `display_order` 排序）、限定轉法（六個面的勾選或直接輸入如 `<R,U>`，文字優先）與「允許整顆轉動」勾選。策略選單（IDA*／Kociemba）一律顯示；Kociemba 只在目前的解法只有一段、且該段為完整指定的目標時可選（例如最佳解），其他解法只能選 IDA*，其中完整指定的段以 IDA*（Korf，保證最短）搜尋。切回可選 Kociemba 的解法時，還原先前的選擇。時限不在介面上設定，使用預設 60 秒。

#### Scenario: 解法選單順序
- **WHEN** 開啟主視窗
- **THEN** 解法選單依序為最佳解、LBL、CFOP、Roux（pytest-qt）

#### Scenario: 介面沒有時限設定
- **WHEN** 檢查主視窗的控制項
- **THEN** 沒有時限設定，求解使用預設 60 秒（pytest）

#### Scenario: 多段解法只能選 IDA*
- **WHEN** 解法選單切換到最佳解，再切換到 CFOP
- **THEN** 兩者都顯示策略選單；最佳解時 Kociemba 可選，CFOP 時選單為 IDA* 且 Kociemba 不可選（pytest-qt）

#### Scenario: 切回最佳解還原選擇
- **WHEN** 最佳解選 Kociemba，切到 CFOP 再切回最佳解
- **THEN** 策略回到 Kociemba（pytest-qt）

#### Scenario: 多段解法固定用 IDA*
- **WHEN** 策略選單曾選 Kociemba，之後切換到 CFOP 並求解
- **THEN** 以 `strategy: ida` 求解（pytest-qt）
