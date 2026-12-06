# Design

## Context

- 目前 stage 目標是 `TargetItem = (角/邊, 塊編號, SOLVE|ORIENT)` 的清單，**以塊為中心**：「這顆塊歸位」或「這顆塊方向對（在哪都行）」。`runner.stage_items()` 把前面各段的目標累積進來。
- 搜尋狀態以塊為中心（`cs[塊] = 位置*3+方向`）。每個 `Component` 追蹤一組塊，座標 = 這些塊的位置（部分排列）× 方向；full 模式則改記「所有位置的方向」。
- **PDB 建表已支援多個目標狀態**：`tables/pdb.py` 的 `_mark_goals` 會掃過所有座標，用 `component_is_goal()` 判斷，把符合的全部設為距離 0，再做 BFS。所以擴充目標語意時，只要擴充 `component_is_goal()`，BFS 與 IDA* 都不用改。
- IDA* 以「所有 component 的距離都是 0」判斷到達目標；這要求 component 的切分涵蓋目標的每一項要求。
- facelet 的幾何（`core/facelet.py`）：`CORNER_FACELETS`／`EDGE_FACELETS` 是每個位置的貼紙格；`CORNER_COLORS`／`EDGE_COLORS` 的第一個字母剛好就是方向基準色（角：U／D；邊：U／D，中層邊為 F／B）。方向 0 ⇔ 塊的第一色在位置的第一格。
- 動機見 proposal.md「Why」。

## Goals / Non-Goals

**Goals:**
- 遮罩是唯一的目標寫法；引擎內部把它轉成「每個位置允許哪些（塊, 方向）」
- 能用現有座標表達的部分（歸位、全部方向）繼續用現有座標，速度與快取都不變
- 新增的「位置限制」只擴充 component 的目標判斷，不改 BFS、IDA* 與搜尋狀態表示法

**Non-Goals:**
- 不做以「貼紙投影」為座標的通用 PDB（狀態空間難以控制大小）
- 不支援「指定塊方向對、位置不限」（遮罩以位置描述，表達不了；內建解法也用不到）

## Decisions

### D1. 遮罩模組：`engine/mask.py`
- `parse_mask(text) -> str`：接受單行 54 字元或 9 行展開圖，回傳 URFDLB 順序的 54 字元；檢查符號與中心格。
- `mask_from_moves(text) -> str`：`standard.parse` 只收 18 種面轉，套用到復原狀態後 `from_cubie()`。
- `slot_rules(mask) -> SlotRules`：對每個角位置（8 個）與邊位置（12 個），列舉所有（塊, 方向），用與 `from_cubie()` 相同的幾何算出該組合在這個位置每一格顯示的顏色，留下符合各格符號的組合，得到 24 bit 的允許集合（`塊*3+方向`／`塊*2+方向`）。全部是 `?` 的位置為「無限制」。
  - 大寫 X：該格顯示 X
  - 小寫 x：該塊的顏色中含 X
  - `*`：該格顯示的是塊的第一色
- 合法性檢查：允許集合為空 → 指出位置；各位置要求能否同時成立 → 以二分圖匹配（位置 ↔ 塊，簡單的增廣路徑）檢查角、邊各一次；54 格全部指定 → `to_cubie()` 再 `validate()`。
- `mask_met(cube, mask) -> bool`：純 Python 判斷，給測試與驗證用。
- **理由**：遮罩的解析、檢查與轉換集中在一處，`coord_builder` 只看到「允許集合」，不知道顏色或遮罩語法。

### D2. 允許集合 → 引擎目標（三種）
依序分類每個有限制的位置：

1. **歸位**：允許集合 = {(本位的塊, 方向 0)} → 現有的 `SOLVE` 項目。
2. **全部方向**：某種塊的**每一個**位置都是「任何塊、方向 0」（例如 12 個邊的基準格都是 `*`）→ 該種塊全部的 `ORIENT` 項目，沿用 full 模式。
3. **位置限制**：其餘位置 → `SlotRule(位置, 允許集合)`。

4. **（使用者決定加入的最佳化）被限制的方向要求**：某種塊的位置要求都是「同一組塊 P、方向 0」，且 |P| 等於這些位置的數量，其餘位置全部要求歸位（塊不在 P 中）→ P 只能待在這些位置，因此等價於「P 方向正確」→ P 的 ORIENT 項目（沿用 full 方向模式）。OLL、LBL 頂層各段都屬於這種，與改版前的目標完全相同，heuristic 也回到同時看方向與位置的表。

前三種（含第 4 種）產生的 `TargetItem` 交給現有的 `partition()`。`partition()` 依「新加入的塊在前」分組；遮罩沒有列舉順序，所以改由 runner 提供「前一段遮罩沒有要求的塊」作為新加入的塊，其餘依位置排序。

- 塊的集合與順序和改版前相同的目標（例如十字、整顆復原），component 與 hash 完全相同，**既有的表直接沿用**。
- 實作時確認：F2L、OLL 這類「累積後的目標」改版前的順序來自 YAML 列舉順序，遮罩下分組會不同（例如 F2L 由 `DFR DBL DRB FR BR`／`DLF DR DF FL BL`／`DL DB` 變成 `DFR DLF DBL DRB FR`／`DR DF FL BL BR`／`DL DB`），因此第一次用到時會重建幾張表（各數秒），heuristic 強弱也可能略有不同；以 5.1 的改版前後比較把關。

### D3. 位置限制 component
- `Component` 新增兩個欄位：`corner_slots`、`edge_slots`，各為 `(位置, 允許集合)` 的 tuple，預設空。
- 位置限制需要知道「這個位置上是哪顆塊」，所以 component 追蹤所有可能出現在這些位置的塊（新的追蹤種類 `TRACK`：只記位置與方向，本身沒有目標）。允許集合對所有塊都成立、只限制方向時（例如 4 個位置的 `*`），改用 full 方向座標，不必追蹤塊。
- `component_is_goal()` 擴充：原本的 SOLVE／ORIENT 判斷不變；再逐一檢查位置規則──找出追蹤的塊中哪一顆在該位置，檢查（塊, 方向）是否在允許集合；沒有追蹤的塊在該位置就不符合（因為所有可能的塊都有追蹤）；只限方向時看 full 方向陣列。
- numba 端的 row 加上 20 個位置的允許集合（int64 bitmask，0 = 無限制）。
- **hash 相容**：`key` 只在有位置規則時把新欄位放進 hash，沒有時沿用原本的 `repr` 內容，所以既有表的檔名不變。
- **理由**：BFS 的 `_mark_goals` 本來就逐一判斷每個座標是不是目標，多個目標狀態自然被支援；IDA* 只看距離，不用改。

### D4. 位置限制的切分
- 每條位置規則需要的塊必須在同一個 component，才能保證「全部為 0 ⇔ 目標成立」。
- 依位置順序（U 面 → 中層 → D 面）貪婪地把規則塞進 component，追蹤的塊數使大小超過 600 萬就開新的；單一規則本身就超過上限時，載入解法時回報錯誤（實務上不會發生：一個位置最多追蹤 8 個角或 12 個邊中的一部分，`u` 這類規則只追蹤 4 顆）。
- 與歸位項目分開切分；同一顆塊可能同時出現在兩個 component，heuristic 取最大值仍然 admissible。

### D5. 各段目標獨立
- `runner.run_stage()` 只用 `stage.target`；移除 `stage_items()` 的累積，`iter_stage_targets()` 直接回傳各段自己的目標。
- 內建 preset 由我改寫：每段遮罩包含前面已完成的部分，求出的步數應與改版前相同（同樣的目標、同樣的最短解）。

### D6. 完整指定的目標
- 遮罩 = 完全復原 → 與現在的 `solve: all` 相同，走 `optimal.solve_all()`（Korf 或 Kociemba）。
- 遮罩完整指定但不是復原（狀態 X）→ 令 `d = X⁻¹ · 目前狀態`，對 `d` 做 `solve_all()`；同樣的轉法 m 會讓 `目前狀態 · m = X`。`core/cubie.py` 新增 `inverse()`（核心本來就有的群運算，不涉及記號或解法）。
- `Stage` 以 `goal_state`（`CubieCube | None`）記錄 X；`solve_all` 屬性保留，代表「完整指定」。

### D7. `Stage.target` 的型別
- 由 `tuple[TargetItem, ...]` 改為 `StageTarget`：保存原始遮罩、`items`（D2 的歸位／方向項目）、`slot_rules` 與 `goal_state`。
- `TargetItem`、`SOLVE`、`ORIENT`、`partition()`、`Component`、`target_met()` 等引擎內部 API 保留，相關的既有引擎測試不動。

### D8. hold 與拿法
- 遮罩以「轉完 hold 之後的拿法」解讀，與原本塊名的規則相同；`use_hold=False` 時以使用者目前的拿法解讀。字母代表面中心的顏色，所以顏色配置不影響遮罩的意思。

## Risks / Trade-offs

- [位置限制的 heuristic 比原本的 ORIENT 寬鬆，OLL、LBL 頂層等段可能變慢] → 實作後以 20 個隨機打亂比較改版前後各段耗時並記錄；若某段慢超過 2 倍，再研究把「被其他要求限制在某層、只要求方向」的規則還原成 ORIENT 項目的最佳化。
  - 量測結果（2026-11-22，同一組 20 個隨機狀態，Kociemba 策略；各段耗時總和，括號內為最慢一次）：
    - LBL 頂層十字 254 → 1506 ms（99 → 759）；頂層角塊方向 583 → 2882 ms（178 → 987）；其餘各段持平
    - CFOP F2L 45.5 → 62.1 s（13.3 → 17.1 s，分組改變所致）；OLL 537 → 5081 ms（209 → 1023）
    - Roux 各段持平
    - 步數：LBL、Roux 完全相同；CFOP 有 2 個狀態的 OLL／PLL 步數不同（F2L 同為 14 步但選到另一個同樣最短的解，OLL 起點因此不同），總步數 41→40、46→44
  - 超過 2 倍的段：LBL 頂層十字、頂層角塊方向、CFOP OLL → 依 tasks 5.1 暫停；使用者決定加入最佳化（D2 第 4 種：被限制的方向要求 → ORIENT）
  - 最佳化後再量測（同一組 20 個狀態）：LBL 頂層十字 254 → 296 ms、頂層角塊方向 583 → 597 ms、頂層角塊位置 973 → 1115 ms；CFOP OLL 537 → 509 ms；Roux 持平或略快。CFOP F2L 仍為 45.5 → 62.6 s（約 1.37 倍，原因是遮罩沒有列舉順序導致分組不同，屬於延後的搜尋優化）
  - 步數：LBL、Roux 完全相同；CFOP 只剩 1 個狀態不同，原因是 F2L 有多個同樣 14 步的最短解、選到另一個，之後 OLL／PLL 起點不同。各段在相同起點下的最短步數不變（目標等價已由測試驗證）
- [numba 快取不追蹤跨檔案的相依：改了 `coord_builder.py` 的目標判斷，`tables/pdb.py` 的快取仍是舊的編譯結果（實作時發生過）] → 打包環境下 `paths.configure()` 以套件原始碼的 hash 判斷，改變時清空 numba 快取（見 tasks 2.4）；開發環境改了 numba 函式的相依時，手動刪除 `src/` 下的 `*.nbi`／`*.nbc`（寫在 README）。
- [遮罩比塊名長，手寫容易出錯] → 展開圖格式、載入時逐格指出錯誤；README 附上內建解法的遮罩當範例。
- [部分指定的遮罩可能因奇偶而永遠達不到，載入時檢查不出來] → 搜尋到 40 步仍找不到時回報「找不到解」（沿用現有錯誤）；README 說明。
- [移除 `solve`／`orient` 會讓使用者自訂的 YAML 失效] → 這是使用者要求的「單一寫法」；錯誤訊息明確說明改用 `target`，README 提供對照範例。
- [改寫內建 preset 可能引入錯誤] → 測試檢查「每段遮罩 ⇒ 前一段遮罩」（不累積後仍保留前面的成果），並以 100 個隨機打亂驗收。

## Migration Plan

1. 先加入 `engine/mask.py` 與其測試（不影響現有行為）。
2. 擴充 `Component` 與 `component_is_goal()`，確認既有 component 的 hash 不變、既有測試全過。
3. 切換 stage 解析與 runner（不累積），同步改寫內建 preset 與 `tests/presets/cross.yaml`，並依 tasks 改寫綁定舊語意的測試。
4. 完整指定狀態的換算。
5. 回復方式：`git revert` 此 change 的 commit。
