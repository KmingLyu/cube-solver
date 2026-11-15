"""M3：通用階段引擎、IDA*、YAML 定義的 Cross。"""

import random
from collections import deque
from pathlib import Path

import pytest

from cube_solver import api
from cube_solver.core.cubie import MOVE_CUBES, CubieCube
from cube_solver.core.moves import ALL_MOVES, Move
from cube_solver.engine.coord_builder import (
    ORIENT,
    SOLVE,
    Component,
    cube_to_pieces,
    partition,
    pieces_to_cube,
    target_met,
)
from cube_solver.engine.stage import load_method, parse_method, parse_pieces
from cube_solver.errors import MethodError
from cube_solver.notation import standard
from cube_solver.search.ida import ida_star
from cube_solver.tables.pdb import build_distances, pack, unpack
from tests.conftest import random_moves

# 本檔多處用測試專用的 cross 解法（只做十字）
pytestmark = pytest.mark.usefixtures("cross_preset")
CROSS = [("e", p, SOLVE) for p in (4, 5, 6, 7)]  # DR DF DL DB


@pytest.fixture(scope="module")
def cross_distances() -> dict[tuple[int, ...], int]:
    """獨立驗證用：用純 Python BFS 算出所有十字狀態的最短距離（不經過 numba 與 PDB）。"""
    start = (4 * 2, 5 * 2, 6 * 2, 7 * 2)  # 四個邊塊的 (位置*2+方向)
    edge_move = [[0] * 18 for _ in range(24)]
    for m, mc in enumerate(MOVE_CUBES):
        for p in range(12):
            j = mc.ep.index(p)
            for o in range(2):
                edge_move[p * 2 + o][m] = j * 2 + (o + mc.eo[j]) % 2
    dist = {start: 0}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        for m in range(18):
            t = tuple(edge_move[x][m] for x in s)
            if t not in dist:
                dist[t] = dist[s] + 1
                queue.append(t)
    return dist


def test_cross_state_space(cross_distances: dict[tuple[int, ...], int]) -> None:
    """十字共有 12*11*10*9*16 = 190080 個狀態，最遠 8 步（已知結果）。"""
    assert len(cross_distances) == 190080
    assert max(cross_distances.values()) == 8


def test_cross_is_optimal(rng: random.Random, cross_distances: dict[tuple[int, ...], int]) -> None:
    """驗收：隨機打亂的 Cross 解 ≤ 8 步且為該段最佳，套用後十字完成。"""
    for _ in range(30):
        scramble = standard.format(random_moves(rng, 25))
        sol = api.solve(scramble, "cross")
        moves = standard.parse(sol.stages[0].moves_standard)
        cube = CubieCube().apply_moves(standard.parse(scramble))
        _, es = cube_to_pieces(cube)
        key = tuple(int(es[p]) for p in (4, 5, 6, 7))
        assert len(moves) == cross_distances[key] <= 8
        assert target_met(cube.apply_moves(moves), CROSS)


def test_pdb_matches_bfs(cross_distances: dict[tuple[int, ...], int]) -> None:
    """numba 建的 PDB 與純 Python BFS 結果一致（抽樣比對）。"""
    comp = partition(CROSS)[0]
    dist = unpack(pack(build_distances(comp)), comp.size)
    rng = random.Random(1)
    for _ in range(200):
        cube = CubieCube().apply_moves(random_moves(rng, 20))
        cs, es = cube_to_pieces(cube)
        import numpy as np

        from cube_solver.engine.coord_builder import component_index

        idx = component_index(comp.to_row(), cs, es, np.empty(24, np.int64))
        key = tuple(int(es[p]) for p in (4, 5, 6, 7))
        assert dist[idx] == cross_distances[key]


def test_piece_representation_roundtrip(rng: random.Random) -> None:
    for _ in range(20):
        cube = CubieCube().apply_moves(random_moves(rng, 20))
        assert pieces_to_cube(*cube_to_pieces(cube)) == cube


def test_partition_respects_cap() -> None:
    """塊太多時自動拆成多組，每組都不超過上限；全部角都在目標時用 full 方向。"""
    items = [("c", p, SOLVE) for p in range(4)] + [("e", p, SOLVE) for p in range(8)]
    for c in partition(items):
        assert c.size <= 5_000_000
    oll_like = [("c", p, ORIENT) for p in range(4)] + [("c", p, SOLVE) for p in range(4, 8)]
    comps = partition(oll_like)
    assert all(c.corner_full for c in comps)


def test_component_key_is_content_hash() -> None:
    a = Component(edges=(4, 5), edge_kinds=(SOLVE, SOLVE))
    b = Component(edges=(4, 5), edge_kinds=(SOLVE, SOLVE))
    c = Component(edges=(4, 6), edge_kinds=(SOLVE, SOLVE))
    assert a.key == b.key != c.key


def test_parse_pieces() -> None:
    assert parse_pieces(["UFR", "fu"], "t") == [("c", 0), ("e", 1)]
    assert len(parse_pieces(["U-layer"], "t")) == 8
    assert len(parse_pieces(["E-layer"], "t")) == 4
    assert len(parse_pieces("all", "t")) == 20
    with pytest.raises(MethodError):
        parse_pieces(["XYZ"], "t")


def test_stage_yaml_validation() -> None:
    with pytest.raises(MethodError):
        parse_method("bad", {"stages": [{"name": "x"}]})
    with pytest.raises(MethodError):
        parse_method("bad", {"stages": [{"name": "x", "solve": ["UF"], "color": 1}]})
    # 一段就是一個搜尋目標，不再支援把一段拆成小步的 groups/order
    with pytest.raises(MethodError):
        parse_method("bad", {"stages": [{"name": "x", "groups": [["UF"]], "order": "any"}]})
    m = load_method("cross")
    assert m.stages[0].target == tuple(CROSS[i] for i in (1, 0, 3, 2))


def test_generic_ida_star_small() -> None:
    """純 Python 版 IDA* 能找到最短解（用 4 步打亂、heuristic 0 驗證）。"""
    scramble = standard.parse("R U F' D")
    start = CubieCube().apply_moves(scramble)
    moves = [(int(m), m.face, (lambda s, m=m: s.apply(m))) for m in ALL_MOVES]
    path = ida_star(start, CubieCube.is_solved, moves, lambda s: 0, timeout=60, max_depth=4)
    assert path is not None and len(path) == 4
    assert start.apply_moves([Move(i) for i in path]).is_solved()


def test_engine_has_no_method_names() -> None:
    """解法只是資料：engine/、search/、core/ 中不得出現解法名稱。"""
    import cube_solver

    root = Path(cube_solver.__file__).parent
    banned = ["cfop", "roux", "lbl", "oll", "pll", "f2l", "cmll", "lse", "zz", "petrus"]
    offenders = []
    for sub in ("engine", "search", "core"):
        for path in (root / sub).rglob("*.py"):
            text = path.read_text(encoding="utf-8").lower()
            offenders += [f"{path.name}: {w}" for w in banned if f"{w}" in _words(text)]
    assert offenders == []


def _words(text: str) -> set[str]:
    import re

    return set(re.findall(r"[a-z0-9]+", text))
