"""貼紙遮罩：每一段的目標寫成 54 格貼紙的樣子。

遮罩的格子順序與 facelet 字串相同（U R F D L B 六面，每面從外側看由左上到右下）。每格一個符號：

- 大寫 `U R F D L B`：這一格必須是該面中心的顏色
- 小寫 `u r f d l b`：這一格所在的那顆塊必須「含有」該顏色（方向不拘）
- `*`：這一格必須是該塊的第一色（方向基準色），也就是方向正確
- `?`：不管

引擎不直接處理顏色：這裡把遮罩轉成「每個位置允許哪些（塊, 方向）」，
以 bitmask 表示（角：`塊*3+方向`，邊：`塊*2+方向`），之後的座標與搜尋只看這個集合。
"""

from dataclasses import dataclass

from cube_solver.core.cubie import CubieCube
from cube_solver.core.facelet import (
    CENTER_INDICES,
    CORNER_COLORS,
    CORNER_FACELETS,
    EDGE_COLORS,
    EDGE_FACELETS,
    from_cubie,
    to_cubie,
)
from cube_solver.core.moves import FACES
from cube_solver.engine.coord_builder import ORIENT, SOLVE, SlotRule, TargetItem
from cube_solver.errors import InvalidCubeError, InvalidInputError, MethodError
from cube_solver.notation import standard

SYMBOLS = set("URFDLBurfdlb*?")
NET_WIDTHS = (3, 3, 3, 12, 12, 12, 3, 3, 3)
"""展開圖 9 行各自的格數：U 面 3 行、L F R B 四面並排 3 行、D 面 3 行。"""
SOLVED_MASK = "".join(face * 9 for face in FACES)

N_CORNERS = 8
N_EDGES = 12


@dataclass(frozen=True)
class SlotRules:
    """每個位置允許的（塊, 方向）集合；0 表示這個位置沒有要求。

    Attributes:
        corners: 8 個角位置的 bitmask，第 `塊*3+方向` 個 bit 為 1 表示允許。
        edges: 12 個邊位置的 bitmask，第 `塊*2+方向` 個 bit 為 1 表示允許。
    """

    corners: tuple[int, ...]
    edges: tuple[int, ...]


# ── 解析 ──────────────────────────────────────────────────────────


def parse_mask(text: str, where: str = "遮罩") -> str:
    """遮罩文字 → URFDLB 順序的 54 個字元。

    接受兩種寫法：一行 54 個字元（與 facelet 相同順序），或 9 行的展開圖。
    空白與縮排都會被忽略。
    """
    lines = ["".join(line.split()) for line in text.splitlines()]
    lines = [line for line in lines if line]
    if len(lines) == len(NET_WIDTHS):
        result = _parse_net(lines, where)
    else:
        result = "".join(lines)
        if len(result) != 54:
            raise MethodError(
                f"{where}：遮罩需要 54 格（一行）或 9 行展開圖，"
                f"收到 {len(result)} 格、{len(lines)} 行"
            )
    _check_symbols(result, where)
    return result


def _parse_net(lines: list[str], where: str) -> str:
    """9 行展開圖 → URFDLB 順序。"""
    for i, (line, width) in enumerate(zip(lines, NET_WIDTHS, strict=True)):
        if len(line) != width:
            raise MethodError(f"{where}：展開圖第 {i + 1} 行應有 {width} 格，收到 {len(line)} 格")
    u = "".join(lines[0:3])
    middle = lines[3:6]
    left, front, right, back = ("".join(row[k * 3 : k * 3 + 3] for row in middle) for k in range(4))
    d = "".join(lines[6:9])
    return u + right + front + d + left + back


def _check_symbols(mask: str, where: str) -> None:
    for i, ch in enumerate(mask):
        if ch not in SYMBOLS:
            raise MethodError(
                f"{where}：{_cell_name(i)} 的符號「{ch}」不認得（可用：URFDLB urfdlb * ?）"
            )
    for face, index in zip(FACES, CENTER_INDICES, strict=True):
        if mask[index] not in ("?", face):
            raise MethodError(
                f"{where}：{face} 面中心只能是 ? 或 {face}（中心不會移動），收到「{mask[index]}」"
            )


def _cell_name(index: int) -> str:
    """格子編號 → 人看得懂的名稱，例如 U 面第 5 格。"""
    return f"{FACES[index // 9]} 面第 {index % 9 + 1} 格"


def mask_from_moves(text: str, where: str = "target_moves") -> str:
    """把轉法序列套用到復原狀態，得到完整指定的遮罩（只接受 18 種面轉）。"""
    try:
        moves = standard.parse(text)
    except InvalidInputError as e:
        raise MethodError(f"{where}：{e}（只能用 18 種面轉，不能用整顆轉動或自訂代號）") from e
    return from_cubie(CubieCube().apply_moves(moves))


# ── 遮罩 → 每個位置允許的集合 ─────────────────────────────────────


def _allowed(chars: str, colors: tuple[str, ...], n_ori: int) -> int:
    """一個位置的各格符號 → 允許的（塊, 方向）bitmask。

    塊 p 以方向 o 放在這個位置時，位置上的第 j 格顯示塊的第 (j - o) 個顏色
    （與 `core/facelet.py` 的 `from_cubie()` 相同的幾何）。
    """
    if all(ch == "?" for ch in chars):
        return 0
    mask = 0
    for piece, piece_colors in enumerate(colors):
        for ori in range(n_ori):
            if all(_sticker_ok(ch, piece_colors, (j - ori) % n_ori) for j, ch in enumerate(chars)):
                mask |= 1 << (piece * n_ori + ori)
    return mask


def _sticker_ok(ch: str, piece_colors: str, k: int) -> bool:
    """一格的符號是否被「塊的第 k 個顏色」滿足。"""
    if ch == "?":
        return True
    if ch == "*":
        return k == 0  # 第一色（方向基準色）落在這一格
    if ch.isupper():
        return piece_colors[k] == ch
    return ch.upper() in piece_colors  # 小寫：塊含有這個顏色即可


def slot_rules(mask: str) -> SlotRules:
    """遮罩 → 每個位置允許的（塊, 方向）集合。"""
    corners = tuple(
        _allowed("".join(mask[i] for i in CORNER_FACELETS[s]), CORNER_COLORS, 3)
        for s in range(N_CORNERS)
    )
    edges = tuple(
        _allowed("".join(mask[i] for i in EDGE_FACELETS[s]), EDGE_COLORS, 2) for s in range(N_EDGES)
    )
    return SlotRules(corners, edges)


def is_complete(mask: str) -> bool:
    """54 格是否全部指定（每格都是大寫）。"""
    return all(ch.isupper() for ch in mask)


# ── 合法性檢查 ────────────────────────────────────────────────────


def validate_mask(mask: str, where: str = "遮罩") -> SlotRules:
    """檢查遮罩能否達成，回傳允許集合；不合法時丟出 `MethodError` 並指出原因。"""
    if is_complete(mask):
        try:
            to_cubie(mask)
        except InvalidCubeError as e:
            raise MethodError(f"{where}：54 格全部指定，但不是合法的方塊狀態（{e}）") from e
    rules = slot_rules(mask)
    _check_slots(mask, rules.corners, CORNER_FACELETS, CORNER_COLORS, 3, where)
    _check_slots(mask, rules.edges, EDGE_FACELETS, EDGE_COLORS, 2, where)
    return rules


def _check_slots(
    mask: str,
    rules: tuple[int, ...],
    facelets: tuple[tuple[int, ...], ...],
    names: tuple[str, ...],
    n_ori: int,
    where: str,
) -> None:
    """每個位置都要有塊能滿足；各位置要的塊要能同時分配（二分圖匹配）。"""
    candidates: dict[int, list[int]] = {}
    for slot, bits in enumerate(rules):
        constrained = any(mask[i] != "?" for i in facelets[slot])
        if not constrained:
            continue
        if bits == 0:
            raise MethodError(f"{where}：{names[slot]} 位置的要求沒有任何塊能滿足")
        any_ori = (1 << n_ori) - 1
        candidates[slot] = [p for p in range(len(names)) if bits >> (p * n_ori) & any_ori]
    # 增廣路徑：每個位置找一顆塊，塊不能重複使用
    owner: dict[int, int] = {}

    def assign(slot: int, seen: set[int]) -> bool:
        for piece in candidates[slot]:
            if piece in seen:
                continue
            seen.add(piece)
            if piece not in owner or assign(owner[piece], seen):
                owner[piece] = slot
                return True
        return False

    for slot in candidates:
        if not assign(slot, set()):
            raise MethodError(
                f"{where}：各位置的要求無法同時成立（{names[slot]} 位置需要的塊已被其他位置佔用）"
            )


# ── 判斷 ──────────────────────────────────────────────────────────


def mask_met(cube: CubieCube, mask: str) -> bool:
    """狀態是否符合遮罩（純 Python，用於驗證與測試）。"""
    rules = slot_rules(mask)
    for slot, bits in enumerate(rules.corners):
        if bits and not bits >> (cube.cp[slot] * 3 + cube.co[slot]) & 1:
            return False
    for slot, bits in enumerate(rules.edges):
        if bits and not bits >> (cube.ep[slot] * 2 + cube.eo[slot]) & 1:
            return False
    return True


# ── 遮罩 → 引擎的目標 ─────────────────────────────────────────────


@dataclass(frozen=True)
class CompiledTarget:
    """遮罩轉成引擎能搜尋的形式。

    Attributes:
        items: 歸位／方向項目（沿用逐塊追蹤的座標與既有的表）。
        rules: 其餘的位置規則（順序不拘、花樣、部分方向）。
    """

    items: list[TargetItem]
    rules: list[SlotRule]


def compile_mask(mask: str) -> CompiledTarget:
    """把每個位置的要求分成三種，能用既有座標表達的就用既有座標。

    1. 歸位：只允許「本位的塊、方向 0」→ SOLVE 項目
    2. 全部方向：某種塊的每個位置都是「任何塊、方向 0」或歸位 → 這種塊全部改成 SOLVE／ORIENT 項目
       （位置全部都有要求時，「每個位置的塊方向都對」⇔「每顆塊方向都對」）
    3. 其他 → 位置規則
    """
    rules = slot_rules(mask)
    items: list[TargetItem] = []
    slot_list: list[SlotRule] = []
    for piece_type, bits_list, n_ori in (("c", rules.corners, 3), ("e", rules.edges, 2)):
        n = len(bits_list)
        kinds = [_classify(slot, bits, n_ori, n) for slot, bits in enumerate(bits_list)]
        all_simple = all(k[0] in ("solve", "orient0") for k in kinds)
        confined = _confined_orientation(kinds, n_ori)
        if confined is not None:
            # 第 4 種：被其他歸位要求限制住的方向要求，等價於「這組塊方向正確」
            solved = [slot for slot, (kind, _) in enumerate(kinds) if kind == "solve"]
            items += [(piece_type, slot, SOLVE) for slot in solved]
            items += [(piece_type, p, ORIENT) for p in sorted(confined)]
            continue
        for slot, (kind, value) in enumerate(kinds):
            if kind == "solve":
                items.append((piece_type, slot, SOLVE))
            elif kind == "orient0" and all_simple:
                pass  # 下面統一補上 ORIENT
            elif kind in ("orient", "orient0"):
                slot_list.append(SlotRule(piece_type, slot, ori_bits=value))
            elif kind == "pieces":
                slot_list.append(SlotRule(piece_type, slot, piece_bits=value))
        if all_simple:
            solved = {slot for slot, (kind, _) in enumerate(kinds) if kind == "solve"}
            items += [(piece_type, p, ORIENT) for p in range(len(bits_list)) if p not in solved]
    return CompiledTarget(items, slot_list)


def _confined_orientation(kinds: list[tuple[str, int]], n_ori: int) -> set[int] | None:
    """「被限制的方向要求」：能轉成 ORIENT 項目時回傳那組塊，否則回傳 None。

    條件（例：頂面 4 個角位置都要「某顆頂層角、朝上」，底層 4 個角都要歸位）：
    - 每個位置都有要求，且只有兩種：歸位，或「同一組塊 P、方向 0」
    - P 的塊數等於後者的位置數，而且 P 裡沒有被要求歸位的塊

    其他位置都被歸位的塊佔住，P 就只能放在這些位置；所以「這些位置放 P、方向 0」
    ⇔「P 方向正確」。改用 ORIENT 項目後，heuristic 會用同時看方向與位置的表，估得比較準。
    """
    groups: set[int] = set()
    slots = 0
    solved: set[int] = set()
    for slot, (kind, bits) in enumerate(kinds):
        if kind == "solve":
            solved.add(slot)
            continue
        if kind != "pieces":
            return None
        pieces = {p for p in range(len(kinds)) if bits >> (p * n_ori) & ((1 << n_ori) - 1)}
        only_ori0 = all(bits >> (p * n_ori) & ((1 << n_ori) - 1) == 1 for p in pieces)
        if not only_ori0:
            return None
        if groups and pieces != groups:
            return None
        groups = pieces
        slots += 1
    if slots == 0 or len(groups) != slots or groups & solved:
        return None
    return groups


def _classify(slot: int, bits: int, n_ori: int, n_pieces: int) -> tuple[str, int]:
    """一個位置的允許集合屬於哪一種：none、solve、orient0、orient（只限方向）、pieces。"""
    if bits == 0:
        return ("none", 0)
    if bits == 1 << (slot * n_ori):
        return ("solve", 0)
    oris = bits & ((1 << n_ori) - 1)  # 第 0 顆塊允許的方向
    same_for_all = all((bits >> (p * n_ori)) & ((1 << n_ori) - 1) == oris for p in range(n_pieces))
    if same_for_all:
        return ("orient0", oris) if oris == 1 else ("orient", oris)
    return ("pieces", bits)
