"""M4：自訂代號、限定轉法、可解性、整顆轉動。"""

import random
import time
from pathlib import Path

import pytest

from cube_solver import api
from cube_solver.core.cubie import CubieCube
from cube_solver.core.moves import Move
from cube_solver.errors import (
    GroupSyntaxError,
    MoveSetError,
    UnknownTokenError,
    UnsupportedMoveError,
)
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


# ── move-grouping：括號群組與次方 ──────────────────────────────────


def _expand(text: str, notes: mapping.Notation | None = None) -> str:
    return " ".join(mapping.expand_text(text, notes))


@pytest.mark.parametrize(
    ("token", "inverse"),
    [("R", "R'"), ("R'", "R"), ("R2", "R2"), ("R2'", "R2"), ("x", "x'"), ("y2", "y2"), ("z'", "z")],
)
def test_invert_token(token: str, inverse: str) -> None:
    assert standard.invert_token(token) == inverse


def test_invert_token_unsupported() -> None:
    with pytest.raises(UnsupportedMoveError):
        standard.invert_token("M")


@pytest.mark.parametrize(
    ("text", "expanded"),
    [
        ("(R U)2", "R U R U"),  # 正次方重複
        ("(R U) F", "R U F"),  # 沒寫次方
        ("((R U)2 F)2", "R U R U F R U R U F"),  # 巢狀
        ("R(U)2", "R U U"),  # 括號是 token 分界
        ("(R)4", "R R R R"),  # 不依狀態化簡
        ("(R U)-1", "U' R'"),
        ("(R U)-2", "U' R' U' R'"),
        ("(R2 U x)-1", "x' U' R2"),
        ("(R U R' U')-1", "U R U' R'"),
        ("(R U)'", "R' U'"),
        ("(R U)2'", "R' U' R' U'"),
        ("(R U R' U')'", "R' U' R U"),
        ("(R2' U' x y2 z')'", "R2 U x' y2 z"),
        ("((R U)')'", "R U"),
        ("((R U)')-1", "U R"),
        ("((R U)-1)'", "U R"),
        ("((R U)-1)-1", "R U"),
        ("", ""),
    ],
)
def test_group_expansion(text: str, expanded: str) -> None:
    assert _expand(text) == expanded


def test_group_with_custom_aliases() -> None:
    """群組內可用自訂代號與整顆轉動；自訂代號先展開再取逆。"""
    mine = mapping.load("mine")
    assert _expand("(Sx y)2", mine) == "R U R' U' y R U R' U' y"
    assert _expand("(Sx)-1", mine) == "U R U' R'"


@pytest.mark.parametrize(
    ("text", "token"),
    [
        ("(R U", "("),
        ("R U)", ")"),
        ("()2", "()"),
        ("(R U)-1'", "-1'"),
        ("(R U)0'", "0'"),
        ("(R U)100'", "100'"),
        ("((R U)99)99'", "99'"),
        ("(R U)0", "0"),
        ("(R U)100", "100"),
        ("(R U)-100", "-100"),
        ("(R U)2F", "2F"),
        ("(R U)''", "''"),
    ],
)
def test_group_syntax_errors(text: str, token: str) -> None:
    with pytest.raises(GroupSyntaxError) as e:
        mapping.expand_text(text, None)
    assert e.value.token == token


def test_group_too_long_fails_fast() -> None:
    """展開超過 10,000 步：在產生串列前就報錯。"""
    start = time.perf_counter()
    with pytest.raises(GroupSyntaxError) as e:
        mapping.expand_text("((R U)99)99", None)
    assert e.value.token == "99"
    assert time.perf_counter() - start < 1.0


def test_detached_power_is_unknown_token() -> None:
    """`(R U) 2`：次方與括號隔了空白，`2` 是未定義的代號。"""
    with pytest.raises(UnknownTokenError) as e:
        mapping.expand_text("(R U) 2", None)
    assert e.value.token == "2"


def test_alias_definition_may_use_groups(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    (tmp_path / "grp.yaml").write_text(
        "name: grp\naliases:\n  Sx2: \"(R U R' U')2\"\n", encoding="utf-8"
    )
    monkeypatch.setattr(mapping, "PRESET_DIR", tmp_path)
    notes = mapping.load("grp")
    assert _expand("Sx2", notes) == "R U R' U' R U R' U'"


def _random_sequence(rng: random.Random) -> str:
    """隨機面轉中插入整顆轉動，回傳以空白分隔的文字。"""
    tokens = [str(m) for m in random_moves(rng, rng.randint(1, 12))]
    for _ in range(rng.randint(0, 3)):
        tokens.insert(rng.randint(0, len(tokens)), rng.choice(frame.ROTATION_TOKENS))
    return " ".join(tokens)


def _state(text: str) -> CubieCube:
    moves, _ = frame.strip_rotations(mapping.expand_text(text, None))
    return CubieCube().apply_moves(moves)


def test_group_inverse_cancels(rng: random.Random) -> None:
    """A·A⁻¹ = I：序列接著它的逆序列，方塊回到復原狀態（視角也回到原位）。"""
    solved = _state("")
    for _ in range(50):
        a = _random_sequence(rng)
        assert _state(f"{a} ({a})-1") == solved
        _, final = frame.strip_rotations(mapping.expand_text(f"{a} ({a})-1", None))
        assert final == frame.IDENTITY


def test_group_inverse_of_product(rng: random.Random) -> None:
    """(AB)⁻¹ = B⁻¹A⁻¹。"""
    for _ in range(50):
        a, b = _random_sequence(rng), _random_sequence(rng)
        assert _state(f"({a} {b})-1") == _state(f"({b})-1 ({a})-1")


def test_group_inverse_of_power(rng: random.Random) -> None:
    """(Aⁿ)⁻¹ = (A⁻¹)ⁿ = A⁻ⁿ（展開後的標準序列相同）。"""
    for _ in range(50):
        a, n = _random_sequence(rng), rng.randint(1, 5)
        expected = mapping.expand_text(f"({a})-{n}", None)
        assert mapping.expand_text(f"(({a}){n})-1", None) == expected
        assert mapping.expand_text(f"(({a})-1){n}", None) == expected


def test_solve_with_group_scramble() -> None:
    """打亂可用群組：起點是展開後的序列，套用解法後十字完成。"""
    sol = api.solve("(R U)2 (F)'", "cross")
    assert sol.scramble_standard == "R U R U F'"
    cube = CubieCube().apply_moves(standard.parse("R U R U F' " + sol.stages[0].moves_standard))
    assert all(cube.ep[p] == p and cube.eo[p] == 0 for p in (4, 5, 6, 7))


def test_translate_keeps_groups() -> None:
    custom = mapping.translate("(R U)2 F2 (R)'", None, CHINESE)
    assert custom == "(右上)2 F2 (右)'"
    assert mapping.translate(custom, CHINESE, None) == "(R U)2 F2 (R)'"


def test_translate_direction_inversion() -> None:
    custom = mapping.translate("(R U)2'", None, CHINESE)
    assert custom == "(右上)2'"
    assert _expand(custom, CHINESE) == "R' U' R' U'"
    assert mapping.translate(custom, CHINESE, None) == "(R U)2'"


def test_direction_inversion_in_yaml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "directions.yaml").write_text(
        'name: directions\naliases:\n  A: "(R U)\'"\n  B: "(R U)-1"\n', encoding="utf-8"
    )
    monkeypatch.setattr(mapping, "PRESET_DIR", tmp_path)
    assert _expand("A B", mapping.load("directions")) == "R' U' U' R'"
