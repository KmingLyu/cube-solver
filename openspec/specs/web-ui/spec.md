# web-ui

## Purpose

瀏覽器介面（`web/`）：輸入打亂、選擇解法與記號、限定轉法，並以 cubing.js 的 3D 動畫播放解法（FR-6 核心、FR-7）。

## Requirements

### Requirement: 前端不需 build
前端 SHALL 是純 HTML/JS，不裝 Node。cubing.js 用 CDN 並鎖定版本號：版本號只放在單一設定處 `web/cubing-loader.js`，它產生 import map，直接載入 npm 套件 `dist/` 中的 ES module，相依的 three、random-uint-below 也鎖定版本。MUST NOT 使用 jsDelivr `+esm`（它會重複打包內部 chunk，導致 custom element 重複註冊而無法渲染）。

#### Scenario: CDN 網址鎖定版本
- **WHEN** 檢查前端載入 cubing.js 的網址
- **THEN** 都帶有明確版本號

### Requirement: 離線 vendor
`cube-solver vendor`（選配）SHALL 用 Python 從 npm registry 下載同一版本的套件壓縮檔（驗證 sha512），解到 `web/vendor/<套件>@<版本>/`，不需要 Node；並把 bare import 改寫成相對路徑，讓 web worker 也能離線使用。server 以 `GET /vendor-config.js` 告訴前端有哪些本地套件；有本地檔時優先載入，沒有就用 CDN。`web/vendor/` MUST NOT 進版控。

#### Scenario: 斷網仍顯示方塊
- **WHEN** 已執行 vendor 且網路中斷
- **THEN** 頁面仍能顯示 3D 方塊

### Requirement: 3D 動畫播放
介面 SHALL 以 cubing.js 的 `<twisty-player>` 顯示 3D 方塊，以 `scramble_standard` 作為播放起點：

- 可用滑鼠旋轉視角
- 控制：播放、暫停、上一步、下一步、速度
- 時間軸依 stage 分段，點選某段就跳到該段開頭

#### Scenario: 跳到某段
- **WHEN** 點選時間軸上的某一段
- **THEN** 方塊跳到該段開頭的狀態

#### Scenario: 播放後復原
- **WHEN** 求解完成後播放到最後
- **THEN** 方塊復原

### Requirement: 輸入方式
介面 SHALL 支援三種輸入：打亂序列（標準或自訂代號）、隨機打亂、54 字元 facelet 字串。另有解法 / 記號下拉、限定轉法勾選、求解按鈕與解法列表。

隨機打亂：cubing.js 的隨機狀態打亂在 web worker 中執行，worker 不支援 import map 也不能跨網域載入，因此只在 vendor 模式可用；CDN 模式改用前端產生的 25 步隨機轉法。

#### Scenario: 隨機打亂
- **WHEN** 點「隨機打亂」
- **THEN** 打亂欄位填入一組打亂序列

### Requirement: 記號顯示切換
介面 SHALL 可切換解法的記號顯示：自訂代號、標準記號、兩者並列；選擇記在瀏覽器（localStorage），切換不需重新求解。

#### Scenario: 切換顯示
- **WHEN** 求解後切換顯示方式
- **THEN** 解法列表更新，不送出新的 `/solve`

### Requirement: 轉動記號設定
頁面上方 SHALL 獨立提供「轉動記號」設定（localStorage 記住選擇），套用至打亂輸入、隨機打亂與解法文字：

- 隨機打亂先產生標準序列，再以所選對照表做最長匹配；未匹配者保留標準記號
- 切換記號時轉換現有打亂與已求出的解法，不改變打亂狀態、不重新求解；Facelet 輸入不受影響
- 若打亂包含無法轉換的代號或轉換後有歧義，保留原文字與原設定並提示原因
- 前端轉換規則與 `notation/mapping.py` 相同（`web/notation.js`）；修改 YAML 後重新整理頁面，即可更新前端對照

#### Scenario: 打亂在記號間切換
- **WHEN** 代號 YAML 定義 `右: "R"`、`上: "U"`、`右上: "R U"`，輸入 `R U F2` 後切到自訂記號
- **THEN** 顯示 `右上 F2`；切回標準記號則為 `R U F2`

#### Scenario: 隨機打亂套用代號
- **WHEN** 選取自訂記號後點「隨機打亂」
- **THEN** 可匹配的序列使用自訂代號，其餘保留標準記號，切換前後序列展開完全相同

#### Scenario: 求解後切換記號
- **WHEN** 求解後切換轉動記號
- **THEN** 解法文字更新，不送出新的 `/solve`，動畫使用的標準序列不變

#### Scenario: 記住選擇與錯誤處理
- **WHEN** 重新整理頁面，或輸入未定義代號後切換設定
- **THEN** 重新整理後保留記號選擇；未定義代號時提示錯誤並保留原輸入與原選擇；Facelet 字串不被轉換
