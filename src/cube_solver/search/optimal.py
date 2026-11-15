"""整體最佳解（FR-1）：Korf 的 IDA* 加 pattern database。

heuristic = max(角塊 PDB, 邊塊 PDB A, 邊塊 PDB B)：

- 角塊：8 個角的排列與方向，8! × 3^7 = 88,179,840 個狀態
- 邊塊 A、B：各 6 個邊的位置與方向，12!/6! × 2^6 = 42,577,920 個狀態

三張表都是「只看部分塊」的最短距離，取最大值仍不會高估，所以 IDA* 找到的第一個解就是最佳解。
這三張表其實就是通用引擎的 component，只是固定這幾組塊。

隨機狀態的最佳解通常是 17～18 步，即使有這些表，Python（numba）也可能要算很久。
所以先用 Kociemba 拿到一個上限：IDA* 只需要找比它短的解；超時就回傳 Kociemba 的解並標記非最佳。
若 IDA* 在上限內窮舉完畢都沒找到更短的，就證明 Kociemba 的解已經是最佳。
"""

import time

import numpy as np

from cube_solver.core.cubie import CubieCube
from cube_solver.core.moves import Move
from cube_solver.engine.coord_builder import PREBUILT_COMPONENTS, Component, cube_to_pieces
from cube_solver.engine.pdb_builder import get_table, load_components, table_name
from cube_solver.errors import SolveTimeoutError, UnsolvableError
from cube_solver.search import kociemba
from cube_solver.search.ida import EXHAUSTED, FOUND, ida_star_pieces
from cube_solver.tables import registry
from cube_solver.tables.pdb import ProgressFn

KORF_COMPONENTS: tuple[Component, ...] = PREBUILT_COMPONENTS

MAX_DEPTH_FULL = 20
"""任何狀態都能在 20 步內復原（God's number）。"""
MAX_DEPTH_RESTRICTED = 40
"""限定轉法時解可能更長。"""
KOCIEMBA_SHARE = 0.5
"""時限中最多分給 Kociemba 找上限的比例。"""


def ensure_tables(progress: ProgressFn | None = None) -> None:
    """建立 Korf 與 Kociemba 需要的所有表。"""
    kociemba.ensure_tables(progress)
    for c in KORF_COMPONENTS:
        get_table(c, build=True, progress=progress)


def table_names() -> list[str]:
    """`solve: all` 會用到的所有表名。"""
    return [*kociemba.table_names(), *(table_name(c) for c in KORF_COMPONENTS)]


def tables_ready() -> bool:
    """`solve: all` 需要的表是否都已存在。"""
    return all(registry.exists(name) for name in table_names())


def korf_search(
    cube: CubieCube, moves: list[Move], max_depth: int, deadline: float
) -> tuple[int, list[Move]]:
    """Korf IDA*；回傳 (狀態, 解)，狀態為 FOUND / EXHAUSTED / TIMEOUT。"""
    from cube_solver.engine.runner import face_repeat_mask

    rows, arena, offsets = load_components(list(KORF_COMPONENTS))
    cs, es = cube_to_pieces(cube)
    out = np.zeros(max_depth + 1, np.int64)
    status, length = ida_star_pieces(
        cs,
        es,
        np.array([int(m) for m in moves], np.int64),
        face_repeat_mask(moves),
        rows,
        arena,
        offsets,
        np.array([0, len(KORF_COMPONENTS)], np.int64),
        np.arange(len(KORF_COMPONENTS), dtype=np.int64),
        max_depth,
        deadline,
        out,
    )
    return status, [Move(int(m)) for m in out[:length]]


def solve_all(
    cube: CubieCube, moves: list[Move], strategy: str, deadline: float
) -> tuple[list[Move], bool]:
    """整顆復原。回傳 (解, 是否保證最佳)。

    - `kociemba`：二階段法，快但不保證最佳；有限定轉法時自動退回 IDA*。
    - `ida`：Korf IDA*，保證最佳；超時則回傳目前最好的解（Kociemba 的上限）。
    """
    if cube.is_solved():
        return [], True
    full = len(moves) == 18
    if strategy == "kociemba" and full:
        sol = kociemba.solve(cube, deadline)
        if sol is None:
            raise SolveTimeoutError("Kociemba 在時限內沒有找到解")
        return sol, False

    upper: list[Move] | None = None
    if full:
        # 先用一小段時間拿到上限，最多到 20 步就停（任何狀態的最佳解都 ≤ 20）
        budget = max(0.05, (deadline - time.perf_counter()) * KOCIEMBA_SHARE)
        upper = kociemba.solve(cube, min(deadline, time.perf_counter() + budget), target=20)
        max_depth = (len(upper) - 1) if upper else MAX_DEPTH_FULL
    else:
        max_depth = MAX_DEPTH_RESTRICTED

    status, path = korf_search(cube, moves, max_depth, deadline)
    if status == FOUND:
        return path, True
    if status == EXHAUSTED:
        if upper is not None:
            return upper, True  # 比上限短的解都不存在，上限就是最佳
        raise UnsolvableError(f"在 {max_depth} 步內找不到解")
    if upper is not None:
        return upper, False
    raise SolveTimeoutError("超時，尚未找到任何解")
