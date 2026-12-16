# Tasks

> 既有測試都必須**不修改**就通過。每組都先寫測試（Scenario → pytest），再寫程式。

## 1. 取逆與例外

- [x] 1.1 先在 `tests/test_notation.py` 新增 `standard.invert_token` 的測試（`R`→`R'`、`R'`→`R`、`R2`→`R2`、`x`→`x'`、`y2`→`y2`；不支援的轉法丟 `UnsupportedMoveError`），再在 `notation/standard.py` 實作，測試通過
- [x] 1.2 在 `errors.py` 新增 `GroupSyntaxError(NotationError)`（docstring 說明 token 可能是 `(`、`)`、`()` 或次方文字），並確認 `uv run pytest tests/test_architecture.py` 仍通過

## 2. 群組解析與展開（`notation/grouping.py`）

- [x] 2.1 先寫「括號群組與正次方」的 Scenario 測試（正次方、沒寫次方、巢狀、`R(U)2`、`(R)4` 不化簡），再實作 `parse`（詞法依 design D5）與 `expand(seq, expand_leaf)`，測試通過
- [x] 2.2 先寫「負次方取逆」的展開 Scenario 測試（`(R U)-1`、`(R U)-2`、`(R2 U x)-1`、`(R U R' U')'`、`(R U)2'`），再實作負次方與撇號，測試通過
- [x] 2.3 先寫「群組語法錯誤」的 Scenario 測試（`(R U`、`R U)`、`()2`、`(R U)0`、`(R U)100`、`(R U)2F`、`((R U)99)99`），斷言例外為 `GroupSyntaxError` 且 `.token` 正確；再實作檢查與展開前的長度上限（design D6），測試通過；`((R U)99)99` 的測試需在 1 秒內完成
- [x] 2.4 在 `grouping.py` 的取逆處以註解說明對應 (AB)⁻¹ = B⁻¹A⁻¹，模組 docstring 列出語法；`uv run ruff check src/cube_solver/notation` 通過

## 3. 接上自訂代號與輸入路徑

- [x] 3.1 先寫測試：以 `mine` 展開 `(Sx y)2` 與 `(Sx)-1`；YAML 定義 `Sx2: "(R U R' U')2"` 可以載入並展開（用 `tmp_path` 下的暫存 preset，或測試內建 `Notation`）；再新增 `mapping.expand_text`，並讓 `mapping.load` 解析定義時改用群組解析（design D3），測試通過
- [x] 3.2 先寫群論性質測試（以 `tests.conftest.random_moves` 產生面轉，再隨機插入 `frame.ROTATION_TOKENS` 中的整顆轉動，各跑 50 組）：`A (A)-1` 套用到 `CubieCube` 後為復原狀態（經 `frame.strip_rotations`）；`(A B)-1` 與 `(B)-1 (A)-1` 狀態相同；`((A)n)-1`、`((A)-1)n`、`(A)-n` 展開相同；測試通過
- [x] 3.3 `api.parse_state` 改用 `mapping.expand_text`；新增測試 `api.solve("(R U)2 (F)'", "cross")`（沿用本檔的測試用 cross 解法，避免慢速的完整解法）套用 `moves_standard` 後十字完成、`scramble_standard == "R U R U F'"`，測試通過
- [x] 3.4 `gui/main_window._parse_scramble` 改用 `mapping.expand_text`；在 `tests/test_gui_window.py` 新增 pytest-qt 測試：輸入 `(R U` 時欄位下方指出 token `(`、3D 維持上一個合法預覽；輸入 `(R U)2` 時預覽為 `R U R U` 的狀態，測試通過

## 4. 記號互轉保留結構

- [x] 4.1 先寫測試：`(R U)2 F2 (R)'` 從標準記號轉成 `右/上/右上` 記號得到 `(右上)2 F2 (右)'`，再轉回得到原文；既有 `translate` 測試照舊通過；再依 design D8 改寫 `mapping.translate`，測試通過
- [x] 4.2 確認介面切換「轉動記號」時群組保留：在 `tests/test_gui_window.py` 新增 pytest-qt 測試，打亂欄位為 `(R U)2` 時切換到 `mine` 再切回 `standard`，欄位文字仍為 `(R U)2`，測試通過

## 5. 展開預覽（介面）

- [x] 5.1 先在 `tests/test_gui_window.py` 寫「打亂的展開預覽」的 pytest-qt 測試：`(R U)2 F` 顯示「展開（5 步）：R U R U F」且欄位文字不變；`R U F` 不顯示；`mine` 下 `(Sx)-1` 顯示「展開（4 步）：Sxi」；`(R U)2 Q` 只顯示錯誤；`(R U R' U')2` 從 `standard` 切到 `mine` 後顯示「展開（8 步）：Sx Sx」；`((R U)10)15` 顯示「展開（300 步）：」加前 200 個 token 並以「…」結尾
- [x] 5.2 依 design D9 在 `gui/prepare_page.py` 新增 `scramble_expansion` 標籤（`muted` role、可換行、文字可選取），在 `gui/main_window._parse_scramble` 決定顯示錯誤、展開預覽或都不顯示；5.1 的測試通過，既有介面測試照舊通過

## 6. 文件

- [x] 6.1 確認 `docs/move-grouping.md` 的規則與最終實作一致（逐條對照 spec Scenario，包含展開預覽；有出入時以 spec 為準修正文件）
- [x] 6.2 更新 `README.md`：「使用方式」的打亂序列說明加上括號群組與次方（附 `(R U)2`、`(R U)-1` 範例與 `docs/move-grouping.md` 連結），並說明含括號時欄位下方會顯示展開結果；「自訂解法與代號」說明 YAML 定義也可以用群組；`mine.yaml` 開頭的格式註解補一行群組寫法

## 7. 整體驗證

- [x] 7.1 `uv run pytest` 全綠（修改了 notation 層，屬演算法核心，跑完整測試，約 18 分鐘）
- [x] 7.2 `uv run ruff check .` 與 `uv run ruff format --check .` 通過
- [x] 7.3 `openspec validate --all --strict` 通過

## Workflow follow-up

- 使用者確認後執行 `/opsx:archive`，把差異併回 `openspec/specs/`
- 一個 change 一個 commit，訊息以 `move-grouping:` 開頭
