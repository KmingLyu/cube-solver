# cube-solver

3x3 魔術方塊自動求解器：Python 演算法 + FastAPI + cubing.js 3D 動畫。規格見 [`openspec/specs/`](openspec/specs/)，架構總覽見 [`docs/architecture.md`](docs/architecture.md)。

- **整體最佳解**：Korf 的 IDA* + pattern database，保證最少步數（HTM）
- **近似最佳解**：Kociemba 二階段法，隨機狀態約數毫秒、≤ 21 步
- **分階段解**：LBL、CFOP、Roux，或用 YAML 自訂任何解法，每一段都是該段最佳解
- **自訂轉法代號**、**限定轉法**（如 `<R,U>`）、**整顆轉動**（x/y/z）
- 瀏覽器 3D 播放，時間軸依階段分段

## 啟動

第一次啟動會建表（約 1 分鐘，存在 `data/`，約 220 MB），之後直接讀檔。

### Windows 一鍵啟動

雙擊 `start.bat`。它會：

1. 檢查 [uv](https://docs.astral.sh/uv/)，沒有就自動安裝
2. `uv sync`：自動下載 Python 3.12 並安裝套件（不需事先安裝 Python）
3. `uv run cube-solver`：建表 → 啟動 server → 開瀏覽器

`start.bat docker` 改用 Docker Compose 啟動。

### macOS / Linux / 已安裝 uv

```bash
uv sync
uv run cube-solver
```

### Docker Compose

```bash
docker compose up -d          # 開 http://localhost:8000
docker compose logs -f        # 看建表進度
docker compose down -v        # 停止並清除表（下次啟動重建）
```

表存在 named volume，重建容器不會重建表。image 在 build 時就下載好 cubing.js，斷網也能顯示 3D 方塊。
開發時可用 `docker compose -f compose.yaml -f compose.dev.yaml up`（bind mount `src/`、自動 reload）。

## 開發

```bash
uv run cube-solver --dev          # 程式修改後自動重啟
uv run cube-solver build-tables   # 只建表
uv run cube-solver vendor         # 下載 cubing.js 到 web/vendor/（完全離線、隨機狀態打亂）
uv run pytest                     # 全部測試（含里程碑驗收，約數分鐘）
uv run pytest -m "not slow"       # 略過大量隨機的驗收測試
uv run ruff check                 # lint
uv run ruff format                # 格式化
```

## 環境變數

| 變數 | 本機預設 | Docker | 說明 |
| --- | --- | --- | --- |
| `HOST` | `127.0.0.1` | `0.0.0.0` | 監聽位址 |
| `PORT` | `8000` | `8000` | 本機模式下被佔用時自動改用下一個可用埠 |
| `OPEN_BROWSER` | `true` | `false` | 啟動後自動開瀏覽器 |
| `DATA_DIR` | `./data` | `/app/data` | 表的存放位置 |

## 在 Python 中使用

核心不依賴 FastAPI，可以直接在 Jupyter 或腳本中使用：

```python
from cube_solver import api

api.ensure_tables()  # 第一次會建表
sol = api.solve("R U R' F2 D", "cfop")
for stage in sol.stages:
    print(stage.name, stage.moves_standard, stage.length)

api.solve("R U R' U'", "optimal")  # 最佳解
api.solve("R U F2 D", "optimal", strategy="kociemba")  # 二階段法
api.solve("Sx Sx", "cfop", notation="mine")  # 自訂代號
api.solve("R U R' U R U2 R'", "optimal", allowed_moves="<R,U>")
api.solve("R U F2 D B", "cfop", allowed_moves="<U,R,F,L>", allow_rotations=True)
```

## 自訂解法與代號

**解法**放在 `src/cube_solver/methods/presets/*.yaml`，新增檔案即可，不需改程式：

```yaml
name: 我的解法
stages:
  - name: 十字
    solve: [DF, DR, DB, DL]
  - name: 前兩層
    solve: [DFR, FR, DRB, BR, DBL, BL, DLF, FL]
  - name: 頂層方向
    orient: [U-layer]
  - name: 完成
    solve: all
```

塊名用位置表示（`UFR`、`DF`…），層名 `U-layer`、`E-layer` 等是塊清單的簡寫。
每一段是一個搜尋目標，引擎一次搜出整段的最短解；想要更細的步驟就多寫幾段。
解法層級可加 `hold: z2`（先整顆轉 z2，白色朝下、綠色在前，塊名以轉完後的拿法稱呼）與 `display_order`（選單排序）。
內建的 LBL、CFOP、Roux 都以白色為底。
新增解法後重新啟動一次，讓它建立需要的表。

**自訂代號**放在 `src/cube_solver/notation/presets/*.yaml`（目前是範例 `mine.yaml`，請改成自己的習慣），
每次求解都重新讀取，修改後不需重啟：

```yaml
name: mine
aliases:
  A: "R"              # 一對一
  Sx: "R U R' U'"     # 一對多
```

頁面最上方的「轉動記號」設定會套用至打亂輸入、隨機打亂與解法文字，並記住選擇。
選擇自訂代號後，「隨機打亂」會先產生標準轉法，再依對照表做最長匹配；沒有對應的轉法仍顯示標準記號。
切換設定會轉換目前的打亂與已求出的解法，不改變方塊狀態，也不需要重新求解。
若輸入含未定義代號，會保留原文字與原設定並提示原因。Facelet 字串不受此設定影響。
修改 YAML 後重新整理頁面，即可更新前端的代號對照；求解時仍會重新讀取 YAML。

## API

| 方法 | 路徑 | 說明 |
| --- | --- | --- |
| GET | `/meta` | 解法、記號、可用代號對照（`notation_aliases`）、轉法清單，表是否就緒 |
| POST | `/solve` | 求解；`scramble` 與 `facelets` 二擇一 |

```bash
curl -X POST localhost:8000/solve -H 'content-type: application/json' \
  -d '{"scramble": "R U R'"'"' F2 D", "method": "cfop"}'
```

時限不在 UI 上設定，預設 60 秒（`timeout_s` 仍可在 API 或 `api.solve()` 指定）。

狀態碼：200 成功（超時但有部分結果時 `optimal: false` 或 `complete: false`）、408 超時且無解、
422 輸入不合法（`detail` 說明原因；代號錯誤時 `detail.token` 指出是哪一個）、503 表尚未建立。

## 前端與 cubing.js

前端是純 HTML/JS，不需要 Node。cubing.js 鎖定版本，版本號集中在
[`src/cube_solver/web/cubing-loader.js`](src/cube_solver/web/cubing-loader.js)；
它用 import map 從 jsDelivr 載入 npm 套件原本的 ES module（jsDelivr 的 `+esm` 版本會重複打包內部 chunk 而無法渲染，所以不用）。

執行過 `cube-solver vendor` 時改從 `web/vendor/` 載入本地檔。cubing.js 的隨機狀態打亂在 web worker 裡執行，
而 worker 無法使用 import map、也不能從 CDN 跨網域載入，所以：

- **CDN 模式**：「隨機打亂」改用 25 步隨機轉法
- **vendor 模式**（含 Docker image）：使用 cubing.js 的隨機狀態打亂

vendor 下來的檔案不進版控（cubing.js 授權為 MPL-2.0 或 GPL-3.0）。

## 架構

```text
web/（瀏覽器）→ server/app.py（FastAPI，只做轉接）→ api.solve()（核心唯一入口）
                                                    ├── notation/  記號：標準、自訂代號、x/y/z 視角
                                                    ├── engine/    通用階段引擎：YAML → 座標 → PDB → IDA*
                                                    ├── search/    IDA*、限定轉法、可解性、Kociemba、Korf
                                                    ├── tables/    move table、PDB 建立與快取
                                                    └── core/      CubieCube、facelet、座標
```

解法只是資料：`engine/`、`search/`、`core/` 中沒有任何解法名稱，所有解法都由 YAML 描述。
