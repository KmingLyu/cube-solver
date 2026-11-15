"""M2：CubieCube、轉法、facelet、合法性、標準記號。"""

import random

import pytest

from cube_solver.core import coords
from cube_solver.core.cubie import CubieCube
from cube_solver.core.facelet import SOLVED_FACELETS, from_cubie, to_cubie
from cube_solver.core.moves import ALL_MOVES, Move, invert
from cube_solver.errors import (
    ColorCountError,
    FlipError,
    InvalidPieceError,
    ParityError,
    TwistError,
)
from cube_solver.notation import standard
from tests.conftest import random_moves


def test_scramble_then_inverse_is_solved(rng: random.Random) -> None:
    """驗收：任意打亂加上其反序會回到復原。"""
    for _ in range(50):
        moves = random_moves(rng, 30)
        cube = CubieCube().apply_moves(moves)
        assert not cube.is_solved()
        assert cube.apply_moves(invert(moves)).is_solved()


@pytest.mark.parametrize("move", [Move.U, Move.R, Move.F, Move.D, Move.L, Move.B])
def test_basic_move_four_times_is_identity(move: Move) -> None:
    """驗收：每個基本轉法套 4 次會回到原狀。"""
    cube = CubieCube()
    for _ in range(4):
        cube = cube.apply(move)
    assert cube.is_solved()


def test_known_sequence_order() -> None:
    """R U R' U' 做 6 次會復原（已知的週期）。"""
    seq = standard.parse("R U R' U'")
    cube = CubieCube()
    for _ in range(6):
        cube = cube.apply_moves(seq)
    assert cube.is_solved()


def test_facelet_roundtrip(rng: random.Random) -> None:
    """驗收：facelet 來回轉換一致。"""
    assert from_cubie(CubieCube()) == SOLVED_FACELETS
    for _ in range(50):
        cube = CubieCube().apply_moves(random_moves(rng, 25))
        text = from_cubie(cube)
        assert to_cubie(text) == cube
        assert from_cubie(to_cubie(text)) == text


def test_facelet_known_state() -> None:
    """套用 R 之後的 facelet 與實體方塊一致（F 面右欄變成 D 色）。"""
    text = from_cubie(CubieCube().apply(Move.R))
    assert text == "UUFUUFUUFRRRRRRRRRFFDFFDFFDDDBDDBDDBLLLLLLLLLUBBUBBUBB"


def test_facelet_accepts_any_colors() -> None:
    """可以用任意 6 個字元當顏色，依中心格判斷。"""
    colored = SOLVED_FACELETS.translate(str.maketrans("URFDLB", "WRGYOB"))
    assert to_cubie(colored).is_solved()


def _swap(text: str, i: int, j: int) -> str:
    chars = list(text)
    chars[i], chars[j] = chars[j], chars[i]
    return "".join(chars)


def test_invalid_color_count() -> None:
    with pytest.raises(ColorCountError):
        to_cubie("U" * 54)
    with pytest.raises(ColorCountError):
        to_cubie(SOLVED_FACELETS[:-1])


def test_invalid_twist() -> None:
    """單獨扭一個角（URF 的三張貼紙輪換）。"""
    text = list(SOLVED_FACELETS)
    text[8], text[9], text[20] = text[20], text[8], text[9]
    with pytest.raises(TwistError):
        to_cubie("".join(text))


def test_invalid_flip() -> None:
    """單獨翻一個邊（UF 的兩張貼紙對調）。"""
    with pytest.raises(FlipError):
        to_cubie(_swap(SOLVED_FACELETS, 7, 19))


def test_invalid_parity() -> None:
    """只交換兩個邊塊 UF 與 UR。"""
    text = _swap(_swap(SOLVED_FACELETS, 7, 5), 19, 10)
    with pytest.raises(ParityError):
        to_cubie(text)


def test_invalid_piece() -> None:
    """不存在的顏色組合（UF 邊變成 U-D）。"""
    text = list(SOLVED_FACELETS)
    text[19] = "D"
    text[28] = "F"  # 保持每色 9 個
    with pytest.raises(InvalidPieceError):
        to_cubie("".join(text))


def test_standard_notation_roundtrip() -> None:
    moves = standard.parse("R U' F2 D2' B L'")
    assert moves == [Move.R, Move.Ui, Move.F2, Move.D2, Move.B, Move.Li]
    assert standard.format(moves) == "R U' F2 D2 B L'"
    assert standard.format(list(ALL_MOVES)).split()[:3] == ["U", "U2", "U'"]


def test_coordinates_roundtrip(rng: random.Random) -> None:
    """座標函式與其反函式一致。"""
    for _ in range(30):
        cube = CubieCube().apply_moves(random_moves(rng, 20))
        c = CubieCube()
        coords.set_twist(c, coords.twist(cube))
        assert c.co == cube.co
        coords.set_flip(c, coords.flip(cube))
        assert c.eo == cube.eo
        coords.set_corner_perm(c, coords.corner_perm(cube))
        assert c.cp == cube.cp
        s = coords.slice_sorted(cube)
        c2 = CubieCube()
        coords.set_slice_sorted(c2, s)
        assert coords.slice_sorted(c2) == s
    assert coords.slice_sorted(CubieCube()) < 24  # 復原時中層邊塊在中層
    for r in range(coords.N_SLICE):
        assert coords.rank_combination(coords.unrank_combination(r, 4, 12)) == r
