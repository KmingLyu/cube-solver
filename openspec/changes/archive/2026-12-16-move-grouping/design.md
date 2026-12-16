# Design

## Context

- 現在文字 → 標準 token 的路徑是 `mapping.expand(standard.tokenize(text), notation)`，散在三處：`api.parse_state`、`gui/main_window._parse_scramble`、`mapping.translate`。`mapping.load` 解析 YAML 定義時也用 `standard.tokenize`。
- `standard.tokenize` 會把 `(`、`)` 換成空白，所以括號目前只是排版用，沒配對也不會報錯。
- 展開後的標準 token 交給 `frame.strip_rotations` 換算成核心面轉；核心、搜尋、`Solution` 結構都不需要知道括號。
- 介面顯示錯誤時靠 `NotationError.token` 指出哪個 token（`_format_error`）。
- 規則本身見 `docs/move-grouping.md`；需求見 `specs/custom-notation/spec.md`。

## Goals / Non-Goals

**Goals:**
- 群組的解析、展開與取逆都集中在 notation 層一個模組，只有一個入口把文字變成標準 token。
- 取逆的規則和矩陣（群）運算一致，並用核心 `CubieCube` 做性質測試來保證。
- 錯誤能指出具體 token，沿用現有的介面錯誤顯示。

**Non-Goals:**
- 不保留每個 token 在原文中的字元位置（介面目前只顯示 token 文字，沒有標出位置）。
- 不提供把標準序列「壓縮」成群組的函式（輸出壓縮不在範圍內）。
- 展開預覽不提供「套用到欄位」之類的互動，純顯示。

## Decisions

### D1：先解析成樹，再展開（不用字串取代）

新增 `notation/grouping.py`，分兩步：

1. `parse(text) -> Sequence`：把文字解析成樹。`Sequence` 是節點串列，每個節點是 `Leaf(token: str)` 或 `Group(body: Sequence, power: int, suffix: str)`。`suffix` 保留原本寫的次方文字（`2`、`-1`、`'`），供 `translate` 原樣寫回，也供錯誤訊息指出 token。
2. `expand(seq, expand_leaf) -> list[str]`：走訪這棵樹。葉子交給呼叫端提供的 `expand_leaf`（展開自訂代號並整理成標準寫法）；群組先展開 body，power > 0 時重複，power < 0 時先取逆再重複 |power| 次。

**為什麼**：巢狀、取逆、錯誤定位、`translate` 保留結構這四件事都需要知道群組的邊界，樹是最直接的表示。
**替代方案**：用正規表示式從最內層括號往外反覆取代成展開文字。缺點是取逆需要先知道代號展開，`translate` 也會失去結構；巢狀時錯誤訊息也很難指出是哪一層。

### D2：先展開代號，再取逆

取逆在**標準 token** 上做：葉子先經 `expand_leaf` 變成標準 token，群組再對整串標準 token 取逆。

**為什麼**：自訂代號 `Sx` 的逆是什麼，只有展開成 `R U R' U'` 之後才知道。
**替代方案**：要求 YAML 為每個代號另外定義逆代號。這會增加使用者負擔，而且定義錯了會悄悄改變方塊狀態。

### D3：`grouping.py` 不 import `mapping`

`grouping` 只懂語法與取逆，代號展開由呼叫端以 `expand_leaf` 傳入：

- `mapping.expand_text(text, notation)`：`grouping.expand(grouping.parse(text), leaf)`，其中 leaf 是 `lambda t: expand([t], notation)`。這是唯一對外入口，`api.py` 和 `gui/main_window.py` 都改用它。
- `mapping.load`：解析 YAML 定義時，leaf 為「只接受標準 token」的 `_normalize`（定義裡不能引用其他代號，這點不變）。

**為什麼**：避免 `grouping ↔ mapping` 循環 import；`grouping` 也能單獨測試。

### D4：單一 token 的取逆放在 `standard.py`

新增 `standard.invert_token(token)`：面轉與 x/y/z 的 power p 換成 4 − p（1↔3，2 不變），再用 `normalize_token` 的寫法輸出。序列的取逆是 `[invert_token(t) for t in reversed(tokens)]`，寫在 `grouping.py`，並在註解說明對應 (AB)⁻¹ = B⁻¹A⁻¹。

### D5：詞法規則

- 以空白切開後，再把 `(`、`)` 切成獨立的 token；因此 `R(U)` 與 `R (U)` 相同。
- `)` 後面緊接的非空白、非括號文字視為次方 suffix。合法形式為 `n`、`-n`、`'`、`n'`（n 為十進位正整數），正規表示式為 `^(?:(\d+)('?)|-(\d+)|')$`。
- `)` 後面隔了空白的數字（如 `(R U) 2`）是一般 token，會因為未定義而報 `UnknownTokenError`，和現在一樣。
- `standard.tokenize` 維持不變（既有測試與 `stage_text` 等處仍在用，意思也不變），只是文字輸入路徑不再經過它。

### D6：上限在展開前檢查

先算出群組展開後的長度（body 長度 × |n|），超過 10,000 就丟出錯誤，不實際產生串列。所以 `((R U)99)99`（98,010 步）會立即報錯，不會先吃掉記憶體。|n| ≤ 99 在解析時就檢查。

**為什麼是 99 與 10,000**：實際公式的次方很少超過個位數；10,000 步遠大於任何合理的打亂，即時預覽每次按鍵都重新解析也不會卡。

### D7：新例外 `GroupSyntaxError(NotationError)`

放在 `errors.py`，`token` 為 `(`、`)`、`()` 或次方文字。因為繼承 `NotationError`，`_format_error` 不用改就會顯示「（代號：…）」。

### D8：`translate` 保留結構

走訪來源文字的樹，同一層裡連續的葉子視為一段：先用 source 記號展開成標準 token，再用 target 記號做最長匹配（`collapse`）。群組輸出成 `"(" + 內容 + ")" + suffix`，suffix 原樣保留。最長匹配不跨越括號，因為跨越就得改寫群組結構。最後照舊驗證 `expand_text(結果, target) == expand_text(原文, source)`，不相等時丟出 `NotationConflictError`。輸出的空白正規化為單一空白，括號內側不加空白。

### D9：展開預覽是獨立的次要文字標籤

在 `gui/prepare_page.py` 新增 `scramble_expansion`（`role_label("", "muted")`，可換行、文字可選取以便複製），放在 `scramble_message` 的同一位置。`_parse_scramble` 決定顯示哪一個：

1. 解析失敗：顯示錯誤、隱藏展開預覽（沿用現有行為）。
2. 解析成功且 `grouping.parse` 的樹裡有 `Group` 節點：用 `mapping.collapse(標準 token, 目前記號)` 收回代號，組成「展開（N 步）：…」，N 只算面轉（`standard.is_rotation` 為假的 token），超過 200 個 token 時截斷並加「…」。
3. 其他情況：兩者都隱藏。

切換記號（`_on_notation_changed`）成功後會改寫欄位文字並觸發重新解析，所以展開預覽會跟著更新，不需要額外的掛勾；測試仍要明確覆蓋這條路徑。

**為什麼另開一個標籤，而不是共用 `scramble_message`**：錯誤用 `error` role（紅字），預覽用 `muted` role（次要灰字）。分開兩個元件，role 不必在執行時切換，測試也能直接斷言是哪一個在顯示。
**為什麼「只在有括號時顯示」由樹判斷，而不是檢查文字裡有沒有 `(`**：判斷依據和展開用的是同一份解析結果，不會出現兩套規則不一致。
**替代方案**：一律顯示標準記號。不採用，因為使用者是用自己的記號在思考；想看標準記號時切換記號即可。

## Risks / Trade-offs

- [展開預覽用最長匹配收回代號，可能跟使用者預期的「完全拆開」不同（例如 `mine` 下 `(Sx)-1` 顯示成 `Sxi`）] → 這是正確的等價寫法，也和解法輸出的顯示方式一致；文件中舉這個例子說明。

- [以前沒配對的括號會被忽略，現在會報錯] → 屬於刻意的 BREAKING；錯誤訊息會指出是哪個括號，使用者補上或刪掉即可。隨機打亂與解法輸出都不含括號，不受影響。
- [打字途中（例如剛打完 `(R U`）即時預覽會短暫顯示錯誤] → 跟現在打到一半的未定義代號行為一致：保留上一個合法的預覽，打完 `)` 就恢復。
- [代號名稱本身含括號（如 `(A)`）] → 這種代號以前就被 `tokenize` 拆掉而無法使用，所以沒有退步；本 change 不額外檢查。
- [錯誤只顯示 token 文字，同一段有兩個 `(` 時看不出是哪一個] → 可接受；介面本來就只顯示 token。真的需要時再加字元位置（Non-Goal）。
- [取逆寫錯會悄悄改變方塊狀態] → 用 `CubieCube` 做群論性質測試（A·A⁻¹ = I、(AB)⁻¹ = B⁻¹A⁻¹、(Aⁿ)⁻¹ = (A⁻¹)ⁿ），以隨機序列反覆驗證。

## Migration Plan

不需要搬資料。既有 YAML 不含群組就照舊運作；沒配對括號的打亂改為報錯（見上）。回退方式是 revert 這個 commit。
