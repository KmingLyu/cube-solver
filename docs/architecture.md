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
| Stage | 分階段求解中的一段，用貼紙遮罩宣告要到達的狀態；座標與 PDB 由引擎自動產生 |
| 貼紙遮罩 | 54 格的目標描述：大寫＝指定顏色、小寫＝塊含有該色、`*`＝方向正確、`?`＝不管 |

## 2. 系統架構

系統分成兩層：桌面介面只透過 `api.py` 使用演算法，所有演算法都在不依賴介面套件的 Python 核心裡。

```text
┌──────────────────────────────────────────────────────────────┐
│ gui/（PySide6 ＋ pyqtgraph）                                  │
│ main_window · 各頁 widget · preferences · theme · cube_view   │
│ player · stage_text · cube_model · startup                    │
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
│   ├── notation/             # 標準記號、自訂代號 mapping、括號群組 grouping、frame、presets/*.yaml
│   ├── tables/               # move table、PDB 的存讀與快取
│   ├── search/               # IDA*、moveset、reachability、kociemba、optimal
│   ├── engine/               # 通用階段引擎：stage、mask（貼紙遮罩）、coord_builder、pdb_builder、runner
│   ├── methods/presets/      # lbl.yaml、cfop.yaml、roux.yaml、optimal.yaml
│   ├── colors/               # 顏色配置（拿法）：scheme.py、presets/*.yaml
│   ├── api.py                # solve()、random_scramble()
│   └── gui/                  # 主視窗（選單、兩頁）、各頁 widget（prepare_page、solve_bar、
│                             # solution_panel、playback_bar）、顏色編輯器（facelet_editor）、
│                             # 偏好設定、主題（theme）、圖示、
│                             # 3D view、播放邏輯、解法文字、顯示模型、啟動進度、設定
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
| `app-icon` | App 圖示 |
| `sticker-mask-targets` | 解法目標改用貼紙遮罩（唯一寫法）、各段不累積、指定狀態（花樣）、Kociemba 只用於單一狀態 |
| `ui-redesign` | 介面改版：選單列與快捷鍵、偏好設定視窗、「準備方塊／求解」兩頁、即時預覽、可點選的步驟、主題（跟隨系統淺／深色）、不用框線分組 |
| `resizable-panes` | 左欄寬度可拖拉（分隔線滑過才出現）、左欄可收起（⌘\）、求解設定可摺疊成一行摘要、細捲軸 |
| `facelet-editor` | 顏色編輯器取代 facelet 字串欄：十字展開圖與色票、拖曳上色、即時檢查、從打亂載入、「編輯」選單的復原與複製／貼上 facelet |

## 4. 待確認事項

**時限**：介面不提供設定；`solve()` 的預設為 60 秒（`api.DEFAULT_TIMEOUT_S`）。
CFOP 的 F2L 整段搜尋實測最慢約 29 秒，60 秒留一倍餘裕。最佳解（Korf）對隨機狀態常無法在 60 秒內證明最短，此時回傳 Kociemba 的解並標記 `optimal: false`。

**之後可優化（暫不做，記錄備查）**：

- [ ] F2L 這類大目標的 heuristic 太弱：十字完成後 PDB 估 6～8 步、實際 13～15 步，IDA* 要多搜 6～7 層。可行方向：
  - 自動切分時依「角塊 + 對應邊塊」配對分組（目前會把 DFR 與 FR 拆到不同表）
  - 針對大目標放寬 `COMPONENT_SIZE_CAP`，建更大、更準的表（代價：建表時間與硬碟空間）
  - 加入 additive / 對稱 PDB 等更強的 heuristic
- [ ] 優化後重新量測 100 個隨機狀態的最慢耗時，把預設時限調回較小的值
- [ ] 貼紙遮罩沒有列舉順序，F2L 的表分組與改版前不同，F2L 約慢 1.37 倍（20 個狀態總和 45.5 → 62.6 秒）；可與上面「角塊 + 對應邊塊配對分組」一起處理

**之後可做的介面功能（2026-12-06，ui-redesign 時提出）**：

- [ ] **求解中取消**：目前背景求解無法中斷；要做必須讓搜尋迴圈定期檢查取消旗標（牽動 `search/`），介面再加「取消」按鈕

**待決定（2026-11-22，sticker-mask-targets 實作時提出）**：

- [ ] **Roux LSE 用 IDA* 很慢**：多段解法的最後一段（整顆復原）固定用 IDA*（Korf）。同一組 20 個隨機狀態，Roux 全程中位數 0.9 秒、平均 3.4 秒，2 次超過 10 秒（12.8、38.3 秒，LSE 14～15 步）；每多 1 步約慢 3～9 倍，16 步以上推估數分鐘到數小時（未實測）。目前靠 60 秒時限保底（超時改回傳 Kociemba 的解，約 20 步）。選項：維持 IDA*，或 IDA* 跑 N 秒仍未證明最短就改用 Kociemba（N = 3 秒時 20 個中有 3 個會變成約 20 步）
- [ ] **LSE 理論上最多幾步**：角塊與兩個區塊完成後約 11,520 種狀態，最大步數未知（≤ 20）。可在背景逐一求最佳解算出精確值（可能需數小時），再決定上面的時限
- [ ] **CFOP 是否可能超過 1 分鐘**：實測最慢 18.9 秒（20 個）、約 29 秒（100 個），瓶頸在 F2L；極少數 F2L 需要較多步時可能超時並只回傳部分階段。改善屬於上面的搜尋優化。LBL 實測最慢約 1.6 秒，風險極低
- [ ] **空白打亂按「求解」**：目前把空白視為復原狀態，每段回報 0 步、「完成：0 步」，容易誤會。建議：打亂與 Facelet 都空白時不求解，提示「請先輸入打亂，或按『隨機打亂』」；有輸入但剛好是復原狀態（例如 `R R'`）時維持顯示 0 步

**之後另開 change（已討論的方向）**：

- [ ] 選到新解法時自動建表，不需重新啟動（背景建表並顯示進度）
- [ ] 介面上直接指定目的地（起點＝打亂、終點＝輸入的狀態）
- [ ] 使用者 preset 資料夾（放在使用者資料夾、與內建 preset 合併）與 UI 匯入、開啟資料夾

**已決定**：本版不支援中間層（M/E/S、寬層轉），以免修改核心定義。支援整顆轉動（x/y/z），全部在 notation 層處理，核心仍只有 18 種面轉。自訂代號與標準記號的顯示在介面切換。3D 顯示用 `gui/cube_model.py` 的貼紙模型（支援 x/y/z），不依賴外部 JavaScript 套件。

- [ ] 提供自訂代號的初版對照表，放進 `notation/presets/mine.yaml`（之後可隨時修改）；目前是範例（Sx、Sl、Su 等）
- [ ] Roux 的 LSE 是否需要真正的 M 轉？需要的話，在 core 加上中心朝向（24 種），其他模組不受影響
