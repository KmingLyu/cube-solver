# cube-solver

3x3 魔術方塊自動求解器：全部用 Python 實作的桌面程式（演算法 + PySide6 介面 + 3D 動畫），Mac 與 Windows 都能安裝後直接啟動。規格見 [`openspec/specs/`](openspec/specs/)，架構總覽見 [`docs/architecture.md`](docs/architecture.md)。

- **整體最佳解**：Korf 的 IDA* + pattern database，保證最少步數（HTM）
- **近似最佳解**：Kociemba 二階段法，隨機狀態約數毫秒、≤ 21 步
- **分階段解**：LBL、CFOP、Roux，或用 YAML 自訂任何解法，每一段都是該段最佳解
- **自訂轉法代號**、**限定轉法**（如 `<R,U>`）、**整顆轉動**（x/y/z）
- 3D 方塊播放（滑鼠拖曳旋轉視角），時間軸依階段分段

## 安裝與啟動（使用者）

- **Mac**：打開 `CubeSolver.dmg`，把 CubeSolver 拖進「應用程式」，再雙擊開啟。
  安裝檔沒有簽章，第一次開啟要在 App 上按右鍵 →「打開」。
- **Windows**：執行 `CubeSolver-Setup.exe`，從開始選單開啟。
  安裝檔沒有簽章，SmartScreen 出現警告時按「其他資訊」→「仍要執行」。

不需要事先安裝 Python。第一次啟動會建立查表（約 1 分鐘，約 110 MB），之後直接讀檔、數秒內就能求解。

表與設定放在使用者資料夾（不在安裝目錄）：

| 系統 | 位置 |
| --- | --- |
| Mac | `~/Library/Application Support/CubeSolver` |
| Windows | `%LOCALAPPDATA%\CubeSolver` |

刪除這個資料夾即可清除表與設定（下次啟動會重建）。

## 使用方式

主畫面分成兩個步驟，用頂部的「① 準備方塊 › ② 求解」切換（也可以用 ⌘1／⌘2）。每一頁的操作都在左欄，由上往下就是操作順序；3D 方塊固定在右邊。

1. **準備方塊**：先在「輸入方式」選「打亂序列」或「顏色編輯」
   - 打亂序列：可用自訂代號、可含 x/y/z；輸入的同時 3D 方塊就會顯示打亂後的狀態，打錯代號時欄位下方會指出是哪一個
     - 括號可巢狀，`(R U)2` 重複兩次。**逐步反向** `(R U)'` 展開為 `R' U'`，**整體取逆** `(R U)-1` 展開為 `U' R'`。欄位下方會預覽展開結果與步數；轉法那一行點一下就全選，按 ⌘C 只複製轉法（不含「展開（N 步）」），錯誤訊息也可以拖曳選取或點一下後按 ⌘A、⌘C 複製。詳見[群組記號規則](docs/move-grouping.md)。
     - **舊公式與 YAML** 若要保留原本的取逆效果，請把群組後綴 `)'` 改成 `)-1`、`)2'` 改成 `)-2`，其餘次數類推。單步 `R'` 等寫法不變。
   - 顏色編輯：照著實體方塊，在十字展開圖上點顏色（U 在上，L F R B 一排，D 在下；中心格固定）。先點色票或按 1～6 選色，點一下上色、按住拖曳連續上色、右鍵清掉一格。色票旁顯示每種顏色已用幾格；下方即時說明還差幾格、哪個顏色太多，或填滿後哪裡不合法。「清除全部」只留中心格、「重設為復原」填成復原狀態、「從打亂載入」把打亂序列的結果帶進來再修改。3D 會即時顯示，沒填的格子是灰色
   - 「隨機打亂」產生一組隨機狀態的打亂
   - 按輸入下方的「下一步：求解」切到求解頁（不會自動開始求解）
2. **求解**：左欄上方選解法與策略，需要時打開「限定轉法」，再按下面的「開始求解」。「最佳解」的策略預設為 Kociemba：數秒內就有 ≤ 20 步的解，但不保證最短；要證明最短時改選 IDA*（隨機狀態常要跑滿 60 秒的時限）。其他解法只能選 IDA*，最後一段（整顆復原）保證該段最短。求解在背景進行，會顯示已經過的秒數，視窗仍可操作
3. **看解法**：結果接在「開始求解」下面，有總步數與各段的每一步；點任一步就跳到那一步之前的狀態，播放時目前這一步會亮起來。「複製解法」把每段一行「段名：轉法」放到剪貼簿。3D 下方是分段時間軸（點某段跳到該段開頭）與播放控制；滑鼠拖曳旋轉視角，右上角的 ⟲ 回到預設視角

**調整版面**：左欄和 3D 之間的分隔線平常看不到，滑鼠移到交界處會出現細線，拖曳就能調整寬度，雙擊回到預設寬度。用「檢視 → 顯示左欄」（⌘\）或把分隔線拖到最左邊可以收起左欄，讓 3D 佔滿寬度；選擇頁面時左欄會自動打開。求解頁的「求解設定」按「收起」會變成一行摘要（例如「CFOP・IDA*・不限定」），解法列表就有更多空間，點摘要即展開。這些調整都會記住。

**編輯選單**：「復原」「重做」（⌘Z／⇧⌘Z）作用在顏色編輯的步驟上（拖曳一次算一步）；「複製 facelet」把填好的狀態複製成 54 字元的 URFDLB 字串，「貼上 facelet」可貼上 54 字元字串（任意 6 種符號，依中心格對應）。

修改輸入使方塊狀態改變時，已求出的解法會清除（只切換記號、狀態沒變時保留）。

**偏好設定**（⌘, ／ Ctrl+,）：顏色配置（你的拿法，預設「標準」為白上綠前）、轉動記號、解法顯示方式（自訂代號／標準記號／兩者並列；「檢視」選單也能切換）。改了立即生效並記住，下次開啟還原；視窗大小與位置也會記住。

介面跟隨系統的淺色／深色模式。

**快捷鍵**（macOS 用 ⌘，Windows 用 Ctrl）

| 動作 | 快捷鍵 |
| --- | --- |
| 偏好設定 | ⌘, |
| 隨機打亂 | ⌘R |
| 開始求解 | ⌘↩ |
| 準備方塊／求解頁 | ⌘1／⌘2 |
| 顯示／收起左欄 | ⌘\ |
| 顏色編輯：復原／重做 | ⌘Z／⇧⌘Z |
| 顏色編輯：選色 | 1～6 |
| 播放／暫停 | 空白鍵 |
| 上一步／下一步 | ← ／ → |
| 回到開頭／跳到結尾 | Home／End |

焦點在文字欄位時，空白鍵、方向鍵、Home、End 照常用來打字，不會控制播放。

時限不在介面上設定，預設 60 秒。

## 開發

需要 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync                             # 安裝 Python 3.12 與套件
uv run cube-solver                  # 開啟桌面程式（第一次會建表）
uv run cube-solver build-tables     # 只建表，不開視窗
uv run cube-solver --self-test      # 不開視窗，求解固定打亂並驗證、確認介面可載入（結束碼 0 = 成功）
uv run pytest -m "not slow"         # 預設快速測試，略過慢速演算法驗收
uv run pytest                       # 完整測試，包含慢速演算法驗收
uv run ruff check                   # lint
uv run ruff format                  # 格式化
```

每個 change 預設只跑快速測試。只有實際改動命中 [完整測試白名單](openspec/specs/architecture/spec.md#requirement-可測試) 才跑完整測試。只改記號解析或代號顯示用快速測試，若同時改了求解視角換算、解法階段或搜尋策略，就跑完整測試。兩種模式都要通過 `uv run ruff check .` 和 `openspec validate --all --strict`。

介面測試用 pytest-qt，以 `QT_QPA_PLATFORM=offscreen` 執行，不會跳出視窗。

開發時若修改了 numba 函式所呼叫的其他檔案（例如 `engine/coord_builder.py` 的目標判斷），numba 的快取不會自動失效，請刪除 `src/` 底下的 `*.nbi`、`*.nbc` 再執行。打包後的程式會在升級時自動清除快取。

### 環境變數

| 變數 | 預設 | 說明 |
| --- | --- | --- |
| `DATA_DIR` | 使用者資料夾（見上表） | 表的存放位置；設定檔 `settings.ini` 也放在這裡 |
| `NUMBA_CACHE_DIR` | 打包後為 `<DATA_DIR>/numba-cache`；開發時為 numba 預設 | numba 編譯快取 |

開發時想沿用專案裡既有的表：`DATA_DIR=./data uv run cube-solver`。

## 打包

PyInstaller 不能跨平台打包：Mac 版在 Mac 上打包，Windows 版在 Windows 上打包。

**Mac**（產出 `dist/CubeSolver.app` 約 240 MB、`dist/CubeSolver.dmg` 約 100 MB）：

```bash
bash packaging/build_macos.sh
```

產出的 App 只支援執行打包的那台機器的晶片（Apple Silicon 或 Intel）。

**Windows**（需先安裝 [Inno Setup](https://jrsoftware.org/isinfo.php) 6 以上；產出 `dist\CubeSolver-Setup.exe`）：

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
```

腳本會自動尋找 Inno Setup（依序找 PATH、登錄檔、預設安裝位置）。執行 PyInstaller 時只用最小的 PATH（Windows 系統資料夾與 uv），所以 PATH 上的 Anaconda、Git 等程式附帶的 DLL 不會被打包進去，不需要手動調整 PATH。若出現「打包中止：下列 DLL 來自專案環境與 Windows 以外的資料夾」，代表有外部 DLL 被收進來（例如直接執行 `pyinstaller` 而沒有透過腳本），訊息會列出每個檔案與來源。

**App 圖示**：原始圖放在 `packaging/icon-source.png`（圓角外的黑色背景會自動變透明）。換圖後重新產生 Mac 的 `.icns`、Windows 的 `.ico` 與視窗用的 `gui/assets/icon.png`，再重新打包：

```bash
uv run python packaging/make_icons.py
```

產生 `.icns` 需要 Mac 內建的 `iconutil`；在其他系統執行只會產生 `.ico` 與 PNG。

兩個腳本都會對打包結果執行兩次 `--self-test`（第二次應在數秒內完成，代表表與編譯快取都有沿用）。自我測試除了求解驗證，也會以不顯示畫面的方式載入介面套件（PySide6、pyqtgraph），打包漏掉或收錯 DLL 時會在這一步失敗；但不會測 3D 繪圖，畫面仍需實際開啟確認。
Windows 的打包程式沒有終端機，自我測試的結果（失敗時含原因）寫在資料夾的 `self-test.log`，打包腳本會印出來。

## 在 Python 中使用

核心不依賴任何介面套件，可以直接在 Jupyter 或腳本中使用：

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
api.random_scramble()  # 隨機狀態打亂（標準記號）
```

輸入不合法時丟出 `InvalidInputError` 的子類別（`str(例外)` 為原因；代號錯誤另有 `.token`），
超時且無解丟出 `SolveTimeoutError`，表未建立丟出 `TablesNotReadyError`。

## 自訂解法與代號

**解法**放在 `src/cube_solver/methods/presets/*.yaml`，新增檔案即可，不需改程式。
每一段寫「要到達的狀態」，引擎一次搜出到達整段目標的最短轉法；想要更細的步驟就多寫幾段。

### 目標：貼紙遮罩

每一段的目標用 **54 格貼紙遮罩**描述，每格一個符號：

| 符號 | 意思 |
| --- | --- |
| `U R F D L B`（大寫） | 這一格必須是該面**中心**的顏色 |
| `u r f d l b`（小寫） | 這一格所在的那顆塊必須**含有**該顏色（方向不拘） |
| `*` | 這一格必須是該塊的第一色（方向基準色），也就是**方向正確** |
| `?` | 不管 |

顏色以面中心為準（不是固定的白、黃），所以換了顏色配置意思也不變。

遮罩可以照方塊展開圖排成 9 行（上 3 行 U 面；中 3 行依序 L F R B；下 3 行 D 面），
也可以寫成一行 54 個字元（順序同 facelet：U R F D L B）。展開圖的 U、D 面有縮排，
YAML 要用 `target: |2`（`2` 告訴 YAML 內容從哪一欄開始，縮排才會保留）：

```yaml
name: 我的解法
stages:
  - name: 十字
    target: |2
          ???
          ???
          ???
      ??? ??? ??? ???
      ??? ??? ??? ???
      ?L? ?F? ?R? ?B?
          ?D?
          DDD
          ?D?
  - name: 頂層邊在頂層就好（順序、方向不拘）
    target: |2
          ?u?
          u?u
          ?u?
      ??? ??? ??? ???
      LLL FFF RRR BBB
      LLL FFF RRR BBB
          DDD
          DDD
          DDD
  - name: 棋盤格
    target_moves: "U2 D2 F2 B2 L2 R2"
  - name: 完成
    target_moves: ""
```

- **`target_moves`**：用轉法序列產生完整的遮罩（套用到復原狀態的結果）；只能用 18 種面轉。`""` 就是復原狀態
- **各段目標不累積**：每段只檢查自己的遮罩。要保留前面完成的部分，就把它寫進這一段（如上例第 2 段包含前兩層）
- **完整指定的目標**（54 格全是大寫，例如復原或棋盤格）可用 `strategy: kociemba`（快）或 Korf（保證最短）；
  只指定一部分的目標一律用 IDA* 搜尋
- 載入時會檢查：符號、中心格、某個位置沒有塊能滿足、兩個位置搶同一顆塊、完整狀態不合法，並指出是哪一格
- **限制**：遮罩以位置描述，所以寫不出「指定某幾顆塊方向正確、但不管它們在哪裡」；
  只指定一部分時，若因奇偶永遠達不到，載入時檢查不出來，會在搜尋 40 步找不到解時回報

內建的 LBL、CFOP、Roux 都以白色為底，可以打開 `methods/presets/` 當範例。
解法層級可加 `hold: z2`（先整顆轉 z2，白色朝下、綠色在前，遮罩以轉完後的拿法解讀）與 `display_order`（選單排序）。
新增解法後重新啟動一次，讓它建立需要的表。

**舊寫法的改寫**：`solve`／`orient` 已移除，改成遮罩：

| 舊寫法 | 遮罩 |
| --- | --- |
| `solve: [DF]` | DF 邊的兩格寫成 `D`、`F`（D 面第 2 格與 F 面第 8 格） |
| `solve: all` | 全部大寫，或 `target_moves: ""` |
| `orient: [U-layer]`（前兩層已完成時） | 前兩層照寫，U 面 9 格全寫 `U` |
| 所有邊方向正確 | 12 個邊位置的基準格（U／D 面格；中層邊為 F／B 面格）寫 `*` |

**自訂代號**放在 `src/cube_solver/notation/presets/*.yaml`（範例 `mine.yaml`、`keming.yaml`，請改成自己的習慣），
每次求解或切換記號都重新讀取，修改後不需重啟：

```yaml
name: mine
aliases:
  A: "R"              # 一對一
  Sx: "R U R' U'"     # 一對多
  Sx2: "(R U R' U')2" # 可用括號群組與次方
```

視窗上方的「轉動記號」設定會套用至打亂輸入、隨機打亂與解法文字，並記住選擇。
選擇自訂代號後，「隨機打亂」會先產生標準轉法，再依對照表做最長匹配；沒有對應的轉法仍顯示標準記號。
切換設定會轉換目前的打亂與已求出的解法（括號與次方原樣保留，只轉換括號內的代號），不改變方塊狀態，也不需要重新求解。
若輸入含未定義代號，會保留原文字與原設定並提示原因。顏色編輯不受此設定影響。

## 自訂顏色配置（拿法）

顏色配置描述你的拿法：每個方向（U 上、R 右、F 前、D 下、L 左、B 後）是什麼顏色。
放在 `src/cube_solver/colors/presets/*.yaml`，新增檔案就會出現在「顏色配置」選單（範例：`white-bottom.yaml`）：

```yaml
name: 白底綠前
faces:
  U: 黃
  D: 白
  F: 綠
  B: 藍
  R: 橘
  L: 紅
```

- 顏色只有白、黃、紅、橘、綠、藍六種，可寫 `白`、`白色` 或英文 `white`
- 6 個面都要設定，顏色不能重複；不檢查是否為實體存在的配色
- 選「標準」（白上綠前）：行為不變，LBL、CFOP、Roux 照常以 `z2` 翻成白色朝下
- 選自訂配置：3D 方塊依配置上色，**打亂與解法都用這個拿法**，解法不再以 `z2` 之類的整顆轉動開頭；
  例如 CFOP 的十字做在你設定的 D 面顏色上
- 自訂配置下，打亂是套用在你的拿法上；比賽打亂（WCA 規定白上綠前）要重現時請用「標準」
- 已求出解法後切換「標準」↔ 自訂配置，若該解法有預設拿法（如 CFOP），會清除解法並提示重新求解
- 每次選取都重新讀檔，修改後不需重新啟動；選擇會記住

## 架構

```text
gui/（PySide6 視窗、pyqtgraph 3D）→ api.py（核心唯一入口）
                                    ├── colors/    顏色配置（拿法）
                                    ├── notation/  記號：標準、自訂代號、x/y/z 視角
                                    ├── engine/    通用階段引擎：YAML → 座標 → PDB → IDA*
                                    ├── search/    IDA*、限定轉法、可解性、Kociemba、Korf
                                    ├── tables/    move table、PDB 建立與快取
                                    └── core/      CubieCube、facelet、座標
```

解法只是資料：`engine/`、`search/`、`core/` 中沒有任何解法名稱，所有解法都由 YAML 描述。
`gui/` 只透過 `api.py` 使用演算法；`gui/cube_model.py` 是顯示用的貼紙模型（支援 x/y/z），與核心的 `CubieCube` 交叉驗證。介面的間距、字級與顏色全部定義在 `gui/theme.py`（淺色／深色兩組），各元件只設定 `role`，不自己寫樣式。
