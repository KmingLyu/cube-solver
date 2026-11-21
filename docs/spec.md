# 魔術方塊自動求解器 規格書（SDD）

2026-11-15 · 可名

## 1. 概述

本專案是一個 3x3 魔術方塊自動求解器：演算法用 Python，瀏覽器用 3D 動畫播放解法，可以一鍵啟動（uv 或 Docker Compose）。開發採用 SDD（Spec-Driven Development），AI agent 依本規格逐一實作里程碑。

**範圍**

- 第一版只支援 3x3x3
- 求解模式：整體最佳解、近似最佳解、分階段解（LBL / CFOP / Roux / 自訂）
- 不在範圍內：實體方塊辨識（相機）、其他階數、多人或帳號功能

**名詞定義**

| 名詞 | 定義 |
| --- | --- |
| Facelet | 54 張貼紙的表示法，字串順序 URFDLB，用於輸入與顯示 |
| Cubie | 20 顆可動塊（8 角、12 邊）的排列與方向表示法，用於內部運算 |
| HTM | Half Turn Metric，90° 與 180° 都算 1 步 |
| 座標（coordinate） | 把部分狀態壓成整數 index，用於查表 |
| Move table | `座標 × 轉法 → 新座標` 的查表 |
| PDB | Pattern database，某座標到復原狀態的最短距離表，作為 heuristic |
| Stage | 分階段求解中的一段，用 YAML 宣告哪些塊要達成什麼狀態；座標與 PDB 由引擎自動產生 |

## 2. 功能需求

七項功能需求中，FR-1、FR-3、FR-4、FR-5、FR-6 是核心需求。每項的驗收條件都要寫成 pytest 或手動驗證步驟。

### FR-1 整體最佳解（核心）

用 Korf 的 IDA\* 加 pattern database，保證找到 HTM 步數最少的解。

- 任何合法狀態都回傳 ≤ 20 步的解，套用後狀態為復原
- 已知最佳步數的測試狀態（例如打亂 n 步、n ≤ 10），回傳步數等於已知最佳值
- 超過 timeout 時回傳目前找到的最佳解，並標記 `optimal: false`

### FR-2 近似最佳解

用 Kociemba 二階段法快速求解整顆方塊。它是求解策略（`strategy: kociemba`），不是解法，只適用於 `solve: all` 的階段。

- 隨機狀態平均 1 秒內回傳解，步數 ≤ 24
- 有限定轉法（FR-5）時自動退回通用 IDA\*

### FR-3 分階段求解（核心）

每個解法是一份 stage 清單，每一段用 IDA\* 找該段最佳解。

- 一段就是一個搜尋目標：一次搜出達成整段目標的最短轉法，不得把一段再拆成小步分別搜尋（各小步最短、接起來不是整段最短，交界還會出現 `R R'` 這類互相抵銷的轉法）

- 程式不知道自己在跑哪一種解法：層先法、CFOP、Roux、自訂的任意中間狀態，都是同一種格式的 YAML preset，只描述要依序達成哪些狀態
- 內建 preset：`lbl`、`cfop`、`roux`、`optimal`（單一階段 `solve: all`）
- 新增或修改解法只改 YAML，不改任何程式碼
- 每段結束時，該段及前面所有段的目標都成立
- 回傳每段的名稱、轉法、步數

### FR-4 自訂轉法代號（核心）

使用者用 YAML 定義自己的代號，對應到標準記號。

- 支援一對一（`A → R`）與一對多（`Sx → R U R' U'`）
- 對照表可隨時修改：每次求解都重新讀取 preset，不需重啟
- 輸入的打亂可用自訂代號；輸出的解法同時提供自訂代號版與標準記號版
- 輸出反向對應用最長匹配，收不掉的保留標準記號
- 頁面上方獨立提供「轉動記號」設定（localStorage 記住選擇），套用至打亂輸入、隨機打亂與解法文字。隨機打亂先產生標準序列，再以所選對照表做最長匹配；未匹配者保留標準記號
- 切換記號時轉換現有打亂與已求出的解法，不改變打亂狀態、不重新求解；Facelet 輸入不受影響。若打亂包含無法轉換的代號或轉換後有歧義，保留原文字與原設定並提示原因
- 本版不支援的轉法（寬層轉、M/E/S）：對應到它們的自訂代號不用於輸出，該位置一律顯示標準記號；若出現在輸入的打亂中，回 422 並指出該 token
- 未定義的代號回 422，並指出是哪一個 token

### FR-5 限定轉法（核心）

求解時可以只允許部分轉法，例如 `<R,U>` 或白名單 `["R","U2","F"]`。

- 實際允許集合 = stage 的轉法 ∩ 使用者指定的轉法；交集為空就回 422
- 解法中不出現任何不允許的轉法
- **嚴格模式**（`allow_rotations: false`，預設）：只用允許的面轉搜尋；搜尋前先判斷可解性（sympy Schreier-Sims），不可解就回 422 並說明原因
- **整顆轉動模式**（`allow_rotations: true`）：用 x/y/z 把被禁止的面轉到允許的位置。例如禁用 B 時，B 改寫成 `y2` 加 F
    - 搜尋時不限制面，只套用角度限制（例如只用 90°），求出面轉步數最少的解
    - 再用動態規劃改寫：狀態是 24 種視角，成本是整顆轉動次數，找出插入最少整顆轉動的寫法
    - 只要允許至少一個面，改寫一定成功，不需要可解性檢查
    - 面轉步數保持最佳；整顆轉動另外計數，不保證「面轉 + 整顆轉動」合計最少
- 輸入的打亂可以含 x/y/z；notation 層會把它換算成後續面轉的重新對應，核心不需要知道視角

### FR-6 3D 動畫播放（核心）

瀏覽器用 cubing.js 的 `<twisty-player>` 顯示 3D 方塊。

- 可用滑鼠旋轉視角
- 控制：播放、暫停、上一步、下一步、速度
- 時間軸依 stage 分段，點選某段就跳到該段開頭
- 記號顯示可在介面切換：自訂代號、標準記號、兩者並列；選擇記在瀏覽器（localStorage），切換不需重新求解

### FR-7 輸入方式

- 打亂序列（標準或自訂代號）
- 隨機打亂（由前端 cubing.js 產生）
- 54 字元 facelet 字串
- 不合法狀態（奇偶、方向和不對、顏色數量錯誤）回 422，並說明是哪一項不合法

## 3. 非功能需求

| 編號 | 需求 | 說明 |
| --- | --- | --- |
| NFR-1 | 演算法用 Python | 使用者要藉此學習 Python：優先可讀性，加上 type hints 與 docstring；效能瓶頸才用 numpy / numba，且不改介面 |
| NFR-2 | Windows 一鍵啟動 | 雙擊 `start.bat` 就能從零跑起來，不預設本機已裝 Python |
| NFR-3 | Docker Compose 啟動 | `docker compose up -d` 就能跑起來，表的資料存在 volume |
| NFR-4 | 核心與介面解耦 | `cube_solver` 核心不 import FastAPI，可以單獨在 Jupyter 或 CLI 使用 |
| NFR-5 | 前端不需 build | 純 HTML/JS，不裝 Node；cubing.js 用 CDN 並鎖定版本號，離線需求由選配的 vendor 指令處理 |
| NFR-6 | 可測試 | 核心模組都有 pytest；每個里程碑結束時測試全綠 |
| NFR-7 | 求解可中斷 | 所有搜尋都接受 timeout，不卡住 server |
| NFR-8 | 本機使用 | 預設只聽 `127.0.0.1`，無認證；容器內聽 `0.0.0.0` |

## 4. 系統架構

系統分成三層：瀏覽器只呼叫兩支 API，FastAPI 只做轉接，所有演算法都在不依賴 web 的 Python 核心裡。

```text
┌──────────────────────────────────────────────────────────────┐
│ 瀏覽器（web/）                                                │
│ index.html · app.js · cubing.js twisty-player（3D 動畫）      │
└──────────────────────────────┬───────────────────────────────┘
                               │ HTTP / JSON：GET /meta、POST /solve
┌──────────────────────────────▼───────────────────────────────┐
│ server/app.py（FastAPI）                                      │
│ 解析輸入 → 呼叫 solve() → 回傳 JSON；同時 serve web/          │
└──────────────────────────────┬───────────────────────────────┘
                               │ solve(state, method, notation, allowed_moves, ...)
┌ cube_solver 核心（純 Python，不依賴 FastAPI）──────────────────┐
│ ┌───────────────────────────▼──────────────────────────────┐ │
│ │ api.py — solve() 唯一入口                                 │ │
│ └──────┬──────────┬───────────┬───────────┬──────────┬─────┘ │
│        ▼          ▼           ▼           ▼          ▼       │
│  notation/    engine/      search/     tables/     core/     │
│  標準記號     通用階段引擎  IDA*        move table  CubieCube │
│  自訂代號     讀 YAML      Kociemba    PDB 建立    facelet   │
│  frame        preset       Korf 可解性  快取        座標      │
└───────────────────────────────────────────┬──────────────────┘
                                            ▼
                                  data/*.npy（表的快取）
```

`api.py` 的 `solve()` 是核心唯一的對外入口；之後要接 CLI、Jupyter 或換掉 FastAPI，都不影響演算法。

### 目錄結構

```text
cube-solver/
├── start.bat                 # Windows 一鍵啟動（uv 或 docker）
├── pyproject.toml            # Python 3.12、套件、cube-solver 指令入口
├── uv.lock / .python-version
├── Dockerfile / compose.yaml / compose.dev.yaml / .dockerignore
├── AGENTS.md                 # agent 規範，指向 docs/spec.md
├── docs/spec.md              # 本規格書
├── src/cube_solver/
│   ├── __main__.py           # 入口：檢查建表 → 啟動 server → 開瀏覽器
│   ├── core/                 # CubieCube、facelet、合法性
│   ├── notation/             # 標準記號、自訂代號 mapping、frame、presets/*.yaml
│   ├── tables/               # move table、PDB 的存讀與快取
│   ├── search/               # IDA*、moveset、reachability、kociemba、optimal
│   ├── engine/               # 通用階段引擎：stage、coord_builder、pdb_builder、runner
│   ├── methods/presets/      # lbl.yaml、cfop.yaml、roux.yaml、optimal.yaml
│   ├── api.py                # solve()
│   ├── server/app.py         # FastAPI
│   └── web/                  # index.html、app.js、style.css
├── data/                     # 產生的表（gitignore）
└── tests/
```

## 5. 模組規格

核心只認標準 18 種轉法（U U2 U' … B'），其他記號都在 `notation/` 層轉換。

### core/

- `CubieCube`：`cp[8]`、`co[8]`（0/1/2）、`ep[12]`、`eo[12]`（0/1）
- `multiply(a, m)`：對狀態 `a` 套用轉法 `m`；6 個基本轉法定義為常數，2、3 次轉就是重複套用
- 方向慣例：U/D 不改方向；F/B/L/R 使 4 顆角塊依序 +1 +2 +1 +2；只有 F/B 翻邊
- `validate()`：排列奇偶一致、`sum(co) % 3 == 0`、`sum(eo) % 2 == 0`，失敗時丟出具名例外
- `facelet.py`：54 字元字串 ↔ `CubieCube`
- `coords.py`：各種座標函式（corner orientation、edge orientation、cross edges、UD-slice 等）

### notation/

- `standard.py`：`parse("R U' F2") -> list[Move]`、`format(moves) -> str`
- `mapping.py`：讀取 `presets/*.yaml`；`expand(tokens)` 展開成標準記號；`collapse(moves)` 用最長匹配轉回自訂代號
- `frame.py`：24 種視角與 x/y/z 的換算表；`strip_rotations(moves)` 把打亂中的整顆轉動換算掉；`with_rotations(moves, allowed_faces)` 用動態規劃插入最少的整顆轉動
- preset 格式：`name` + `aliases: {代號: "標準序列"}`
- 整個 notation 層只做序列轉換，不碰 `CubieCube`

### tables/

- `movetable.py`：由 `core` 產生每個座標的 move table（numpy array）
- `pdb.py`：從復原狀態做 BFS 建 PDB，每筆 4 bit，存成 `data/*.npy`
- `registry.py`：統一載入，缺表時建立並顯示進度；request 中不建表

### search/

- `ida.py`：通用 `ida_star(start, goal, moves, h, timeout)`；剪枝規則：同面不連續、對面只允許一種順序
- `moveset.py`：解析 `"<R,U>"` 或白名單 → `MoveSet`
- `reachability.py`：用 sympy 判斷狀態是否在該 MoveSet 生成的群內
- `kociemba.py`：二階段法（FR-2）
- `optimal.py`：Korf，`h = max(角塊 PDB, 邊塊 PDB A, 邊塊 PDB B)`（FR-1）

### engine/ 與 methods/

解法是資料，不是程式。`engine/` 只認得「階段」這個通用概念，`methods/presets/*.yaml` 描述各解法要依序達成哪些狀態。

- `engine/stage.py`：把 YAML 的一段解析成 `Stage(name, targets, moves)`
- `engine/coord_builder.py`：依塊清單自動產生座標與 move table
- `engine/pdb_builder.py`：自動建 PDB，以定義內容的 hash 當快取 key；塊太多時自動拆成多組 PDB（每組 ≤ 600 萬狀態），heuristic 取最大值
    - 某種塊（角或邊）全部在目標中時，改用「所有位置的方向」（角 3^7、邊 2^11）加上 solve 塊的位置，稱為 full 模式
    - 預建的大型 PDB（Korf 的角塊表與兩張 6 邊表）只要其目標被本段目標蘊含，也一併用於 heuristic（通用規則，與解法無關）
    - 載入後所有 PDB 放在同一塊連續記憶體（arena），搜尋時只傳 offset，避免多執行緒下的參考計數競爭
- `engine/runner.py`：依序執行各段；每段目標 = 本段 + 前面所有段（累積）
- IDA* 每一輪依開頭兩步把搜尋樹切成子樹，以 numba `nogil` 函式在執行緒池中並行搜尋；同一輪找到的解都是最佳解
- `methods/presets/`：`lbl.yaml`、`cfop.yaml`、`roux.yaml`、`optimal.yaml`
- `solve: all` 的階段可以改用預建的 Korf 大型 PDB（`strategy: ida`）或 Kociemba（`strategy: kociemba`）

解法層級的欄位（與 `stages` 同層）：

| 欄位 | 說明 |
| --- | --- |
| `name` | 解法名稱，顯示用 |
| `hold` | 開始解之前的整顆轉動，例如 `z2`（白色朝下、綠色在前）；以下各段的塊名與 `moves` 都以轉完後的拿法稱呼。只能用不改變上下、前後軸的 `x2`、`y2`、`z2`，否則 `orient` 的意義會變。輸出的解法第一段以這個轉動開頭 |
| `display_order` | 前端選單排序，小的在前 |

內建解法的選單順序：最佳解、LBL、CFOP、Roux；LBL、CFOP、Roux 都以白色為底（`hold: z2`）。

Stage 欄位：

| 欄位 | 說明 |
| --- | --- |
| `name` | 階段名稱，顯示用 |
| `solve` | 塊清單或 `all`：位置與方向都要對 |
| `orient` | 塊清單或層名：只要方向對 |
| `moves` | 該段允許的轉法，選填，預設全部 |

塊名用位置表示：角塊 `UFR`、`DFR`…，邊塊 `UF`、`FR`…；`U-layer` 這類層名是塊清單的簡寫。

```yaml
name: CFOP
stages:
  - name: Cross
    solve: [DF, DR, DB, DL]
  - name: F2L
    solve: [DFR, FR, DRB, BR, DBL, BL, DLF, FL]
  - name: OLL
    orient: [U-layer]
  - name: PLL
    solve: all
```

Roux 在支援 M 轉之前，LSE 不設 `moves` 限制。

### api.py（核心唯一入口）

`solve(state, method, notation="standard", allowed_moves=None, allow_rotations=False, strategy="ida", timeout_s=60) -> Solution`

- `Solution`：`method`、`stages: list[StageResult]`、`total_length`、`rotations`、`elapsed_ms`、`optimal: bool`、`complete: bool`、`scramble_standard: str | None`
    - `optimal`：整個解保證為整體最佳（只有單一 `solve: all` 階段且完整搜尋時為 true）
    - `complete`：是否完成所有階段；超時時可能只完成前幾段
    - `scramble_standard`：打亂換算成標準記號（含 x/y/z），前端當作播放起點；facelet 輸入時為 null
- `state` 可以是 `CubieCube`、54 字元 facelet 字串或打亂序列；打亂可用自訂代號與 x/y/z，解法以打亂結束時的視角表示
- `StageResult`：`name`、`moves`（使用者記號）、`moves_standard`、`length`

### server/ 與 web/

- `server/app.py`：FastAPI，只做輸入解析、呼叫 `solve()`、包成 JSON；`/solve` 用 `def`，讓 FastAPI 丟進 threadpool
- `web/index.html` + `app.js`：打亂輸入、隨機打亂、解法 / 記號下拉、限定轉法勾選、求解按鈕、`<twisty-player>`、分段時間軸、解法列表
- cubing.js 載入：CDN 網址寫死版本號（jsDelivr 的 `cubing@<版本>`），版本號放在單一設定處 `web/cubing-loader.js`；它產生 import map，直接載入 npm 套件 `dist/` 中的 ES module，相依的 three、random-uint-below 也鎖定版本（不用 jsDelivr `+esm`：它會重複打包內部 chunk，導致 custom element 重複註冊而無法渲染）；`web/vendor/` 有本地檔時優先載入本地檔，沒有就用 CDN（M8）
- `cube-solver vendor`（選配）：用 Python 從 npm registry 下載同一版本的套件壓縮檔（驗證 sha512），解到 `web/vendor/<套件>@<版本>/`，不需要 Node；並把 bare import 改寫成相對路徑，讓 web worker 也能離線使用。server 以 `GET /vendor-config.js` 告訴前端有哪些本地套件
- 隨機打亂：cubing.js 的隨機狀態打亂在 web worker 中執行，worker 不支援 import map 也不能跨網域載入，因此只在 vendor 模式可用；CDN 模式改用前端產生的 25 步隨機轉法

## 6. API 規格

API 只有兩支，其餘路徑都是靜態前端。

### GET /meta

回傳前端下拉選單需要的資料。

```json
{
  "methods": [{"id": "cfop", "name": "CFOP", "stages": ["Cross", "F2L", "OLL", "PLL"]}],
  "optimal_methods": ["optimal"],
  "notations": ["standard", "mine"],
  "notation_aliases": {"standard": {}, "mine": {"Sx": ["R", "U", "R'", "U'"]}},
  "moves": ["U", "U2", "U'", "..."],
  "tables_ready": true
}
```

`optimal_methods`：只有一段且為 `solve: all` 的解法 id，這類解法的 `optimal` 才有「已證明最短」的意義；
前端據此在超時時說明「回傳的是 Kociemba 的解，未證明最短」。

`notation_aliases`：各記號 preset 的可用代號 → 標準 token 陣列，排除本版不支援的轉法，讓前端轉換打亂與解法文字。
每次取得 `/meta` 都重新讀取 YAML；修改 YAML 後重新整理頁面，即可更新前端對照。

記號設定的手動驗收：

1. 在代號 YAML 定義 `右: "R"`、`上: "U"`、`右上: "R U"`，重新整理頁面並選取該記號。
2. 輸入 `R U F2`，切到標準記號再切回自訂，應顯示 `右上 F2`；切回標準應為 `R U F2`。
3. 點「隨機打亂」，凡可匹配的序列應使用自訂代號，其他保留標準記號；切換前後序列展開應完全相同。
4. 求解後切換記號，解法文字應更新，網路不應發出新的 `/solve`，動畫使用的標準序列保持相同。
5. 重新整理應保留記號選擇；輸入未定義代號後切換設定，應提示錯誤並保留原輸入與原選擇；Facelet 字串不得被轉換。

### POST /solve

請求：`scramble` 與 `facelets` 二擇一，其餘欄位選填。

```json
{
  "scramble": "R U R' F2 D",
  "facelets": null,
  "method": "cfop",
  "strategy": "ida",
  "notation": "standard",
  "allowed_moves": "<R,U,F>",
  "allow_rotations": false,
  "timeout_s": 60
}
```

`method` 是 preset 名稱（對應 `methods/presets/*.yaml`）；`strategy` 為 `ida`（預設）或 `kociemba`，後者只用於 `solve: all` 的階段。

回應：

```json
{
  "method": "cfop",
  "optimal": false,
  "stages": [
    {"name": "Cross", "moves": "D' F2", "moves_standard": "D' F2", "length": 2}
  ],
  "total_length": 52,
  "rotations": 0,
  "elapsed_ms": 812,
  "complete": true,
  "scramble_standard": "R U R' F2 D"
}
```

`length` 與 `total_length` 只算面轉（HTM）；`rotations` 是整顆轉動次數。

| 狀態碼 | 情況 |
| --- | --- |
| 200 | 成功；超時但有部分結果時也回 200，`optimal: false` |
| 408 | 超時且沒有任何解 |
| 422 | 狀態不合法、代號未定義、限定轉法下不可解、轉法交集為空；`detail` 帶原因（代號錯誤時為 `{"message", "token"}`） |
| 503 | 表尚未建立完成 |

## 7. 環境與啟動

日常開發用 uv，展示、給別人跑用 Docker Compose；兩種方式共用同一個入口 `cube-solver`，只靠環境變數切換行為。

### 環境變數

| 變數 | 本機預設 | Docker | 說明 |
| --- | --- | --- | --- |
| `HOST` | `127.0.0.1` | `0.0.0.0` | 監聽位址 |
| `PORT` | `8000` | `8000` | 被佔用時，本機模式自動改用下一個可用埠 |
| `OPEN_BROWSER` | `true` | `false` | 啟動後自動打開瀏覽器 |
| `DATA_DIR` | `./data` | `/app/data` | 表的存放位置 |

### 流程 A：uv（預設）

雙擊 `start.bat`：

1. 檢查 uv，沒有就用官方 PowerShell 腳本自動安裝
2. `uv sync`：依 `.python-version`（3.12）自動下載 Python，建 `.venv`，依 `uv.lock` 安裝套件
3. `uv run cube-solver`：檢查並建表 → 啟動 uvicorn → 開瀏覽器

開發指令：

- `uv run cube-solver --dev`：程式改了自動重啟
- `uv run pytest`：跑測試
- `uv run cube-solver build-tables`：只建表
- `uv run cube-solver vendor`：下載 cubing.js 到本地，支援完全離線（選配）

### 流程 B：Docker Compose

- `start.bat docker` 或 `docker compose up -d`，再開 `http://localhost:8000`
- `Dockerfile`：基底 `ghcr.io/astral-sh/uv:python3.12-bookworm-slim`；先複製 `pyproject.toml` 與 `uv.lock` 做 `uv sync --frozen`，再複製原始碼，吃到 layer cache；build 時執行 vendor 指令，image 本身即可離線
- `compose.yaml`：port `8000:8000`、named volume 掛 `/app/data`、healthcheck 打 `GET /meta`
- `compose.dev.yaml`：bind mount `src/`，搭配 `--dev` 自動 reload
- 看建表進度：`docker compose logs -f`；清除表重建：`docker compose down -v`

### Windows 注意事項

- Docker 需要 Docker Desktop + WSL2；Korf 的 PDB 很吃記憶體，可能要在 `.wslconfig` 調高上限
- bind mount 在 Windows 檔案系統上較慢，開發優先用 uv

## 8. 里程碑與驗收

依序實作，前一個里程碑驗收通過才進下一個。M5 的三份 preset 最後一段都是 `solve: all`，需要 M6/M7 的策略，所以實際完成順序為 M6 → M7 → M5。每個里程碑結束時，`uv run pytest` 全綠，而且 `start.bat` 仍能一鍵啟動。

| 里程碑 | 內容 | 對應需求 | 驗收條件 |
| --- | --- | --- | --- |
| M1 骨架 | uv 專案、`start.bat`、FastAPI、靜態頁面 | NFR-2、NFR-5 | 乾淨的 Windows 雙擊 `start.bat`，瀏覽器出現一顆可旋轉的靜止 3D 方塊；cubing.js 網址鎖定版本號 |
| M2 core | `CubieCube`、轉法、facelet、合法性、標準記號 | FR-7 | 任意打亂加上其反序會回到復原；每個基本轉法套 4 次會回到原狀；facelet 來回轉換一致 |
| M3 第一個 stage | 通用階段引擎（自動座標、PDB）、IDA\*、用 YAML 定義 Cross、`/solve`、前端播放 | FR-3、FR-6 | 隨機打亂的 Cross 解 ≤ 8 步且為該段最佳；畫面上播放後十字完成（Cross 只做為測試用 preset，放在 `tests/presets/`，不出現在產品的解法清單） |
| M4 代號與限定 | notation mapping、MoveSet、reachability、frame | FR-4、FR-5 | 自訂代號來回轉換一致；限定 `<R,U>` 時解法只含 R/U；不可解狀態在 1 秒內回 422；禁用 B、D 且允許整顆轉動時，解法不含 B、D，且在 cubing.js 播放後復原 |
| M5 分階段解法 | lbl、cfop、roux 三份 YAML preset；分段時間軸 | FR-3、FR-6 | 只新增 YAML、不改程式；100 個隨機打亂全部解開，每段結束時該段與前段目標成立 |
| M6 Kociemba | 二階段法、表的自動建立 | FR-2 | 100 個隨機打亂平均 < 1 秒、步數 ≤ 24 |
| M7 Korf | 角塊與邊塊 PDB、optimal 求解、必要時加 numba | FR-1、NFR-1 | 已知最佳步數的測試集全部符合；timeout 時回傳部分結果 |
| M8 Docker | `Dockerfile`、`compose.yaml`、`compose.dev.yaml` | NFR-3 | `docker compose up -d` 後功能與本機相同；重建容器不重建表；斷網時頁面仍能顯示 3D 方塊 |

## 9. AI agent 開發規範

本文件是唯一的規格來源：agent 一次只做一個里程碑，規格沒寫的事先問，不自行發揮。

**工作流程（每個里程碑）**

1. 讀對應的 FR / NFR 與驗收條件，列出要改的檔案與介面，給使用者確認
2. 先寫測試（驗收條件 → pytest），再實作
3. 跑 `uv run pytest` 與 `ruff check`，全綠才算完成
4. 更新 `README.md` 的使用說明，以及本規格中有變動的地方
5. 一個里程碑一個 commit（或一個 PR），訊息開頭寫里程碑編號，例如 `M3: cross stage`

**程式風格**

- Python 3.12、全面 type hints、公開函式寫 docstring；註解與 docstring 用繁體中文，識別字用英文
- 以可讀性優先（使用者要學習）：演算法關鍵步驟加註解說明「為什麼」
- 格式與 lint：ruff；不引入本規格未列的套件，需要時先問
- `cube_solver` 核心不得 import FastAPI 或任何 web 套件（NFR-4）

**禁止事項**

- 不得修改或刪除已通過的測試來讓新程式通過
- 不得在 request 處理中建表
- 不得把產生的表（`data/`）或 `.venv` 進版控
- 效能優化不得改變 `solve()` 與 API 的介面
- `engine/`、`search/`、`core/` 中不得出現任何解法名稱（如 cfop、roux），也不得有針對特定解法的分支；解法只存在於 YAML preset

## 10. 待確認事項

**時限**：UI 不提供設定；`solve()` 與 `/solve` 的預設為 60 秒（`api.DEFAULT_TIMEOUT_S`）。
CFOP 的 F2L 整段搜尋實測最慢約 29 秒，60 秒留一倍餘裕。最佳解（Korf）對隨機狀態常無法在 60 秒內證明最短，此時回傳 Kociemba 的解並標記 `optimal: false`。

**之後可優化（暫不做，記錄備查）**：

- [ ] F2L 這類大目標的 heuristic 太弱：十字完成後 PDB 估 6～8 步、實際 13～15 步，IDA* 要多搜 6～7 層。可行方向：
  - 自動切分時依「角塊 + 對應邊塊」配對分組（目前會把 DFR 與 FR 拆到不同表）
  - 針對大目標放寬 `COMPONENT_SIZE_CAP`，建更大、更準的表（代價：建表時間與硬碟空間）
  - 加入 additive / 對稱 PDB 等更強的 heuristic
- [ ] 優化後重新量測 100 個隨機狀態的最慢耗時，把預設時限調回較小的值

**已決定**：套件除本文件列出者外，另用 pyyaml（讀 YAML preset）與 httpx（僅測試）。本版不支援中間層（M/E/S、寬層轉），以免修改核心定義。支援整顆轉動（x/y/z），全部在 notation 層處理，核心仍只有 18 種面轉。自訂代號與標準記號的顯示在 UI 切換。cubing.js 用 CDN 並鎖定版本，離線需求由選配的 vendor 指令處理。

- [ ] 提供自訂代號的初版對照表，放進 `notation/presets/mine.yaml`（之後可隨時修改）；目前是範例（Sx、Sl、Su 等）
- [ ] Roux 的 LSE 是否需要真正的 M 轉？需要的話，在 core 加上中心朝向（24 種），其他模組不受影響
- [ ] 若要把 vendor 下來的 cubing.js 放進 repo，先確認其授權條款
