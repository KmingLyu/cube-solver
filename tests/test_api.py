"""solve-api：介面用的查詢函式與隨機狀態打亂。

`/meta` 相關的驗收原本在 test_server.py（HTTP API 已移除），改成直接測 `api` 的函式。
"""

import inspect
import random
from pathlib import Path

import pytest

from cube_solver import api
from cube_solver.core.cubie import CubieCube
from cube_solver.notation import standard

# ── 隨機狀態打亂 ────────────────────────────────────────────────


def test_random_scramble_is_reproducible() -> None:
    """同一個種子得到同一組打亂，方便測試與重現問題。"""
    a = api.random_scramble(random.Random(7))
    b = api.random_scramble(random.Random(7))
    assert a == b


def test_random_scramble_reaches_sampled_state() -> None:
    """打亂套用到復原狀態後，就是當初抽樣出來的那個合法狀態。"""
    rng = random.Random(11)
    expected = api.random_state(random.Random(11))
    scramble = api.random_scramble(rng)
    cube = CubieCube().apply_moves(standard.parse(scramble))
    cube.validate()
    assert not cube.is_solved()
    actual = (cube.cp, cube.co, cube.ep, cube.eo)
    assert actual == (expected.cp, expected.co, expected.ep, expected.eo)


@pytest.mark.parametrize("seed", range(5))
def test_random_scramble_length_and_no_repeated_face(seed: int) -> None:
    """Kociemba 的解 ≤ 24 步；打亂中不會連續轉同一面。"""
    moves = standard.parse(api.random_scramble(random.Random(seed)))
    assert 0 < len(moves) <= 24
    assert all(a.face != b.face for a, b in zip(moves, moves[1:], strict=False))


def test_random_state_is_valid_and_varied() -> None:
    """抽樣的狀態都合法，而且不會每次都一樣。"""
    rng = random.Random(3)
    states = [api.random_state(rng) for _ in range(20)]
    for c in states:
        c.validate()
    assert len({(tuple(c.cp), tuple(c.ep)) for c in states}) == 20


# ── 介面用的查詢（原 GET /meta） ─────────────────────────────────


def test_method_infos() -> None:
    """解法清單含 id、名稱與各段名稱，依 display_order 排序（原 test_meta）。"""
    lbl_stages = [
        "底層十字",
        "底層角塊",
        "中層邊塊",
        "頂層十字",
        "頂層角塊方向",
        "頂層角塊位置",
        "頂層邊塊位置",
    ]
    infos = api.method_infos()
    assert {"id": "lbl", "name": "LBL", "stages": lbl_stages} in infos
    assert [i["id"] for i in infos] == ["optimal", "lbl", "cfop", "roux"]


def test_notation_names_and_tables_ready() -> None:
    """記號清單以 standard 開頭；測試前已建表（原 test_meta）。"""
    assert api.notation_names()[0] == "standard"
    assert api.tables_ready() is True


def test_move_names() -> None:
    """18 種標準面轉，前三個是 U U2 U'（原 test_meta 的 moves 欄位）。"""
    assert len(api.MOVE_NAMES) == 18
    assert api.MOVE_NAMES[:3] == ["U", "U2", "U'"]


def test_optimal_method_ids() -> None:
    """可證明最短的解法只有 optimal（原 test_meta_optimal_methods）。"""
    assert api.optimal_method_ids() == ["optimal"]


def test_default_timeout_is_generous() -> None:
    """時限不在介面上設定，solve() 預設 60 秒。

    原 test_timeout_not_in_ui_and_default_is_generous。
    """
    assert inspect.signature(api.solve).parameters["timeout_s"].default == 60


def test_notation_aliases() -> None:
    """可用代號對照：standard 為空、排除不支援的 Mx（原 test_meta_notation_aliases）。"""
    aliases = api.notation_aliases()
    assert aliases["standard"] == {}
    assert aliases["mine"]["Sx"] == ("R", "U", "R'", "U'")
    assert "Mx" not in aliases["mine"]


def test_notation_aliases_reload(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """修改 YAML 後再查詢就是新內容，不需要重啟（原 test_meta_reloads_notation_aliases）。"""
    from cube_solver.notation import mapping

    preset = tmp_path / "chinese.yaml"
    preset.write_text('name: chinese\naliases:\n  右上: "R U"\n', encoding="utf-8")
    monkeypatch.setattr(mapping, "PRESET_DIR", tmp_path)
    assert api.notation_aliases()["chinese"] == {"右上": ("R", "U")}
    preset.write_text('name: chinese\naliases:\n  右: "R"\n', encoding="utf-8")
    assert api.notation_aliases()["chinese"] == {"右": ("R",)}


# ── 不套用 hold（自訂顏色配置：以使用者的拿法求解） ──────────────


def test_use_hold_false_cfop() -> None:
    """不套用 hold：CFOP 不以 z2 開頭，十字做在目前的 D 面，整個解法能復原。"""
    scramble = "R U F' D2 L B'"
    sol = api.solve(scramble, "cfop", use_hold=False)
    assert not sol.stages[0].moves_standard.startswith("z2")
    cross = api.parse_state(f"{scramble} {sol.stages[0].moves_standard}").cube
    d_edges = [4, 5, 6, 7]  # DR DF DL DB
    assert all(cross.ep[i] == i and cross.eo[i] == 0 for i in d_edges)
    moves = " ".join(s.moves_standard for s in sol.stages)
    assert api.parse_state(f"{scramble} {moves}").cube.is_solved()


def test_use_hold_true_is_default() -> None:
    """預設照常套用 hold：CFOP 以 z2 開頭。"""
    sol = api.solve("R U F' D2 L B'", "cfop")
    assert sol.stages[0].moves_standard.startswith("z2")


def test_use_hold_no_effect_without_hold() -> None:
    """沒有 hold 的解法（optimal）不受 use_hold 影響。"""
    scramble = "R U F' D2 L B' R2 U'"
    a = api.solve(scramble, "optimal", strategy="kociemba", use_hold=True)
    b = api.solve(scramble, "optimal", strategy="kociemba", use_hold=False)
    assert [s.moves_standard for s in a.stages] == [s.moves_standard for s in b.stages]


def test_method_has_hold() -> None:
    assert api.method_has_hold("cfop") is True
    assert api.method_has_hold("optimal") is False
