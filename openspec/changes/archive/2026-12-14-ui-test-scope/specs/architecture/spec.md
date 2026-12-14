# Spec Delta

## MODIFIED Requirements

### Requirement: 可測試
核心模組 SHALL 都有 pytest。每個 change 完成時 `ruff check` MUST 全綠；有修改演算法核心（`src/cube_solver/` 中 `gui/` 與 `__main__.py` 以外的程式碼，或 `methods/presets/*.yaml`）的 change 要 `uv run pytest` 全綠，沒有修改核心的介面類 change 只需 `uv run pytest -m "not slow"` 全綠。

#### Scenario: change 完成
- **WHEN** 一個修改演算法核心的 change 標記完成
- **THEN** `uv run pytest` 與 `ruff check` 都通過

#### Scenario: 介面類 change 完成
- **WHEN** 一個只修改介面、文件、打包或資料檔的 change 標記完成
- **THEN** `uv run pytest -m "not slow"` 與 `ruff check` 都通過（手動驗收：依 tasks 的紀錄）
