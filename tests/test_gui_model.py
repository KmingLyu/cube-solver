"""desktop-ui：3D 顯示用的方塊模型（純 Python，不需要視窗）。"""

import random

import pytest

from cube_solver.core.cubie import CubieCube
from cube_solver.core.facelet import SOLVED_FACELETS, from_cubie
from cube_solver.gui.cube_model import TOKENS, CubeModel, inverse_token, turn_for
from tests.conftest import random_cube, random_moves


def test_solved_model_matches_core() -> None:
    assert CubeModel().facelets() == SOLVED_FACELETS
    assert CubeModel().is_solved()


def test_face_moves_match_core(rng: random.Random) -> None:
    """任意面轉序列後，貼紙顏色與核心的 CubieCube 一致（兩套模型交叉驗證）。"""
    for _ in range(30):
        moves = random_moves(rng, 25)
        model = CubeModel()
        model.apply_all([str(m) for m in moves])
        assert model.facelets() == from_cubie(CubieCube().apply_moves(moves))


@pytest.mark.parametrize("token", TOKENS)
def test_four_quarter_turns_restore(token: str) -> None:
    """每種轉動（含 x/y/z）轉 4 次回到原狀；逆轉動抵銷正轉動。"""
    model = CubeModel()
    model.apply_all([token] * 4)
    assert model.facelets() == SOLVED_FACELETS
    model.apply_all(["R", "U", token, inverse_token(token)])
    expected = CubeModel()
    expected.apply_all(["R", "U"])
    assert model.facelets() == expected.facelets()


@pytest.mark.parametrize(
    ("left", "right"),
    [
        # 先整顆轉再轉某面，等於先轉「轉動前在那個位置的面」再整顆轉
        ("x U", "F x"),
        ("y R", "B y"),
        ("z U", "L z"),
        ("x' F", "U x'"),
    ],
)
def test_rotations_equivalent_to_face_moves(left: str, right: str) -> None:
    a, b = CubeModel(), CubeModel()
    a.apply_all(left.split())
    b.apply_all(right.split())
    assert a.facelets() == b.facelets()


def test_rotation_keeps_solved() -> None:
    """整顆轉動不改變「已復原」。"""
    model = CubeModel()
    model.apply_all(["x", "y2", "z'"])
    assert model.is_solved()
    assert model.facelets() != SOLVED_FACELETS  # 但各面看到的顏色換了


def test_from_facelets(rng: random.Random) -> None:
    """由 facelet 字串建立的模型就是那個狀態。"""
    for _ in range(10):
        text = from_cubie(random_cube(rng))
        assert CubeModel(text).facelets() == text


def test_from_facelets_with_custom_colors() -> None:
    """facelet 可用任意 6 個字元；模型以中心判斷顏色屬於哪一面。"""
    text = SOLVED_FACELETS.translate(str.maketrans("URFDLB", "WRGYOB"))
    assert CubeModel(text).facelets() == SOLVED_FACELETS


def test_turn_for_layers() -> None:
    """動畫需要知道：繞哪個軸、哪幾層、轉幾個 90°（正值為逆時針）。"""
    r = turn_for("R")
    assert (r.axis, r.layers, r.quarters) == (0, frozenset({1}), -1)
    assert turn_for("L2").layers == frozenset({-1})
    assert turn_for("L2").quarters == 2
    assert turn_for("x").layers == frozenset({-1, 0, 1})
    assert turn_for("U'").quarters == 1


def test_cubies_for_view() -> None:
    """給繪圖用：26 顆小方塊，每顆列出外側貼紙的法向量與顏色。"""
    cubies = CubeModel().cubies()
    assert len(cubies) == 26
    assert sum(len(stickers) for stickers in cubies.values()) == 54
    assert cubies[(1, 1, 1)] == {(1, 0, 0): "R", (0, 1, 0): "U", (0, 0, 1): "F"}


# ── 含未填格子的預覽狀態（facelet-editor） ──────────────────────────


def test_partial_model_keeps_unfilled() -> None:
    """`partial` 可建立含 `.` 的狀態，facelets 原樣回傳；轉動時未填的格子跟著移動。"""
    text = "." * 4 + "U" + "." * 4 + "R" * 9 + "F" * 9 + "." * 27
    model = CubeModel.partial(text)
    assert model.facelets() == text
    model.apply("U")
    moved = model.facelets()
    assert moved.count(".") == text.count(".")
    assert moved != text
