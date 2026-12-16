# Spec Delta

## ADDED Requirements

### Requirement: 括號群組與正次方
打亂輸入 SHALL 支援括號群組：`(A)n` 代表序列 A 重複 n 次（n 為正整數，緊接在 `)` 之後、不可有空白）；沒寫次方時等於次方 1。群組內可以放面轉、x/y/z 與自訂代號，群組可以巢狀。括號本身也是 token 的分界，`R(U)` 與 `R (U)` 相同。展開只改寫符號，MUST NOT 依方塊狀態化簡。

#### Scenario: 正次方重複
- **WHEN** 展開 `(R U)2`
- **THEN** 得到 `R U R U`

#### Scenario: 沒寫次方
- **WHEN** 展開 `(R U) F`
- **THEN** 得到 `R U F`，與目前的行為相同

#### Scenario: 巢狀群組
- **WHEN** 展開 `((R U)2 F)2`
- **THEN** 得到 `R U R U F R U R U F`

#### Scenario: 群組內的自訂代號與整顆轉動
- **WHEN** 以 `mine` 記號展開 `(Sx y)2`
- **THEN** 得到 `R U R' U' y R U R' U' y`

#### Scenario: 括號是 token 分界
- **WHEN** 展開 `R(U)2`
- **THEN** 得到 `R U U`

#### Scenario: 不依狀態化簡
- **WHEN** 展開 `(R)4`
- **THEN** 得到 `R R R R`（4 步），不會消成空序列

### Requirement: 負次方取逆
`(A)-n` SHALL 代表 A 的逆序列重複 n 次。逆序列為 A 展開成標準記號後，把順序倒過來，每一步取反向：`X`↔`X'`、`X2` 不變，x/y/z 同理。`(A)'` 等於 `(A)-1`，`(A)n'` 等於 `(A)-n`。自訂代號先展開再取逆。

#### Scenario: 逆一次
- **WHEN** 展開 `(R U)-1`
- **THEN** 得到 `U' R'`

#### Scenario: 逆兩次
- **WHEN** 展開 `(R U)-2`
- **THEN** 得到 `U' R' U' R'`

#### Scenario: 半圈與整顆轉動的逆
- **WHEN** 展開 `(R2 U x)-1`
- **THEN** 得到 `x' U' R2`

#### Scenario: 撇號寫法
- **WHEN** 分別展開 `(R U R' U')'` 與 `(R U)2'`
- **THEN** 分別得到 `U R U' R'` 與 `U' R' U' R'`

#### Scenario: 自訂代號的逆
- **WHEN** 以 `mine` 記號展開 `(Sx)-1`
- **THEN** 得到 `U R U' R'`

#### Scenario: 序列與其逆序列抵消
- **WHEN** 對隨機產生的序列 A（含面轉與 x/y/z），把 `A (A)-1` 套用到復原狀態
- **THEN** 方塊仍為復原狀態

#### Scenario: 乘積的逆
- **WHEN** 對隨機產生的序列 A、B，分別套用 `(A B)-1` 與 `(B)-1 (A)-1`
- **THEN** 兩者得到相同的方塊狀態

#### Scenario: 次方的逆
- **WHEN** 對隨機產生的序列 A 與 n（1 到 5），分別套用 `((A)n)-1`、`((A)-1)n` 與 `(A)-n`
- **THEN** 三者展開後的標準序列相同

### Requirement: 群組語法錯誤
群組寫法不合法時，系統 SHALL 回報錯誤並指出是哪一個 token：括號沒配對（指出 `(` 或 `)`）、空括號（指出 `()`）、次方格式錯誤、次方為 0、次方絕對值超過 99（皆指出次方文字），以及整段展開後超過 10,000 步（指出造成超出的次方文字）。這類錯誤 MUST 和代號錯誤一樣能在介面上顯示該 token。

#### Scenario: 括號沒配對
- **WHEN** 分別展開 `(R U` 與 `R U)`
- **THEN** 分別回報錯誤並指出 `(` 與 `)`

#### Scenario: 空括號
- **WHEN** 展開 `()2`
- **THEN** 回報錯誤並指出 `()`

#### Scenario: 次方為 0 或過大
- **WHEN** 分別展開 `(R U)0` 與 `(R U)100`
- **THEN** 分別回報錯誤並指出 `0` 與 `100`

#### Scenario: 次方格式錯誤
- **WHEN** 展開 `(R U)2F`
- **THEN** 回報錯誤並指出 `2F`

#### Scenario: 展開過長
- **WHEN** 展開 `((R U)99)99`
- **THEN** 回報錯誤並指出 `99`，不產生展開結果

#### Scenario: 介面指出群組錯誤
- **WHEN** 在打亂欄位輸入 `(R U`
- **THEN** 輸入欄位下方說明錯誤並指出 token `(`（pytest-qt）

## MODIFIED Requirements

### Requirement: 代號 preset 格式
代號 preset SHALL 放在 `notation/presets/*.yaml`，格式為 `name` + `aliases: {代號: "標準序列"}`，支援一對一（`A → R`）與一對多（`Sx → R U R' U'`），序列可含整顆轉動 x/y/z 與括號群組（如 `"(R U R' U')2"`，規則同打亂輸入）。記號清單以檔名列出，`standard` 為內建標準記號。

#### Scenario: 代號來回轉換一致
- **WHEN** 以 `expand(tokens)` 把自訂代號展開成標準記號，再以 `collapse(moves)` 轉回
- **THEN** 展開後的標準序列相同

#### Scenario: 代號定義使用群組
- **WHEN** 對照表含 `Sx2: "(R U R' U')2"`，展開 `Sx2`
- **THEN** 得到 `R U R' U' R U R' U'`

### Requirement: 記號互轉
notation 層 SHALL 提供把一段打亂從一種記號轉成另一種記號的函式：先展開成標準記號，再以目標對照表做最長匹配。括號群組與次方 MUST 保留，只轉換群組內的代號（最長匹配不跨越括號）。若結果無法完整還原原本的標準序列（例如自訂代號與標準記號同名），MUST 回報錯誤而不是改變方塊狀態。

#### Scenario: 標準記號轉自訂代號
- **WHEN** 對照表為 `右: "R"`、`上: "U"`、`右上: "R U"`，把 `R U F2` 從標準記號轉成該記號
- **THEN** 得到 `右上 F2`，再轉回標準記號為 `R U F2`

#### Scenario: 代號與標準記號衝突
- **WHEN** 對照表把 `R` 定義為 `U`，把 `R U` 轉成該記號
- **THEN** 回報衝突錯誤

#### Scenario: 未定義代號
- **WHEN** 轉換含未定義代號的打亂
- **THEN** 回報錯誤並指出該 token

#### Scenario: 保留群組結構
- **WHEN** 對照表為 `右: "R"`、`上: "U"`、`右上: "R U"`，把 `(R U)2 F2 (R)'` 從標準記號轉成該記號
- **THEN** 得到 `(右上)2 F2 (右)'`，再轉回標準記號為 `(R U)2 F2 (R)'`
