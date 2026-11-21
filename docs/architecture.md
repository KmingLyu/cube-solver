# 魔術方塊自動求解器 架構總覽

2026-11-15 · 可名（2026-11-21 起規格改由 OpenSpec 管理）

> **規格（需求與驗收情境）在 [`openspec/specs/`](../openspec/specs/)，那裡是唯一的規格來源。**
> 本文件只保留總覽、名詞、架構圖、目錄結構、里程碑歷史與待確認事項，不含規範性需求。

## 1. 概述

本專案是一個 3x3 魔術方塊自動求解器：全部用 Python 實作的桌面程式，演算法加上 PySide6 視窗與 pyqtgraph 3D 動畫，以 PyInstaller 打包成 Mac／Windows 安裝檔。開發採用 SDD（Spec-Driven Development）。

2026-11-21 的 `desktop-app` change 把原本的網頁版（FastAPI ＋ cubing.js）與 Docker 換成桌面程式；`web-ui`、`http-api`、`deployment` 三個 capability 隨之移除，由 `desktop-ui`、`desktop-packaging` 取代。

**範圍**

- 第一版只支援 3x3x3
- 求解模式：整體最佳解、近似最佳解、分階段解（LBL / CFOP / Roux / 自訂）
- 不在範圍內：實體方塊辨識（相機）、其他階數、多人或帳號功能

**規格對照**（原 `docs/spec.md` 的需求編號 → OpenSpec capability）

| 原編號 | capability |
| --- | --- |
| FR-1 整體最佳解 | `optimal-solving` |
| FR-2 近似最佳解 | `kociemba-solving` |
| FR-3 分階段求解 | `staged-solving` |
| FR-4 自訂轉法代號 | `custom-notation`、`web-ui`（記號設定） |
| FR-5 限定轉法 | `move-restriction` |
| FR-6 3D 動畫播放 | `web-ui`（現為 `desktop-ui`） |
| FR-7 輸入方式 | `web-ui`（現為 `desktop-ui`）、`cube-model`（合法性） |
| NFR-1、NFR-4、NFR-6 | `architecture` |
| NFR-2、NFR-3 | `deployment`（現為 `desktop-packaging`） |
| NFR-5 | `web-ui`（已移除：不再有網頁前端） |
| NFR-7 | `solve-api` |
| NFR-8 | `http-api`（已移除：不再監聽網路埠） |
| 第 5 節模組規格 | `cube-model`、`custom-notation`、`pruning-tables`、`staged-solving`、`solve-api` |
| 第 6 節 API 規格 | `http-api`（已移除，改用 `solve-api`） |
| 第 7 節環境與啟動 | `deployment`（現為 `desktop-packaging`） |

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

## 2. 系統架構

系統分成兩層：桌面介面只透過 `api.py` 使用演算法，所有演算法都在不依賴介面套件的 Python 核心裡。

```text
┌──────────────────────────────────────────────────────────────┐
│ gui/（PySide6 ＋ pyqtgraph）                                  │
│ main_window · cube_view（3D）· player · cube_model · startup  │
│ 求解在背景執行緒（QThread）；numba nogil 期間視窗照常回應     │
└──────────────────────────────┬───────────────────────────────┘
                               │ solve(state, method, notation, allowed_moves, ...)
┌ cube_solver 核心（純 Python，不依賴介面套件）──────────────────┐
│ ┌───────────────────────────▼──────────────────────────────┐ │
│ │ api.py — solve()、random_scramble() 與查詢函式            │ │
│ └──────┬──────────┬───────────┬───────────┬──────────┬─────┘ │
│        ▼          ▼           ▼           ▼          ▼       │
│  notation/    engine/      search/     tables/     core/     │
│  標準記號     通用階段引擎  IDA*        move table  CubieCube │
│  自訂代號     讀 YAML      Kociemba    PDB 建立    facelet   │
│  frame        preset       Korf 可解性  快取        座標      │
└───────────────────────────────────────────┬──────────────────┘
                                            ▼
                     <使用者資料夾>/*.npy（表）、numba-cache/、settings.ini
```

`api.py` 的 `solve()` 是核心唯一的對外入口；之後要接 CLI、Jupyter 或換掉桌面介面，都不影響演算法。

### 目錄結構

```text
cube-solver/
├── pyproject.toml            # Python 3.12、套件、cube-solver 指令入口
├── uv.lock / .python-version
├── AGENTS.md                 # agent 規範與開發流程
├── openspec/
│   ├── config.yaml           # OpenSpec 設定（語言、規則）
│   ├── specs/<capability>/   # 規格：唯一的規格來源
│   └── changes/              # 進行中的變更；完成後移到 changes/archive/
├── docs/architecture.md      # 本文件
├── packaging/                # PyInstaller 設定、Mac／Windows 打包腳本、Inno Setup 設定
├── src/cube_solver/
│   ├── __main__.py           # 入口：開視窗、build-tables、--self-test
│   ├── paths.py              # 資料位置（DATA_DIR／使用者資料夾）與 numba 快取位置
│   ├── core/                 # CubieCube、facelet、合法性
│   ├── notation/             # 標準記號、自訂代號 mapping、frame、presets/*.yaml
│   ├── tables/               # move table、PDB 的存讀與快取
│   ├── search/               # IDA*、moveset、reachability、kociemba、optimal
│   ├── engine/               # 通用階段引擎：stage、coord_builder、pdb_builder、runner
│   ├── methods/presets/      # lbl.yaml、cfop.yaml、roux.yaml、optimal.yaml
│   ├── colors/               # 顏色配置（拿法）：scheme.py、presets/*.yaml
│   ├── api.py                # solve()、random_scramble()
│   └── gui/                  # 主視窗、3D view、播放邏輯、顯示模型、啟動進度、設定
├── data/                     # 開發時可用 DATA_DIR=./data 存表（gitignore）
└── tests/
```

## 3. 里程碑歷史

M1～M8 已在導入 OpenSpec 前完成，各自的驗收條件已轉成 `openspec/specs/` 中的 Scenario。實際完成順序為 M6 → M7 → M5（M5 的 preset 最後一段需要 M6/M7 的策略）。

| 里程碑 | 內容 | 驗收條件所在 capability |
| --- | --- | --- |
| M1 骨架 | uv 專案、`start.bat`、FastAPI、靜態頁面 | `deployment`、`web-ui` |
| M2 core | `CubieCube`、轉法、facelet、合法性、標準記號 | `cube-model` |
| M3 第一個 stage | 通用階段引擎、IDA*、Cross、`/solve`、前端播放 | `staged-solving` |
| M4 代號與限定 | notation mapping、MoveSet、reachability、frame | `custom-notation`、`move-restriction` |
| M5 分階段解法 | lbl、cfop、roux preset；分段時間軸 | `staged-solving`、`web-ui` |
| M6 Kociemba | 二階段法、表的自動建立 | `kociemba-solving` |
| M7 Korf | 角塊與邊塊 PDB、optimal 求解、numba | `optimal-solving` |
| M8 Docker | `Dockerfile`、`compose.yaml`、`compose.dev.yaml` | `deployment`（已由 `desktop-app` 移除） |

之後的工作都以 OpenSpec change 進行（見 `AGENTS.md`）：

| change | 內容 |
| --- | --- |
| `desktop-app` | 網頁版與 Docker 換成 PySide6 桌面程式、PyInstaller 打包 |
| `custom-colors-and-reset-view` | 自訂顏色配置（拿法，自訂時不套用解法的 hold）、重設視角按鈕 |

## 4. 待確認事項

**時限**：介面不提供設定；`solve()` 的預設為 60 秒（`api.DEFAULT_TIMEOUT_S`）。
CFOP 的 F2L 整段搜尋實測最慢約 29 秒，60 秒留一倍餘裕。最佳解（Korf）對隨機狀態常無法在 60 秒內證明最短，此時回傳 Kociemba 的解並標記 `optimal: false`。

**之後可優化（暫不做，記錄備查）**：

- [ ] F2L 這類大目標的 heuristic 太弱：十字完成後 PDB 估 6～8 步、實際 13～15 步，IDA* 要多搜 6～7 層。可行方向：
  - 自動切分時依「角塊 + 對應邊塊」配對分組（目前會把 DFR 與 FR 拆到不同表）
  - 針對大目標放寬 `COMPONENT_SIZE_CAP`，建更大、更準的表（代價：建表時間與硬碟空間）
  - 加入 additive / 對稱 PDB 等更強的 heuristic
- [ ] 優化後重新量測 100 個隨機狀態的最慢耗時，把預設時限調回較小的值

**已決定**：本版不支援中間層（M/E/S、寬層轉），以免修改核心定義。支援整顆轉動（x/y/z），全部在 notation 層處理，核心仍只有 18 種面轉。自訂代號與標準記號的顯示在介面切換。3D 顯示用 `gui/cube_model.py` 的貼紙模型（支援 x/y/z），不依賴外部 JavaScript 套件。

- [ ] 提供自訂代號的初版對照表，放進 `notation/presets/mine.yaml`（之後可隨時修改）；目前是範例（Sx、Sl、Su 等）
- [ ] Roux 的 LSE 是否需要真正的 M 轉？需要的話，在 core 加上中心朝向（24 種），其他模組不受影響
