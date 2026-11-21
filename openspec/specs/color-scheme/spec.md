# color-scheme Specification

## Purpose
顏色配置：使用者用 YAML 描述自己的拿法，也就是每個方向（U R F D L B）是什麼顏色；未選自訂配置時使用標準西方配色（白上綠前）。

## Requirements

### Requirement: 配置 preset 格式
顏色配置 SHALL 放在 preset 資料夾的 `*.yaml`，格式為 `name`（顯示名稱）加上 `faces`，`faces` 把 U、R、F、D、L、B 六個面代號各對應到一個顏色。配置清單以檔名列出。

#### Scenario: 讀取配置
- **WHEN** 讀取內容為 `faces: {U: 黃, D: 白, F: 綠, B: 藍, R: 橘, L: 紅}` 的配置
- **THEN** 得到 6 個面各自的顏色（pytest）

### Requirement: 可用顏色
顏色 SHALL 限於白、黃、紅、橘、綠、藍六種，可用中文（`白` 或 `白色`）或英文（`white`，不分大小寫）書寫。

#### Scenario: 中英文寫法相同
- **WHEN** 兩份配置分別寫 `D: 白色` 與 `D: White`
- **THEN** D 面都是白色（pytest）

### Requirement: 配置的合法性
配置 MUST 剛好定義 6 個面，且 6 個顏色互不相同；不檢查是否對應實體存在的配色（例如鏡像的配色也接受）。不合法時 SHALL 回報錯誤並指出是哪一個面或哪一個顏色。

#### Scenario: 缺少面
- **WHEN** 配置只定義了 5 個面
- **THEN** 回報錯誤並指出缺少的面（pytest）

#### Scenario: 顏色重複
- **WHEN** 兩個面都設成白色
- **THEN** 回報錯誤並指出重複的顏色（pytest）

#### Scenario: 不認得的顏色
- **WHEN** 某個面設成 `紫`
- **THEN** 回報錯誤並指出該顏色與可用的顏色（pytest）

### Requirement: 標準配置
系統 SHALL 內建「標準」配置：U 白、R 紅、F 綠、D 黃、L 橘、B 藍。它不是 preset 檔案，選它代表沿用目前的行為，包括解法 preset 的 `hold`。

#### Scenario: 標準配置的顏色
- **WHEN** 取得標準配置
- **THEN** U 白、R 紅、F 綠、D 黃、L 橘、B 藍（pytest）

### Requirement: 配置即時生效
每次選取或使用配置時 SHALL 重新讀取 YAML，修改後不需重新啟動。

#### Scenario: 修改後重新選取
- **WHEN** 修改某份配置的 YAML 後重新選取它
- **THEN** 使用新的顏色（pytest）

### Requirement: 範例配置
系統 SHALL 內建一份範例配置「白底綠前」：D 白、U 黃、F 綠、B 藍、R 橘、L 紅。

#### Scenario: 範例配置可用
- **WHEN** 列出配置
- **THEN** 含「白底綠前」，且讀取後通過合法性檢查（pytest）
