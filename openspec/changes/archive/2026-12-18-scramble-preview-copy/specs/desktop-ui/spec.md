# Spec Delta

## MODIFIED Requirements

### Requirement: 打亂的展開預覽
打亂序列含括號群組且合法時，輸入欄位下方 SHALL 以次要文字顯示唯讀的展開預覽：第一行是標題「展開（N 步）」（N 只算面轉），第二行是展開後的轉法，例如「R U R U」。轉法使用目前選的轉動記號：拆開括號後以最長匹配收回代號，收不掉的保留標準記號。超過 200 個 token 時只顯示前 200 個並以「…」結尾。轉法那一行點一下（沒有拖曳）MUST 全選轉法。不含括號時不顯示；有錯誤時只顯示錯誤。展開預覽 MUST NOT 修改打亂欄位的文字。

#### Scenario: 含括號時顯示展開
- **WHEN** 記號為 `standard`，在打亂欄位輸入 `(R U)2 F`
- **THEN** 輸入欄位下方顯示標題「展開（5 步）」與轉法「R U R U F」，打亂欄位文字仍為 `(R U)2 F`（pytest-qt）

#### Scenario: 不含括號時不顯示
- **WHEN** 在打亂欄位輸入 `R U F`
- **THEN** 不顯示展開預覽（pytest-qt）

#### Scenario: 用目前的記號收回代號
- **WHEN** 記號為 `mine`，在打亂欄位輸入 `(Sx)-1`
- **THEN** 展開預覽的標題為「展開（4 步）」，轉法為「Sxi」（pytest-qt）

#### Scenario: 有錯誤時只顯示錯誤
- **WHEN** 在打亂欄位輸入 `(R U)2 Q`
- **THEN** 只顯示指出 token `Q` 的錯誤，不顯示展開預覽（pytest-qt）

#### Scenario: 切換記號後更新
- **WHEN** 打亂欄位為 `(R U R' U')2`，記號從 `standard` 切到 `mine`
- **THEN** 展開預覽的標題為「展開（8 步）」，轉法改為「Sx Sx」（pytest-qt）

#### Scenario: 過長時截斷
- **WHEN** 記號為 `standard`，在打亂欄位輸入 `((R U)10)15`
- **THEN** 展開預覽的標題為「展開（300 步）」，轉法為前 200 個 token 並以「…」結尾（pytest-qt）

#### Scenario: 點一下全選轉法
- **WHEN** 在打亂欄位輸入 `(R U)2`，在轉法那一行點一下（不拖曳）
- **THEN** 選取的文字為「R U R U」（pytest-qt）

#### Scenario: 拖曳選取部分轉法
- **WHEN** 在轉法那一行從第一個字拖曳到中間
- **THEN** 只選取拖曳經過的部分，不會變成全選（pytest-qt）

### Requirement: 打亂訊息可選取複製
打亂欄位下方的錯誤訊息與展開預覽 SHALL 可以用滑鼠拖曳選取，也 MUST 可以在取得焦點後用鍵盤全選並複製到剪貼簿；右鍵選單 MUST 提供複製。訊息仍是唯讀，不得被編輯。

#### Scenario: 複製展開預覽
- **WHEN** 在打亂欄位輸入 `(R U)2`，點選展開預覽的轉法後按全選與複製
- **THEN** 剪貼簿內容為「R U R U」，不含標題（pytest-qt）

#### Scenario: 複製錯誤訊息
- **WHEN** 在打亂欄位輸入 `R Q`，點選錯誤訊息後按全選與複製
- **THEN** 剪貼簿內容為錯誤訊息全文，且含 `Q`（pytest-qt）

#### Scenario: 訊息不可編輯
- **WHEN** 錯誤訊息或展開預覽取得焦點後輸入文字
- **THEN** 訊息內容不變（pytest-qt）
