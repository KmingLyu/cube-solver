# kociemba-solving

## Purpose

近似最佳解（FR-2）：用 Kociemba 二階段法快速求解整顆方塊（`search/kociemba.py`）。它是求解策略（`strategy: kociemba`），不是解法。

## Requirements

### Requirement: 二階段法策略
系統 SHALL 提供 `strategy: kociemba`，只適用於 `solve: all` 的階段；`strategy` 預設為 `ida`。

#### Scenario: 隨機狀態的速度與步數
- **WHEN** 以 Kociemba 求解 100 個隨機狀態
- **THEN** 平均耗時 < 1 秒，且每個解步數 ≤ 24

### Requirement: 限定轉法時退回 IDA*
有限定轉法（見 move-restriction）時，系統 MUST 自動退回通用 IDA*，不使用二階段法。

#### Scenario: 限定轉法下仍可求解
- **WHEN** 指定 `strategy: kociemba` 並限定轉法
- **THEN** 以通用 IDA* 求解，解法只含允許的轉法
