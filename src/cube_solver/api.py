"""核心唯一的對外入口：`solve()`。

CLI、Jupyter、FastAPI 都只透過這個模組使用演算法，所以之後換掉介面層也不影響核心。
"""

import time
from dataclasses import dataclass, field

from cube_solver.core.cubie import CubieCube
from cube_solver.core.facelet import to_cubie
from cube_solver.engine import runner
from cube_solver.engine.pdb_builder import get_table, table_name
from cube_solver.engine.stage import Method, list_method_ids, load_method
from cube_solver.errors import InvalidInputError
from cube_solver.notation import standard
from cube_solver.search.moveset import FULL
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


def looks_like_facelets(text: str) -> bool:
    """54 個字元、沒有空白，視為 facelet 字串。"""
    return len(text) == 54 and not any(ch.isspace() for ch in text)


def parse_state(state: str | CubieCube) -> tuple[CubieCube, str | None]:
    """把輸入轉成 CubieCube：可以是 CubieCube、facelet 字串或打亂序列。

    回傳 (方塊, 標準記號的打亂)；不是打亂序列時第二項為 None。
    """
    if isinstance(state, CubieCube):
        cube = state.copy()
        cube.validate()
        return cube, None
    text = state.strip()
    if looks_like_facelets(text):
        return to_cubie(text), None
    moves = standard.parse(text)
    return CubieCube().apply_moves(moves), standard.format(moves)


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
        state: CubieCube、54 字元 facelet 字串，或打亂序列。
        method: 解法 preset 名稱（`methods/presets/*.yaml` 的檔名）。
        notation: 輸出的記號；`standard` 為標準記號。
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
    m = load_method(method)
    cube, scramble_standard = parse_state(state)
    ctx = runner.SearchContext(allowed=FULL, strategy=strategy, deadline=start + timeout_s)
    run = runner.run_method(cube, m, ctx)

    solution = Solution(method=m.id, complete=run.complete, scramble_standard=scramble_standard)
    for outcome in run.stages:
        text = standard.format(outcome.moves)
        solution.stages.append(StageResult(outcome.name, text, text, len(outcome.moves)))
    solution.total_length = sum(s.length for s in solution.stages)
    solution.optimal = (
        run.complete
        and len(m.stages) == 1
        and m.stages[0].solve_all
        and all(o.optimal for o in run.stages)
    )
    solution.elapsed_ms = round((time.perf_counter() - start) * 1000)
    return solution


# ── 建表與 metadata ──────────────────────────────────────────────


def _all_methods() -> list[Method]:
    return [load_method(mid) for mid in list_method_ids()]


def ensure_tables(progress: ProgressFn | None = None) -> None:
    """建立所有內建解法需要的表（啟動時呼叫，不在 request 中呼叫）。"""
    for m in _all_methods():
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
    return all(
        registry.exists(table_name(c)) for m in methods for c in runner.required_components(m)
    )


def notation_names() -> list[str]:
    """可選的記號：standard 加上自訂代號 preset。"""
    return ["standard"]


def method_infos() -> list[dict[str, object]]:
    """給前端下拉選單用的解法清單。"""
    return [
        {"id": m.id, "name": m.name, "stages": [s.name for s in m.stages]} for m in _all_methods()
    ]
