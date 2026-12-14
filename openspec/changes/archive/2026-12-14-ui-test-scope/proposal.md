# Proposal

## Why

完整的 `uv run pytest` 約 18 分鐘，幾乎都花在標記 `slow` 的演算法驗收測試（LBL／CFOP／Roux 各解 100 個隨機打亂、Kociemba 100 個隨機狀態、Korf 已知最短步數）。只改介面的 change 不會影響這些演算法，每次收尾都跑完整套件只是在等待。使用者決定：介面類的 change 只跑 `uv run pytest -m "not slow"`。

## What Changes

- 「介面類 change」：沒有修改演算法核心的 change。核心指 `src/cube_solver/` 中 `gui/` 與 `__main__.py` 以外的程式碼，以及解法 preset（`methods/presets/*.yaml`）。只改介面、文件、打包、顏色配置或記號等資料檔的 change 屬於介面類。
- 介面類 change 完成時跑 `uv run pytest -m "not slow"`；其他 change 照舊跑完整的 `uv run pytest`。兩者都要 `ruff check` 全綠。
- 更新 `architecture` 規格的「可測試」、`AGENTS.md` 的工作方式，以及 `openspec/config.yaml` 中 tasks 的固定規則。

## 不在範圍內

- 讓慢測試本身變快（搜尋優化，見 `docs/architecture.md` 第 4 節）。
- 刪除或修改任何測試。

## Capabilities

### New Capabilities

（無）

### Modified Capabilities

- `architecture`：「可測試」依 change 類型決定要跑完整測試或略過 `slow`。

## Impact

- **文件與設定**：`AGENTS.md`、`openspec/config.yaml`、`README.md`（開發指令說明）。
- **程式、測試、套件**：不改。
