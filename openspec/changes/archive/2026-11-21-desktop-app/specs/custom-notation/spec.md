# Spec Delta

## MODIFIED Requirements

### Requirement: 不支援的轉法與未定義代號
對應到本版不支援的轉法（寬層轉、M/E/S）的代號 MUST NOT 用於輸出，該位置一律顯示標準記號；若出現在輸入的打亂中，系統 SHALL 回報錯誤並指出該 token。未定義的代號也 SHALL 回報錯誤並指出是哪一個 token（介面顯示該 token）。

#### Scenario: 未定義代號
- **WHEN** 打亂含未定義的代號
- **THEN** 回報錯誤，並指出該 token

#### Scenario: 不支援的轉法不出現在輸出
- **WHEN** 對照表含 `Mx: "M"`
- **THEN** 該代號不出現在輸出，也不出現在提供給介面的代號對照中

## ADDED Requirements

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
