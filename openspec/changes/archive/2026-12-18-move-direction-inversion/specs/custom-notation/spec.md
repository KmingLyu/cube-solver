## ADDED Requirements

### Requirement: 群組逐步反向
系統 SHALL 將 `(A)'` 解讀為先展開 A 的內層群組與自訂代號，再依原順序將每個標準轉動反向。面轉和 x/y/z 的四分之一圈互換方向，半圈不變。`(A)n'` SHALL 重複此結果 n 次，n 沿用正次方限制。打亂輸入與 YAML 代號定義都適用。單步後綴維持原義。

#### Scenario: 逐步反向與重複
- **WHEN** 分別展開 `(R U)'`、`(R U)2'`、`(R U R' U')'`
- **THEN** 依序得到 `R' U'`、`R' U' R' U'`、`R' U' R U`

#### Scenario: 面轉與整顆轉動
- **WHEN** 展開 `(R2' U' x y2 z')'`
- **THEN** 得到 `R2 U x' y2 z`

#### Scenario: 巢狀反向與取逆
- **WHEN** 分別展開 `((R U)')'`、`((R U)')-1` 和 `((R U)-1)'`
- **THEN** 依序得到 `R U`、`U R` 和 `U R`

#### Scenario: 代號與記號互轉
- **WHEN** 目標記號定義 `右上` 為 `R U`，將標準記號 `(R U)2'` 轉成目標記號
- **THEN** 得到 `(右上)2'`，展開為 `R' U' R' U'`

#### Scenario: YAML 使用逐步反向
- **WHEN** YAML 將代號 A 定義為 `(R U)'`，將 B 定義為 `(R U)-1`
- **THEN** 輸入 `A B` 展開為 `R' U' U' R'`

## MODIFIED Requirements

### Requirement: 負次方取逆
`(A)-n` SHALL 代表 A 的逆序列重複 n 次。逆序列為 A 展開成標準記號後，把順序倒過來，每一步取反向：`X`↔`X'`、`X2` 不變，x/y/z 同理。自訂代號先展開再取逆。

#### Scenario: 逆一次
- **WHEN** 展開 `(R U)-1`
- **THEN** 得到 `U' R'`

#### Scenario: 逆兩次
- **WHEN** 展開 `(R U)-2`
- **THEN** 得到 `U' R' U' R'`

#### Scenario: 半圈與整顆轉動的逆
- **WHEN** 展開 `(R2 U x)-1`
- **THEN** 得到 `x' U' R2`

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

#### Scenario: 連續兩次取逆
- **WHEN** 展開 `((R U)-1)-1`
- **THEN** 得到 `R U`

#### Scenario: 撇號寫法
- **WHEN** 舊公式 `(R U R' U')'` 和 `(R U)2'` 需要保留整體取逆效果，分別改寫成 `(R U R' U')-1` 和 `(R U)-2` 後展開
- **THEN** 分別得到 `U R U' R'` 和 `U' R' U' R'`
