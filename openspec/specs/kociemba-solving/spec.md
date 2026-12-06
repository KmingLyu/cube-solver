# kociemba-solving

## Purpose

近似最佳解（FR-2）：用 Kociemba 二階段法快速求解整顆方塊（`search/kociemba.py`）。它是求解策略（`strategy: kociemba`），不是解法。

## Requirements

### Requirement: 二階段法策略
系統 SHALL 提供 `strategy: kociemba`，只適用於遮罩為完整指定（完全復原或完整指定狀態）的階段；`strategy` 預設為 `ida`。

#### Scenario: 隨機狀態的速度與步數
- **WHEN** 以 Kociemba 求解 100 個隨機狀態
- **THEN** 平均耗時 < 1 秒，且每個解步數 ≤ 24

### Requirement: 限定轉法時退回 IDA*
有限定轉法（見 move-restriction）時，系統 MUST 自動退回通用 IDA*，不使用二階段法。

#### Scenario: 限定轉法下仍可求解
- **WHEN** 指定 `strategy: kociemba` 並限定轉法
- **THEN** 以通用 IDA* 求解，解法只含允許的轉法

### Requirement: Kociemba 只用於單一狀態
Kociemba 二階段法 SHALL 只用於目標為單一完整狀態（遮罩 54 格全部指定，包括完全復原與花樣）的階段；只指定一部分的遮罩對應許多狀態，MUST 改用 IDA*，即使呼叫端選擇 `strategy: kociemba`。

#### Scenario: 部分目標不使用 Kociemba
- **WHEN** 以 `strategy: kociemba` 求解只有十字遮罩的解法
- **THEN** 以 IDA* 搜尋，結果符合遮罩且為該段最短（pytest）

#### Scenario: 單一狀態使用 Kociemba
- **WHEN** 以 `strategy: kociemba` 求解目標為棋盤格的解法
- **THEN** 使用 Kociemba，在 1 秒內到達棋盤格（pytest）
