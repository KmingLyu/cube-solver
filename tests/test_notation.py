"""M4：自訂代號、限定轉法、可解性、整顆轉動。"""

import random
import time

import pytest

from cube_solver import api
from cube_solver.core.cubie import CubieCube
from cube_solver.core.moves import Move
from cube_solver.errors import MoveSetError, UnknownTokenError, UnsupportedMoveError
from cube_solver.notation import frame, mapping, standard
from cube_solver.search.moveset import parse_moveset
from cube_solver.search.reachability import group_order, is_reachable
from tests.conftest import random_moves

# 本檔多處用測試專用的 cross 解法（只做十字）
pytestmark = pytest.mark.usefixtures("cross_preset")
MINE = mapping.Notation(
    name="test",
    aliases={
        "A": ("R",),
        "Sx": ("R", "U", "R'", "U'"),
        "Sx2": ("R", "U", "R'", "U'", "R", "U", "R'", "U'"),
        "W": ("r",),  # 不支援的轉法
        "Y": ("y",),
    },
)


def test_alias_roundtrip(rng: random.Random) -> None:
    """驗收：自訂代號來回轉換一致（展開後再收合、再展開結果相同）。"""
    for _ in range(50):
        tokens = [str(m) for m in random_moves(rng, 20)]
        collapsed = mapping.collapse(tokens, MINE)
        assert mapping.expand(collapsed, MINE) == tokens


def test_collapse_longest_match() -> None:
    tokens = ["R", "U", "R'", "U'", "R", "U", "R'", "U'", "R", "F"]
    assert mapping.collapse(tokens, MINE) == ["Sx2", "A", "F"]


def test_unsupported_alias_not_used_for_output_and_rejected_on_input() -> None:
    assert mapping.collapse(["r"], MINE) == ["r"]  # 不用 W 輸出
    with pytest.raises(UnsupportedMoveError) as e:
        mapping.expand(["W"], MINE)
    assert e.value.token == "W"
    with pytest.raises(UnsupportedMoveError) as e2:
        mapping.expand(["M"], None)
    assert e2.value.token == "M"
    with pytest.raises(UnknownTokenError) as e3:
        mapping.expand(["Q"], MINE)
    assert e3.value.token == "Q"


def test_builtin_mine_preset_loads() -> None:
    notes = mapping.load("mine")
    assert notes.aliases["Sx"] == ("R", "U", "R'", "U'")
    assert "mine" in api.notation_names()


def test_moveset_parsing() -> None:
    assert parse_moveset("<R,U>").moves == frozenset(
        {Move.R, Move.R2, Move.Ri, Move.U, Move.U2, Move.Ui}
    )
    assert parse_moveset(["R", "U2", "F"]).moves == frozenset({Move.R, Move.U2, Move.F})
    assert parse_moveset("R U2").moves == frozenset({Move.R, Move.U2})
    assert parse_moveset(None).is_full
    with pytest.raises(MoveSetError):
        parse_moveset("<R,Q>")


def test_reachability_is_fast_and_correct() -> None:
    """驗收：不可解狀態在 1 秒內判斷出來。"""
    ru = parse_moveset("<R,U>").moves
    assert group_order(ru) == 73_483_200  # 已知 <R,U> 群的大小
    start = time.perf_counter()
    assert is_reachable(CubieCube().apply_moves(standard.parse("R U2 R' U' R U' R'")), ru)
    assert not is_reachable(CubieCube().apply_moves(standard.parse("F")), ru)
    assert time.perf_counter() - start < 1


def test_strip_rotations() -> None:
    # y 之後使用者說的 R 是原本的 B
    moves, f = frame.strip_rotations(["y", "R"])
    assert moves == [Move.B]
    # x y z 各轉 4 次回到原視角
    for axis in "xyz":
        f = frame.IDENTITY
        for _ in range(4):
            f = frame.rotate(f, axis)
        assert f == frame.IDENTITY
    assert len(frame.FRAMES) == 24


def test_rotation_sequence_equivalent_to_face_moves(rng: random.Random) -> None:
    """含 x/y/z 的序列換算後，與原本的方塊狀態（以中心為準）一致。"""
    for _ in range(30):
        tokens: list[str] = []
        for m in random_moves(rng, 15):
            tokens.append(str(m))
            if rng.random() < 0.3:
                tokens.append(rng.choice(frame.ROTATION_TOKENS))
        moves, f = frame.strip_rotations(tokens)
        # 同樣的動作改用「面轉 + 最後換視角」表示：把面轉換回使用者稱呼再解析一次要一樣
        relabeled = frame.relabel(moves, frame.IDENTITY)
        assert frame.strip_rotations(relabeled)[0] == moves


def test_with_rotations_avoids_forbidden_faces(rng: random.Random) -> None:
    """禁用 B、D：插入整顆轉動後只出現允許的面，且換算回來與原解相同。"""
    allowed = [m for m in Move if m.face not in (3, 5)]
    for _ in range(30):
        moves = random_moves(rng, 20)
        tokens = frame.with_rotations(moves, allowed)
        faces = [t[0] for t in tokens if not standard.is_rotation(t)]
        assert not set(faces) & {"B", "D"}
        assert frame.strip_rotations(tokens)[0] == moves


def test_with_rotations_minimal_count() -> None:
    """只禁用 B 時，B 改寫成 y2 加 F 之類，只需要一次整顆轉動。"""
    allowed = [m for m in Move if m.face != 5]
    tokens = frame.with_rotations([Move.B], allowed)
    assert frame.count_rotations(tokens) == 1


def test_solve_with_custom_notation() -> None:
    """輸入可用自訂代號，輸出同時提供自訂代號版與標準記號版。"""
    sol = api.solve("Sx Sx F2 D", "cross", notation="mine")
    assert sol.scramble_standard == "R U R' U' R U R' U' F2 D"
    stage = sol.stages[0]
    assert mapping.expand(stage.moves.split(), mapping.load("mine")) == stage.moves_standard.split()


def test_solve_restricted_moves_cross() -> None:
    """限定轉法：解法中不出現不允許的轉法。"""
    sol = api.solve("R U F2 L' D B", "cross", allowed_moves="<R,U,F,L,D>")
    assert "B" not in sol.stages[0].moves_standard


def test_solve_with_rotations_in_scramble() -> None:
    """打亂含 x/y/z：解法用打亂結束時的視角表示，套用後十字完成。"""
    scramble = "R U F y R' D2 x L"
    sol = api.solve(scramble, "cross")
    tokens = standard.tokenize(scramble) + sol.stages[0].moves_standard.split()
    moves, _ = frame.strip_rotations(tokens)
    cube = CubieCube().apply_moves(moves)
    assert all(cube.ep[p] == p and cube.eo[p] == 0 for p in (4, 5, 6, 7))


def test_cross_with_rotations_forbids_faces() -> None:
    sol = api.solve("R U F2 L' D B R", "cross", allowed_moves="<R,U,F,L>", allow_rotations=True)
    faces = {t[0] for t in sol.stages[0].moves_standard.split() if not standard.is_rotation(t)}
    assert faces <= set("RUFL")
    tokens = ["R", "U", "F2", "L'", "D", "B", "R"] + sol.stages[0].moves_standard.split()
    cube = CubieCube().apply_moves(frame.strip_rotations(tokens)[0])
    assert all(cube.ep[p] == p and cube.eo[p] == 0 for p in (4, 5, 6, 7))
    assert sol.rotations == frame.count_rotations(sol.stages[0].moves_standard.split())


def test_empty_intersection_is_rejected() -> None:
    with pytest.raises(MoveSetError):
        api.solve("R", "cross", allowed_moves="<>")


# ── 記號互轉（取代 web/notation.js 的 translateNotation） ─────────────

CHINESE = mapping.Notation(name="chinese", aliases={"右": ("R",), "上": ("U",), "右上": ("R", "U")})


def test_translate_standard_to_custom_and_back() -> None:
    """`R U F2` 轉成自訂代號是 `右上 F2`（最長匹配），轉回標準記號不變。"""
    custom = mapping.translate("R U F2", None, CHINESE)
    assert custom == "右上 F2"
    assert mapping.translate(custom, CHINESE, None) == "R U F2"


def test_translate_between_custom_notations() -> None:
    """兩種自訂記號之間也能互轉，展開後的標準序列不變。"""
    assert mapping.translate("Sx A", MINE, CHINESE) == "右上 R' U' 右"


def test_translate_rejects_conflicting_alias() -> None:
    """代號與標準記號同名、導致無法還原時要報錯，不能改變方塊狀態。"""
    tricky = mapping.Notation(name="tricky", aliases={"R": ("U",)})
    with pytest.raises(mapping.NotationConflictError):
        mapping.translate("R U", None, tricky)


def test_translate_unknown_token() -> None:
    """未定義的代號：指出是哪一個 token。"""
    with pytest.raises(UnknownTokenError) as e:
        mapping.translate("R Q", None, CHINESE)
    assert e.value.token == "Q"


def test_translate_keeps_rotations() -> None:
    """整顆轉動沒有對應代號時保留原樣。"""
    assert mapping.translate("x R U", None, CHINESE) == "x 右上"
