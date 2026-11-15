"""依序執行各階段。

每段的目標是「累積」的：本段 + 前面所有段。所以每段結束時，前面完成的東西都還在。

`order: any` 的階段每一步多完成一組、順序不限：把每一組都當成一個「選項」，
IDA* 的目標是「任一選項成立」，heuristic 取各選項的最小值。
"""

import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np

from cube_solver.core.cubie import CubieCube
from cube_solver.core.moves import Move
from cube_solver.engine.coord_builder import (
    SOLVE,
    Component,
    TargetItem,
    cube_to_pieces,
    heuristic_components,
    target_met,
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


def step_items(
    history: list[tuple[TargetItem, ...]],
    stage: Stage,
    done: tuple[int, ...],
    new: int,
) -> list[TargetItem]:
    """某一步的累積目標（新的在前）。

    history 是前面各段已完成的組（依時間先後）。同一段內已完成的組依 YAML 順序排列，
    而不是實際完成的順序：這樣同一個目標組合一定產生同一組 component，建表時才能事先列舉。
    """
    groups = [stage.targets[new]]
    groups += [stage.targets[i] for i in sorted(done, reverse=True)]
    groups += list(reversed(history))
    return merge_items(groups)


def iter_step_targets(method: Method) -> Iterator[tuple[Stage, list[TargetItem]]]:
    """列舉一份解法所有可能出現的「一步的目標」，建表時用來決定要建哪些 PDB。"""
    history: list[tuple[TargetItem, ...]] = []
    for stage in method.stages:
        n = len(stage.targets)
        if stage.solve_all:
            pass
        elif stage.order_any:
            for new in range(n):
                others = [i for i in range(n) if i != new]
                for r in range(len(others) + 1):
                    for done in combinations(others, r):
                        yield stage, step_items(history, stage, done, new)
        else:
            for new in range(n):
                yield stage, step_items(history, stage, tuple(range(new)), new)
        history += list(stage.targets)


def required_components(method: Method) -> list[Component]:
    """一份解法需要的所有 component（去除重複）。"""
    seen: dict[str, Component] = {}
    for _, items in iter_step_targets(method):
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


def search_options(
    cube: CubieCube, options: list[list[TargetItem]], moves: list[Move], deadline: float
) -> list[Move]:
    """用 IDA* 找出「達成任一選項」的最短轉法。"""
    components: dict[str, Component] = {}
    option_keys: list[list[str]] = []
    for items in options:
        comps = heuristic_components(items)
        option_keys.append([c.key for c in comps])
        for c in comps:
            components.setdefault(c.key, c)
    comp_list = list(components.values())
    index = {c.key: i for i, c in enumerate(comp_list)}
    rows, arena, offsets = load_components(comp_list)

    opt_ptr = np.zeros(len(options) + 1, np.int64)
    opt_comps = np.array([index[k] for keys in option_keys for k in keys], np.int64)
    for i, keys in enumerate(option_keys):
        opt_ptr[i + 1] = opt_ptr[i] + len(keys)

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
    """執行一段，回傳 (這一段的轉法（各步串接）, 是否保證為該段最佳)。"""
    moves = stage_moves(stage, ctx.allowed)
    if stage.solve_all:
        # 延遲 import：只有用到時才載入大型表
        from cube_solver.search.optimal import solve_all

        return solve_all(cube, moves, ctx.strategy, ctx.deadline)

    result: list[Move] = []
    n = len(stage.targets)
    if not stage.order_any:
        for new in range(n):
            items = step_items(history, stage, tuple(range(new)), new)
            step = search_options(cube, [items], moves, ctx.deadline)
            cube = cube.apply_moves(step)
            result += step
        return result, True

    done: set[int] = set()
    while len(done) < n:
        remaining = [i for i in range(n) if i not in done]
        frozen = tuple(sorted(done))
        options = [step_items(history, stage, frozen, new) for new in remaining]
        step = search_options(cube, options, moves, ctx.deadline)
        cube = cube.apply_moves(step)
        result += step
        # 一步可能同時完成好幾組（例如某組本來就是好的），全部記為完成
        for new, items in zip(remaining, options, strict=True):
            if target_met(cube, items):
                done.add(new)
    return result, True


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
        history += list(stage.targets)
    return result


def remaining_time(deadline: float) -> float:
    """距離截止還有幾秒。"""
    return deadline - time.perf_counter()
