# deployment

## Purpose

環境與啟動：日常開發用 uv，展示、給別人跑用 Docker Compose；兩種方式共用同一個入口 `cube-solver`，只靠環境變數切換行為。

## Requirements

### Requirement: 環境變數
入口 `cube-solver` SHALL 依下列環境變數切換行為：

| 變數 | 本機預設 | Docker | 說明 |
| --- | --- | --- | --- |
| `HOST` | `127.0.0.1` | `0.0.0.0` | 監聽位址 |
| `PORT` | `8000` | `8000` | 被佔用時，本機模式自動改用下一個可用埠 |
| `OPEN_BROWSER` | `true` | `false` | 啟動後自動打開瀏覽器 |
| `DATA_DIR` | `./data` | `/app/data` | 表的存放位置 |

#### Scenario: 埠被佔用
- **WHEN** 本機模式啟動時 8000 埠已被佔用
- **THEN** 自動改用下一個可用埠

### Requirement: uv 一鍵啟動
`uv run cube-solver` SHALL 依序檢查並建表 → 啟動 uvicorn → 開瀏覽器。Windows 雙擊 `start.bat` MUST 能從零跑起來，不預設本機已裝 Python：

1. 檢查 uv，沒有就用官方 PowerShell 腳本自動安裝
2. `uv sync`：依 `.python-version`（3.12）自動下載 Python，建 `.venv`，依 `uv.lock` 安裝套件
3. `uv run cube-solver`

開發指令：`uv run cube-solver --dev`（程式改了自動重啟）、`uv run cube-solver build-tables`（只建表）、`uv run cube-solver vendor`（下載 cubing.js 到本地，選配）。

#### Scenario: 乾淨的 Windows 一鍵啟動
- **WHEN** 在未安裝 Python 的 Windows 上雙擊 `start.bat`
- **THEN** 瀏覽器開啟並出現可旋轉的 3D 方塊

### Requirement: Docker image
`Dockerfile` SHALL 以 `ghcr.io/astral-sh/uv:python3.12-bookworm-slim` 為基底；先複製 `pyproject.toml` 與 `uv.lock` 做 `uv sync --frozen`，再複製原始碼，吃到 layer cache；build 時執行 vendor 指令，image 本身即可離線。

#### Scenario: 容器離線
- **WHEN** 斷網時開啟容器提供的頁面
- **THEN** 仍能顯示 3D 方塊

### Requirement: Docker Compose 啟動
`docker compose up -d`（或 `start.bat docker`）SHALL 能跑起來，再開 `http://localhost:8000`。`compose.yaml`：port `8000:8000`、named volume 掛 `/app/data`、healthcheck 打 `GET /meta`。`compose.dev.yaml`：bind mount `src/`，搭配 `--dev` 自動 reload。看建表進度用 `docker compose logs -f`；清除表重建用 `docker compose down -v`。

Windows 注意：需要 Docker Desktop + WSL2；Korf 的 PDB 很吃記憶體，可能要在 `.wslconfig` 調高上限；bind mount 較慢，開發優先用 uv。

#### Scenario: 容器功能與本機相同
- **WHEN** `docker compose up -d` 後開啟頁面
- **THEN** 功能與本機相同

#### Scenario: 重建容器不重建表
- **WHEN** 重建容器
- **THEN** 沿用 volume 中的表，不重新建表
