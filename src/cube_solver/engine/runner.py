"""依序執行各階段。

各段目標獨立、不累積：每段只搜尋本段的遮罩。要保留前面完成的部分，由 preset 寫進本段的遮罩。

每一段只跑一次 IDA*，直接搜出達成整段目標的最短轉法；不會把一段再拆成小步，
否則各小步各自最短、接起來卻不是整段最短（交界還會出現 `R R'` 這種互相抵銷的轉法）。
"""

import time
from dataclasses import dataclass, field

import numpy as np

from cube_solver.core.cubie import CubieCube
from cube_solver.core.moves import Move
from cube_solver.engine.coord_builder import (
    Component,
    SlotRule,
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


def ordered_items(stage: Stage, previous: Stage | None) -> list[TargetItem]:
    """本段的歸位／方向項目，「前一段沒有要求的塊」排在前面。

    這只影響 component 的分組（新加入的塊與剛完成的塊放在一起，heuristic 比較能反映牽制），
    不影響目標本身：目標只有本段的遮罩。
    """
    before = {(t, p) for t, p, _ in previous.target.items} if previous else set()
    return sorted(
        stage.target.items, key=lambda it: ((it[0], it[1]) in before, it[0] != "c", it[1])
    )


def iter_stage_targets(method: Method) -> list[tuple[list[TargetItem], list[SlotRule]]]:
    """一份解法各段（完整指定的階段除外）的目標，建表時用來決定要建哪些 PDB。"""
    targets: list[tuple[list[TargetItem], list[SlotRule]]] = []
    previous: Stage | None = None
    for stage in method.stages:
        if not stage.solve_all:
            targets.append((ordered_items(stage, previous), list(stage.target.rules)))
        previous = stage
    return targets


def required_components(method: Method) -> list[Component]:
    """一份解法需要的所有 component（去除重複）。"""
    seen: dict[str, Component] = {}
    for items, rules in iter_stage_targets(method):
        for c in heuristic_components(items, rules):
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
    cube: CubieCube,
    items: list[TargetItem],
    moves: list[Move],
    deadline: float,
    rules: list[SlotRule] | None = None,
) -> list[Move]:
    """用 IDA* 找出達成目標（歸位／方向項目 ＋ 位置規則）的最短轉法。"""
    comp_list = heuristic_components(items, rules)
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
    previous: Stage | None,
    ctx: SearchContext,
) -> tuple[list[Move], bool]:
    """執行一段，回傳 (這一段的轉法, 是否保證為該段最佳)。"""
    moves = stage_moves(stage, ctx.allowed)
    if stage.solve_all:
        # 延遲 import：只有用到時才載入大型表
        from cube_solver.search.optimal import solve_all

        goal = stage.target.goal_state
        if goal is not None:
            # 到達狀態 X ⇔ 把 X⁻¹·目前狀態 解開：同一串轉法 m 讓 X⁻¹·目前·m = 復原，即 目前·m = X。
            # 這樣花樣、指定狀態都能沿用整顆復原的 Korf／Kociemba。
            cube = goal.inverse().multiply(cube)
        return solve_all(cube, moves, ctx.strategy, ctx.deadline)

    items = ordered_items(stage, previous)
    return search_target(cube, items, moves, ctx.deadline, list(stage.target.rules)), True


def run_method(cube: CubieCube, method: Method, ctx: SearchContext) -> RunResult:
    """依序執行所有階段。超時時回傳已完成的部分（complete=False）。"""
    result = RunResult()
    previous: Stage | None = None
    for stage in method.stages:
        try:
            moves, optimal = run_stage(cube, stage, previous, ctx)
        except SolveTimeoutError:
            if not result.stages:
                raise
            result.complete = False
            return result
        cube = cube.apply_moves(moves)
        result.stages.append(StageOutcome(stage.name, moves, optimal))
        previous = stage
    return result


def remaining_time(deadline: float) -> float:
    """距離截止還有幾秒。"""
    return deadline - time.perf_counter()
