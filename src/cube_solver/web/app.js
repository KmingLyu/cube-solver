// 前端進入點：載入 cubing.js 的 <twisty-player> 並顯示 3D 方塊。
// "cubing/twisty" 這個名稱由 cubing-loader.js 產生的 import map 對應到鎖定版本的 CDN 網址。

const status = document.getElementById("status");

try {
  // import 後 cubing.js 會註冊 <twisty-player> 這個 custom element，頁面上的元素就會自動渲染
  await import("cubing/twisty");
  status.textContent = "拖曳方塊即可旋轉視角";
} catch (err) {
  status.textContent = `cubing.js 載入失敗：${err}`;
  status.classList.add("error");
  console.error(err);
}
