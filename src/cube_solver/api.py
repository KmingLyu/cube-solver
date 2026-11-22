"""核心唯一的對外入口：`solve()`。

桌面介面、CLI、Jupyter 都只透過這個模組使用演算法，所以之後換掉介面層也不影響核心。

一次求解的流程：

1. 記號層：自訂代號展開 → 去掉 x/y/z（記下最後的視角）→ 18 種面轉
2. 限定轉法：使用者的稱呼換算到核心視角；嚴格模式先用 sympy 判斷可解性
3. 引擎：依 preset 逐段 IDA*
4. 記號層：換回使用者的視角（或用動態規劃插入整顆轉動）→ 收成自訂代號
"""

import random
import time
from dataclasses import dataclass, field

from cube_solver.core.cubie import CORNER_NAMES, EDGE_NAMES, CubieCube, permutation_parity
from cube_solver.core.facelet import to_cubie
from cube_solver.core.moves import ALL_MOVES, MOVE_NAMES, Move, invert
from cube_solver.engine import runner
from cube_solver.engine.pdb_builder import get_table, table_name
from cube_solver.engine.stage import Method, list_method_ids
from cube_solver.engine.stage import load_method as load_raw_method
from cube_solver.errors import (
    InvalidInputError,
    MethodError,
    MoveSetError,
    NotationError,
    SolveTimeoutError,
    UnsolvableError,
)
from cube_solver.notation import frame as frames
from cube_solver.notation import mapping, standard
from cube_solver.search import kociemba, optimal
from cube_solver.search.moveset import MoveSet, parse_moveset
from cube_solver.search.reachability import group_order, is_reachable
from cube_solver.tables import registry
from cube_solver.tables.pdb import ProgressFn

STRATEGIES = ("ida", "kociemba")
DEFAULT_TIMEOUT_S = 60.0
"""預設時限（秒）。分階段解法實測最慢約 30 秒，留一倍餘裕；之後優化演算法再調小。"""
MOVE_NAMES: list[str] = list(MOVE_NAMES)
"""18 種標準面轉（U U2 U' … B'），給介面的限定轉法選項使用。"""
RANDOM_SCRAMBLE_TIMEOUT_S = 10.0
"""隨機打亂的 Kociemba 時限；實測平均遠低於 1 秒。"""


@dataclass
class StageResult:
    """一個階段的結果。"""

    name: str
    moves: str
    """使用者選的記號。"""
    moves_standard: str
    """標準記號。"""
    length: int
    """面轉步數（HTM），不含整顆轉動。"""


@dataclass
class Solution:
    """求解結果。"""

    method: str
    stages: list[StageResult] = field(default_factory=list)
    total_length: int = 0
    rotations: int = 0
    elapsed_ms: int = 0
    optimal: bool = False
    """整個解是否保證為整體最佳（只有單一 `solve: all` 階段且完整搜尋時為 True）。"""
    complete: bool = True
    """是否完成所有階段；超時時可能只有前面幾段。"""
    scramble_standard: str | None = None
    """打亂換算成標準記號（含 x/y/z），介面播放時當作起點；facelet 輸入時為 None。"""


@dataclass
class ParsedState:
    """解析後的輸入。"""

    cube: CubieCube
    frame: frames.Frame
    """打亂結束時的視角；解法要用這個視角換回使用者的稱呼。"""
    scramble_standard: str | None


def looks_like_facelets(text: str) -> bool:
    """54 個字元、沒有空白，視為 facelet 字串。"""
    return len(text) == 54 and not any(ch.isspace() for ch in text)


def parse_state(state: str | CubieCube, notation: mapping.Notation | None = None) -> ParsedState:
    """把輸入轉成 CubieCube：可以是 CubieCube、facelet 字串或打亂序列（可含自訂代號、x/y/z）。"""
    if isinstance(state, CubieCube):
        cube = state.copy()
        cube.validate()
        return ParsedState(cube, frames.IDENTITY, None)
    text = state.strip()
    if looks_like_facelets(text):
        return ParsedState(to_cubie(text), frames.IDENTITY, None)
    tokens = mapping.expand(standard.tokenize(text), notation)
    moves, final_frame = frames.strip_rotations(tokens)
    return ParsedState(CubieCube().apply_moves(moves), final_frame, " ".join(tokens))


def _core_allowed(user: MoveSet, frame: frames.Frame, allow_rotations: bool) -> MoveSet:
    """使用者的允許集合（用他的稱呼）→ 核心搜尋用的轉法。

    - 嚴格模式：使用者稱呼 L 的面，實際是 frame 中值為 L 的那個中心。
    - 整顆轉動模式：面不限制（之後再用 x/y/z 轉到允許的位置），只保留角度限制。
    """
    if allow_rotations:
        return MoveSet(frozenset(m for m in ALL_MOVES if m.power in user.powers))
    return MoveSet(
        frozenset(Move.from_face_power(frame.index(m.face), m.power) for m in user.moves)
    )


def solve(
    state: str | CubieCube,
    method: str,
    notation: str = "standard",
    allowed_moves: str | list[str] | None = None,
    allow_rotations: bool = False,
    strategy: str = "ida",
    timeout_s: float = DEFAULT_TIMEOUT_S,
    use_hold: bool = True,
) -> Solution:
    """求解。

    Args:
        state: CubieCube、54 字元 facelet 字串，或打亂序列（可用自訂代號與 x/y/z）。
        method: 解法 preset 名稱（`methods/presets/*.yaml` 的檔名）。
        notation: 輸入與輸出的記號；`standard` 為標準記號，其餘為 `notation/presets/*.yaml`。
        allowed_moves: 限定轉法，例如 `"<R,U>"` 或 `["R", "U2"]`。
        allow_rotations: 允許用 x/y/z 把被禁止的面轉到允許的位置。
        strategy: `ida`（預設）或 `kociemba`，只影響 `solve: all` 的階段。
        timeout_s: 秒數上限。
        use_hold: 是否套用解法的 `hold`（例如白色朝下的 z2）。使用者以自訂顏色配置
            說明了自己的拿法時傳 False：不加整顆轉動，各段目標以目前的拿法解讀。

    Raises:
        InvalidInputError: 輸入不合法（介面顯示原因）。
        SolveTimeoutError: 超時且沒有任何解。
        TablesNotReadyError: 表尚未建立。
    """
    start = time.perf_counter()
    if strategy not in STRATEGIES:
        raise InvalidInputError(f"strategy 只能是 {' 或 '.join(STRATEGIES)}")
    notes = None if notation == mapping.STANDARD else mapping.load(notation)
    m = load_method(method)
    parsed = parse_state(state, notes)
    # 解法有 hold（例如白色朝下）時：使用者先整顆轉到那個拿法（lead），
    # 引擎直接在「拿法下看到的狀態」上搜尋，解出來的面轉就是拿法下的稱呼
    cube = parsed.cube
    solve_frame = parsed.frame
    search_frame = parsed.frame
    # 不套用 hold 時，就當作這個解法沒有 hold：以使用者目前的拿法直接求解
    apply_hold = use_hold and bool(m.hold)
    if apply_hold:
        solve_frame = hold_frame(m)
        search_frame = frames.IDENTITY
        cube = to_hold_view(cube, solve_frame)
    lead = frames.TRANSITIONS[(parsed.frame, solve_frame)]
    user_allowed = parse_moveset(allowed_moves)
    allowed = _core_allowed(user_allowed, search_frame, allow_rotations)

    for stage in m.stages:
        if not runner.stage_moves(stage, allowed):
            raise MoveSetError(f"階段 {stage.name} 的轉法與限定轉法沒有交集")
    # 可解性只對「最後整顆復原」的解法有意義；只做部分目標（例如只做十字）時不檢查整體狀態
    # 指定狀態（花樣）的階段，可解性要看 X⁻¹·狀態，這裡只檢查以「復原」為目標的情況
    needs_full_solve = any(
        stage.solve_all and stage.target.goal_state is None for stage in m.stages
    )
    if (
        needs_full_solve
        and not allowed.is_full
        and not allow_rotations
        and not is_reachable(cube, allowed.moves)
    ):
        names = " ".join(str(x) for x in user_allowed.sorted())
        raise UnsolvableError(
            f"這個狀態無法只用 {names} 復原（這些轉法只能產生 "
            f"{group_order(allowed.moves):,} 種狀態，目前的狀態不在其中）"
        )

    ctx = runner.SearchContext(allowed=allowed, strategy=strategy, deadline=start + timeout_s)
    run = runner.run_method(cube, m, ctx)
    # 搜尋結果換回以中心塊為準的面轉，後面統一用 solve_frame 換成使用者的稱呼
    core_stages = [
        [Move.from_face_power(solve_frame.index(mv.face), mv.power) for mv in o.moves]
        if apply_hold
        else o.moves
        for o in run.stages
    ]

    # 換回使用者的視角：整顆轉動模式整串一起做動態規劃，再依面轉數切回各段
    per_stage: list[list[str]]
    if allow_rotations:
        all_moves = [mv for moves in core_stages for mv in moves]
        tokens = lead + frames.with_rotations(all_moves, user_allowed.moves, solve_frame)
        per_stage = _split_by_face_moves(tokens, [len(o.moves) for o in run.stages])
    else:
        per_stage = [frames.relabel(moves, solve_frame) for moves in core_stages]
        if per_stage:
            per_stage[0] = lead + per_stage[0]

    solution = Solution(
        method=m.id, complete=run.complete, scramble_standard=parsed.scramble_standard
    )
    for outcome, tokens in zip(run.stages, per_stage, strict=True):
        solution.stages.append(
            StageResult(
                name=outcome.name,
                moves=" ".join(mapping.collapse(tokens, notes)),
                moves_standard=" ".join(tokens),
                length=len(outcome.moves),
            )
        )
        solution.rotations += sum(1 for t in tokens if standard.is_rotation(t))
    solution.total_length = sum(s.length for s in solution.stages)
    solution.optimal = (
        run.complete
        and len(m.stages) == 1
        and m.stages[0].solve_all
        and all(o.optimal for o in run.stages)
    )
    solution.elapsed_ms = round((time.perf_counter() - start) * 1000)
    return solution


def random_state(rng: random.Random | None = None) -> CubieCube:
    """均勻抽樣一個合法狀態（random-state）。

    比「隨機轉 25 步」更能代表任意狀態：每種合法狀態被抽到的機率相同。
    合法條件（見 `CubieCube.validate`）在抽樣時直接滿足：
    角、邊排列的奇偶要一致；角方向總和 % 3 == 0；邊方向總和 % 2 == 0。
    """
    rng = rng or random.Random()
    cp = list(range(8))
    ep = list(range(12))
    rng.shuffle(cp)
    rng.shuffle(ep)
    if permutation_parity(cp) != permutation_parity(ep):
        # 交換兩個邊塊會翻轉邊的奇偶，讓兩者一致；其餘排列仍是均勻的
        ep[0], ep[1] = ep[1], ep[0]
    # 前 7 個角的方向自由，第 8 個由總和決定；邊同理
    co = [rng.randrange(3) for _ in range(7)]
    co.append(-sum(co) % 3)
    eo = [rng.randrange(2) for _ in range(11)]
    eo.append(sum(eo) % 2)
    return CubieCube(cp, co, ep, eo)


def random_scramble(rng: random.Random | None = None) -> str:
    """隨機狀態打亂：抽樣一個狀態，用 Kociemba 解出來，再把解法反過來就是打亂。

    回傳標準記號。需要 Kociemba 的表（啟動時已建好）。
    """
    cube = random_state(rng)
    # 抽到復原狀態的機率約 4.3e19 分之一；保險起見仍處理，讓打亂不為空
    while cube.is_solved():
        cube = random_state(rng)
    moves = kociemba.solve_with_timeout(cube, RANDOM_SCRAMBLE_TIMEOUT_S)
    if moves is None:
        raise SolveTimeoutError("產生隨機打亂超時")
    return standard.format(invert(moves))


def _split_by_face_moves(tokens: list[str], lengths: list[int]) -> list[list[str]]:
    """把插入整顆轉動後的 token 串依各段的面轉數切開；整顆轉動跟著它後面的面轉。"""
    result: list[list[str]] = []
    i = 0
    for n in lengths:
        part: list[str] = []
        faces = 0
        while faces < n:
            part.append(tokens[i])
            if not standard.is_rotation(tokens[i]):
                faces += 1
            i += 1
        result.append(part)
    return result


# ── 建表與 metadata ──────────────────────────────────────────────


# ── 解法的拿法（hold） ───────────────────────────────────────────

_FACES = "URFDLB"


def hold_frame(m: Method) -> frames.Frame:
    """解法 hold 對應的視角（相對於標準拿法：白上綠前）。"""
    f = frames.IDENTITY
    for token in m.hold:
        try:
            f = frames.rotate(f, token)
        except (NotationError, KeyError, ValueError) as err:
            raise MethodError(f"解法 {m.id}：hold 只能是 x/y/z 整顆轉動，不認得 {token}") from err
    # 「方向」目標（orient）以 U/D、F/B 為基準；拿法必須保持這兩個軸，意義才不會變
    if f[0] not in (0, 3) or f[2] not in (2, 5):
        raise MethodError(f"解法 {m.id}：hold 只能用不改變上下、前後軸的轉法（x2、y2、z2）")
    return f


def _hold_permutation(names: tuple[str, ...], f: frames.Frame) -> list[int]:
    """核心位置 i 的塊，在拿法下叫什麼位置（逐一換算塊名的面字母）。"""
    result = []
    for name in names:
        letters = {_FACES[f[_FACES.index(ch)]] for ch in name}
        result.append(next(j for j, n in enumerate(names) if set(n) == letters))
    return result


def to_hold_view(cube: CubieCube, f: frames.Frame) -> CubieCube:
    """把方塊狀態換成「拿法下」看到的狀態：Z⁻¹ · cube · Z（Z 是整顆轉動對應的塊置換）。

    換完之後，拿法下的面轉 M 作用在新狀態上，等於核心的 `f.index(M 的面)` 作用在原狀態。
    x2、y2、z2 不改變 U/D、F/B 軸，塊名第一個字母仍落在同一個軸上，所以方向不變、只換位置。
    這樣解法 YAML 的目標（例如底層 D-layer）可以原封不動地用，也能沿用預建的大型 PDB。
    """
    pc = _hold_permutation(CORNER_NAMES, f)
    pe = _hold_permutation(EDGE_NAMES, f)
    z = CubieCube(pc, [0] * 8, pe, [0] * 12)
    z_inv = CubieCube(
        [pc.index(i) for i in range(8)], [0] * 8, [pe.index(i) for i in range(12)], [0] * 12
    )
    return z_inv.multiply(cube).multiply(z)


def load_method(method_id: str) -> Method:
    """讀取解法並檢查 hold 是否合法。各段目標維持拿法下的稱呼，求解時改換方塊狀態。"""
    m = load_raw_method(method_id)
    if m.hold:
        hold_frame(m)
    return m


def _all_methods() -> list[Method]:
    methods = [load_method(mid) for mid in list_method_ids()]
    return sorted(methods, key=lambda m: (m.display_order, m.id))


def ensure_tables(progress: ProgressFn | None = None) -> None:
    """建立所有內建解法需要的表（啟動時呼叫，求解時不呼叫）。"""
    methods = _all_methods()
    if any(stage.solve_all for m in methods for stage in m.stages):
        optimal.ensure_tables(progress)
    for m in methods:
        for c in runner.required_components(m):
            get_table(c, build=True, progress=progress)


def warm_up() -> None:
    """用每份解法各解一次固定打亂，觸發 numba 編譯並把表載入記憶體。"""
    for mid in list_method_ids():
        solve("R U F' D2 L B'", mid, timeout_s=60)


def tables_ready() -> bool:
    """所有內建解法的表是否都已存在。"""
    try:
        methods = _all_methods()
    except InvalidInputError:
        return False
    if any(stage.solve_all for m in methods for stage in m.stages) and not optimal.tables_ready():
        return False
    return all(
        registry.exists(table_name(c)) for m in methods for c in runner.required_components(m)
    )


def notation_names() -> list[str]:
    """可選的記號：standard 加上自訂代號 preset。"""
    return [mapping.STANDARD, *mapping.list_notations()]


def notation_aliases() -> dict[str, dict[str, tuple[str, ...]]]:
    """提供介面可顯示的代號對照；每次讀取 YAML，略過不支援的轉法。"""
    result: dict[str, dict[str, tuple[str, ...]]] = {mapping.STANDARD: {}}
    for name in mapping.list_notations():
        notes = mapping.load(name)
        result[name] = {
            alias: seq for alias, seq in notes.aliases.items() if notes.supported(alias)
        }
    return result


def method_has_hold(method_id: str) -> bool:
    """解法是否有 `hold`（開始前的整顆轉動）；介面切換顏色配置時用來判斷要不要重新求解。"""
    return bool(load_method(method_id).hold)


def optimal_method_ids() -> list[str]:
    """可證明最短的解法 id：只有一段，且那段是整顆復原（`solve: all`）。"""
    return [m.id for m in _all_methods() if len(m.stages) == 1 and m.stages[0].solve_all]


def method_infos() -> list[dict[str, object]]:
    """給介面下拉選單用的解法清單。"""
    return [
        {"id": m.id, "name": m.name, "stages": [s.name for s in m.stages]} for m in _all_methods()
    ]
