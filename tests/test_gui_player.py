"""desktop-ui：播放邏輯（純 Python，不需要視窗）。"""

import pytest

from cube_solver import api
from cube_solver.core.facelet import from_cubie
from cube_solver.gui.cube_model import CubeModel
from cube_solver.gui.player import MAX_SPEED, MIN_SPEED, Player
from tests.conftest import random_cube

SCRAMBLE = "R U F' D2 L B'"


@pytest.fixture(scope="module")
def cfop_player() -> Player:
    """用真正的 CFOP 解法建立 player（白色朝下：解法以 z2 開頭）。"""
    sol = api.solve(SCRAMBLE, "cfop")
    return Player.from_solution(sol)


def _bottom_cross_solved(model: CubeModel) -> bool:
    """底層 4 個邊塊：底面貼紙與底面中心同色，側面貼紙與該側中心同色。"""
    cubies = model.cubies()
    centers = {normal: color for pos, st in cubies.items() for normal, color in st.items()
               if sum(map(abs, pos)) == 1}  # fmt: skip
    for pos in [(1, -1, 0), (-1, -1, 0), (0, -1, 1), (0, -1, -1)]:
        for normal, color in cubies[pos].items():
            if centers[normal] != color:
                return False
    return True


def test_starts_at_scramble(cfop_player: Player) -> None:
    """播放起點是打亂後的狀態。"""
    cfop_player.to_start()
    expected = CubeModel()
    expected.apply_all(SCRAMBLE.split())
    assert cfop_player.model.facelets() == expected.facelets()
    assert cfop_player.index == 0


def test_play_to_end_solves(cfop_player: Player) -> None:
    """一步一步播到最後，方塊復原。"""
    cfop_player.to_start()
    while cfop_player.step_forward() is not None:
        pass
    assert cfop_player.at_end
    assert cfop_player.model.is_solved()


def test_forward_then_back_restores(cfop_player: Player) -> None:
    """下一步再上一步，回到原本的狀態；回傳值是要做動畫的轉動。"""
    cfop_player.to_start()
    before = cfop_player.model.facelets()
    token = cfop_player.step_forward()
    assert token == cfop_player.tokens[0]
    back = cfop_player.step_back()
    assert back is not None
    assert cfop_player.model.facelets() == before
    assert cfop_player.index == 0
    assert cfop_player.step_back() is None  # 已在開頭


def test_jump_to_stage(cfop_player: Player) -> None:
    """跳到 F2L 開頭時十字已完成；跳到結尾為復原。"""
    names = [name for name, _ in cfop_player.stages]
    assert names == ["Cross", "F2L", "OLL", "PLL"]
    cfop_player.jump_to_stage(1)
    assert cfop_player.index == cfop_player.stage_starts[1]
    assert _bottom_cross_solved(cfop_player.model)
    cfop_player.to_end()
    assert cfop_player.model.is_solved()


def test_current_stage() -> None:
    """目前在哪一段（時間軸要標示）：下一步屬於的段；空的段不會是目前段；結尾算最後一段。"""
    player = Player(
        start=CubeModel(), stages=[("A", ["R", "U"]), ("B", []), ("C", ["F"]), ("D", [])]
    )
    assert player.current_stage() == 0
    player.step_forward()
    assert player.current_stage() == 0
    player.step_forward()
    assert player.current_stage() == 2  # B 是空的，下一步 F 屬於 C
    player.to_end()
    assert player.current_stage() == 2


def test_stage_starts_follow_token_counts() -> None:
    """各段起點依各段的 token 數（含整顆轉動）累加；空的段起點與下一段相同。"""
    player = Player(start=CubeModel(), stages=[("A", ["z2", "R"]), ("B", []), ("C", ["U", "F"])])
    assert player.stage_starts == [0, 2, 2]
    assert player.tokens == ["z2", "R", "U", "F"]


def test_facelet_start() -> None:
    """facelet 輸入：起點就是該狀態。"""
    import random

    text = from_cubie(random_cube(random.Random(5)))
    sol = api.solve(text, "optimal", strategy="kociemba")
    player = Player.from_solution(sol, facelets=text)
    assert player.model.facelets() == text
    player.to_end()
    assert player.model.is_solved()


def test_speed_is_clamped() -> None:
    """速度限制在 0.25×～4×；速度越快，每步動畫越短。"""
    player = Player(start=CubeModel(), stages=[])
    player.speed = 10
    assert player.speed == MAX_SPEED == 4
    player.speed = 0.1
    assert player.speed == MIN_SPEED == 0.25
    player.speed = 1
    slow = player.move_duration()
    player.speed = 2
    assert player.move_duration() == pytest.approx(slow / 2)


def test_play_and_pause() -> None:
    """播放到結尾會自動停下。"""
    player = Player(start=CubeModel(), stages=[("A", ["R", "U"])])
    player.play()
    assert player.playing
    assert player.step_forward() == "R"
    assert player.step_forward() == "U"
    assert player.step_forward() is None
    assert not player.playing
    player.play()  # 已在結尾：從頭開始播
    assert player.index == 0
    assert player.playing
    player.pause()
    assert not player.playing


# ── 跳到任一步（ui-redesign：點選解法面板的步驟） ──────────────────


def test_seek_to_step(cfop_player: Player) -> None:
    """seek(4)：前 4 步已執行、暫停。"""
    cfop_player.to_start()
    expected = cfop_player.model.copy()
    expected.apply_all(cfop_player.tokens[:4])
    cfop_player.play()
    cfop_player.seek(4)
    assert cfop_player.index == 4
    assert cfop_player.model.facelets() == expected.facelets()
    assert not cfop_player.playing


def test_seek_clamps(cfop_player: Player) -> None:
    """超出範圍時夾在開頭與結尾之間。"""
    cfop_player.seek(-3)
    assert cfop_player.index == 0
    cfop_player.seek(10_000)
    assert cfop_player.at_end
    assert cfop_player.model.is_solved()
