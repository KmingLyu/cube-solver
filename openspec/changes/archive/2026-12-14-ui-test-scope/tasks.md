# Tasks

## 1. 規則文件

- [x] 1.1 更新 `AGENTS.md`「工作方式」第 3 點：核心 change 跑 `uv run pytest`、介面類 change 跑 `uv run pytest -m "not slow"`，並寫明介面類的定義；常用指令加上 `uv run pytest -m "not slow"`
- [x] 1.2 更新 `openspec/config.yaml` 中 tasks 的固定規則：最後一組的測試指令依 change 類型而定
- [x] 1.3 更新 `README.md` 的「開發」：說明兩種測試指令的使用時機

## 2. 整體驗證

- [x] 2.1 `uv run pytest -m "not slow"` 全綠（本 change 不改程式，屬介面類）
- [x] 2.2 `uv run ruff check .` 通過
- [x] 2.3 `openspec validate --all --strict` 通過
