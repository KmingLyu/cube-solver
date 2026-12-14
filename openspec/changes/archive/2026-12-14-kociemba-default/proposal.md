# Proposal

## Why

「最佳解」的策略目前預設是 IDA*（Korf）。它保證最短，但隨機狀態常常要跑滿 60 秒的時限才放棄、改回傳 Kociemba 的解，等待時間太長。日常使用多半只要一個夠短的解，所以使用者希望選「最佳解」時，策略預設為 Kociemba（數秒內就有 ≤ 20 步的解）；真的要證明最短時再手動切到 IDA*。

## What Changes

- 開啟主視窗時，「最佳解」的策略預設為 Kociemba（原本是 IDA*）。
- 其餘行為不變：多段解法（LBL、CFOP、Roux）仍只能選 IDA*；從多段解法切回最佳解時，仍還原使用者先前在最佳解選的策略（使用者改選 IDA* 後，切走再切回來仍是 IDA*）。
- 策略選單的選項順序不變（IDA* 在前、Kociemba 在後），只改預設選取。

## 不在範圍內

- 把策略選擇記到下次開啟（目前策略不保存，每次開啟都回到預設）。
- `api.solve()` 的預設策略（核心維持 IDA*；只改介面的預設選取）。
- 其他解法的策略。

## Capabilities

### New Capabilities

（無）

### Modified Capabilities

- `desktop-ui`：「求解設定」新增「最佳解的策略預設為 Kociemba」。

## Impact

- **程式**：`gui/main_window.py` 記住策略的初始值（`_kept_strategy`）改為 Kociemba。
- **測試**：新增預設值的測試；既有測試不修改（它們都明確選取策略，或使用只能選 IDA* 的多段解法）。
- **文件**：`README.md` 的「使用方式」策略說明。
- **核心、套件**：不改。
