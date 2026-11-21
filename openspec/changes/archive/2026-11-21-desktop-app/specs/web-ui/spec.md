# Spec Delta

## REMOVED Requirements

### Requirement: 前端不需 build
**Reason**: 網頁前端整個移除，改用 Python 桌面視窗。
**Migration**: 見 `desktop-ui`；不再有 HTML／JS 或 cubing.js。

### Requirement: 離線 vendor
**Reason**: 不再使用 cubing.js，`cube-solver vendor` 與 `web/vendor/` 一併移除。
**Migration**: 桌面程式本身即可離線使用，見 `desktop-packaging`。

### Requirement: 3D 動畫播放
**Reason**: 改由桌面視窗的 3D 方塊播放。
**Migration**: 見 `desktop-ui` 的「3D 方塊顯示」、「播放控制」、「分段時間軸」。

### Requirement: 輸入方式
**Reason**: 改由桌面視窗提供。
**Migration**: 見 `desktop-ui` 的「輸入方式」、「隨機打亂」、「求解設定」。

### Requirement: 記號顯示切換
**Reason**: 改由桌面視窗提供，設定改存在使用者設定。
**Migration**: 見 `desktop-ui` 的「解法顯示方式」、「記住設定」。

### Requirement: 轉動記號設定
**Reason**: 改由桌面視窗提供，轉換規則直接使用 Python 的記號層，不再需要 `web/notation.js`。
**Migration**: 見 `desktop-ui` 的「轉動記號設定」、「代號表即時生效」。
