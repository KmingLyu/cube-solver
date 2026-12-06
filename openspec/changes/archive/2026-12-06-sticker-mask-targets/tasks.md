# Tasks

## 1. 遮罩模組（`engine/mask.py`，不影響現有行為）

- [x] 1.1 先寫 `tests/test_mask.py` 的解析測試：單行與展開圖結果相同、格數或某一行格數不對時指出原因、未知符號與中心格指定成別色時指出是哪一格、`target_moves` 只接受 18 種面轉且產生完整遮罩（棋盤格）；再實作 `parse_mask()`、`mask_from_moves()`，測試通過
- [x] 1.2 先寫允許集合與判斷測試：完全復原遮罩只有復原狀態符合；底層十字遮罩 ⇔ DF、DR、DB、DL 歸位（以 `target_met` 交叉驗證 200 個隨機狀態）；`u` 規則「頂層邊塊順序方向不拘」；`*` 規則「12 個邊方向正確」⇔ 所有 `eo == 0`；F2L 完成＋U 面 9 格 `U` ⇔ F2L 完成且頂層塊方向正確；UFR 位置 `U`＋`f` 只允許 UFR、ULF 以 U 朝上；再實作 `slot_rules()` 與 `mask_met()`，測試通過
- [x] 1.3 先寫合法性檢查測試：邊位置兩格都寫 `U` → 指出該位置；UF 與 UR 搶同一顆塊 → 回報無法同時成立；完整指定但兩角對調 → 回報不是合法狀態；再實作檢查（含二分圖匹配），測試通過

## 2. 座標：位置限制 component

- [x] 2.1 先寫測試：允許集合分類成「歸位」「全部方向」「位置限制」三種；塊的集合與順序不變時 component 的 `key` 與改版前相同（以 cfop 十字與整顆復原相關的 component 比對既有 `data/` 中的檔名）；再實作 `engine/mask.py` 的分類與 `coord_builder.Component` 的新欄位與 hash 規則，測試通過，且 `tests/test_engine.py` 既有測試全部通過
- [x] 2.2 先寫測試：位置限制 component 的 PDB 與純 Python BFS 結果一致（以「頂層 4 個邊塊順序方向不拘」與「4 個位置的 `*`」兩個小目標驗證）、距離 0 ⇔ `mask_met`；再擴充 numba 的 row 與 `component_is_goal()`，以及位置規則的切分（D4），測試通過
- [x] 2.3 先寫測試：以「頂層 4 個邊塊順序方向不拘」的遮罩搜尋 20 個隨機打亂，結果符合遮罩且步數等於 BFS 的最短步數；再接上搜尋，測試通過

- [x] 2.4 （實作時發現）numba 的 `cache=True` 只看函式所在檔案是否變更：`tables/pdb.py` 的快取不會因 `coord_builder.py` 的目標判斷改變而失效，會沿用舊的編譯結果。打包後的快取放在使用者資料夾、跨版本保留，升級後可能算錯。先寫 `tests/test_paths.py` 新測試：打包環境下套件原始碼的 hash 改變時清空 numba 快取、未改變時保留；再在 `paths.configure()` 實作（快取路徑不變）；測試通過

## 3. Stage 解析、不累積與內建解法

- [x] 3.1 先寫測試：stage 用 `target` 或 `target_moves` 其中之一；兩者都有、都沒有、或使用 `solve`／`orient` 時回報錯誤並說明改用 `target`；再改寫 `engine/stage.py`（`StageTarget`、移除 `parse_pieces` 與 `solve`／`orient`），測試通過
- [x] 3.2 先寫測試「各段目標獨立」：第 1 段棋盤格（`target_moves`）、第 2 段完全復原，兩段都能解出；再移除 `runner` 的累積（`stage_items`、`merge_items` 不再用於求解），測試通過
- [x] 3.3 改寫 `tests/presets/cross.yaml` 為遮罩，並改寫綁定舊語意的既有測試（需求已由本 change 修改或移除）：
  - `test_engine.py::test_parse_pieces` → 刪除（`parse_pieces` 隨 `solve`／`orient` 移除）；等價驗證為 1.1、1.2 的遮罩解析與允許集合測試
  - `test_engine.py::test_stage_yaml_validation` → 改成遮罩版：缺 `target`、未知欄位、舊的 `groups` 欄位仍回報錯誤；`cross` 的 `stage.target.items` 等於 `CROSS`
  - `test_methods.py::test_builtin_presets` → F2L 原本斷言「8 顆塊」（累積語意下的寫法），改成斷言 F2L 遮罩包含十字、PLL 為完整指定
  - `test_methods.py::_check_method`、`_check_method_without_hold` → 由「累積的 `target_met`」改成「每段 `mask_met`」
  - `test_methods.py::test_hold_must_keep_orientation_axes`、`test_new_method_needs_only_yaml` → 測試用的 YAML 由 `solve:` 改寫成 `target:`，斷言不變
  - 執行 `uv run pytest tests/test_engine.py tests/test_methods.py -m "not slow"` 通過
- [x] 3.4 改寫 `methods/presets/` 的 lbl、cfop、roux、optimal 為遮罩（每段包含前面的成果）；先寫測試「每段遮罩 ⇒ 前一段遮罩」（以 200 個隨機狀態抽樣），並以同樣 20 個打亂比較改版前後各段步數相同；測試通過（結果：LBL、Roux 完全相同；CFOP 1 個狀態因 F2L 同長度的最短解有多個而選到另一個，後續段起點不同，記錄於 design.md）

## 4. 完整指定狀態

- [x] 4.1 先寫測試：`CubieCube.inverse()` 與原狀態相乘為復原；只有一段 `target_moves: "U2 D2 F2 B2 L2 R2"` 的解法，對隨機打亂求解結束時為棋盤格，`strategy: kociemba` 在 1 秒內回傳；再實作 `inverse()` 與 runner 的換算（D6），測試通過
- [x] 4.2 確認 `api.optimal_method_ids()` 仍為 `["optimal"]`，`Solution.optimal` 只在單一完整指定階段且完整搜尋時為 true；`uv run pytest tests/test_api.py tests/test_optimal.py tests/test_kociemba.py` 通過

## 5. 效能與文件

- [x] 5.0 （使用者決定加入最佳化）先寫測試：某種塊的位置要求都是「同一組塊 P、方向 0」且 |P| 等於這些位置的數量，其餘位置全部歸位（塊不在 P 中）時，轉成「P 的 ORIENT ＋ 其餘 SOLVE」項目，不產生位置規則；OLL、LBL 頂層十字／頂層角塊方向／頂層角塊位置的項目與改版前累積的目標相同；以 200 個隨機狀態交叉驗證轉換後的項目與 `mask_met` 等價；其餘位置有未指定的格子時不轉換；再實作，測試通過
- [x] 5.0b 先寫測試：只指定一部分的遮罩即使選 `strategy: kociemba` 也以 IDA* 搜尋（結果符合遮罩、為該段最短），完整指定的階段才使用 Kociemba；確認行為後測試通過
- [x] 5.1 以 20 個隨機打亂比較改版前後 lbl、cfop、roux 各段耗時並記錄在 design.md 的 Risks；若某段慢超過 2 倍，暫停並回報使用者再決定是否加入最佳化
- [x] 5.2 更新 `README.md`：遮罩語法（四種符號、單行與展開圖、`target_moves`）、不累積的規則、內建 CFOP 的遮罩作為範例、表達不了的目標與奇偶限制、舊 `solve`／`orient` 寫法的改寫對照；更新 `docs/architecture.md`（目錄結構加上 `engine/mask.py`、change 歷史）

- [x] 5.3 （使用者決定，後續修正為「一律顯示、多段解法只能選 IDA*」）策略選單一律顯示；Kociemba 只在「只有一段、且為完整指定」的解法可選（目前只有最佳解），其他解法只能選 IDA*，完整指定的段固定用 IDA*；切回最佳解時還原先前的選擇。先在 `tests/test_gui_window.py` 新增／修正本 change 新增的測試：切換最佳解／CFOP 時 Kociemba 可選／不可選、切回時還原；曾選 Kociemba 後切到 CFOP 求解時傳入 `strategy="ida"`；再實作，測試通過，並更新 README「使用方式」

## 6. 整體驗證

- [x] 6.1 `uv run pytest` 全綠（完整 252 個通過；之後只改策略選單，再跑 not slow 的 247 個通過）
- [x] 6.2 `uv run ruff check .` 與 `uv run ruff format --check .` 通過
- [x] 6.3 `openspec validate --all --strict` 通過

## Workflow follow-up

- 使用者確認後執行 `/opsx:archive`，並 commit（訊息以 `sticker-mask-targets:` 開頭）
- 之後另開 change：選到新解法時自動建表（不需重新啟動）、介面上直接輸入目的地
