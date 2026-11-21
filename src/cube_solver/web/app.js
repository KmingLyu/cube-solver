// 前端進入點：輸入打亂 → POST /solve → 用 cubing.js 的 <twisty-player> 播放解法。
// "cubing/..." 這些模組名稱由 cubing-loader.js 產生的 import map 對應到鎖定版本的網址。
import { collapseNotation, translateNotation } from "./notation.js";

const $ = (id) => document.getElementById(id);
const player = $("player");
const DISPLAY_KEY = "cube-solver.display";
const NOTATION_KEY = "cube-solver.notation";
let notationAliases = { standard: {} };
let activeNotation = "standard";

let lastSolution = null; // 最近一次的求解結果
let inputMode = "scramble";
const methodNames = new Map(); // 解法 id → 顯示名稱
let optimalMethods = new Set(); // 可證明最短的解法 id

// ── 載入 cubing.js ──────────────────────────────────────────────

let algModule = null;
try {
  // import 後 cubing.js 會註冊 <twisty-player>，頁面上的元素就會自動渲染
  await import("cubing/twisty");
  algModule = await import("cubing/alg");
} catch (err) {
  showMessage(`cubing.js 載入失敗：${err}`, true);
  console.error(err);
}

// ── 初始化 ─────────────────────────────────────────────────────

const FACES = ["U", "R", "F", "D", "L", "B"];

// twisty-player 的 color-scheme 預設 "auto" 實際上一律當淺色，控制列在深色頁面上會看不清楚，
// 所以自己跟著系統主題切換
function syncPlayerColorScheme() {
  const dark = window.matchMedia("(prefers-color-scheme: dark)");
  const apply = () => player.setAttribute("color-scheme", dark.matches ? "dark" : "light");
  apply();
  dark.addEventListener("change", apply);
}

async function init() {
  syncPlayerColorScheme();
  buildFaceCheckboxes();
  restoreDisplayMode();
  bindEvents();
  await loadMeta();
}

async function loadMeta() {
  try {
    const meta = await (await fetch("meta")).json();
    for (const m of meta.methods) methodNames.set(m.id, m.name);
    optimalMethods = new Set(meta.optimal_methods ?? []);
    // 只有一段且段名與解法同名時（如「最佳解」），不必再括號重複一次
    const methodLabel = (m) =>
      m.stages.length === 1 && m.stages[0] === m.name ? m.name : `${m.name}（${m.stages.join(" → ")}）`;
    fillSelect($("method"), meta.methods.map((m) => [m.id, methodLabel(m)]));
    fillSelect($("notation"), meta.notations.map((n) => [n, n === "standard" ? "標準記號" : n]));
    notationAliases = meta.notation_aliases;
    try {
      const saved = localStorage.getItem(NOTATION_KEY);
      if (meta.notations.includes(saved)) activeNotation = saved;
    } catch {
      // 瀏覽器不允許儲存設定時，使用標準記號。
    }
    $("notation").value = activeNotation;
    $("notation").disabled = false;
    $("random").disabled = false;
    $("method").value = meta.methods.some((m) => m.id === "cfop") ? "cfop" : meta.methods[0]?.id;
    const badge = $("tables-status");
    badge.textContent = meta.tables_ready ? "表已就緒" : "表建立中…";
    badge.classList.toggle("warn", !meta.tables_ready);
  } catch (err) {
    showMessage(`無法取得 /meta：${err}`, true);
  }
}

function fillSelect(select, items) {
  select.replaceChildren(
    ...items.map(([value, label]) => {
      const opt = document.createElement("option");
      opt.value = value;
      opt.textContent = label;
      return opt;
    }),
  );
}

function buildFaceCheckboxes() {
  // 每個面一個勾選框；全部勾選等於不限定
  $("faces").replaceChildren(
    ...FACES.map((face) => {
      const label = document.createElement("label");
      label.className = "check";
      label.innerHTML = `<input type="checkbox" value="${face}" checked> ${face}`;
      return label;
    }),
  );
}

function bindEvents() {
  document.querySelectorAll(".tab").forEach((tab) =>
    tab.addEventListener("click", () => setInputMode(tab.dataset.input)),
  );
  $("random").addEventListener("click", randomScramble);
  $("notation").addEventListener("change", changeNotation);
  $("solve").addEventListener("click", solve);
  $("speed").addEventListener("input", () => {
    const v = Number($("speed").value);
    player.tempoScale = v;
    $("speed-value").textContent = `${v}×`;
  });
  document.querySelectorAll('input[name="display"]').forEach((radio) =>
    radio.addEventListener("change", () => {
      try {
        localStorage.setItem(DISPLAY_KEY, radio.value);
      } catch {
        // 瀏覽器不允許 localStorage 時就只在這次頁面有效
      }
      renderStages(); // 切換顯示不需要重新求解
    }),
  );
}

function changeNotation() {
  const next = $("notation").value;
  try {
    // 先用舊設定展開，再用新設定收合，保持打亂狀態完全相同。
    $("scramble").value = translateNotation(
      $("scramble").value, notationAliases[activeNotation], notationAliases[next],
    );
    activeNotation = next;
    $("notation-message").hidden = true;
    try {
      localStorage.setItem(NOTATION_KEY, next);
    } catch {
      // 設定僅在這次頁面有效。
    }
    renderStages();
  } catch (err) {
    $("notation").value = activeNotation;
    $("notation-message").textContent = err.message;
    $("notation-message").hidden = false;
  }
}

function setInputMode(mode) {
  inputMode = mode;
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.input === mode));
  $("input-scramble").hidden = mode !== "scramble";
  $("input-facelets").hidden = mode !== "facelets";
}

function displayMode() {
  return document.querySelector('input[name="display"]:checked')?.value ?? "both";
}

function restoreDisplayMode() {
  let saved = "both";
  try {
    saved = localStorage.getItem(DISPLAY_KEY) ?? "both";
  } catch {
    // 忽略
  }
  const radio = document.querySelector(`input[name="display"][value="${saved}"]`);
  (radio ?? document.querySelector('input[name="display"][value="both"]')).checked = true;
}

// ── 隨機打亂 ───────────────────────────────────────────────────

async function randomScramble() {
  $("random").disabled = true;
  try {
    let scramble;
    try {
      // cubing.js 的隨機狀態打亂需要 web worker；worker 不吃 import map、也不能跨網域，
      // 所以只有在 `cube-solver vendor` 下載到本地後才能用。給它幾秒，失敗就改用隨機轉法。
      const { randomScrambleForEvent } = await import("cubing/scramble");
      scramble = (await withTimeout(randomScrambleForEvent("333"), 8000)).toString();
    } catch (err) {
      console.info("cubing.js 隨機狀態打亂不可用，改用 25 步隨機轉法：", err);
      scramble = randomMoveScramble(25);
    }
    setInputMode("scramble");
    $("scramble").value = translateNotation(scramble, {}, notationAliases[activeNotation]);
    $("notation-message").hidden = true;
  } catch (err) {
    showMessage(`無法產生打亂：${err.message}`, true);
  } finally {
    $("random").disabled = false;
  }
}

function withTimeout(promise, ms) {
  return Promise.race([
    promise,
    new Promise((_, reject) => setTimeout(() => reject(new Error("timeout")), ms)),
  ]);
}

// 隨機轉法打亂：不連續轉同一面，也不出現「U D U」這種同軸三連（等於少一步）
function randomMoveScramble(n) {
  const suffixes = ["", "2", "'"];
  const axis = (face) => "UDRLFB".indexOf(face) >> 1;
  const moves = [];
  while (moves.length < n) {
    const face = FACES[Math.floor(Math.random() * 6)];
    const prev = moves.at(-1)?.[0];
    const prev2 = moves.at(-2)?.[0];
    if (face === prev) continue;
    if (prev && prev2 && axis(face) === axis(prev) && axis(prev) === axis(prev2)) continue;
    moves.push(face + suffixes[Math.floor(Math.random() * 3)]);
  }
  return moves.join(" ");
}

// ── 求解 ───────────────────────────────────────────────────────

function allowedMoves() {
  const text = $("allowed-text").value.trim();
  if (text) return text;
  const faces = [...$("faces").querySelectorAll("input:checked")].map((c) => c.value);
  if (faces.length === FACES.length) return null;
  return `<${faces.join(",")}>`;
}

async function solve() {
  const body = {
    method: $("method").value,
    strategy: $("strategy").value,
    notation: $("notation").value,
    allowed_moves: allowedMoves(),
    allow_rotations: $("allow-rotations").checked,
  };
  if (inputMode === "scramble") body.scramble = $("scramble").value;
  else body.facelets = $("facelets").value;

  $("solve").disabled = true;
  showMessage("求解中…");
  try {
    const resp = await fetch("solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showMessage(`錯誤 ${resp.status}：${formatDetail(data.detail)}`, true);
      return;
    }
    lastSolution = { ...data, input: body };
    const note = data.complete ? "" : "（超時，只完成部分階段）";
    showMessage(`完成：${data.total_length} 步${note}`, !data.complete);
    renderStages();
    loadIntoPlayer();
  } catch (err) {
    showMessage(`求解失敗：${err}`, true);
  } finally {
    $("solve").disabled = false;
  }
}

function formatDetail(detail) {
  if (typeof detail === "string") return detail;
  if (detail?.message) return detail.message;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join("；");
  return JSON.stringify(detail);
}

function showMessage(text, isError = false) {
  const el = $("message");
  el.textContent = text;
  el.classList.toggle("error", isError);
}

// ── 顯示結果 ───────────────────────────────────────────────────

function renderStages() {
  const sol = lastSolution;
  if (!sol) return;
  const mode = displayMode();
  const rot = sol.rotations ? `，整顆轉動 ${sol.rotations} 次` : "";
  const name = methodNames.get(sol.method) ?? sol.method;
  const seconds = (sol.elapsed_ms / 1000).toFixed(sol.elapsed_ms < 10000 ? 2 : 1);
  $("summary").textContent = `${name}：共 ${sol.total_length} 步（HTM${rot}），耗時 ${seconds} 秒`;
  $("optimality").textContent = optimalityNote(sol);
  $("stages").replaceChildren(
    ...sol.stages.map((stage) => {
      const li = document.createElement("li");
      const head = document.createElement("div");
      head.className = "stage-head";
      head.textContent = `${stage.name}（${stage.length} 步）`;
      li.append(head);
      const custom = collapseNotation(
        stage.moves_standard.trim().split(/\s+/).filter(Boolean), notationAliases[activeNotation],
      );
      const lines =
        mode === "custom" ? [custom] : mode === "standard" ? [stage.moves_standard] : [custom, stage.moves_standard];
      // 兩者相同時只顯示一行
      for (const line of [...new Set(lines)]) {
        const code = document.createElement("code");
        code.textContent = line || "（不需要轉動）";
        li.append(code);
      }
      return li;
    }),
  );
}

// 說明這個解是否保證最短；只對「可證明最短」的解法顯示
function optimalityNote(sol) {
  if (!optimalMethods.has(sol.method)) return "";
  if (sol.optimal) return "已證明是最短解。";
  if (sol.input.strategy === "kociemba") return "Kociemba 求的是快速的短解，不保證最短。";
  return "時限內沒能證明這是最短解：回傳的是 Kociemba 找到的解（≤ 20 步），最短解可能更短。";
}

// 把一段標準記號字串切成 token 數（每個 token 在 twisty-player 裡是一步）
const countTokens = (text) => (text.trim() ? text.trim().split(/\s+/).length : 0);

function loadIntoPlayer() {
  const sol = lastSolution;
  const solutionText = sol.stages.map((s) => s.moves_standard).filter(Boolean).join(" ");
  // 打亂輸入：直接播放原本的打亂（含 x/y/z）當作起點；facelet 輸入：用解法的反序列當起點
  let setup;
  if (sol.scramble_standard != null) {
    setup = sol.scramble_standard;
  } else if (algModule) {
    // 起點要是標準拿法（白上綠前）。解法可能含整顆轉動（例如白色朝下的 z2），
    // 單純反轉會讓起點也是轉過的拿法，所以前面再補上解法的淨整顆轉動
    const rotations = solutionText.split(/\s+/).filter((t) => /^[xyz]/.test(t)).join(" ");
    setup = new algModule.Alg(`${rotations} ${new algModule.Alg(solutionText).invert()}`).toString();
  } else {
    setup = "";
  }
  player.experimentalSetupAlg = setup;
  player.alg = solutionText;
  player.timestamp = "start";
  buildTimeline();
}

function buildTimeline() {
  const sol = lastSolution;
  const timeline = $("timeline");
  let index = 0;
  timeline.replaceChildren(
    ...sol.stages.map((stage) => {
      const start = index;
      index += countTokens(stage.moves_standard);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "segment";
      btn.style.flexGrow = String(Math.max(1, stage.length));
      btn.textContent = stage.name;
      btn.title = `${stage.name}：${stage.length} 步`;
      btn.addEventListener("click", () => jumpTo(start));
      return btn;
    }),
  );
}

async function jumpTo(moveIndex) {
  // 跳到某段的開頭：用 twisty-player 的 indexer 把「第幾步」換成時間戳
  try {
    player.pause();
    const indexer = await player.experimentalModel.indexer.get();
    player.timestamp = indexer.indexToMoveStartTimestamp(moveIndex);
  } catch (err) {
    console.error(err);
  }
}

await init();
