# desktop-ui Specification

## Purpose
桌面視窗介面：輸入打亂或 facelet、選擇解法與記號、限定轉法，在背景求解，並以可旋轉的 3D 方塊播放解法。

## Requirements

### Requirement: 啟動與建表進度
啟動時系統 SHALL 先確認表已就緒；缺表時在背景建表並顯示進度視窗，建表完成前 MUST NOT 允許求解。表就緒後開啟主視窗。

#### Scenario: 第一次啟動
- **WHEN** 資料夾中沒有任何表時啟動程式
- **THEN** 顯示建表進度，完成後開啟主視窗且可以求解（手動驗收）

#### Scenario: 表未就緒時不能求解
- **WHEN** 表尚未就緒
- **THEN** 求解按鈕停用，狀態列說明表尚未就緒（pytest-qt）

### Requirement: 輸入方式
主視窗 SHALL 提供兩種輸入：打亂序列（標準或自訂代號，可含 x/y/z）與 54 字元 facelet 字串，兩者以分頁切換，求解時使用目前分頁的輸入。

#### Scenario: Facelet 輸入求解
- **WHEN** 在 facelet 分頁輸入合法字串並求解
- **THEN** 顯示解法，播放起點為該狀態（pytest-qt）

### Requirement: 隨機打亂
「隨機打亂」SHALL 產生隨機狀態打亂（隨機合法狀態的解法反序），填入打亂欄位並切到打亂分頁；以所選記號顯示，未匹配者保留標準記號。

#### Scenario: 產生隨機打亂
- **WHEN** 按下「隨機打亂」
- **THEN** 打亂欄位填入打亂序列，套用後的狀態不是復原狀態（pytest-qt）

### Requirement: 求解設定
主視窗 SHALL 提供解法選單（依 `display_order` 排序）、策略選單（IDA*／Kociemba）、限定轉法（六個面的勾選或直接輸入如 `<R,U>`，文字優先）與「允許整顆轉動」勾選。時限不在介面上設定，使用預設 60 秒。

#### Scenario: 解法選單順序
- **WHEN** 開啟主視窗
- **THEN** 解法選單依序為最佳解、LBL、CFOP、Roux（pytest-qt）

#### Scenario: 介面沒有時限設定
- **WHEN** 檢查主視窗的控制項
- **THEN** 沒有時限設定，求解使用預設 60 秒（pytest）

### Requirement: 背景求解
求解 SHALL 在背景執行，求解期間視窗保持回應；求解中求解按鈕停用並顯示「求解中」。

#### Scenario: 求解中視窗仍可操作
- **WHEN** 送出需要數秒的求解
- **THEN** 求解期間視窗仍能回應操作，完成後顯示結果（pytest-qt）

### Requirement: 錯誤顯示
輸入不合法、代號未定義、限定轉法下不可解、轉法交集為空、超時且無解或解法不存在時，介面 SHALL 顯示錯誤原因；代號錯誤時 MUST 指出是哪一個 token。

#### Scenario: 未定義代號
- **WHEN** 以 `R Q` 求解
- **THEN** 顯示錯誤並指出 token `Q`，不顯示解法（pytest-qt）

#### Scenario: 不合法 facelet
- **WHEN** 以 54 個 `U` 求解
- **THEN** 顯示說明哪一項不合法的錯誤（pytest-qt）

### Requirement: 解法列表
求解完成後，介面 SHALL 顯示摘要（解法名稱、HTM 步數、整顆轉動次數、耗時）、每段的名稱、步數與轉法；未完成所有階段時標示超時。

#### Scenario: 顯示各段
- **WHEN** 以 cfop 求解完成
- **THEN** 列出 Cross、F2L、OLL、PLL 各段的步數與轉法，總步數等於各段之和（pytest-qt）

### Requirement: 最短解說明
對可證明最短的解法，介面 SHALL 說明結果是否已證明最短：已證明時說明是最短解；策略為 Kociemba 時說明不保證最短；超時時說明回傳的是 Kociemba 的解（≤ 20 步），最短解可能更短。

#### Scenario: Kociemba 策略
- **WHEN** 以最佳解、Kociemba 策略求解
- **THEN** 說明「不保證最短」（pytest-qt）

### Requirement: 3D 方塊顯示
介面 SHALL 以 3D 方塊顯示目前狀態，可用滑鼠拖曳旋轉視角；轉動時以動畫顯示該層旋轉，支援 18 種面轉與 x/y/z。

#### Scenario: 播放後復原
- **WHEN** 求解後播放到最後
- **THEN** 3D 方塊為復原狀態（pytest：顯示模型的狀態）

#### Scenario: 滑鼠旋轉視角
- **WHEN** 在 3D 區域拖曳滑鼠
- **THEN** 視角跟著旋轉（手動驗收）

### Requirement: 播放控制
介面 SHALL 提供播放、暫停、上一步、下一步、回到開頭、跳到結尾與速度（0.25×～4×）。播放起點為打亂後的狀態；facelet 輸入時為該 facelet 狀態。

#### Scenario: 上一步與下一步
- **WHEN** 按「下一步」再按「上一步」
- **THEN** 方塊回到原本的狀態（pytest：播放邏輯）

### Requirement: 分段時間軸
時間軸 SHALL 依 stage 分段，寬度依該段步數比例；點選某段就跳到該段開頭並暫停。

#### Scenario: 跳到某段
- **WHEN** 點選 F2L 段
- **THEN** 方塊顯示 Cross 完成、F2L 開始前的狀態（pytest：播放邏輯）

### Requirement: 轉動記號設定
主視窗 SHALL 提供「轉動記號」設定，套用至打亂輸入、隨機打亂與解法文字；切換時轉換現有打亂與已求出的解法，不改變打亂狀態、不重新求解，facelet 輸入不受影響。

#### Scenario: 打亂在記號間切換
- **WHEN** 代號表定義 `右: "R"`、`上: "U"`、`右上: "R U"`，輸入 `R U F2` 後切到該記號
- **THEN** 顯示 `右上 F2`；切回標準記號則為 `R U F2`（pytest）

#### Scenario: 求解後切換記號
- **WHEN** 求解後切換轉動記號
- **THEN** 解法文字更新，不重新求解，播放的轉法不變（pytest-qt）

#### Scenario: 無法轉換時保留原設定
- **WHEN** 打亂含未定義代號時切換記號
- **THEN** 提示錯誤，保留原文字與原記號選擇（pytest-qt）

### Requirement: 解法顯示方式
介面 SHALL 可切換解法的顯示方式：自訂代號、標準記號、兩者並列（兩者相同時只顯示一行）；切換不需重新求解。

#### Scenario: 切換顯示方式
- **WHEN** 求解後切換為「標準記號」
- **THEN** 每段只顯示標準記號，不重新求解（pytest-qt）

### Requirement: 記住設定
轉動記號與解法顯示方式 SHALL 保存在使用者設定中，下次啟動時還原；保存的記號已不存在時改用標準記號。

#### Scenario: 重新開啟後還原
- **WHEN** 選擇自訂記號與「標準記號」顯示後關閉，再開啟主視窗
- **THEN** 還原相同的選擇（pytest-qt）

### Requirement: 代號表即時生效
修改代號 YAML 後，介面 SHALL 在下次求解或切換記號時使用新內容，不需重新啟動。

#### Scenario: 修改 YAML 後切換記號
- **WHEN** 修改代號 YAML 後重新選取該記號
- **THEN** 使用新的對照（pytest）

### Requirement: 開發啟動
開發時 `uv run cube-solver` SHALL 直接開啟桌面視窗；`uv run cube-solver build-tables` 只建表後結束。

#### Scenario: 只建表
- **WHEN** 執行 `cube-solver build-tables`
- **THEN** 建立所有內建解法需要的表後結束，不開視窗（pytest）

### Requirement: 顏色配置選單
主視窗 SHALL 提供「顏色配置」下拉選單，選項為「標準」加上所有顏色配置 preset，預設為「標準」。選擇 SHALL 保存在使用者設定中，下次啟動時還原；保存的配置已不存在或不合法時改用「標準」。

#### Scenario: 選單內容
- **WHEN** 開啟主視窗
- **THEN** 顏色配置選單第一項為「標準」，其後為各 preset（含「白底綠前」）（pytest-qt）

#### Scenario: 重新開啟後還原
- **WHEN** 選擇「白底綠前」後關閉，再開啟主視窗
- **THEN** 顏色配置仍為「白底綠前」（pytest-qt）

#### Scenario: 不合法的配置
- **WHEN** 選取一份顏色重複的配置
- **THEN** 顯示錯誤原因，保留原本的選擇（pytest-qt）

### Requirement: 依配置顯示顏色
3D 方塊 SHALL 依目前的顏色配置為各面上色；打亂套用在這個拿法上（打亂中的 `U` 轉的就是配置中 U 面的顏色）。切換配置時立即重新上色。

#### Scenario: 白底綠前的復原狀態
- **WHEN** 選擇「白底綠前」且方塊為復原狀態
- **THEN** 3D 方塊上面為黃、下面為白、前面為綠、右面為橘（pytest：顏色對照）

#### Scenario: 切換配置立即重新上色
- **WHEN** 從「標準」切換到「白底綠前」
- **THEN** 3D 方塊的顏色立即改變，不需重新求解（pytest-qt）

### Requirement: 自訂配置以使用者拿法求解
選擇自訂配置時，求解 SHALL 不套用解法 preset 的 `hold`，解法不以 `hold` 的整顆轉動開頭；選擇「標準」時照常套用 `hold`。

#### Scenario: CFOP 不以 z2 開頭
- **WHEN** 選擇「白底綠前」並以 cfop 求解
- **THEN** 解法第一段不以 `z2` 開頭，播放到最後方塊復原（pytest-qt）

#### Scenario: 標準配置維持 hold
- **WHEN** 選擇「標準」並以 cfop 求解
- **THEN** 解法第一段以 `z2` 開頭（pytest-qt）

### Requirement: 切換配置與既有解法
切換顏色配置使拿法改變（「標準」↔ 自訂配置），且目前的解法所用的解法有 `hold` 時，系統 SHALL 清除已求出的解法與播放內容，並提示需要重新求解；其他情況保留解法，只重新上色。

#### Scenario: 有 hold 的解法被清除
- **WHEN** 以「標準」配置求出 cfop 解法後切換到「白底綠前」
- **THEN** 解法列表清空，訊息提示重新求解（pytest-qt）

#### Scenario: 沒有 hold 的解法保留
- **WHEN** 以「標準」配置求出 optimal 解法後切換到「白底綠前」
- **THEN** 解法保留，只有 3D 顏色改變（pytest-qt）

### Requirement: 重設視角
3D 區 SHALL 提供「重設視角」按鈕，按下後把滑鼠旋轉、縮放過的視角回到啟動時的預設方位；不改變方塊狀態與播放位置。

#### Scenario: 旋轉後重設
- **WHEN** 拖曳旋轉視角後按「重設視角」
- **THEN** 視角回到預設方位，方塊狀態與目前步數不變（pytest：view 的相機參數；pytest-qt：按鈕呼叫 view）
