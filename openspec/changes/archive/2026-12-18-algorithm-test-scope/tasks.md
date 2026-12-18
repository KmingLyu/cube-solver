# Tasks

## 1. 測試政策

- [x] 1.1 先手動驗收 architecture 差異規格。純記號、介面和一般測試用快速模式，求解策略、解法定義、混合視角、相關執行期依賴或慢測試用完整模式。對照原指引確認純記號案例會誤判。
- [x] 1.2 更新 AGENTS.md 及 openspec/config.yaml，確認 openspec instructions tasks 回傳預設快速測試、命中任一白名單項目才完整測試的指引。

## 2. 整體驗證

- [x] 2.1 本次只改測試政策、文件與規劃設定，執行 `uv run pytest -m "not slow"` 並確認通過。
- [x] 2.2 執行 `uv run ruff check .` 並確認通過。
- [x] 2.3 更新 README.md 的測試指令與判斷範例，核對規格連結和兩種指令。
- [x] 2.4 執行 `openspec validate --all --strict` 並確認通過。

快速測試結果為 434 項通過、略過 8 項慢測試，耗時 112.02 秒。Ruff 和 OpenSpec 嚴格驗證通過。
