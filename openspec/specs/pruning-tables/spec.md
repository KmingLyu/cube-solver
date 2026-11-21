# pruning-tables

## Purpose

Move table 與 PDB（pattern database）的建立、磁碟快取與載入（`tables/`）。所有搜尋的查表與 heuristic 都來自這裡，建表只在啟動階段進行。

## Requirements

### Requirement: 建表
`tables/movetable.py` SHALL 由 `core` 產生每個座標的 move table（numpy array）；`tables/pdb.py` SHALL 從復原狀態做 BFS 建 PDB，每筆 4 bit。

#### Scenario: PDB 的復原狀態距離
- **WHEN** 查詢任一 PDB 中復原狀態的值
- **THEN** 距離為 0

### Requirement: 表的快取與存放位置
`tables/registry.py` SHALL 統一載入表：記憶體快取 → 磁碟快取 → 建表。磁碟快取存成 `*.npy`，位置由啟動入口設定：預設為使用者資料夾，環境變數 `DATA_DIR` 可覆寫。產生的表 MUST NOT 進版控。

#### Scenario: 第二次啟動直接讀檔
- **WHEN** 表已存在於設定的資料位置
- **THEN** 直接載入，不重新建表

### Requirement: 不在求解請求中建表
缺表時系統 SHALL 在啟動階段建立並顯示進度；求解時 MUST NOT 建表。表未就緒時介面 SHALL 不允許求解；直接呼叫 `solve()` 時丟出表未就緒的錯誤。

#### Scenario: 只建表
- **WHEN** 執行 `uv run cube-solver build-tables`
- **THEN** 建立所有內建解法需要的表後結束，不開啟視窗

#### Scenario: 表未就緒
- **WHEN** 表尚未建立完成時呼叫 `solve()`
- **THEN** 丟出表未就緒的錯誤，而不是在求解中建表
