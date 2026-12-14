# Tasks

> 既有測試都必須**不修改**就通過。

## 1. 最佳解預設為 Kociemba

- [x] 1.1 先在 `tests/test_gui_window.py` 新增測試：開啟主視窗時解法為最佳解、`strategy_combo.currentData() == "kociemba"`，`strategy()` 回傳 `kociemba`；以 spy 確認直接求解時傳入 `strategy="kociemba"`；最佳解改選 IDA*、切到 CFOP 再切回最佳解，策略為 IDA*；再把 `MainWindow` 的 `_kept_strategy` 初始值改為 Kociemba，測試通過

## 2. 整體驗證

- [x] 2.1 `uv run pytest -m "not slow"` 全綠（372 passed；依 `ui-test-scope` 的新規則，本 change 只改介面，略過 slow）
- [x] 2.2 `uv run ruff check .` 與 `uv run ruff format --check .` 通過
- [x] 2.3 更新 `README.md` 的「使用方式」：最佳解預設用 Kociemba（快速、≤ 20 步、不保證最短），要保證最短時改選 IDA*
- [x] 2.4 `openspec validate --all --strict` 通過

## Workflow follow-up

- 使用者確認後執行 `/opsx:archive`，把差異併回 `openspec/specs/`
- 一個 change 一個 commit，訊息以 `kociemba-default:` 開頭
