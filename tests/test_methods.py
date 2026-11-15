"""M5：lbl、cfop、roux 三份 YAML preset；只靠 YAML 就能新增解法。"""

import random
from pathlib import Path

import pytest

from cube_solver import api
from cube_solver.core.cubie import CubieCube
from cube_solver.engine import stage as stage_module
from cube_solver.engine.runner import merge_items
from cube_solver.engine.stage import list_method_ids, load_method
from cube_solver.notation import standard
from tests.conftest import random_cube

SCRAMBLES_PER_METHOD = 100


def test_builtin_presets() -> None:
    assert {"lbl", "cfop", "roux", "optimal"} <= set(list_method_ids())
    cfop = load_method("cfop")
    assert [s.name for s in cfop.stages] == ["Cross", "F2L", "OLL", "PLL"]
    assert cfop.stages[1].order_any
    assert cfop.stages[3].solve_all


def _check_method(method_id: str, cube: CubieCube) -> None:
    """解開，且每段結束時「該段與前面各段」的目標都成立。"""
    from cube_solver.engine.coord_builder import target_met

    sol = api.solve(cube, method_id)
    assert sol.complete
    m = load_method(method_id)
    assert [s.name for s in sol.stages] == [s.name for s in m.stages]
    done: list = []
    for stage, result in zip(m.stages, sol.stages, strict=True):
        cube = cube.apply_moves(standard.parse(result.moves_standard))
        assert result.length == len(result.moves_standard.split())
        done += list(stage.targets)
        assert target_met(cube, merge_items(list(reversed(done)))), f"{stage.name} 後目標不成立"
    assert cube.is_solved()
    assert sol.total_length == sum(s.length for s in sol.stages)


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
    (tmp_path / "custom.yaml").write_text(
        """
name: 自訂
stages:
  - name: 十字
    solve: [DF, DR, DB, DL]
  - name: 底角
    groups: [[DFR], [DRB], [DBL], [DLF]]
    order: any
  - name: 其餘
    solve: all
""",
        encoding="utf-8",
    )
    monkeypatch.setattr(stage_module, "PRESET_DIR", tmp_path)
    api.ensure_tables()  # 新解法用到的小表（啟動時建立）
    _check_method("custom", random_cube(random.Random(7)))
