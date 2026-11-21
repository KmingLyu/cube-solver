# Spec Delta

## ADDED Requirements

### Requirement: hold 可由呼叫端停用
解法 preset 的 `hold` 是預設拿法；呼叫端 SHALL 可以選擇不套用它（見 `solve-api` 的 `use_hold`）。不套用時，各段的塊名與 `moves` 以呼叫端目前的拿法解讀，引擎本身不需要知道顏色。

#### Scenario: 停用 hold 時各段目標仍成立
- **WHEN** 以 lbl、cfop、roux 各用 `use_hold=False` 求解 20 個隨機打亂
- **THEN** 全部解開，且每段結束時該段與前段目標在目前的拿法下成立（pytest）
