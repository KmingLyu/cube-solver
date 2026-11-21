# http-api

## Purpose

FastAPI 轉接層（`server/app.py`）：只做輸入解析、呼叫 `api.solve()`、包成 JSON，同時 serve `web/` 靜態前端。API 只有兩支，其餘路徑都是靜態前端。

## Requirements

### Requirement: 轉接層不含演算法
`server/app.py` SHALL 只做輸入解析、呼叫 `solve()`、包成 JSON；`/solve` 用 `def`，讓 FastAPI 丟進 threadpool。效能優化 MUST NOT 改變 API 介面。

#### Scenario: 求解不阻塞其他請求
- **WHEN** 一個 `/solve` 正在搜尋
- **THEN** 其他請求（例如 `/meta`）仍能回應

### Requirement: GET /meta
`GET /meta` SHALL 回傳介面下拉選單需要的資料：

```json
{
  "methods": [{"id": "cfop", "name": "CFOP", "stages": ["Cross", "F2L", "OLL", "PLL"]}],
  "optimal_methods": ["optimal"],
  "notations": ["standard", "mine"],
  "notation_aliases": {"standard": {}, "mine": {"Sx": ["R", "U", "R'", "U'"]}},
  "moves": ["U", "U2", "U'", "..."],
  "tables_ready": true
}
```

- `optimal_methods`：只有一段且為 `solve: all` 的解法 id；前端據此在超時時說明「回傳的是 Kociemba 的解，未證明最短」
- `notation_aliases`：各記號 preset 的可用代號 → 標準 token 陣列，排除本版不支援的轉法；每次取得 `/meta` 都重新讀取 YAML

#### Scenario: 修改代號 YAML 後重新取得
- **WHEN** 修改代號 YAML 後再呼叫 `GET /meta`
- **THEN** `notation_aliases` 反映新內容，不需重啟

### Requirement: POST /solve
`POST /solve` SHALL 接受 `scramble` 與 `facelets` 二擇一，其餘欄位選填：

```json
{
  "scramble": "R U R' F2 D",
  "facelets": null,
  "method": "cfop",
  "strategy": "ida",
  "notation": "standard",
  "allowed_moves": "<R,U,F>",
  "allow_rotations": false,
  "timeout_s": 60
}
```

回應為 `Solution` 的 JSON：

```json
{
  "method": "cfop",
  "optimal": false,
  "stages": [
    {"name": "Cross", "moves": "D' F2", "moves_standard": "D' F2", "length": 2}
  ],
  "total_length": 52,
  "rotations": 0,
  "elapsed_ms": 812,
  "complete": true,
  "scramble_standard": "R U R' F2 D"
}
```

#### Scenario: scramble 與 facelets 都給
- **WHEN** 請求同時帶 `scramble` 與 `facelets`
- **THEN** 回 422

### Requirement: 錯誤狀態碼
系統 SHALL 依下表回應：

| 狀態碼 | 情況 |
| --- | --- |
| 200 | 成功；超時但有部分結果時也回 200，`optimal: false` |
| 408 | 超時且沒有任何解 |
| 422 | 狀態不合法、代號未定義、限定轉法下不可解、轉法交集為空；`detail` 帶原因（代號錯誤時為 `{"message", "token"}`） |
| 503 | 表尚未建立完成 |

#### Scenario: 未定義代號
- **WHEN** 打亂含未定義代號
- **THEN** 回 422，`detail` 為 `{"message", "token"}` 並指出該 token

### Requirement: 本機使用
系統 SHALL 預設只聽 `127.0.0.1`、無認證；容器內聽 `0.0.0.0`。

#### Scenario: 本機預設位址
- **WHEN** 未設定 `HOST` 啟動
- **THEN** 只在 `127.0.0.1` 監聽
