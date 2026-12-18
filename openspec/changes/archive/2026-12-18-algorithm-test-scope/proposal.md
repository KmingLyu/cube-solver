# Proposal

## Why

原規則以程式路徑判定測試範圍，連純記號解析都要跑耗時的隨機求解與最佳步數驗收。按實際改動選擇測試，可保留求解驗收並縮短其他變更的等待時間。

## What Changes

- 每個 change 預設執行快速測試。只有命中求解行為白名單、影響該行為的執行期依賴變更或慢測試本身變更，才執行完整測試。
- 混合變更取所有項目的聯集。兩種模式都保留 Ruff 及 OpenSpec 嚴格驗證。

## Capabilities

### New Capabilities

無。

### Modified Capabilities

- `architecture` 的「可測試」改用行為白名單。

## Impact

同步 AGENTS.md、openspec/config.yaml 和 README.md，讓後續任務規劃與驗收遵循同一規則。

## 不在範圍內

不修改應用程式、測試內容、pytest 標記、預設收集方式或 CI。不新增套件或自動判別工具。
