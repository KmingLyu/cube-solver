"""M5：lbl、cfop、roux 三份 YAML preset；只靠 YAML 就能新增解法。"""

import random
from pathlib import Path

import pytest

from cube_solver import api
from cube_solver.core.cubie import CubieCube
from cube_solver.engine import stage as stage_module
from cube_solver.engine.mask import is_complete, mask_met
from cube_solver.engine.stage import list_method_ids, load_method
from cube_solver.notation import frame, standard
from tests.conftest import random_cube

SCRAMBLES_PER_METHOD = 100


def test_builtin_presets() -> None:
    assert set(list_method_ids()) == {"lbl", "cfop", "roux", "optimal"}
    cfop = load_method("cfop")
    assert [s.name for s in cfop.stages] == ["Cross", "F2L", "OLL", "PLL"]
    # （sticker-mask-targets 改寫）各段不累積：F2L 的遮罩自己包含十字（原本斷言 F2L 只有 8 顆塊）
    cross, f2l = cfop.stages[0].target, cfop.stages[1].target
    assert set(cross.items) <= set(f2l.items)
    assert len(f2l.items) == 12  # 十字 4 邊 + 四組角邊
    assert cfop.stages[3].solve_all and is_complete(cfop.stages[3].target.mask)


def _check_method(method_id: str, cube: CubieCube) -> None:
    """解開，且每段結束時該段的遮罩成立（sticker-mask-targets：各段不累積，改用 mask_met）。

    解法可能以整顆轉動開頭（`hold`，例如白色朝下的 z2），所以用 frame 把各段 token
    換算回以中心塊為準的面轉；遮罩是拿法下的樣子，檢查時把狀態換成拿法下看到的樣子。
    """
    sol = api.solve(cube, method_id)
    assert sol.complete
    m = api.load_method(method_id)
    assert [s.name for s in sol.stages] == [s.name for s in m.stages]
    tokens: list[str] = []
    applied = 0
    for stage, result in zip(m.stages, sol.stages, strict=True):
        stage_tokens = standard.tokenize(result.moves_standard)
        tokens += stage_tokens
        moves, _ = frame.strip_rotations(tokens)
        cube = cube.apply_moves(moves[applied:])
        applied = len(moves)
        assert result.length == sum(1 for t in stage_tokens if not standard.is_rotation(t))
        view = api.to_hold_view(cube, api.hold_frame(m)) if m.hold else cube
        assert mask_met(view, stage.target.mask), f"{stage.name} 後目標不成立"
    assert cube.is_solved()
    assert sol.total_length == sum(s.length for s in sol.stages)


@pytest.mark.parametrize("method_id", ["lbl", "cfop", "roux"])
def test_white_bottom(method_id: str) -> None:
    """分階段解法以白色為底：先 z2（白色轉到下面、綠色仍在前），第一段完成白色那層的塊。"""
    from cube_solver.engine.coord_builder import SOLVE, target_met

    sol = api.solve("R U F' D2 L B' R2 U'", method_id)
    first = standard.tokenize(sol.stages[0].moves_standard)
    assert first[0] == "z2"
    assert sol.rotations >= 1
    moves, _ = frame.strip_rotations(first)
    cube = CubieCube().apply_moves(standard.parse("R U F' D2 L B' R2 U'")).apply_moves(moves)
    # 白色中心是核心的 U 面：第一段之後，白色那面的塊（核心 U 層）該歸位的已歸位
    white_edges = [("e", p, SOLVE) for p in (0, 1, 2, 3)]  # UR UF UL UB
    if method_id == "roux":
        # First Block 是拿法下的 DL FL BL DLF DBL；z2 後的 D/L 是核心的 U/R
        white_block = [("e", p, SOLVE) for p in (0, 8, 11)] + [("c", p, SOLVE) for p in (0, 3)]
        assert target_met(cube, white_block)
    else:
        assert target_met(cube, white_edges)


def test_method_menu_order() -> None:
    """下拉選單順序：最佳解、LBL、CFOP、Roux。"""
    assert [m["id"] for m in api.method_infos()] == ["optimal", "lbl", "cfop", "roux"]


def test_hold_must_keep_orientation_axes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """hold 只能是不改變 U/D 與 F/B 軸的轉法（x2、y2、z2），否則「方向」目標的意義會變。"""
    from cube_solver.errors import MethodError

    (tmp_path / "bad.yaml").write_text(
        f'name: bad\nhold: x\nstages:\n  - name: a\n    target: "{"?" * 54}"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(stage_module, "PRESET_DIR", tmp_path)
    with pytest.raises(MethodError):
        api.load_method("bad")


@pytest.mark.slow
@pytest.mark.parametrize("method_id", ["lbl", "cfop", "roux"])
def test_random_scrambles_all_solved(method_id: str) -> None:
    """驗收：100 個隨機打亂全部解開，每段結束時該段與前段目標成立。"""
    rng = random.Random(f"method-{method_id}")
    for _ in range(SCRAMBLES_PER_METHOD):
        _check_method(method_id, random_cube(rng))


def test_new_method_needs_only_yaml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """只新增 YAML、不改程式：自訂一份「十字 → 角塊 → 其餘」的解法也能直接用。"""
    for p in stage_module.PRESET_DIR.glob("*.yaml"):
        (tmp_path / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    # （sticker-mask-targets 改寫：solve 改成 target 遮罩；不累積，所以第 2 段包含十字）
    (tmp_path / "custom.yaml").write_text(
        """
name: 自訂
stages:
  - name: 十字
    target: |2
          ???
          ???
          ???
      ??? ??? ??? ???
      ??? ??? ??? ???
      ?L? ?F? ?R? ?B?
          ?D?
          DDD
          ?D?
  - name: 底角
    target: |2
          ???
          ???
          ???
      ??? ??? ??? ???
      ??? ??? ??? ???
      LLL FFF RRR BBB
          DDD
          DDD
          DDD
  - name: 其餘
    target_moves: ""
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(stage_module, "PRESET_DIR", tmp_path)
    api.ensure_tables()  # 新解法用到的小表（啟動時建立）
    _check_method("custom", random_cube(random.Random(7)))


@pytest.mark.parametrize("token", ["x2", "y2", "z2"])
def test_hold_view_matches_relabelled_moves(token: str) -> None:
    """拿法下看到的狀態：做拿法下的面轉 M，等於在原狀態做核心的對應面轉。"""
    from cube_solver.core.moves import ALL_MOVES, Move

    f = frame.rotate(frame.IDENTITY, token)
    for m in ALL_MOVES:
        held = Move.from_face_power(f[m.face], m.power)
        assert api.to_hold_view(CubieCube().apply(m), f) == CubieCube().apply(held)


SCRAMBLES_WITHOUT_HOLD = 20


def _check_method_without_hold(method_id: str, cube: CubieCube) -> None:
    """不套用 hold：解法不含整顆轉動，各段遮罩直接以目前的拿法檢查（不累積，改用 mask_met）。"""
    sol = api.solve(cube, method_id, use_hold=False)
    assert sol.complete
    assert sol.rotations == 0
    m = api.load_method(method_id)
    for stage, result in zip(m.stages, sol.stages, strict=True):
        cube = cube.apply_moves(standard.parse(result.moves_standard))
        assert mask_met(cube, stage.target.mask), f"{stage.name} 後目標不成立"
    assert cube.is_solved()


@pytest.mark.slow
@pytest.mark.parametrize("method_id", ["lbl", "cfop", "roux"])
def test_random_scrambles_without_hold(method_id: str) -> None:
    """自訂顏色配置時不套用 hold：20 個隨機打亂全部解開，每段結束時目標在目前的拿法下成立。"""
    rng = random.Random(f"no-hold-{method_id}")
    for _ in range(SCRAMBLES_WITHOUT_HOLD):
        _check_method_without_hold(method_id, random_cube(rng))


@pytest.mark.parametrize("method_id", ["lbl", "cfop", "roux"])
def test_each_stage_keeps_previous(method_id: str) -> None:
    """不累積後，每段遮罩都要包含前面的成果：符合某段遮罩的狀態一定也符合前一段的遮罩。

    遮罩是各位置要求的「且」，所以逐位置檢查「後一段允許的集合 ⊆ 前一段允許的集合」就是精確的蘊含。
    """
    from cube_solver.engine.mask import slot_rules

    m = load_method(method_id)
    for before, after in zip(m.stages, m.stages[1:], strict=False):
        a, b = slot_rules(before.target.mask), slot_rules(after.target.mask)
        for old, new in zip(a.corners + a.edges, b.corners + b.edges, strict=True):
            assert old == 0 or (new != 0 and new & ~old == 0), (
                f"{after.name} 沒有保留 {before.name}"
            )
