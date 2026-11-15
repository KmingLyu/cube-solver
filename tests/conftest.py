"""共用的測試工具。"""

import random

import pytest

from cube_solver.core.moves import Move


def random_moves(rng: random.Random, n: int) -> list[Move]:
    """產生 n 步隨機面轉（不連續轉同一面）。"""
    moves: list[Move] = []
    while len(moves) < n:
        m = Move(rng.randrange(18))
        if moves and moves[-1].face == m.face:
            continue
        moves.append(m)
    return moves


@pytest.fixture
def rng() -> random.Random:
    """固定種子的亂數，讓測試可重現。"""
    return random.Random(20261115)


@pytest.fixture(scope="session", autouse=True)
def built_tables() -> None:
    """測試開始前確保表都建好（存在專案的 data/，第一次會比較久，之後直接讀檔）。"""
    from pathlib import Path

    from cube_solver import api
    from cube_solver.tables import registry

    registry.configure(Path(__file__).resolve().parent.parent / "data")
    api.ensure_tables(progress=print)
