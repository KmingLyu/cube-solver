"""desktop-ui：主視窗的互動（pytest-qt，offscreen，不需要 OpenGL）。

求解與錯誤相關的驗收原本在 test_server.py（`/solve`），HTTP API 移除後改在這裡測介面。
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractButton, QWidget
from pytestqt.qtbot import QtBot

from cube_solver import api
from cube_solver.colors import scheme
from cube_solver.gui.cube_model import CubeModel
from cube_solver.gui.main_window import MainWindow
from cube_solver.gui.settings import UiSettings
from cube_solver.notation import mapping

SOLVE_TIMEOUT_MS = 60_000


class FakeView(QWidget):
    """不用 OpenGL 的 3D view：記錄收到的狀態與動畫，動畫立刻結束。"""

    def __init__(self) -> None:
        super().__init__()
        self.model = CubeModel()
        self.animated: list[str] = []
        self.color_schemes: list[str] = []
        self.camera_resets = 0

    def set_model(self, model: CubeModel) -> None:
        self.model = model.copy()

    def animate(
        self, token: str, duration: float, after: CubeModel, done: Callable[[], None]
    ) -> None:
        self.animated.append(token)
        self.model = after.copy()
        done()

    def is_animating(self) -> bool:
        return False

    def set_colors(self, color_scheme: scheme.ColorScheme) -> None:
        self.color_schemes.append(color_scheme.id)

    def reset_camera(self) -> None:
        self.camera_resets += 1


@pytest.fixture
def settings(tmp_path: Path) -> UiSettings:
    return UiSettings(tmp_path / "settings.ini")


@pytest.fixture
def make_window(qtbot: QtBot, settings: UiSettings) -> Callable[..., MainWindow]:
    def make(tables_ready: bool = True, ui_settings: UiSettings | None = None) -> MainWindow:
        window = MainWindow(FakeView(), ui_settings or settings, tables_ready=tables_ready)
        qtbot.addWidget(window)
        return window

    return make


@pytest.fixture
def chinese_notation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """掛上測試用的代號表 chinese（右、上、右上），內建的 mine 照常可用。"""
    preset_dir = tmp_path / "notation"
    preset_dir.mkdir()
    for src in mapping.PRESET_DIR.glob("*.yaml"):
        (preset_dir / src.name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    (preset_dir / "chinese.yaml").write_text(
        'name: chinese\naliases:\n  右: "R"\n  上: "U"\n  右上: "R U"\n', encoding="utf-8"
    )
    monkeypatch.setattr(mapping, "PRESET_DIR", preset_dir)
    return "chinese"


def _select(combo, value: str) -> None:  # noqa: ANN001
    combo.setCurrentIndex(combo.findData(value))


def _solve(qtbot: QtBot, window: MainWindow, scramble: str, method: str, **kw: str) -> None:
    window.input_tabs.setCurrentIndex(0)
    window.scramble_edit.setPlainText(scramble)
    _select(window.method_combo, method)
    if "strategy" in kw:
        _select(window.strategy_combo, kw["strategy"])
    qtbot.mouseClick(window.solve_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.is_solving(), timeout=SOLVE_TIMEOUT_MS)


# ── 版面與狀態 ────────────────────────────────────────────────────


def test_window_contains_3d_view(make_window: Callable[..., MainWindow]) -> None:
    """主視窗放了 3D view（取代網頁的 twisty-player）。"""
    window = make_window()
    assert isinstance(window.view, FakeView)
    assert window.view.parent() is not None


def test_method_menu_order(make_window: Callable[..., MainWindow]) -> None:
    """解法選單依序為最佳解、LBL、CFOP、Roux。"""
    window = make_window()
    ids = [window.method_combo.itemData(i) for i in range(window.method_combo.count())]
    assert ids[:4] == ["optimal", "lbl", "cfop", "roux"]


def test_no_timeout_control(make_window: Callable[..., MainWindow]) -> None:
    """時限不在介面上設定（預設 60 秒，見 test_api）。"""
    window = make_window()
    labels = [w.text() for w in window.findChildren(QAbstractButton)]
    assert not any("時限" in t or "timeout" in t.lower() for t in labels)
    assert not hasattr(window, "timeout_edit")


def test_solve_disabled_until_tables_ready(make_window: Callable[..., MainWindow]) -> None:
    window = make_window(tables_ready=False)
    assert not window.solve_button.isEnabled()
    assert "尚未就緒" in window.message_label.text()
    window.set_tables_ready(True)
    assert window.solve_button.isEnabled()


def test_input_tabs(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    assert window.input_mode() == "scramble"
    window.input_tabs.setCurrentIndex(1)
    assert window.input_mode() == "facelets"


def test_allowed_moves(make_window: Callable[..., MainWindow]) -> None:
    """全部勾選代表不限定；只勾 R、U 為 <U,R>（依 URFDLB 順序）；有輸入文字時文字優先。"""
    window = make_window()
    assert window.allowed_moves() is None
    for face, check in window.face_checks.items():
        check.setChecked(face in "RU")
    assert window.allowed_moves() == "<U,R>"
    window.allowed_edit.setText("R U2 F")
    assert window.allowed_moves() == "R U2 F"


# ── 背景求解與錯誤（原 test_server.py 的 /solve 測試） ─────────────────


@pytest.mark.usefixtures("cross_preset")
def test_solve_cross(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """以 cross 解法求解：顯示 Cross 段且 ≤ 8 步；播放器起點為打亂。"""
    window = make_window()
    window.input_tabs.setCurrentIndex(0)
    window.scramble_edit.setPlainText("R U F D2 L B2")
    _select(window.method_combo, "cross")
    qtbot.mouseClick(window.solve_button, Qt.MouseButton.LeftButton)
    assert not window.solve_button.isEnabled()  # 求解中停用
    qtbot.waitUntil(lambda: not window.is_solving(), timeout=SOLVE_TIMEOUT_MS)
    assert window.solve_button.isEnabled()
    assert not window.message_is_error
    sol = window.solution
    assert sol is not None
    assert sol.stages[0].name == "Cross"
    assert sol.total_length == sol.stages[0].length <= 8
    assert window.stage_texts()[0][0].startswith("Cross")
    start = CubeModel()
    start.apply_all(["R", "U", "F", "D2", "L", "B2"])
    assert window.view.model.facelets() == start.facelets()


@pytest.mark.usefixtures("cross_preset")
def test_unknown_token_error(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """未定義的代號：顯示錯誤並指出 token，不顯示解法。"""
    window = make_window()
    _solve(qtbot, window, "R Q", "cross")
    assert window.message_is_error
    assert "Q" in window.message_label.text()
    assert window.solution is None
    assert window.stage_texts() == []


@pytest.mark.usefixtures("cross_preset")
def test_invalid_facelets_error(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """不合法的 facelet：顯示說明原因的錯誤。"""
    window = make_window()
    window.input_tabs.setCurrentIndex(1)
    window.facelet_edit.setPlainText("U" * 54)
    _select(window.method_combo, "cross")
    qtbot.mouseClick(window.solve_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.is_solving(), timeout=SOLVE_TIMEOUT_MS)
    assert window.message_is_error
    assert "中心" in window.message_label.text()


def test_facelet_input_starts_from_state(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """facelet 輸入：播放起點就是該狀態，播完復原。"""
    import random

    from cube_solver.core.facelet import from_cubie
    from tests.conftest import random_cube

    text = from_cubie(random_cube(random.Random(9)))
    window = make_window()
    window.input_tabs.setCurrentIndex(1)
    window.facelet_edit.setPlainText(text)
    _select(window.method_combo, "optimal")
    _select(window.strategy_combo, "kociemba")
    qtbot.mouseClick(window.solve_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.is_solving(), timeout=SOLVE_TIMEOUT_MS)
    assert window.view.model.facelets() == text
    window.to_end()
    assert window.view.model.is_solved()


# ── 結果顯示 ──────────────────────────────────────────────────────


def test_cfop_result(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """CFOP 各段名稱與步數；總步數等於各段之和；摘要含解法名稱。"""
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    sol = window.solution
    assert sol is not None
    texts = window.stage_texts()
    assert [t[0].split("（")[0] for t in texts] == ["Cross", "F2L", "OLL", "PLL"]
    assert sol.total_length == sum(s.length for s in sol.stages)
    assert window.summary_label.text().startswith("CFOP：共")
    assert window.optimality_label.text() == ""  # 分階段解法不談最短


def test_kociemba_note(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """最佳解＋Kociemba 策略：說明不保證最短。"""
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B' R2 U'", "optimal", strategy="kociemba")
    assert "不保證最短" in window.optimality_label.text()


def test_timeout_note(make_window: Callable[..., MainWindow]) -> None:
    """未完成所有階段時標示超時；最佳解超時時說明回傳的是 Kociemba 的解。"""
    window = make_window()
    partial = api.Solution(
        method="cfop",
        stages=[api.StageResult("Cross", "D", "D", 1)],
        total_length=1,
        complete=False,
        scramble_standard="D'",
    )
    window.show_solution(partial)
    assert "超時" in window.message_label.text()
    assert window.message_is_error
    not_proven = api.Solution(
        method="optimal",
        stages=[api.StageResult("整體最佳", "R", "R", 1)],
        total_length=1,
        optimal=False,
        scramble_standard="R'",
    )
    window.show_solution(not_proven)
    assert "Kociemba" in window.optimality_label.text()


# ── 記號 ──────────────────────────────────────────────────────────


def test_notation_switch_translates_scramble(
    make_window: Callable[..., MainWindow], chinese_notation: str
) -> None:
    """`R U F2` 切到自訂記號是 `右上 F2`，切回標準記號是 `R U F2`。"""
    window = make_window()
    window.scramble_edit.setPlainText("R U F2")
    _select(window.notation_combo, chinese_notation)
    assert window.scramble_edit.toPlainText() == "右上 F2"
    assert window.notation == chinese_notation
    _select(window.notation_combo, "standard")
    assert window.scramble_edit.toPlainText() == "R U F2"


def test_notation_switch_after_solve_does_not_resolve(
    qtbot: QtBot,
    make_window: Callable[..., MainWindow],
    chinese_notation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """求解後切換記號：解法文字更新，不重新求解，播放的轉法不變。"""
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    assert window.player is not None
    tokens = list(window.player.tokens)
    calls: list[object] = []
    monkeypatch.setattr(api, "solve", lambda *a, **k: calls.append(a))
    _select(window.notation_combo, chinese_notation)
    assert calls == []
    assert window.player.tokens == tokens
    sol = window.solution
    assert sol is not None
    notes = mapping.load(chinese_notation)
    expected = " ".join(mapping.collapse(sol.stages[0].moves_standard.split(), notes))
    assert expected in window.stage_texts()[0]


def test_notation_switch_error_keeps_state(
    make_window: Callable[..., MainWindow], chinese_notation: str
) -> None:
    """打亂含未定義代號時切換記號：提示錯誤，保留原文字與原選擇。"""
    window = make_window()
    window.scramble_edit.setPlainText("R Q")
    _select(window.notation_combo, chinese_notation)
    assert window.notation == "standard"
    assert window.notation_combo.currentData() == "standard"
    assert window.scramble_edit.toPlainText() == "R Q"
    assert not window.notation_message.isHidden()
    assert "Q" in window.notation_message.text()


def test_facelets_not_translated(
    make_window: Callable[..., MainWindow], chinese_notation: str
) -> None:
    """Facelet 字串不受記號切換影響。"""
    window = make_window()
    text = "UUUUUUUUURRRRRRRRRFFFFFFFFFDDDDDDDDDLLLLLLLLLBBBBBBBBB"
    window.facelet_edit.setPlainText(text)
    _select(window.notation_combo, chinese_notation)
    assert window.facelet_edit.toPlainText() == text


def test_display_modes(
    qtbot: QtBot, make_window: Callable[..., MainWindow], chinese_notation: str
) -> None:
    """三種顯示方式；兩者相同時只顯示一行。切換不重新求解。"""
    window = make_window()
    _select(window.notation_combo, chinese_notation)
    _solve(qtbot, window, "U' R'", "optimal", strategy="kociemba")  # 解為 R U → 右上
    buttons = {b.property("mode"): b for b in window.display_buttons.buttons()}
    buttons["both"].click()
    assert window.stage_texts()[0][1:] == ["右上", "R U"]
    buttons["standard"].click()
    assert window.stage_texts()[0][1:] == ["R U"]
    buttons["custom"].click()
    assert window.stage_texts()[0][1:] == ["右上"]
    _select(window.notation_combo, "standard")
    buttons["both"].click()
    assert window.stage_texts()[0][1:] == ["R U"]  # 兩行相同，只顯示一行


def test_random_scramble_uses_notation(
    make_window: Callable[..., MainWindow],
    chinese_notation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """隨機打亂以所選記號顯示，並切到打亂分頁。"""
    window = make_window()
    window.input_tabs.setCurrentIndex(1)
    _select(window.notation_combo, chinese_notation)
    monkeypatch.setattr(api, "random_scramble", lambda rng=None: "R U F2")
    qtbot_click(window.random_button)
    assert window.input_mode() == "scramble"
    assert window.scramble_edit.toPlainText() == "右上 F2"


def test_random_scramble_is_scrambled(make_window: Callable[..., MainWindow]) -> None:
    """真正的隨機打亂：套用後不是復原狀態。"""
    window = make_window()
    qtbot_click(window.random_button)
    model = CubeModel()
    model.apply_all(window.scramble_edit.toPlainText().split())
    assert not model.is_solved()


def qtbot_click(button: QAbstractButton) -> None:
    button.click()


def test_notation_yaml_reload(
    make_window: Callable[..., MainWindow], chinese_notation: str
) -> None:
    """修改代號 YAML 後重新選取，使用新的對照，不需重新啟動。"""
    window = make_window()
    window.scramble_edit.setPlainText("R U")
    _select(window.notation_combo, chinese_notation)
    assert window.scramble_edit.toPlainText() == "右上"
    _select(window.notation_combo, "standard")
    (mapping.PRESET_DIR / "chinese.yaml").write_text(
        'name: chinese\naliases:\n  RU: "R U"\n', encoding="utf-8"
    )
    _select(window.notation_combo, chinese_notation)
    assert window.scramble_edit.toPlainText() == "RU"


# ── 設定保存 ──────────────────────────────────────────────────────


def test_settings_restored(
    make_window: Callable[..., MainWindow], chinese_notation: str, settings: UiSettings
) -> None:
    """記號與顯示方式在重新開啟視窗後還原。"""
    window = make_window()
    _select(window.notation_combo, chinese_notation)
    {b.property("mode"): b for b in window.display_buttons.buttons()}["standard"].click()
    window.close()
    again = make_window()
    assert again.notation == chinese_notation
    assert again.display_mode() == "standard"


def test_missing_saved_notation_falls_back(
    make_window: Callable[..., MainWindow], settings: UiSettings
) -> None:
    """保存的記號已不存在時改用標準記號。"""
    settings.notation = "deleted"
    window = make_window()
    assert window.notation == "standard"
    assert window.notation_combo.currentData() == "standard"


# ── 播放控制與時間軸 ──────────────────────────────────────────────


@pytest.fixture
def solved_window(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> MainWindow:
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    return window


def test_playback_buttons(solved_window: MainWindow) -> None:
    """下一步、上一步、結尾、開頭都會呼叫 player 並更新 3D view。"""
    window = solved_window
    player = window.player
    assert player is not None
    start = window.view.model.facelets()
    window.next_button.click()
    assert player.index == 1
    assert window.view.animated == [player.tokens[0]]
    window.prev_button.click()
    assert player.index == 0
    assert window.view.model.facelets() == start
    window.end_button.click()
    assert player.at_end
    assert window.view.model.is_solved()
    window.start_button.click()
    assert player.index == 0
    assert window.view.model.facelets() == start


def test_play_runs_to_end(solved_window: MainWindow) -> None:
    """播放會一步一步播到結尾後停止，方塊復原。"""
    window = solved_window
    window.play_button.click()
    player = window.player
    assert player is not None
    assert player.at_end
    assert not player.playing
    assert window.view.model.is_solved()
    assert len(window.view.animated) == len(player.tokens)


def test_timeline_jumps_to_stage(solved_window: MainWindow) -> None:
    """點時間軸的 F2L 段：跳到該段開頭並暫停。"""
    window = solved_window
    player = window.player
    assert player is not None
    assert [b.text() for b in window.timeline_buttons] == ["Cross", "F2L", "OLL", "PLL"]
    window.timeline_buttons[1].click()
    assert player.index == player.stage_starts[1]
    assert not player.playing
    expected = player.model.facelets()
    assert window.view.model.facelets() == expected


def test_speed_slider(solved_window: MainWindow) -> None:
    window = solved_window
    window.speed_slider.setValue(8)  # 8 × 0.25 = 2×
    assert window.player is not None
    assert window.player.speed == 2
    assert window.speed_label.text() == "2×"


# ── 顏色配置 ──────────────────────────────────────────────────────


@pytest.fixture
def bad_color_scheme(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """掛上一份顏色重複的配置 bad，內建的白底綠前照常可用。"""
    folder = tmp_path / "colors"
    folder.mkdir()
    for src in scheme.PRESET_DIR.glob("*.yaml"):
        (folder / src.name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "bad.yaml").write_text(
        "name: bad\nfaces: {U: 白, D: 白, F: 綠, B: 藍, R: 橘, L: 紅}\n", encoding="utf-8"
    )
    monkeypatch.setattr(scheme, "PRESET_DIR", folder)
    return "bad"


def test_color_scheme_menu(make_window: Callable[..., MainWindow]) -> None:
    """顏色配置選單：第一項為「標準」，其後含「白底綠前」；預設套用標準配色。"""
    window = make_window()
    combo = window.color_combo
    assert combo.itemText(0) == "標準"
    assert combo.itemData(0) == scheme.STANDARD_ID
    ids = [combo.itemData(i) for i in range(combo.count())]
    assert "white-bottom" in ids
    assert combo.itemText(ids.index("white-bottom")) == "白底綠前"
    assert window.color_scheme == scheme.STANDARD_ID
    assert window.view.color_schemes[-1] == scheme.STANDARD_ID


def test_switch_color_scheme_recolors(
    make_window: Callable[..., MainWindow], monkeypatch: pytest.MonkeyPatch
) -> None:
    """切換配置立即重新上色，不重新求解。"""
    window = make_window()
    calls: list[object] = []
    monkeypatch.setattr(api, "solve", lambda *a, **k: calls.append(a))
    _select(window.color_combo, "white-bottom")
    assert window.view.color_schemes[-1] == "white-bottom"
    assert window.color_scheme == "white-bottom"
    assert calls == []


def test_invalid_color_scheme_keeps_selection(
    make_window: Callable[..., MainWindow], bad_color_scheme: str
) -> None:
    """不合法的配置：顯示錯誤原因，保留原本的選擇。"""
    window = make_window()
    _select(window.color_combo, bad_color_scheme)
    assert window.color_scheme == scheme.STANDARD_ID
    assert window.color_combo.currentData() == scheme.STANDARD_ID
    assert not window.color_message.isHidden()
    assert "白" in window.color_message.text()


def test_custom_scheme_solves_without_hold(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """自訂配置以使用者的拿法求解：CFOP 不以 z2 開頭，播完復原。"""
    window = make_window()
    _select(window.color_combo, "white-bottom")
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    sol = window.solution
    assert sol is not None
    assert not sol.stages[0].moves_standard.startswith("z2")
    window.to_end()
    assert window.view.model.is_solved()


def test_standard_scheme_keeps_hold(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """標準配置照常套用解法的 hold：CFOP 以 z2 開頭。"""
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    assert window.solution is not None
    assert window.solution.stages[0].moves_standard.startswith("z2")


def test_switch_clears_solution_with_hold(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """標準 → 自訂改變了拿法，而 CFOP 有 hold：清除解法並提示重新求解。"""
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    _select(window.color_combo, "white-bottom")
    assert window.solution is None
    assert window.player is None
    assert window.stage_texts() == []
    assert "重新求解" in window.message_label.text()


def test_switch_keeps_solution_without_hold(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """optimal 沒有 hold：切換配置只重新上色，解法保留。"""
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B'", "optimal", strategy="kociemba")
    sol = window.solution
    _select(window.color_combo, "white-bottom")
    assert window.solution is sol
    assert window.player is not None
    assert window.view.color_schemes[-1] == "white-bottom"


def test_color_combo_disabled_while_solving(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """求解中不能切換配置（否則結果的拿法會與畫面不一致）。"""
    window = make_window()
    window.scramble_edit.setPlainText("R U F' D2 L B'")
    _select(window.method_combo, "cfop")
    window.solve()
    assert not window.color_combo.isEnabled()
    qtbot.waitUntil(lambda: not window.is_solving(), timeout=SOLVE_TIMEOUT_MS)
    assert window.color_combo.isEnabled()


def test_color_scheme_restored(make_window: Callable[..., MainWindow]) -> None:
    """選擇會記住：重新開啟視窗仍為白底綠前。"""
    window = make_window()
    _select(window.color_combo, "white-bottom")
    window.close()
    again = make_window()
    assert again.color_scheme == "white-bottom"
    assert again.color_combo.currentData() == "white-bottom"
    assert again.view.color_schemes[-1] == "white-bottom"


@pytest.mark.parametrize("saved", ["deleted", "bad"])
def test_invalid_saved_color_scheme_falls_back(
    make_window: Callable[..., MainWindow],
    settings: UiSettings,
    bad_color_scheme: str,
    saved: str,
) -> None:
    """保存的配置已不存在或不合法時改用標準。"""
    settings.color_scheme = saved
    window = make_window()
    assert window.color_scheme == scheme.STANDARD_ID
    assert window.color_combo.currentData() == scheme.STANDARD_ID


# ── 重設視角 ──────────────────────────────────────────────────────


def test_reset_view_button(solved_window: MainWindow) -> None:
    """重設視角：呼叫 view 的 reset_camera，方塊狀態與播放位置不變。"""
    window = solved_window
    window.next_button.click()
    assert window.player is not None
    index = window.player.index
    state = window.view.model.facelets()
    window.reset_view_button.click()
    assert window.view.camera_resets == 1
    assert window.player.index == index
    assert window.view.model.facelets() == state


# ── 策略選單只在單一段解法出現（sticker-mask-targets） ─────────────────


def _kociemba_enabled(window: MainWindow) -> bool:
    model = window.strategy_combo.model()
    return model.item(window.strategy_combo.findData("kociemba")).isEnabled()


def test_strategy_kociemba_only_for_single_stage_method(
    make_window: Callable[..., MainWindow],
) -> None:
    """策略選單一律顯示；最佳解可選 Kociemba，CFOP 等多段解法只能選 IDA*。"""
    window = make_window()
    _select(window.method_combo, "optimal")
    assert not window.strategy_combo.isHidden()
    assert _kociemba_enabled(window)
    _select(window.method_combo, "cfop")
    assert not window.strategy_combo.isHidden()
    assert window.strategy_combo.currentData() == "ida"
    assert not _kociemba_enabled(window)


def test_strategy_restored_for_single_stage_method(
    make_window: Callable[..., MainWindow],
) -> None:
    """最佳解選 Kociemba → 切到 CFOP（變成 IDA*）→ 切回最佳解：還原 Kociemba。"""
    window = make_window()
    _select(window.method_combo, "optimal")
    _select(window.strategy_combo, "kociemba")
    _select(window.method_combo, "cfop")
    assert window.strategy_combo.currentData() == "ida"
    _select(window.method_combo, "optimal")
    assert window.strategy_combo.currentData() == "kociemba"


def test_multi_stage_method_uses_ida(
    qtbot: QtBot, make_window: Callable[..., MainWindow], monkeypatch: pytest.MonkeyPatch
) -> None:
    """曾選 Kociemba 後切到 CFOP：求解時固定用 IDA*。"""
    window = make_window()
    _select(window.method_combo, "optimal")
    _select(window.strategy_combo, "kociemba")
    calls: list[dict] = []
    original = api.solve

    def spy(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        calls.append(kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(api, "solve", spy)
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    assert calls and calls[-1]["strategy"] == "ida"
