"""依序執行各階段。

每段的目標是「累積」的：本段 + 前面所有段。所以每段結束時，前面完成的東西都還在。

每一段只跑一次 IDA*，直接搜出達成整段目標的最短轉法；不會把一段再拆成小步，
否則各小步各自最短、接起來卻不是整段最短（交界還會出現 `R R'` 這種互相抵銷的轉法）。
"""

import time
from dataclasses import dataclass, field

import numpy as np

from cube_solver.core.cubie import CubieCube
from cube_solver.core.moves import Move
from cube_solver.engine.coord_builder import (
    SOLVE,
    Component,
    TargetItem,
    cube_to_pieces,
    heuristic_components,
)
from cube_solver.engine.pdb_builder import load_components
from cube_solver.engine.stage import Method, Stage
from cube_solver.errors import SolveTimeoutError, UnsolvableError
from cube_solver.search.ida import EXHAUSTED, TIMEOUT, ida_star_pieces
from cube_solver.search.moveset import MoveSet

MAX_STAGE_DEPTH = 40


@dataclass
class StageOutcome:
    """一個階段的結果（核心視角：標準面轉，未換算記號）。"""

    name: str
    moves: list[Move]
    optimal: bool


@dataclass
class RunResult:
    """整份解法的結果。`complete=False` 表示超時，只完成了前面幾段。"""

    stages: list[StageOutcome] = field(default_factory=list)
    complete: bool = True


@dataclass
class SearchContext:
    """一次求解共用的設定。

    Attributes:
        allowed: 使用者允許的轉法（已換算到核心視角）。
        strategy: `ida` 或 `kociemba`，只影響 `solve: all` 的階段。
        deadline: `time.perf_counter()` 的截止時間。
    """

    allowed: MoveSet
    strategy: str
    deadline: float


# ── 目標組合 ─────────────────────────────────────────────────────


def merge_items(groups_newest_first: list[tuple[TargetItem, ...]]) -> list[TargetItem]:
    """把多組目標合併成一份（新的在前）；同一塊同時要求 solve 與 orient 時以 solve 為準。"""
    merged: dict[tuple[str, int], int] = {}
    for group in groups_newest_first:
        for t, p, kind in group:
            key = (t, p)
            if key not in merged or kind == SOLVE:
                merged[key] = min(kind, merged.get(key, kind))
    return [(t, p, k) for (t, p), k in merged.items()]


def stage_items(history: list[tuple[TargetItem, ...]], stage: Stage) -> list[TargetItem]:
    """某段的累積目標：本段 + 前面所有段（新的在前）。"""
    return merge_items([stage.target, *reversed(history)])


def iter_stage_targets(method: Method) -> list[list[TargetItem]]:
    """一份解法各段（`solve: all` 除外）的累積目標，建表時用來決定要建哪些 PDB。"""
    targets: list[list[TargetItem]] = []
    history: list[tuple[TargetItem, ...]] = []
    for stage in method.stages:
        if not stage.solve_all:
            targets.append(stage_items(history, stage))
        history.append(stage.target)
    return targets


def required_components(method: Method) -> list[Component]:
    """一份解法需要的所有 component（去除重複）。"""
    seen: dict[str, Component] = {}
    for items in iter_stage_targets(method):
        for c in heuristic_components(items):
            seen.setdefault(c.key, c)
    return list(seen.values())


# ── 執行 ─────────────────────────────────────────────────────────


def face_repeat_mask(moves: list[Move]) -> np.ndarray:
    """某面沒有開放全部三種角度時，搜尋必須允許同面連續（例如只有 R 時要能做 R R）。"""
    mask = np.zeros(6, np.int8)
    for face in range(6):
        if sum(1 for m in moves if m.face == face) not in (0, 3):
            mask[face] = 1
    return mask


def search_target(
    cube: CubieCube, items: list[TargetItem], moves: list[Move], deadline: float
) -> list[Move]:
    """用 IDA* 找出達成目標的最短轉法。"""
    comp_list = heuristic_components(items)
    rows, arena, offsets = load_components(comp_list)
    # IDA* 支援「多個選項任一成立」；這裡只有一個選項，包含所有 component
    opt_ptr = np.array([0, len(comp_list)], np.int64)
    opt_comps = np.arange(len(comp_list), dtype=np.int64)

    cs, es = cube_to_pieces(cube)
    move_arr = np.array([int(m) for m in moves], np.int64)
    out = np.zeros(MAX_STAGE_DEPTH + 1, np.int64)
    status, length = ida_star_pieces(
        cs,
        es,
        move_arr,
        face_repeat_mask(moves),
        rows,
        arena,
        offsets,
        opt_ptr,
        opt_comps,
        MAX_STAGE_DEPTH,
        deadline,
        out,
    )
    if status == TIMEOUT:
        raise SolveTimeoutError("搜尋超時")
    if status == EXHAUSTED:
        raise UnsolvableError(f"在 {MAX_STAGE_DEPTH} 步內找不到解（可能是限定轉法下不可解）")
    return [Move(int(m)) for m in out[:length]]


def stage_moves(stage: Stage, allowed: MoveSet) -> list[Move]:
    """本段實際允許的轉法 = 階段轉法 ∩ 使用者允許的轉法。"""
    moves = allowed.moves if stage.moves is None else allowed.moves & stage.moves
    return sorted(moves)


def run_stage(
    cube: CubieCube,
    stage: Stage,
    history: list[tuple[TargetItem, ...]],
    ctx: SearchContext,
) -> tuple[list[Move], bool]:
    """執行一段，回傳 (這一段的轉法, 是否保證為該段最佳)。"""
    moves = stage_moves(stage, ctx.allowed)
    if stage.solve_all:
        # 延遲 import：只有用到時才載入大型表
        from cube_solver.search.optimal import solve_all

        return solve_all(cube, moves, ctx.strategy, ctx.deadline)

    return search_target(cube, stage_items(history, stage), moves, ctx.deadline), True


def run_method(cube: CubieCube, method: Method, ctx: SearchContext) -> RunResult:
    """依序執行所有階段。超時時回傳已完成的部分（complete=False）。"""
    result = RunResult()
    history: list[tuple[TargetItem, ...]] = []
    for stage in method.stages:
        try:
            moves, optimal = run_stage(cube, stage, history, ctx)
        except SolveTimeoutError:
            if not result.stages:
                raise
            result.complete = False
            return result
        cube = cube.apply_moves(moves)
        result.stages.append(StageOutcome(stage.name, moves, optimal))
        history.append(stage.target)
    return result


def remaining_time(deadline: float) -> float:
    """距離截止還有幾秒。"""
    return deadline - time.perf_counter()
