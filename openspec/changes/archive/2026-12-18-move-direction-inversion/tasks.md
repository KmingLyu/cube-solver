# Tasks

## 1. 群組逐步反向與取逆

- [x] 1.1 先在 tests/test_notation.py 將已移除的「撇號寫法」兩筆驗收等價移至 `(R U R' U')-1`、`(R U)-2`，保留原預期序列。另為原撇號輸入新增逐步反向測試，確認舊實作會失敗。其他已通過測試不動。
- [x] 1.2 先補齊差異規格中的半圈、整顆轉動、巢狀、代號互轉及 YAML 測試，檢查非法後綴、次數和展開上限仍會報錯。在 tests/test_gui_window.py 用 pytest-qt 確認標準記號下兩種後綴預覽順序不同且皆為 2 步。
- [x] 1.3 調整 grouping.py 的次方解析、逐步反向與展開，更新 docstring。執行 uv run pytest tests/test_notation.py tests/test_gui_window.py，確認序列、預覽及取逆性質均通過。
- [x] 1.4 更新 docs/move-grouping.md 的速查表、運算規則及矩陣對照，以測試案例核對遷移範例，確認不再宣稱群組撇號等於負次方。

## 2. 整體驗證

- [x] 2.1 執行 uv run pytest，確認完整測試通過。
- [x] 2.2 執行 uv run ruff check .，確認無錯誤。
- [x] 2.3 更新 README.md，並列兩種展開結果及舊公式改寫方式，確認連結可開啟規則文件。
- [x] 2.4 執行 openspec validate --all --strict，確認全部通過。
