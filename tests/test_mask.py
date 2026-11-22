"""target-mask：貼紙遮罩的解析、允許集合、判斷與合法性檢查。"""

import random

import pytest

from cube_solver.core.cubie import CubieCube
from cube_solver.core.facelet import CORNER_FACELETS, EDGE_FACELETS, from_cubie
from cube_solver.engine.coord_builder import SOLVE, target_met
from cube_solver.engine.mask import (
    SOLVED_MASK,
    is_complete,
    mask_from_moves,
    mask_met,
    parse_mask,
    slot_rules,
    validate_mask,
)
from cube_solver.errors import MethodError
from cube_solver.notation import standard
from tests.conftest import random_cube

BLANK = "?" * 54
CHECKERBOARD = "U2 D2 F2 B2 L2 R2"


def with_cells(base: str, cells: dict[int, str]) -> str:
    """在遮罩上指定幾格。"""
    chars = list(base)
    for i, ch in cells.items():
        chars[i] = ch
    return "".join(chars)


def face_cells(face: str, positions: list[int], ch: str) -> dict[int, str]:
    """某面第幾格（1～9）設成某符號。"""
    start = "URFDLB".index(face) * 9
    return {start + p - 1: ch for p in positions}


# 底層十字：D 面十字 + 四個側面下排中間格
CROSS = with_cells(
    BLANK,
    {
        **face_cells("D", [2, 4, 5, 6, 8], "D"),
        **face_cells("F", [8], "F"),
        **face_cells("R", [8], "R"),
        **face_cells("B", [8], "B"),
        **face_cells("L", [8], "L"),
    },
)
CROSS_ITEMS = [("e", p, SOLVE) for p in (4, 5, 6, 7)]  # DR DF DL DB

CROSS_NET = """
        ???
        ???
        ???
    ??? ??? ??? ???
    ??? ??? ??? ???
    ?L? ?F? ?R? ?B?
        ?D?
        DDD
        ?D?
"""


def _f2l_mask() -> str:
    """前兩層完成：D 面與四個側面的下兩排全部指定。"""
    cells = face_cells("D", list(range(1, 10)), "D")
    for face in "FRBL":
        cells.update(face_cells(face, [4, 5, 6, 7, 8, 9], face))
    return with_cells(BLANK, cells)


F2L = _f2l_mask()


def _random_states(n: int, seed: int = 1) -> list[CubieCube]:
    rng = random.Random(seed)
    return [random_cube(rng) for _ in range(n)]


# ── 1.1 解析 ─────────────────────────────────────────────────────


def test_net_equals_single_line() -> None:
    assert parse_mask(CROSS_NET) == CROSS
    assert parse_mask(CROSS) == CROSS
    assert parse_mask(" ".join(CROSS[i : i + 9] for i in range(0, 54, 9))) == CROSS


def test_wrong_length() -> None:
    with pytest.raises(MethodError, match="54"):
        parse_mask("?" * 53)
    bad_net = CROSS_NET.replace("    ??? ??? ??? ???\n", "    ??? ??? ???\n", 1)
    with pytest.raises(MethodError, match="第 4 行"):
        parse_mask(bad_net)


def test_unknown_symbol() -> None:
    with pytest.raises(MethodError, match="U 面第 1 格"):
        parse_mask("X" + "?" * 53)


def test_center_must_be_own_face() -> None:
    with pytest.raises(MethodError, match="U 面中心"):
        parse_mask(with_cells(BLANK, {4: "F"}))
    assert parse_mask(with_cells(BLANK, {4: "U"}))[4] == "U"


def test_mask_from_moves() -> None:
    """轉法序列產生完整遮罩（棋盤格）；只接受 18 種面轉。"""
    board = mask_from_moves(CHECKERBOARD)
    assert is_complete(board)
    assert board == from_cubie(CubieCube().apply_moves(standard.parse(CHECKERBOARD)))
    assert board[0:9] == "UDUDUDUDU"  # U 面是棋盤格
    with pytest.raises(MethodError):
        mask_from_moves("R x")
    with pytest.raises(MethodError):
        mask_from_moves("R Q")


# ── 1.2 允許集合與判斷 ────────────────────────────────────────────


def test_solved_mask_only_solved() -> None:
    assert mask_met(CubieCube(), SOLVED_MASK)
    for cube in _random_states(50):
        assert mask_met(cube, SOLVED_MASK) == cube.is_solved()
    assert not mask_met(CubieCube().apply_moves(standard.parse("R")), SOLVED_MASK)


def test_cross_mask_matches_piece_target() -> None:
    """底層十字遮罩 ⇔ DF、DR、DB、DL 歸位（以原本的塊目標交叉驗證）。"""
    assert parse_mask(CROSS_NET) == CROSS
    states = _random_states(200, seed=2)
    # 隨機狀態幾乎不會剛好十字完成，另外加入十字完成的狀態
    states += [CubieCube().apply_moves(standard.parse(s)) for s in ["U", "R U R' U'", "F2 U F2"]]
    for cube in states:
        assert mask_met(cube, CROSS) == target_met(cube, CROSS_ITEMS)


def test_lowercase_any_order_any_orientation() -> None:
    """U 面 4 個邊格為 u：4 個含 U 色的邊塊在頂層就好，順序方向不拘。"""
    mask = with_cells(BLANK, face_cells("U", [2, 4, 6, 8], "u"))
    rules = slot_rules(mask)
    for slot in range(4):  # UR UF UL UB
        assert bin(rules.edges[slot]).count("1") == 8  # 4 顆 × 2 種方向
    assert mask_met(CubieCube(), mask)
    assert mask_met(CubieCube().apply_moves(standard.parse("U")), mask)
    # 把 UF 翻面但仍在頂層：F R U R' U' F' 只動頂層與方向
    assert mask_met(CubieCube().apply_moves(standard.parse("F R U R' U' F'")), mask)
    assert not mask_met(CubieCube().apply_moves(standard.parse("R")), mask)


def test_star_all_edges_oriented() -> None:
    """12 個邊位置的基準格都是 *：⇔ 所有邊方向正確。"""
    cells = {EDGE_FACELETS[s][0]: "*" for s in range(12)}
    mask = with_cells(BLANK, cells)
    for cube in _random_states(200, seed=3):
        assert mask_met(cube, mask) == all(o == 0 for o in cube.eo)
    assert mask_met(CubieCube().apply_moves(standard.parse("R U L D")), mask)  # 不動邊方向


def test_f2l_plus_top_face_equals_oriented_top() -> None:
    """F2L 完成 + U 面 9 格 U ⇔ F2L 完成且頂層塊方向都正確。"""
    oll = with_cells(F2L, face_cells("U", list(range(1, 10)), "U"))
    f2l_items = [("c", p, SOLVE) for p in range(4, 8)] + [("e", p, SOLVE) for p in range(4, 12)]
    algs = ["", "U", "R U R' U R U2 R'", "F R U R' U' F'", "R U2 R' U' R U' R'", "R U R' U'"]
    for alg in algs:
        cube = CubieCube().apply_moves(standard.parse(alg))
        expected = (
            target_met(cube, f2l_items)
            and all(cube.co[s] == 0 for s in range(4))
            and all(cube.eo[s] == 0 for s in range(4))
        )
        assert mask_met(cube, oll) == expected, alg


def test_combined_rule_on_one_slot() -> None:
    """UFR 位置：U 面格 U、F 面格 f → 只允許 UFR 或 ULF 以 U 朝上。"""
    u_cell, _r_cell, f_cell = CORNER_FACELETS[0]  # URF 位置：U9、R1、F3
    mask = with_cells(BLANK, {u_cell: "U", f_cell: "f"})
    bits = slot_rules(mask).corners[0]
    allowed = {(p, o) for p in range(8) for o in range(3) if bits >> (p * 3 + o) & 1}
    assert allowed == {(0, 0), (1, 0)}  # URF、UFL 角塊，方向 0


# ── 1.3 合法性檢查 ────────────────────────────────────────────────


def test_unsatisfiable_slot() -> None:
    """邊位置的兩格都寫 U：沒有任何邊塊有兩個 U 色。"""
    a, b = EDGE_FACELETS[1]  # UF 位置
    with pytest.raises(MethodError, match="UF 位置"):
        validate_mask(with_cells(BLANK, {a: "U", b: "U"}))


def test_two_slots_need_same_piece() -> None:
    """UF 與 UR 都要求「U 朝上且含 F 色」：只有 UF 邊塊，無法同時成立。"""
    uf_u, uf_f = EDGE_FACELETS[1]
    ur_u, ur_r = EDGE_FACELETS[0]
    mask = with_cells(BLANK, {uf_u: "U", uf_f: "f", ur_u: "U", ur_r: "f"})
    with pytest.raises(MethodError, match="無法同時成立"):
        validate_mask(mask)


def test_complete_but_invalid() -> None:
    """54 格全指定但兩個角對調：奇偶不合。"""
    cube = CubieCube()
    cube.cp[0], cube.cp[1] = cube.cp[1], cube.cp[0]
    # 直接畫出兩角對調後的貼紙（from_cubie 不檢查合法性）
    text = from_cubie(cube)
    with pytest.raises(MethodError, match="不是合法的方塊狀態"):
        validate_mask(text)


def test_valid_masks_pass() -> None:
    for mask in [SOLVED_MASK, CROSS, F2L, mask_from_moves(CHECKERBOARD)]:
        validate_mask(mask)


# ── 2.1 分類與 hash 相容 ──────────────────────────────────────────


def test_compile_cross_is_solve_items() -> None:
    """十字遮罩 → 4 個歸位項目，沒有位置規則。"""
    from cube_solver.engine.mask import compile_mask

    target = compile_mask(CROSS)
    assert sorted(target.items) == sorted(CROSS_ITEMS)
    assert target.rules == []


def test_compile_solved_is_all_solve_items() -> None:
    from cube_solver.engine.mask import compile_mask

    target = compile_mask(SOLVED_MASK)
    assert len(target.items) == 20
    assert all(k == SOLVE for _, _, k in target.items)
    assert target.rules == []


def test_compile_all_edges_oriented_is_orient_items() -> None:
    """12 個邊位置都只要求方向 → 沿用 ORIENT（full 方向模式）。"""
    from cube_solver.engine.coord_builder import ORIENT
    from cube_solver.engine.mask import compile_mask

    mask = with_cells(BLANK, {EDGE_FACELETS[s][0]: "*" for s in range(12)})
    target = compile_mask(mask)
    assert sorted(target.items) == [("e", p, ORIENT) for p in range(12)]
    assert target.rules == []


def test_compile_slot_rules() -> None:
    """順序不拘（u）→ 追蹤塊的規則；部分位置的 * → 只限方向的規則。"""
    from cube_solver.engine.mask import compile_mask

    lower = compile_mask(with_cells(BLANK, face_cells("U", [2, 4, 6, 8], "u")))
    assert lower.items == []
    assert len(lower.rules) == 4
    assert all(r.piece_type == "e" and r.piece_bits and not r.ori_bits for r in lower.rules)

    stars = compile_mask(with_cells(BLANK, {EDGE_FACELETS[s][0]: "*" for s in range(4)}))
    assert stars.items == []
    assert [(r.slot, r.ori_bits, r.piece_bits) for r in stars.rules] == [
        (s, 0b01, 0) for s in range(4)
    ]


def test_legacy_component_keys_unchanged() -> None:
    """只有歸位／方向項目的 component，hash 與改版前相同（既有的表直接沿用）。"""
    from pathlib import Path

    from cube_solver.engine.coord_builder import PREBUILT_COMPONENTS, partition
    from cube_solver.engine.mask import compile_mask

    data = Path(__file__).resolve().parent.parent / "data"
    for comp in partition(compile_mask(CROSS).items):
        assert (data / f"pdb-{comp.key}.npy").exists(), comp.describe()
    for comp in PREBUILT_COMPONENTS:
        assert (data / f"pdb-{comp.key}.npy").exists(), comp.describe()


# ── 2.2 位置規則 component 的 PDB ─────────────────────────────────

U_EDGES_ANY = with_cells(BLANK, face_cells("U", [2, 4, 6, 8], "u"))
U_EDGES_ORIENTED = with_cells(BLANK, {EDGE_FACELETS[s][0]: "*" for s in range(4)})


def _rule_component(mask: str):  # noqa: ANN202
    from cube_solver.engine.coord_builder import partition_rules
    from cube_solver.engine.mask import compile_mask

    comps = partition_rules(compile_mask(mask).rules)
    assert len(comps) == 1
    return comps[0]


def _index(comp, cube: CubieCube) -> int:  # noqa: ANN001
    import numpy as np

    from cube_solver.engine.coord_builder import component_index, cube_to_pieces

    cs, es = cube_to_pieces(cube)
    return int(component_index(comp.to_row(), cs, es, np.zeros(24, np.int64)))


def test_star_rule_pdb_matches_python_bfs() -> None:
    """4 個 U 邊位置方向正確：PDB 與獨立的純 Python BFS（邊方向 2048 種）完全一致。"""
    from collections import deque

    from cube_solver.core.moves import ALL_MOVES
    from cube_solver.tables.pdb import build_distances

    comp = _rule_component(U_EDGES_ORIENTED)
    assert comp.edge_full and comp.edges == ()
    dist = build_distances(comp)

    # 獨立的 BFS：狀態 = 12 個位置的邊方向；目標 = U 層 4 個位置方向為 0
    def neighbors(eo: tuple[int, ...]) -> list[tuple[int, ...]]:
        cube = CubieCube(eo=list(eo))
        return [tuple(cube.apply(m).eo) for m in ALL_MOVES]

    states = [
        tuple(((i >> k) & 1) for k in range(11)) + (bin(i).count("1") % 2,) for i in range(2048)
    ]
    seen = {s: 0 for s in states if all(s[k] == 0 for k in range(4))}
    queue = deque(seen)
    while queue:
        s = queue.popleft()
        for t in neighbors(s):
            if t not in seen:
                seen[t] = seen[s] + 1
                queue.append(t)
    assert len(seen) == 2048
    for eo, d in seen.items():
        assert dist[_index(comp, CubieCube(eo=list(eo)))] == d


def test_lowercase_rule_pdb_is_exact_bfs() -> None:
    """頂層邊塊順序方向不拘：BFS 的距離正確。

    距離 0 ⇔ 符合遮罩；距離 d>0 的狀態一定有鄰居距離 d-1，且沒有鄰居 < d-1。
    """
    from cube_solver.core.moves import ALL_MOVES
    from cube_solver.tables.pdb import build_distances

    comp = _rule_component(U_EDGES_ANY)
    assert len(comp.edges) == 4 and not comp.edge_full
    dist = build_distances(comp)
    assert int(dist.max()) < 255  # 全部可到達
    for cube in _random_states(300, seed=7) + [CubieCube()]:
        d = int(dist[_index(comp, cube)])
        assert (d == 0) == mask_met(cube, U_EDGES_ANY)
        near = [int(dist[_index(comp, cube.apply(m))]) for m in ALL_MOVES]
        assert min(near) >= d - 1
        if d > 0:
            assert d - 1 in near


# ── 2.3 以位置規則搜尋 ────────────────────────────────────────────


def _solve_mask(cube: CubieCube, mask: str) -> list:  # noqa: ANN001
    import time

    from cube_solver.core.moves import ALL_MOVES
    from cube_solver.engine.mask import compile_mask
    from cube_solver.engine.pdb_builder import load_components
    from cube_solver.engine.runner import search_target

    target = compile_mask(mask)
    from cube_solver.engine.coord_builder import heuristic_components

    load_components(heuristic_components(target.items, target.rules), build=True)
    return search_target(
        cube, target.items, list(ALL_MOVES), time.perf_counter() + 60, target.rules
    )


def test_search_any_order_matches_pdb_distance() -> None:
    """這個目標只和 4 顆頂層邊塊有關，PDB 距離就是真正的最短距離：搜尋步數必須相等。"""
    from cube_solver.tables.pdb import build_distances

    comp = _rule_component(U_EDGES_ANY)
    dist = build_distances(comp)
    for cube in _random_states(20, seed=11):
        moves = _solve_mask(cube, U_EDGES_ANY)
        assert mask_met(cube.apply_moves(moves), U_EDGES_ANY)
        assert len(moves) == dist[_index(comp, cube)]


def test_search_any_order_brute_force() -> None:
    """短打亂：與暴力搜尋得到的最短步數相同。"""
    from cube_solver.core.moves import ALL_MOVES

    def brute(cube: CubieCube, depth: int) -> bool:
        if mask_met(cube, U_EDGES_ANY):
            return True
        return depth > 0 and any(brute(cube.apply(m), depth - 1) for m in ALL_MOVES)

    rng = random.Random(12)
    for _ in range(8):
        scramble = [ALL_MOVES[rng.randrange(18)] for _ in range(3)]
        cube = CubieCube().apply_moves(scramble)
        moves = _solve_mask(cube, U_EDGES_ANY)
        assert mask_met(cube.apply_moves(moves), U_EDGES_ANY)
        assert all(not brute(cube, d) for d in range(len(moves)))  # 更短的都不行


# ── 3.1 Stage 欄位 ────────────────────────────────────────────────


def test_stage_target_fields() -> None:
    from cube_solver.engine.stage import parse_method

    m = parse_method(
        "t",
        {
            "stages": [
                {"name": "十字", "target": CROSS_NET},
                {"name": "棋盤格", "target_moves": CHECKERBOARD},
                {"name": "復原", "target": SOLVED_MASK},
            ]
        },
    )
    cross, board, solved = m.stages
    assert cross.target.mask == CROSS
    assert sorted(cross.target.items) == sorted(CROSS_ITEMS)
    assert not cross.solve_all
    assert board.solve_all and board.target.goal_state is not None
    assert solved.solve_all and solved.target.goal_state is None


@pytest.mark.parametrize(
    ("stage", "message"),
    [
        ({"name": "x"}, "target"),
        ({"name": "x", "target": SOLVED_MASK, "target_moves": "R"}, "其中一個"),
        ({"name": "x", "solve": ["UF"]}, "改用 target"),
        ({"name": "x", "orient": ["UF"]}, "改用 target"),
        ({"name": "x", "target": "?" * 53}, "54"),
    ],
)
def test_stage_target_errors(stage: dict, message: str) -> None:
    from cube_solver.engine.stage import parse_method

    with pytest.raises(MethodError, match=message):
        parse_method("bad", {"stages": [stage]})


# ── 3.2 各段目標獨立、4.1 完整指定狀態 ────────────────────────────


@pytest.fixture
def pattern_preset(tmp_path, monkeypatch):  # noqa: ANN001, ANN201
    """掛上「先轉成棋盤格、再復原」的測試解法，內建解法照常可用。"""
    from cube_solver.engine import stage as stage_module

    folder = tmp_path / "methods"
    folder.mkdir()
    for src in stage_module.PRESET_DIR.glob("*.yaml"):
        (folder / src.name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "pattern.yaml").write_text(
        "name: 棋盤格往返\nstages:\n"
        f'  - name: 棋盤格\n    target_moves: "{CHECKERBOARD}"\n'
        f'  - name: 復原\n    target: "{SOLVED_MASK}"\n',
        encoding="utf-8",
    )
    (folder / "board.yaml").write_text(
        f'name: 棋盤格\nstages:\n  - name: 棋盤格\n    target_moves: "{CHECKERBOARD}"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(stage_module, "PRESET_DIR", folder)


def test_inverse() -> None:
    for cube in _random_states(20, seed=21):
        assert cube.multiply(cube.inverse()).is_solved()
        assert cube.inverse().multiply(cube).is_solved()


@pytest.mark.usefixtures("pattern_preset")
def test_stages_are_independent() -> None:
    """不累積：第 1 段轉成棋盤格、第 2 段復原，兩段都能解出。"""
    from cube_solver import api

    board = mask_from_moves(CHECKERBOARD)
    for cube in _random_states(3, seed=22):
        sol = api.solve(cube, "pattern", strategy="kociemba")
        first = cube.apply_moves(standard.parse(sol.stages[0].moves_standard))
        assert from_cubie(first) == board
        assert first.apply_moves(standard.parse(sol.stages[1].moves_standard)).is_solved()


@pytest.mark.usefixtures("pattern_preset")
def test_reach_complete_pattern_fast() -> None:
    """完整指定的狀態沿用整顆復原的搜尋：Kociemba 在 1 秒內到達棋盤格。"""
    import time

    from cube_solver import api

    board = mask_from_moves(CHECKERBOARD)
    for cube in _random_states(5, seed=23):
        start = time.perf_counter()
        sol = api.solve(cube, "board", strategy="kociemba")
        assert time.perf_counter() - start < 1
        assert from_cubie(cube.apply_moves(standard.parse(sol.stages[0].moves_standard))) == board


# ── 5.0 被限制的方向要求 → ORIENT 項目（最佳化） ─────────────────


def _items_of(method_id: str, stage_name: str) -> set:
    from cube_solver.engine.stage import load_method

    stage = next(s for s in load_method(method_id).stages if s.name == stage_name)
    assert stage.target.rules == ()  # 不再有位置規則
    return set(stage.target.items)


F2L_SOLVED = {("c", p, SOLVE) for p in range(4, 8)} | {("e", p, SOLVE) for p in range(4, 12)}


def test_confined_orientation_becomes_orient_items() -> None:
    """頂層塊被前兩層限制在頂層：「頂面朝上」轉成 ORIENT，與改版前累積的目標完全相同。"""
    from cube_solver.engine.coord_builder import ORIENT

    u_corners = {("c", p, ORIENT) for p in range(4)}
    u_edges = {("e", p, ORIENT) for p in range(4)}
    assert _items_of("cfop", "OLL") == F2L_SOLVED | u_corners | u_edges
    assert _items_of("lbl", "頂層十字") == F2L_SOLVED | u_edges
    assert _items_of("lbl", "頂層角塊方向") == F2L_SOLVED | u_corners | u_edges
    solved_corners = {("c", p, SOLVE) for p in range(4)}
    assert _items_of("lbl", "頂層角塊位置") == F2L_SOLVED | solved_corners | u_edges


def test_confined_orientation_is_equivalent() -> None:
    """轉換後的項目與遮罩本身等價（以 mask_met 交叉驗證，含方向錯一顆的狀態）。"""
    from cube_solver.engine.mask import compile_mask

    oll = with_cells(F2L, face_cells("U", list(range(1, 10)), "U"))
    target = compile_mask(oll)
    assert target.rules == []
    states = _random_states(200, seed=31)
    algs = ["", "U", "R U R' U R U2 R'", "F R U R' U' F'", "R U2 R' U' R U' R'", "R U R' U'"]
    states += [CubieCube().apply_moves(standard.parse(a)) for a in algs]
    for cube in states:
        assert mask_met(cube, oll) == target_met(cube, target.items)


def test_not_confined_keeps_rules() -> None:
    """其餘位置沒有全部歸位時不能轉換（頂層塊可能跑到別層），維持位置規則。"""
    from cube_solver.engine.mask import compile_mask

    only_top = with_cells(BLANK, face_cells("U", list(range(1, 10)), "U"))
    target = compile_mask(only_top)
    assert target.items == []
    assert len(target.rules) == 8


# ── 5.0b Kociemba 只用於單一狀態 ──────────────────────────────────


def _count_kociemba(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    from cube_solver.search import kociemba

    calls: list[int] = []
    original = kociemba.solve

    def spy(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(kociemba, "solve", spy)
    return calls


@pytest.mark.usefixtures("cross_preset")
def test_partial_target_never_uses_kociemba(monkeypatch: pytest.MonkeyPatch) -> None:
    """只指定一部分的遮罩（十字）即使選 kociemba 也用 IDA*：沒有呼叫二階段法，且為最短解。"""
    from cube_solver import api

    calls = _count_kociemba(monkeypatch)
    for cube in _random_states(5, seed=41):
        sol = api.solve(cube, "cross", strategy="kociemba")
        ida = api.solve(cube, "cross", strategy="ida")
        assert mask_met(cube.apply_moves(standard.parse(sol.stages[0].moves_standard)), CROSS)
        assert sol.stages[0].length == ida.stages[0].length  # 同樣是該段最短
    assert calls == []


@pytest.mark.usefixtures("pattern_preset")
def test_single_state_uses_kociemba(monkeypatch: pytest.MonkeyPatch) -> None:
    """單一完整狀態（棋盤格）選 kociemba 時使用二階段法。"""
    from cube_solver import api

    calls = _count_kociemba(monkeypatch)
    api.solve(_random_states(1, seed=42)[0], "board", strategy="kociemba")
    assert calls
