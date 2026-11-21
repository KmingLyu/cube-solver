# Spec Delta

## MODIFIED Requirements

### Requirement: 介面用的查詢函式
`api.py` SHALL 提供介面所需的查詢：`method_infos()`（解法 id、名稱、各段名稱）、`optimal_method_ids()`、`notation_names()`、`notation_aliases()`、`tables_ready()`，以及 18 種標準面轉的清單。

#### Scenario: 列出記號
- **WHEN** 呼叫 `notation_names()`
- **THEN** 第一個是 `standard`，其後是 `notation/presets/` 中各 YAML 的檔名

#### Scenario: 列出解法
- **WHEN** 呼叫 `method_infos()`
- **THEN** 含 `{"id": "lbl", "name": "LBL", "stages": [...]}`，順序依 `display_order`

#### Scenario: 面轉清單
- **WHEN** 取得標準面轉清單
- **THEN** 共 18 個，前三個為 `U`、`U2`、`U'`

## ADDED Requirements

### Requirement: 隨機狀態打亂
`api.py` SHALL 提供隨機狀態打亂：均勻抽樣一個合法狀態，以 Kociemba 求解後取反序，回傳標準記號的打亂序列。可傳入亂數產生器以便重現。

#### Scenario: 打亂可重現且合法
- **WHEN** 以相同種子呼叫兩次
- **THEN** 得到相同的打亂；套用後的狀態合法、不是復原狀態，且與抽樣的狀態相同

#### Scenario: 打亂長度
- **WHEN** 產生隨機打亂
- **THEN** 步數 ≤ 24，且不含同面連續轉動
