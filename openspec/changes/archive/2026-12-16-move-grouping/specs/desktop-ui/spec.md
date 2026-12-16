# Spec Delta

## ADDED Requirements

### Requirement: 打亂的展開預覽
打亂序列含括號群組且合法時，輸入欄位下方 SHALL 以次要文字顯示一行唯讀的展開結果與步數（只算面轉），例如「展開（4 步）：R U R U」。展開結果使用目前選的轉動記號：拆開括號後以最長匹配收回代號，收不掉的保留標準記號。超過 200 個 token 時只顯示前 200 個並以「…」結尾。不含括號時不顯示；有錯誤時只顯示錯誤。展開預覽 MUST NOT 修改打亂欄位的文字。

#### Scenario: 含括號時顯示展開
- **WHEN** 記號為 `standard`，在打亂欄位輸入 `(R U)2 F`
- **THEN** 輸入欄位下方顯示「展開（5 步）：R U R U F」，打亂欄位文字仍為 `(R U)2 F`（pytest-qt）

#### Scenario: 不含括號時不顯示
- **WHEN** 在打亂欄位輸入 `R U F`
- **THEN** 不顯示展開預覽（pytest-qt）

#### Scenario: 用目前的記號收回代號
- **WHEN** 記號為 `mine`，在打亂欄位輸入 `(Sx)-1`
- **THEN** 展開預覽顯示「展開（4 步）：Sxi」（pytest-qt）

#### Scenario: 有錯誤時只顯示錯誤
- **WHEN** 在打亂欄位輸入 `(R U)2 Q`
- **THEN** 只顯示指出 token `Q` 的錯誤，不顯示展開預覽（pytest-qt）

#### Scenario: 切換記號後更新
- **WHEN** 打亂欄位為 `(R U R' U')2`，記號從 `standard` 切到 `mine`
- **THEN** 展開預覽改為「展開（8 步）：Sx Sx」（pytest-qt）

#### Scenario: 過長時截斷
- **WHEN** 記號為 `standard`，在打亂欄位輸入 `((R U)10)15`
- **THEN** 展開預覽顯示「展開（300 步）：」加上前 200 個 token，並以「…」結尾（pytest-qt）
