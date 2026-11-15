"""核心唯一的對外入口：`solve()`。

CLI、Jupyter、FastAPI 都只透過這個模組使用演算法，所以之後換掉介面層也不影響核心。

一次求解的流程：

1. 記號層：自訂代號展開 → 去掉 x/y/z（記下最後的視角）→ 18 種面轉
2. 限定轉法：使用者的稱呼換算到核心視角；嚴格模式先用 sympy 判斷可解性
3. 引擎：依 preset 逐段 IDA*
4. 記號層：換回使用者的視角（或用動態規劃插入整顆轉動）→ 收成自訂代號
"""

import time
from dataclasses import dataclass, field

from cube_solver.core.cubie import CubieCube
from cube_solver.core.facelet import to_cubie
from cube_solver.core.moves import ALL_MOVES, Move
from cube_solver.engine import runner
from cube_solver.engine.pdb_builder import get_table, table_name
from cube_solver.engine.stage import Method, list_method_ids, load_method
from cube_solver.errors import InvalidInputError, MoveSetError, UnsolvableError
from cube_solver.notation import frame as frames
from cube_solver.notation import mapping, standard
from cube_solver.search import optimal
from cube_solver.search.moveset import MoveSet, parse_moveset
from cube_solver.search.reachability import group_order, is_reachable
from cube_solver.tables import registry
from cube_solver.tables.pdb import ProgressFn

STRATEGIES = ("ida", "kociemba")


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
    """打亂換算成標準記號（含 x/y/z），前端播放時當作起點；facelet 輸入時為 None。"""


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
    timeout_s: float = 10,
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

    Raises:
        InvalidInputError: 輸入不合法（HTTP 422）。
        SolveTimeoutError: 超時且沒有任何解（HTTP 408）。
        TablesNotReadyError: 表尚未建立（HTTP 503）。
    """
    start = time.perf_counter()
    if strategy not in STRATEGIES:
        raise InvalidInputError(f"strategy 只能是 {' 或 '.join(STRATEGIES)}")
    notes = None if notation == mapping.STANDARD else mapping.load(notation)
    m = load_method(method)
    parsed = parse_state(state, notes)
    user_allowed = parse_moveset(allowed_moves)
    allowed = _core_allowed(user_allowed, parsed.frame, allow_rotations)

    for stage in m.stages:
        if not runner.stage_moves(stage, allowed):
            raise MoveSetError(f"階段 {stage.name} 的轉法與限定轉法沒有交集")
    # 可解性只對「最後整顆復原」的解法有意義；只做部分目標（例如只做十字）時不檢查整體狀態
    needs_full_solve = any(stage.solve_all for stage in m.stages)
    if (
        needs_full_solve
        and not allowed.is_full
        and not allow_rotations
        and not is_reachable(parsed.cube, allowed.moves)
    ):
        names = " ".join(str(x) for x in user_allowed.sorted())
        raise UnsolvableError(
            f"這個狀態無法只用 {names} 復原（這些轉法只能產生 "
            f"{group_order(allowed.moves):,} 種狀態，目前的狀態不在其中）"
        )

    ctx = runner.SearchContext(allowed=allowed, strategy=strategy, deadline=start + timeout_s)
    run = runner.run_method(parsed.cube, m, ctx)

    # 換回使用者的視角：整顆轉動模式整串一起做動態規劃，再依面轉數切回各段
    per_stage: list[list[str]]
    if allow_rotations:
        all_moves = [mv for o in run.stages for mv in o.moves]
        tokens = frames.with_rotations(all_moves, user_allowed.moves, parsed.frame)
        per_stage = _split_by_face_moves(tokens, [len(o.moves) for o in run.stages])
    else:
        per_stage = [frames.relabel(o.moves, parsed.frame) for o in run.stages]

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


def _all_methods() -> list[Method]:
    return [load_method(mid) for mid in list_method_ids()]


def ensure_tables(progress: ProgressFn | None = None) -> None:
    """建立所有內建解法需要的表（啟動時呼叫，不在 request 中呼叫）。"""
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


def method_infos() -> list[dict[str, object]]:
    """給前端下拉選單用的解法清單。"""
    return [
        {"id": m.id, "name": m.name, "stages": [s.name for s in m.stages]} for m in _all_methods()
    ]
