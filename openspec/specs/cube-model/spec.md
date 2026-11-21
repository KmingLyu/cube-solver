# cube-model

## Purpose

方塊狀態的內部表示、18 種標準面轉、facelet 輸入輸出與合法性檢查（`core/` 與 `notation/standard.py`）。核心只認這 18 種面轉，其他記號都在 notation 層轉換。

## Requirements

### Requirement: Cubie 狀態表示
系統 SHALL 以 `CubieCube` 表示方塊狀態：`cp[8]`、`co[8]`（0/1/2）、`ep[12]`、`eo[12]`（0/1）。`multiply(a, m)` 對狀態 `a` 套用轉法 `m`；6 個基本轉法定義為常數，2、3 次轉就是重複套用。

方向慣例：U/D 不改方向；F/B/L/R 使 4 顆角塊依序 +1 +2 +1 +2；只有 F/B 翻邊。

#### Scenario: 打亂加上反序會復原
- **WHEN** 對復原狀態套用任意打亂，再套用該打亂的反序
- **THEN** 狀態回到復原

#### Scenario: 基本轉法的週期
- **WHEN** 任一基本轉法連續套用 4 次
- **THEN** 狀態回到原狀

### Requirement: 核心只有 18 種面轉
核心 MUST 只認標準 18 種面轉（U U2 U' … B'）。整顆轉動（x/y/z）與自訂代號 SHALL 全部在 notation 層轉換。本版不支援中間層（M/E/S）與寬層轉。

#### Scenario: 標準記號解析
- **WHEN** 呼叫 `parse("R U' F2")`
- **THEN** 回傳對應的 3 個 `Move`，且 `format()` 可轉回相同字串

### Requirement: Facelet 表示
系統 SHALL 支援 54 字元 facelet 字串（順序 URFDLB）與 `CubieCube` 的雙向轉換。

#### Scenario: Facelet 來回轉換一致
- **WHEN** 將任一合法 `CubieCube` 轉成 facelet 字串再轉回
- **THEN** 得到相同的狀態

### Requirement: 合法性檢查
`validate()` SHALL 檢查排列奇偶一致、`sum(co) % 3 == 0`、`sum(eo) % 2 == 0`；facelet 輸入另檢查顏色數量。失敗時 MUST 丟出具名例外，指出是哪一項不合法。

#### Scenario: 不合法狀態
- **WHEN** 輸入奇偶不一致、方向和不對或顏色數量錯誤的狀態
- **THEN** 丟出具名例外並說明是哪一項不合法（HTTP 層回 422）

### Requirement: 座標
`coords.py` SHALL 提供把部分狀態壓成整數 index 的座標函式（corner orientation、edge orientation、cross edges、UD-slice 等），供查表使用。

#### Scenario: 復原狀態的座標
- **WHEN** 對復原狀態計算任一座標
- **THEN** 得到該座標定義的復原值
