"""M6：Kociemba 二階段法。"""

import random
import time

import pytest

from cube_solver import api
from cube_solver.core.cubie import CubieCube
from cube_solver.notation import standard
from tests.conftest import random_cube


@pytest.mark.slow
def test_kociemba_random_states() -> None:
    """驗收：100 個隨機狀態平均 < 1 秒、步數 ≤ 24。"""
    rng = random.Random("kociemba")
    api.solve("R U F", "optimal", strategy="kociemba")  # 暖身
    total = 0.0
    for _ in range(100):
        cube = random_cube(rng)
        start = time.perf_counter()
        sol = api.solve(cube, "optimal", strategy="kociemba")
        total += time.perf_counter() - start
        moves = standard.parse(sol.stages[0].moves_standard)
        assert len(moves) <= 24
        assert cube.apply_moves(moves).is_solved()
        assert not sol.optimal
    assert total / 100 < 1


def test_kociemba_falls_back_with_restricted_moves() -> None:
    """有限定轉法時自動退回 IDA*：解法只含允許的轉法。"""
    sol = api.solve("R U R' U R U2 R'", "optimal", strategy="kociemba", allowed_moves="<R,U>")
    tokens = sol.stages[0].moves_standard.split()
    assert {t[0] for t in tokens} <= {"R", "U"}
    cube = CubieCube().apply_moves(standard.parse("R U R' U R U2 R'"))
    assert cube.apply_moves(standard.parse(" ".join(tokens))).is_solved()
