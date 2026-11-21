# Spec Delta

## REMOVED Requirements

### Requirement: 轉接層不含演算法
**Reason**: 桌面視窗直接呼叫核心，不再有 HTTP 轉接層。
**Migration**: 介面只透過 `api.py` 使用演算法（見 `architecture`、`solve-api`）；背景求解見 `desktop-ui`。

### Requirement: GET /meta
**Reason**: HTTP API 移除。
**Migration**: 改用 `api.method_infos()`、`api.optimal_method_ids()`、`api.notation_names()`、`api.notation_aliases()`、`api.tables_ready()`（見 `solve-api`）。

### Requirement: POST /solve
**Reason**: HTTP API 移除。
**Migration**: 直接呼叫 `api.solve()`（見 `solve-api`）。

### Requirement: 錯誤狀態碼
**Reason**: 不再有 HTTP 狀態碼。
**Migration**: 核心丟出的具名例外由介面顯示原因（見 `desktop-ui` 的「錯誤顯示」）。

### Requirement: 本機使用
**Reason**: 不再監聽任何網路埠。
**Migration**: 無需處理；桌面程式不對外提供服務。
