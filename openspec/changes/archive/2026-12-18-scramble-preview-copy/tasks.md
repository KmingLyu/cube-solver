# Tasks

## 1. 刪除固定提示行

- [x] 1.1 `prepare_page.py`：刪除打亂欄位下方的「可用自訂代號，也可以包含整顆轉動 x、y、z。」
- [x] 1.2 確認沒有測試依賴這行文字：`grep` 結果為空；快速測試 442 passed

## 2. 先寫測試（Scenario → pytest-qt）

- [x] 2.1 新增「點一下全選轉法」與「拖曳選取部分轉法」測試，確認實作前會失敗
  - 實作前 11 項失敗（新屬性不存在）、5 項通過
- [x] 2.2 規格從「一行文字」改成「標題＋轉法」，以下既有測試的比對對象失效，改寫成等價測試（逐項比對標題與轉法，斷言的內容不變）：
  - `test_expansion_shown_for_groups`：`展開（5 步）：R U R U F` → 標題 `展開（5 步）`＋轉法 `R U R U F`
  - `test_expansion_uses_current_notation`：`展開（4 步）：Sxi` → 標題＋轉法 `Sxi`
  - `test_expansion_updates_on_notation_switch`：`展開（8 步）：Sx Sx` → 標題＋轉法 `Sx Sx`
  - `test_expansion_truncated`：前綴與 200 個 token → 標題 `展開（300 步）`＋轉法為前 200 個 token 並以「…」結尾
  - `test_expansion_direction_and_inverse`：`R' U'`、`U' R'` 改為比對轉法
  - `test_copy_expansion`：剪貼簿由 `展開（4 步）：R U R U` 改為 `R U R U`（規格情境已修改）
  - `test_messages_read_only_and_keys_inert`、`test_wrapped_expansion_does_not_overlap`：展開預覽的對象改為轉法標籤
  - `test_expansion_contrast`：改為檢查標題與轉法兩個標籤的角色色

## 3. 實作

- [x] 3.1 `widgets.py`：新增 `SelectAllLabel`（放開時沒有選取就全選）
- [x] 3.2 `prepare_page.py`：`scramble_expansion` 改成容器（標題＋轉法），事件過濾器監看容器與轉法標籤
- [x] 3.3 `main_window.py`：`_show_expansion()` 分別設定標題與轉法
- [x] 3.4 2.x 的測試全部通過：`tests/test_gui_window.py` 127 passed

## 4. 視覺檢查

- [x] 4.1 離線截圖檢查淺色與深色：短展開、換行的長展開、錯誤訊息。確認兩行的間距與分組符合設計四原則，結果記在本任務下方
  - 深色與淺色各截 4 張（短展開、轉法被全選、左欄 360 時換行的長展開、錯誤訊息）
  - 對比 ✓：選取時只有轉法反白；標題與轉法同為次要文字（依規格），層次靠分行與位置區分
  - 重複 ✓：兩行與錯誤訊息同字級
  - 對齊 ✓：標題、轉法（含換行）與打亂欄位左緣對齊
  - 親密性 ✓：標題與轉法間距 4px 成一組，和「隨機打亂」分開；固定提示行刪除後，欄位下方只剩相關訊息

## 5. 整體驗證

- [x] 5.1 `uv run pytest -m "not slow"` 通過。理由：只改介面與介面測試，沒有命中 architecture「可測試」白名單，在本任務下方記錄結果
  - 結果：444 passed、8 deselected（109 秒）
- [x] 5.2 `uv run ruff check .` 通過
- [x] 5.3 更新 `README.md`：展開預覽點一下就全選轉法、複製時不含標題
- [x] 5.4 `openspec validate --all --strict` 通過

## Workflow follow-up

- 使用者確認後執行 `/opsx:archive`，並 commit（訊息以 `scramble-preview-copy:` 開頭）
