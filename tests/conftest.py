"""共用的測試工具。"""

import os
import random

import pytest

from cube_solver.core.cubie import CubieCube, permutation_parity
from cube_solver.core.moves import Move

# 介面測試不開真的視窗：Qt 用 offscreen 平台（必須在建立 QApplication 之前設定）
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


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


@pytest.fixture
def cross_preset(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """掛上測試專用的 `cross` 解法（只做十字），內建解法照常可用。"""
    from pathlib import Path

    from cube_solver.engine import stage as stage_module

    preset_dir = tmp_path_factory.mktemp("presets")
    sources = [
        *stage_module.PRESET_DIR.glob("*.yaml"),
        Path(__file__).parent / "presets" / "cross.yaml",
    ]
    for src in sources:
        (preset_dir / src.name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(stage_module, "PRESET_DIR", preset_dir)


def random_cube(rng: random.Random) -> CubieCube:
    """均勻隨機的合法狀態（random-state），比隨機轉法更能代表「任意狀態」。"""

    cp = list(range(8))
    ep = list(range(12))
    rng.shuffle(cp)
    rng.shuffle(ep)
    if permutation_parity(cp) != permutation_parity(ep):
        ep[0], ep[1] = ep[1], ep[0]  # 調整奇偶讓狀態合法
    co = [rng.randrange(3) for _ in range(7)]
    co.append((-sum(co)) % 3)
    eo = [rng.randrange(2) for _ in range(11)]
    eo.append(sum(eo) % 2)
    cube = CubieCube(cp, co, ep, eo)
    cube.validate()
    return cube
