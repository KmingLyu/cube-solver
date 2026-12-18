# Proposal

## Why

目前群組撇號和負次方都會倒序取逆。使用者希望保留原本的步驟順序，只反轉各步方向，並能繼續用負次方撤銷整段操作。

## What Changes

- **BREAKING** 群組 `(A)'` 改為逐步反向，`(A)n'` 將逐步反向的結果重複 n 次。`(R U)'` 展開為 `R' U'`。
- `(A)-n` 保留整體取逆後重複 n 次的語意。舊公式與 YAML 若需維持原結果，將群組後綴 `'`、`n'` 分別改寫為 `-1`、`-n`。
- 自訂代號和巢狀群組先展開。打亂、預覽、記號互轉與 YAML 定義使用相同規則。

## Capabilities

### New Capabilities

無。

### Modified Capabilities

- `custom-notation` 移除「負次方取逆」中的撇號別名，新增「群組逐步反向」。

## Impact

涉及 notation/grouping.py、記號與預覽測試、README.md 及 docs/move-grouping.md。沿用現有介面與套件。

## 不在範圍內

不改單步後綴、空白分隔、次方限制、求解演算法或預覽排版。不自動修改使用者的 YAML，不新增倒序運算符或相容模式。
