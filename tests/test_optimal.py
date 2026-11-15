"""M7：Korf 最佳解；以及 M4 中需要整顆復原的驗收項目。"""

import random
import time

import pytest

from cube_solver import api
from cube_solver.core.cubie import MOVE_CUBES, CubieCube
from cube_solver.core.moves import Move
from cube_solver.errors import SolveTimeoutError, UnsolvableError
from cube_solver.notation import frame, standard
from tests.conftest import random_cube, random_moves

# ── 獨立的最短距離驗證：雙向搜尋（meet in the middle） ──────────────
# 從復原狀態往外 5 步、從待測狀態往外 5 步，兩邊相遇就得到 ≤ 10 步的確切最短距離。
# 完全不使用 PDB 與 IDA*，用來驗證 Korf 的結果。

_HALF = 5


def _piece_tables() -> tuple[list[list[int]], list[list[int]]]:
    corner = [[0] * 18 for _ in range(24)]
    edge = [[0] * 18 for _ in range(24)]
    for m, mc in enumerate(MOVE_CUBES):
        for p in range(8):
            j = mc.cp.index(p)
            for o in range(3):
                corner[p * 3 + o][m] = j * 3 + (o + mc.co[j]) % 3
        for p in range(12):
            j = mc.ep.index(p)
            for o in range(2):
                edge[p * 2 + o][m] = j * 2 + (o + mc.eo[j]) % 2
    return corner, edge


_CORNER, _EDGE = _piece_tables()


def _key(cube: CubieCube) -> tuple[int, ...]:
    cs = [0] * 8
    es = [0] * 12
    for pos in range(8):
        cs[cube.cp[pos]] = pos * 3 + cube.co[pos]
    for pos in range(12):
        es[cube.ep[pos]] = pos * 2 + cube.eo[pos]
    return tuple(cs + es)


def _apply(state: tuple[int, ...], m: int) -> tuple[int, ...]:
    return tuple(_CORNER[s][m] for s in state[:8]) + tuple(_EDGE[s][m] for s in state[8:])


def _ball(start: tuple[int, ...], depth: int) -> dict[tuple[int, ...], int]:
    dist = {start: 0}
    frontier = [start]
    for d in range(1, depth + 1):
        nxt = []
        for s in frontier:
            for m in range(18):
                t = _apply(s, m)
                if t not in dist:
                    dist[t] = d
                    nxt.append(t)
        frontier = nxt
    return dist


@pytest.fixture(scope="module")
def solved_ball() -> dict[tuple[int, ...], int]:
    return _ball(_key(CubieCube()), _HALF)


def exact_distance(cube: CubieCube, solved_ball: dict[tuple[int, ...], int]) -> int:
    """≤ 10 步狀態的確切最短距離。"""
    best = 99
    for state, d in _ball(_key(cube), _HALF).items():
        other = solved_ball.get(state)
        if other is not None:
            best = min(best, d + other)
    return best


@pytest.mark.slow
def test_known_optimal_lengths(solved_ball: dict[tuple[int, ...], int]) -> None:
    """驗收：已知最佳步數的測試集（打亂 n ≤ 10 步，最佳值由雙向搜尋獨立算出）全部符合。"""
    rng = random.Random("korf")
    cases = [standard.parse("U2 D2 F2 B2 L2 R2"), standard.parse("R U R' U'")]
    cases += [random_moves(rng, n) for n in (6, 7, 8, 9, 10, 10)]
    for scramble in cases:
        cube = CubieCube().apply_moves(scramble)
        sol = api.solve(cube, "optimal", timeout_s=120)
        moves = standard.parse(sol.stages[0].moves_standard)
        assert cube.apply_moves(moves).is_solved()
        assert sol.optimal
        assert len(moves) == exact_distance(cube, solved_ball)


def test_known_patterns() -> None:
    """著名圖案的已知最佳步數。"""
    assert api.solve("U2 D2 F2 B2 L2 R2", "optimal").total_length == 6  # 棋盤格
    assert api.solve("R U R' U'", "optimal").total_length == 4


def test_timeout_returns_partial_result() -> None:
    """驗收：超時時回傳目前找到的最佳解，標記 optimal: false。"""
    cube = random_cube(random.Random("hard"))
    sol = api.solve(cube, "optimal", timeout_s=0.5)
    moves = standard.parse(sol.stages[0].moves_standard)
    assert cube.apply_moves(moves).is_solved()
    assert not sol.optimal
    assert len(moves) <= 20  # Kociemba 上限至少找到 20 步以內


def test_timeout_without_any_solution() -> None:
    """限定轉法下沒有 Kociemba 可用，超時又沒找到解 → SolveTimeoutError（HTTP 408）。"""
    cube = CubieCube().apply_moves(random_moves(random.Random(3), 30))
    # <R,U,F,L,D,B> 雖然等於全部面，但只開放 90°，搜尋很慢
    with pytest.raises(SolveTimeoutError):
        api.solve(cube, "optimal", allowed_moves="R U F L D B", timeout_s=0.3)


def test_any_state_at_most_20() -> None:
    """任何合法狀態都回傳 ≤ 20 步的解。"""
    rng = random.Random("god")
    for _ in range(5):
        cube = random_cube(rng)
        sol = api.solve(cube, "optimal", timeout_s=3)
        assert sol.total_length <= 20
        assert cube.apply_moves(standard.parse(sol.stages[0].moves_standard)).is_solved()


# ── M4 中需要整顆復原的驗收 ─────────────────────────────────────


def test_restricted_ru_only_uses_r_and_u() -> None:
    """驗收：限定 <R,U> 時解法只含 R/U。"""
    rng = random.Random("ru")
    for _ in range(5):
        scramble = [Move(rng.choice([0, 1, 2, 3, 4, 5])) for _ in range(12)]
        cube = CubieCube().apply_moves(scramble)
        sol = api.solve(cube, "optimal", allowed_moves="<R,U>", timeout_s=60)
        tokens = sol.stages[0].moves_standard.split()
        assert {t[0] for t in tokens} <= {"R", "U"}
        assert cube.apply_moves(standard.parse(" ".join(tokens))).is_solved()


def test_unsolvable_restricted_rejected_fast() -> None:
    """驗收：不可解狀態在 1 秒內回 422（UnsolvableError）。"""
    start = time.perf_counter()
    with pytest.raises(UnsolvableError):
        api.solve("F", "optimal", allowed_moves="<R,U>")
    assert time.perf_counter() - start < 1


def test_forbid_b_d_with_rotations() -> None:
    """驗收：禁用 B、D 且允許整顆轉動時，解法不含 B、D，且播放（打亂 + 解法）後復原。"""
    rng = random.Random("rot")
    for method in ("optimal", "cfop"):
        scramble = " ".join(str(m) for m in random_moves(rng, 20))
        sol = api.solve(scramble, method, allowed_moves="<U,R,F,L>", allow_rotations=True)
        tokens = [t for s in sol.stages for t in s.moves_standard.split()]
        faces = {t[0] for t in tokens if not standard.is_rotation(t)}
        assert not faces & {"B", "D"}
        # 與 cubing.js 播放相同：打亂與解法（含 x/y/z）接在一起，以中心為準換算後應復原
        moves, _ = frame.strip_rotations(standard.tokenize(scramble) + tokens)
        assert CubieCube().apply_moves(moves).is_solved()
        assert sol.rotations == frame.count_rotations(tokens)
