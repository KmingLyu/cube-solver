# custom-notation

## Purpose

自訂轉法代號（FR-4，核心）與整顆轉動：使用者用 YAML 定義自己的代號，對應到標準記號；整個 notation 層只做序列轉換，不碰 `CubieCube`。

## Requirements

### Requirement: 代號 preset 格式
代號 preset SHALL 放在 `notation/presets/*.yaml`，格式為 `name` + `aliases: {代號: "標準序列"}`，支援一對一（`A → R`）與一對多（`Sx → R U R' U'`），序列可含整顆轉動 x/y/z。記號清單以檔名列出，`standard` 為內建標準記號。

#### Scenario: 代號來回轉換一致
- **WHEN** 以 `expand(tokens)` 把自訂代號展開成標準記號，再以 `collapse(moves)` 轉回
- **THEN** 展開後的標準序列相同

### Requirement: 對照表即時生效
系統 SHALL 每次求解都重新讀取代號 preset，修改 YAML 不需重啟。

#### Scenario: 修改 YAML 後立即生效
- **WHEN** 修改代號 YAML 後再次求解或讀取代號對照
- **THEN** 使用新的對照表

### Requirement: 輸入與輸出的代號轉換
輸入的打亂 SHALL 可用自訂代號；輸出的解法 MUST 同時提供自訂代號版（`moves`）與標準記號版（`moves_standard`）。輸出反向對應用最長匹配（先比序列長度，相同長度再比代號），收不掉的保留標準記號。

#### Scenario: 最長匹配
- **WHEN** 對照表有 `右: "R"`、`上: "U"`、`右上: "R U"`，輸出序列為 `R U F2`
- **THEN** 顯示為 `右上 F2`

### Requirement: 不支援的轉法與未定義代號
對應到本版不支援的轉法（寬層轉、M/E/S）的代號 MUST NOT 用於輸出，該位置一律顯示標準記號；若出現在輸入的打亂中，系統 SHALL 回報錯誤並指出該 token。未定義的代號也 SHALL 回報錯誤並指出是哪一個 token（介面顯示該 token）。

#### Scenario: 未定義代號
- **WHEN** 打亂含未定義的代號
- **THEN** 回報錯誤，並指出該 token

#### Scenario: 不支援的轉法不出現在輸出
- **WHEN** 對照表含 `Mx: "M"`
- **THEN** 該代號不出現在輸出，也不出現在提供給介面的代號對照中

### Requirement: 代號對照供介面使用
`api.notation_aliases()` SHALL 回傳各記號 preset 的可用代號 → 標準 token 陣列，排除本版不支援的轉法；`standard` 對應空表。每次呼叫都重新讀取 YAML。

#### Scenario: 取得代號對照
- **WHEN** 呼叫 `notation_aliases()`
- **THEN** `standard` 為 `{}`，`mine` 含 `Sx: ["R", "U", "R'", "U'"]` 且不含 `Mx`

### Requirement: 整顆轉動與視角
`frame.py` SHALL 提供 24 種視角與 x/y/z 的換算表。輸入的打亂可以含 x/y/z；`strip_rotations(moves)` 把它換算成後續面轉的重新對應，核心不需要知道視角。解法以打亂結束時的視角表示。

#### Scenario: 含整顆轉動的打亂
- **WHEN** 打亂含 x/y/z
- **THEN** 核心收到的只有面轉，且求出的解在打亂結束時的視角下能復原

### Requirement: 記號互轉
notation 層 SHALL 提供把一段打亂從一種記號轉成另一種記號的函式：先展開成標準記號，再以目標對照表做最長匹配。若結果無法完整還原原本的標準序列（例如自訂代號與標準記號同名），MUST 回報錯誤而不是改變方塊狀態。

#### Scenario: 標準記號轉自訂代號
- **WHEN** 對照表為 `右: "R"`、`上: "U"`、`右上: "R U"`，把 `R U F2` 從標準記號轉成該記號
- **THEN** 得到 `右上 F2`，再轉回標準記號為 `R U F2`

#### Scenario: 代號與標準記號衝突
- **WHEN** 對照表把 `R` 定義為 `U`，把 `R U` 轉成該記號
- **THEN** 回報衝突錯誤

#### Scenario: 未定義代號
- **WHEN** 轉換含未定義代號的打亂
- **THEN** 回報錯誤並指出該 token
