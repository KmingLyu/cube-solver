# cube-solver

3x3 魔術方塊自動求解器：Python 演算法 + FastAPI + cubing.js 3D 動畫。完整規格見 [`docs/spec.md`](docs/spec.md)。

> 目前進度：**M4**——自訂代號（`notation/presets/mine.yaml`）、限定轉法、可解性判斷、整顆轉動（x/y/z）。

## 啟動

### Windows 一鍵啟動

雙擊 `start.bat`。它會：

1. 檢查 [uv](https://docs.astral.sh/uv/)，沒有就自動安裝
2. `uv sync`：自動下載 Python 3.12 並安裝套件（不需事先安裝 Python）
3. `uv run cube-solver`：建表 → 啟動 server → 開瀏覽器

### macOS / Linux / 已安裝 uv

```bash
uv sync
uv run cube-solver
```

## 開發

```bash
uv run cube-solver --dev          # 程式修改後自動重啟
uv run cube-solver build-tables   # 只建表（M1 尚無表）
uv run pytest                     # 測試
uv run ruff check                 # lint
uv run ruff format                # 格式化
```

## 環境變數

| 變數 | 預設 | 說明 |
| --- | --- | --- |
| `HOST` | `127.0.0.1` | 監聽位址 |
| `PORT` | `8000` | 本機模式下被佔用時自動改用下一個可用埠 |
| `OPEN_BROWSER` | `true` | 啟動後自動開瀏覽器 |
| `DATA_DIR` | `./data` | 表的存放位置 |

## API

- `GET /meta`：前端下拉選單資料（M1 為 stub：`methods` 為空、`notations` 只有 `standard`）

## 前端與 cubing.js

前端是純 HTML/JS，不需要 Node。cubing.js 鎖定版本，版本號集中在
[`src/cube_solver/web/cubing-loader.js`](src/cube_solver/web/cubing-loader.js)；
它用 import map 從 jsDelivr 載入 npm 套件原本的 ES module（jsDelivr 的 `+esm` 版本會重複打包內部 chunk 而無法渲染，所以不用）。
