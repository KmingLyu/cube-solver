# Design

## Context

- 3D 顏色目前寫死在 `gui/cube_view.py` 的 `COLORS`（面代號 → RGBA）。`CubeModel` 的貼紙以面代號（U R F D L B）記錄「這張貼紙原本屬於哪一面」，所以換配色只需要換「面代號 → 顏色」的對照，不必動模型。
- 拿法目前由解法 preset 的 `hold`（`z2`）決定：`api.solve()` 依 `hold_frame()` 把狀態換到拿法下的視角，再在解法開頭加上 `z2`。
- 視角由 pyqtgraph `GLViewWidget` 的相機參數（distance、elevation、azimuth、center）決定，建構時以 `setCameraPosition(distance=9, elevation=28, azimuth=-60)` 設定。
- 動機見 proposal.md「Why」。

## Goals / Non-Goals

**Goals:**
- 顏色配置與自訂代號的使用方式一致：preset 資料夾、下拉選單、每次重新讀檔、記住選擇
- 不改動搜尋演算法與 `CubeModel`；核心只多一個 `use_hold` 參數
- 「標準」配置的行為與現在完全相同

**Non-Goals:**
- 不讓核心知道顏色：顏色只存在於配置與 3D 顯示
- 不支援半透明、色碼或額外顏色

## Decisions

### D1. 顏色配置放在獨立的 `colors/` 套件
```
src/cube_solver/colors/
├── __init__.py
├── scheme.py        # ColorScheme、load()、list_schemes()、STANDARD；不依賴 Qt
└── presets/white-bottom.yaml
```
- **理由**：配置是使用者可編輯的資料，和 `notation/presets/` 同樣放在套件內；讀取邏輯是純 Python，可直接用 pytest 測試，也不違反「核心不 import 介面套件」。
- **替代方案**：放在 `gui/` 底下——可行，但讀檔與驗證就得跟 Qt 綁在一起測試；放進 `api.py`——顏色與求解無關，不該進核心入口。
- 顏色名稱以字典正規化：`白`／`白色`／`white` → `white`，其餘五色同理；RGBA 值移到 `colors/scheme.py` 的 `RGBA`，`cube_view.py` 不再自己定義顏色。

### D2. 「標準」不是檔案，而是程式內建的常數
- `STANDARD`（U 白、R 紅、F 綠、D 黃、L 橘、B 藍）代表「沿用現在的行為」：3D 用這組顏色、求解 `use_hold=True`。
- **理由**：「沒有設定就用目前的情況」必須永遠可用，不能因為使用者刪改檔案而消失；也讓「是否套用 hold」有明確的判斷依據（選的是不是 `STANDARD`）。

### D3. 自訂配置 = 使用者的拿法，所以停用 hold
- 選自訂配置時，主視窗以 `use_hold=False` 呼叫 `api.solve()`。
- `api.solve()` 內部把 `use_hold=False` 視為「這個解法的 hold 為空」：不做 `to_hold_view`、`lead` 為空、各段結果直接以打亂結束時的視角換回使用者的稱呼。這只是既有程式中 `if m.hold:` 分支的條件多一個參數，不改搜尋本身。
- **理由**：使用者用配置明確說出了自己的拿法，解法 preset 的 `hold`（為白上綠前的使用者設計）就不再適用。
- **替代方案**：把配置換算成一個 hold（例如 D 白 → `z2`）再交給解法——會讓 x2／y2／z2 以外的配置無法表達，也和使用者「打亂與解法用同一個拿法」的要求不符。

### D4. 切換配置時的解法處理
- 拿法是否改變 = 切換前後「是否為 `STANDARD`」不同。
- 拿法改變且目前解法的解法 preset 有 `hold` → 清除解法、播放器與時間軸，訊息提示「顏色配置改變了拿法，請重新求解」。
- 其他情況（自訂 ↔ 自訂、或解法沒有 `hold`）→ 只重新上色；`CubeModel` 不變，因為打亂本身不受顏色影響。
- 判斷「解法有沒有 hold」需要解法的資訊：新增 `api.method_has_hold(method_id) -> bool`，介面不必讀 preset。不在 `method_infos()` 加欄位，因為既有的 `test_method_infos` 以完整 dict 比對，加欄位等於修改已通過的測試。

### D5. 3D view 的配色與重設視角
- `CubeView` 新增 `set_colors(scheme)`：更新面代號 → RGBA 對照後用目前的 `CubeModel` 重畫；`set_model` 需要保存最後一次的 model。
- `CubeView` 新增 `reset_camera()`：把 distance、elevation、azimuth 與 center 設回 `DEFAULT_CAMERA` 常數（建構時也用同一個常數）。不影響動畫與方塊狀態。
- 主視窗的 `CubeViewLike` protocol 加上這兩個方法；測試用的 `FakeView` 同步加上，記錄呼叫。
- 「重設視角」按鈕放在播放控制列的右側（與方塊狀態無關的操作和播放按鈕分開）。

### D6. 設定與打包
- `UiSettings` 新增 `color_scheme`（存 preset 名稱；標準存 `standard`）。
- PyInstaller 設定已用 `collect_data_files("cube_solver", includes=["**/*.yaml"])`，新的 `colors/presets/*.yaml` 會自動收進去；打包後以自我測試之外的手動驗收確認選單有範例配置。

## Risks / Trade-offs

- [使用者在自訂配置下輸入比賽打亂，得到的狀態與比賽不同] → README 說明：自訂配置的打亂套用在自己的拿法上；要重現比賽打亂請用「標準」。
- [鏡像配色（實體不存在）也被接受] → 這是刻意的簡化：只影響顯示，不影響求解正確性；規格已寫明不檢查。

## Migration Plan

- 新功能預設為「標準」，既有使用者升級後畫面與解法不變。
- 回復方式：`git revert` 此 change 的 commit；使用者設定檔中多出的 `color_scheme` 會被舊版忽略。
