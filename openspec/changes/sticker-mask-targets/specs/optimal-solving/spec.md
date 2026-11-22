# Spec Delta

## MODIFIED Requirements

### Requirement: HTM 最佳解
系統 SHALL 以 IDA* 搭配 `h = max(角塊 PDB, 邊塊 PDB A, 邊塊 PDB B)` 搜尋整顆方塊的 HTM 最短解。內建 preset `optimal` 為單一階段，目標為完全復原的遮罩。

#### Scenario: 合法狀態都能解
- **WHEN** 對任何合法狀態求最佳解且未超時
- **THEN** 回傳 ≤ 20 步的解，套用後狀態為復原

#### Scenario: 已知最佳步數
- **WHEN** 求解已知最佳步數的測試狀態（例如打亂 n 步、n ≤ 10）
- **THEN** 回傳步數等於已知最佳值，且 `optimal: true`

### Requirement: 可證明最短的解法
只有一段、且該段遮罩為完整指定（54 格全部指定，包括完全復原）的解法，其 `optimal` 才有「已證明最短」的意義；系統 SHALL 以 `api.optimal_method_ids()` 提供這類解法的 id。

#### Scenario: 列出可證明最短的解法
- **WHEN** 查詢可證明最短的解法
- **THEN** 回傳 `["optimal"]`
