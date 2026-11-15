# AGENTS.md

本專案是 3x3 魔術方塊自動求解器（Python 演算法 + FastAPI + cubing.js 3D 動畫）。

**完整規格在 [`docs/spec.md`](docs/spec.md)，它是唯一的規格來源。開始任何工作前先讀它。**

## 工作方式

- 一次只做一個里程碑（見 spec 第 8 節），依 M1 → M8 順序
- 規格沒寫的事先問使用者，不自行發揮
- 每個里程碑：
  1. 讀對應的 FR / NFR 與驗收條件，列出要改的檔案與介面，給使用者確認
  2. 先寫測試（驗收條件 → pytest），再實作
  3. `uv run pytest` 與 `ruff check` 全綠才算完成
  4. 更新 `README.md`，以及 `docs/spec.md` 中有變動的地方
  5. 一個里程碑一個 commit，訊息開頭寫編號，例如 `M3: cross stage`

## 程式風格

- Python 3.12、全面 type hints、公開函式寫 docstring
- 註解與 docstring 用繁體中文，識別字用英文
- 可讀性優先（使用者藉此學習 Python）：演算法關鍵步驟註解說明「為什麼」
- 格式與 lint 用 ruff；不引入 spec 未列的套件，需要時先問

## 架構原則

- `src/cube_solver/` 核心不得 import FastAPI 或任何 web 套件
- 核心只認 18 種面轉；記號轉換（自訂代號、x/y/z）全部在 `notation/` 層
- 解法只是資料：`engine/`、`search/`、`core/` 中不得出現任何解法名稱（如 cfop、roux），也不得有針對特定解法的分支；解法只存在於 `methods/presets/*.yaml`

## 禁止事項

- 不得修改或刪除已通過的測試來讓新程式通過
- 不得在 request 處理中建表
- 不得把 `data/` 或 `.venv` 進版控
- 效能優化不得改變 `solve()` 與 API 的介面

## 常用指令

```bash
uv run cube-solver          # 啟動（建表 → server → 開瀏覽器）
uv run cube-solver --dev    # 開發模式，自動 reload
uv run pytest               # 測試
ruff check                  # lint
docker compose up -d        # Docker 啟動
```
