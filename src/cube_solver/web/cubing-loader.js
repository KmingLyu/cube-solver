// cubing.js 載入設定（一般 script，必須在任何 module script 之前執行）。
//
// 為什麼不用 jsDelivr 的 "+esm"：它會把 cubing.js 內部共用的 chunk 各自重複打包，
// 同一個 custom element 被註冊兩次而報錯，3D 方塊畫不出來。
// 改用 import map：直接載入 npm 套件裡原本的 ES module，相依（three.js 等）也用網址對應。
// 這樣不需要 Node、不需要 build（NFR-5）。
//
// 離線：`cube-solver vendor` 會把同版本的套件解到 web/vendor/<套件>@<版本>/，
// server 的 vendor-config.js 會列出有哪些，這裡就改用本地檔，沒有才用 CDN。
(() => {
  // 版本號只寫在這裡；升級 cubing.js 時，three 與 random-uint-below 要對照它的 package.json
  const CUBING_VERSION = "0.66.1";
  const THREE_VERSION = "0.170.0";
  const RANDOM_UINT_BELOW_VERSION = "3.3.0";

  const CDN = "https://cdn.jsdelivr.net/npm";
  const local = new Set(window.CUBING_VENDOR || []);
  // 本地與 CDN 的路徑結構相同：<base>/<套件>@<版本>/...
  const base = (pkg) => `${local.has(pkg) ? "./vendor" : CDN}/${pkg}`;

  const cubingDist = `${base(`cubing@${CUBING_VERSION}`)}/dist/lib/cubing`;
  const subpaths = [
    "alg", "bluetooth", "kpuzzle", "notation", "protocol",
    "puzzle-geometry", "puzzles", "scramble", "search", "stream", "twisty",
  ];

  const imports = {
    "three/": `${base(`three@${THREE_VERSION}`)}/`,
    "random-uint-below": `${base(`random-uint-below@${RANDOM_UINT_BELOW_VERSION}`)}/dist/esm/index.js`,
  };
  for (const sub of subpaths) {
    imports[`cubing/${sub}`] = `${cubingDist}/${sub}/index.js`;
  }

  const script = document.createElement("script");
  script.type = "importmap";
  script.textContent = JSON.stringify({ imports });
  document.currentScript.after(script);
})();
