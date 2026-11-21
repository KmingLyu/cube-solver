# Spec Delta

## ADDED Requirements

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
