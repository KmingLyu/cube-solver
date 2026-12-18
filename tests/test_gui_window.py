"""desktop-ui：主視窗的互動（pytest-qt，offscreen，不需要 OpenGL）。

求解與錯誤相關的驗收原本在 test_server.py（`/solve`），HTTP API 移除後改在這裡測介面。
"""

import re
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QKeySequence, QTextCursor
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QFrame,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QWidget,
)
from pytestqt.qtbot import QtBot

from cube_solver import api
from cube_solver.colors import scheme
from cube_solver.gui import main_window, theme
from cube_solver.gui.cube_model import CubeModel
from cube_solver.gui.main_window import (
    DEFAULT_LEFT_WIDTH,
    DEFAULT_WINDOW_SIZE,
    PAGE_PREPARE,
    PAGE_SOLVE,
    MainWindow,
)
from cube_solver.gui.prepare_page import PreparePage
from cube_solver.gui.settings import UiSettings
from cube_solver.gui.widgets import PaneSplitter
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


def test_invalid_facelets_error(make_window: Callable[..., MainWindow]) -> None:
    """不合法的 facelet（貼上 54 個 U）：說明原因（中心格），編輯器不變。

    facelet-editor 改寫：原本在已移除的 facelet 字串欄輸入後求解，現在改由貼上驗證同一件事。
    """
    window = make_window()
    before = window.facelet_editor.state.text()
    window.paste_facelets("U" * 54)
    assert "中心" in window.facelet_editor.check_label.text()
    assert window.facelet_editor.check_label.property("role") == "error"
    assert window.facelet_editor.state.text() == before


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
    window.facelet_editor.load(text)  # facelet-editor 改寫：原本是在 facelet 字串欄輸入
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
    """顏色編輯的狀態不受記號切換影響（facelet-editor 改寫：原本檢查 facelet 字串欄）。"""
    window = make_window()
    model = CubeModel()
    model.apply_all(["R", "U"])
    window.facelet_editor.load(model.facelets())
    _select(window.notation_combo, chinese_notation)
    assert window.facelet_editor.state.text() == model.facelets()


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


# ══ ui-redesign：兩頁、選單、偏好設定、即時預覽、解法面板 ══════════════════


def _show(qtbot: QtBot, window: MainWindow) -> None:
    """快捷鍵只在作用中的視窗有效：顯示並啟用視窗。"""
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    qtbot.waitUntil(lambda: QApplication.activeWindow() is window)


def _menu_titles(window: MainWindow) -> list[str]:
    return [a.text() for a in window.menuBar().actions()]


# ── 偏好設定視窗與設定保存（3.x） ──────────────────────────────────


def test_preferences_from_menu(make_window: Callable[..., MainWindow]) -> None:
    """從選單開啟偏好設定，含顏色配置、轉動記號、解法顯示方式。"""
    window = make_window()
    assert window.preferences.isHidden()
    window.preferences_action.trigger()
    assert window.preferences.isVisible()
    prefs = window.preferences
    assert prefs.isAncestorOf(window.color_combo)
    assert prefs.isAncestorOf(window.notation_combo)
    assert all(prefs.isAncestorOf(b) for b in window.display_buttons.buttons())
    window.preferences.close()


def test_preferences_apply_immediately(make_window: Callable[..., MainWindow]) -> None:
    """偏好設定沒有確定按鈕，切換顏色配置立即重新上色。"""
    window = make_window()
    labels = [b.text() for b in window.preferences.findChildren(QAbstractButton)]
    assert not any(t in ("確定", "取消", "OK", "Cancel") for t in labels)
    _select(window.color_combo, "white-bottom")
    assert window.view.color_schemes[-1] == "white-bottom"


def test_window_size_restored(make_window: Callable[..., MainWindow]) -> None:
    """把視窗調成 1000×700 後關閉，再開啟仍為 1000×700；沒有保存值時為預設大小。"""
    window = make_window()
    assert (window.width(), window.height()) == DEFAULT_WINDOW_SIZE
    window.resize(1000, 700)
    window.close()
    again = make_window()
    assert (again.width(), again.height()) == (1000, 700)


# ── 兩頁與固定的 3D（4.x） ────────────────────────────────────────


def test_starts_on_prepare_page(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    assert window.current_page() == PAGE_PREPARE
    assert window.page_switch.currentIndex() == PAGE_PREPARE


def test_next_button_does_not_solve(make_window: Callable[..., MainWindow]) -> None:
    """「下一步：求解」切到求解頁，但不開始求解。"""
    window = make_window()
    window.scramble_edit.setPlainText("R U")
    window.next_page_button.click()
    assert window.current_page() == PAGE_SOLVE
    assert not window.is_solving()
    assert window.solution is None


def test_view_stays_when_switching_pages(solved_window: MainWindow) -> None:
    """切頁前後 3D view 是同一個元件、parent 不變，方塊狀態與播放位置不變。"""
    window = solved_window
    window.next_button.click()
    window.next_button.click()
    assert window.player is not None
    view, parent = window.view, window.view.parent()
    state, index = view.model.facelets(), window.player.index
    window.set_page(PAGE_PREPARE)
    window.set_page(PAGE_SOLVE)
    assert window.view is view and view.parent() is parent
    assert view.model.facelets() == state
    assert window.player.index == index


def test_input_switch_synced(make_window: Callable[..., MainWindow]) -> None:
    """輸入分頁與分段按鈕雙向同步。"""
    window = make_window()
    window.input_tabs.setCurrentIndex(1)
    assert window.input_switch.currentIndex() == 1
    window.input_switch.buttons[0].click()
    assert window.input_mode() == "scramble"


def test_restrict_button_text(make_window: Callable[..., MainWindow]) -> None:
    """限定轉法按鈕顯示目前的限定。"""
    window = make_window()
    assert "不限定" in window.restrict_button.text()
    for face, check in window.face_checks.items():
        check.setChecked(face in "RU")
    assert "<U,R>" in window.restrict_button.text()
    window.allowed_edit.setText("R U2 F")
    assert "R U2 F" in window.restrict_button.text()


def test_random_scramble_from_solve_page(make_window: Callable[..., MainWindow]) -> None:
    """在求解頁從選單隨機打亂：切到準備頁的打亂序列，欄位填入新打亂。"""
    window = make_window()
    window.input_tabs.setCurrentIndex(1)
    window.set_page(PAGE_SOLVE)
    window.random_action.trigger()
    assert window.current_page() == PAGE_PREPARE
    assert window.input_mode() == "scramble"
    assert window.scramble_edit.toPlainText().strip()


# ── 選單與快捷鍵（5.x） ──────────────────────────────────────────


def test_menu_bar(make_window: Callable[..., MainWindow]) -> None:
    """選單列依序為檔案、編輯、方塊、播放、檢視、說明，各含規格列出的項目。

    facelet-editor 改寫：新增「編輯」選單（原本沒有），其他內容不變。
    """
    window = make_window()
    assert _menu_titles(window) == ["檔案", "編輯", "方塊", "播放", "檢視", "說明"]
    menus = {a.text(): [x.text() for x in a.menu().actions() if not x.isSeparator()]
             for a in window.menuBar().actions()}  # fmt: skip
    assert menus["檔案"] == ["偏好設定…", "結束"]
    assert menus["編輯"] == ["復原", "重做", "複製 facelet", "貼上 facelet"]
    assert menus["方塊"] == ["隨機打亂", "重設為復原", "開始求解"]
    assert menus["播放"] == ["播放／暫停", "上一步", "下一步", "回到開頭", "跳到結尾"]
    assert menus["檢視"][:2] == ["準備方塊", "求解"]
    assert "解法顯示方式" in menus["檢視"] and "重設視角" in menus["檢視"]
    assert menus["說明"] == ["關於魔術方塊求解器"]


def test_shortcuts(make_window: Callable[..., MainWindow]) -> None:
    """各選單項目的快捷鍵。"""
    window = make_window()
    expected = {
        window.preferences_action: "Ctrl+,",
        window.random_action: "Ctrl+R",
        window.solve_action: "Ctrl+Return",
        window.prepare_page_action: "Ctrl+1",
        window.solve_page_action: "Ctrl+2",
        window.play_action: "Space",
        window.prev_action: "Left",
        window.next_action: "Right",
        window.start_action: "Home",
        window.end_action: "End",
    }
    for action, keys in expected.items():
        assert action.shortcut() == QKeySequence(keys), action.text()


def test_play_menu_disabled_without_solution(solved_window: MainWindow) -> None:
    window = solved_window
    assert window.play_action.isEnabled()
    window.reset_cube_action.trigger()
    assert not any(a.isEnabled() for a in window.play_menu.actions())


def test_reset_cube(solved_window: MainWindow) -> None:
    """重設為復原：打亂清空、3D 為復原狀態、解法清除。"""
    window = solved_window
    window.reset_cube_action.trigger()
    assert window.scramble_edit.toPlainText() == ""
    assert window.view.model.is_solved()
    assert window.solution is None
    assert window.stage_texts() == []


def test_reset_view_from_menu(solved_window: MainWindow) -> None:
    window = solved_window
    window.next_button.click()
    assert window.player is not None
    index, state = window.player.index, window.view.model.facelets()
    window.reset_view_action.trigger()
    assert window.view.camera_resets == 1
    assert window.player.index == index
    assert window.view.model.facelets() == state


def test_display_mode_from_view_menu(solved_window: MainWindow) -> None:
    """檢視選單切換顯示方式，偏好設定也同步選取。"""
    window = solved_window
    window.display_actions["standard"].trigger()
    assert window.display_mode() == "standard"
    checked = window.display_buttons.checkedButton()
    assert checked is not None and checked.property("mode") == "standard"
    window.display_buttons.buttons()[0].click()  # 自訂代號
    assert window.display_actions["custom"].isChecked()


def test_solve_shortcut_from_prepare_page(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """在準備頁、焦點在打亂欄位時按 Ctrl+Return：切到求解頁並開始求解。"""
    window = make_window()
    _show(qtbot, window)
    window.scramble_edit.setPlainText("R U")
    _select(window.method_combo, "optimal")
    window.scramble_edit.setFocus()
    qtbot.keyClick(window.scramble_edit, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    assert window.current_page() == PAGE_SOLVE
    qtbot.waitUntil(lambda: window.solution is not None, timeout=SOLVE_TIMEOUT_MS)
    assert window.scramble_edit.toPlainText() == "R U"


def test_text_field_keeps_playback_keys(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """焦點在打亂欄位時，空白鍵與 → 交給文字欄位，不觸發播放。"""
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    _show(qtbot, window)
    window.set_page(PAGE_PREPARE)
    window.scramble_edit.setFocus()
    window.scramble_edit.moveCursor(QTextCursor.MoveOperation.Start)
    qtbot.keyClick(window.scramble_edit, Qt.Key.Key_Right)
    qtbot.keyClick(window.scramble_edit, Qt.Key.Key_Space)
    assert window.player is not None
    assert window.player.index == 0
    assert window.scramble_edit.textCursor().position() == 2


def test_playback_keys_without_text_focus(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """焦點不在文字欄位時，→ 前進一步、End 跳到結尾。"""
    window = make_window()
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    _show(qtbot, window)
    window.set_page(PAGE_SOLVE)
    window.view.setFocus()
    qtbot.keyClick(window.view, Qt.Key.Key_Right)
    assert window.player is not None
    assert window.player.index == 1
    qtbot.keyClick(window.view, Qt.Key.Key_End)
    assert window.player.at_end


# ── 即時預覽與清除過期的解法（6.x） ──────────────────────────────


def test_scramble_live_preview(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("R U")
    expected = CubeModel()
    expected.apply_all(["R", "U"])
    assert window.view.model.facelets() == expected.facelets()
    assert window.solution is None


def test_scramble_preview_error_names_token(make_window: Callable[..., MainWindow]) -> None:
    """`R Q`：輸入欄位下方指出 `Q`，3D 維持最後一個合法的預覽（`R`）。"""
    window = make_window()
    window.scramble_edit.setPlainText("R")
    window.scramble_edit.setPlainText("R Q")
    assert not window.scramble_message.isHidden()
    assert "Q" in window.scramble_message.text()
    expected = CubeModel()
    expected.apply("R")
    assert window.view.model.facelets() == expected.facelets()


def test_scramble_group_error_names_token(make_window: Callable[..., MainWindow]) -> None:
    """`(R U`：括號沒關上，指出 `(`，3D 維持最後一個合法的預覽。"""
    window = make_window()
    window.scramble_edit.setPlainText("R")
    window.scramble_edit.setPlainText("(R U")
    assert not window.scramble_message.isHidden()
    assert "(" in window.scramble_message.text()
    expected = CubeModel()
    expected.apply("R")
    assert window.view.model.facelets() == expected.facelets()


def test_scramble_group_live_preview(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("(R U)2")
    expected = CubeModel()
    expected.apply_all(["R", "U", "R", "U"])
    assert window.view.model.facelets() == expected.facelets()


# ── 打亂的展開預覽（move-grouping） ────────────────────────────────


def _expansion(window: MainWindow) -> tuple[str, str]:
    """展開預覽的（標題, 轉法）兩行文字。"""
    return window.scramble_expansion_title.text(), window.scramble_expansion_moves.text()


def test_expansion_shown_for_groups(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("(R U)2 F")
    assert not window.scramble_expansion.isHidden()
    assert _expansion(window) == ("展開（5 步）", "R U R U F")
    assert window.scramble_edit.toPlainText() == "(R U)2 F"


def test_expansion_hidden_without_groups(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("(R U)2")
    window.scramble_edit.setPlainText("R U F")
    assert window.scramble_expansion.isHidden()


def test_expansion_uses_current_notation(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    _select(window.notation_combo, "mine")
    window.scramble_edit.setPlainText("(Sx)-1")
    assert _expansion(window) == ("展開（4 步）", "Sxi")


def test_expansion_hidden_on_error(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("(R U)2")
    window.scramble_edit.setPlainText("(R U)2 Q")
    assert window.scramble_expansion.isHidden()
    assert not window.scramble_message.isHidden()
    assert "Q" in window.scramble_message.text()


def test_expansion_updates_on_notation_switch(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("(R U R' U')2")
    _select(window.notation_combo, "mine")
    assert _expansion(window) == ("展開（8 步）", "Sx Sx")


def test_expansion_truncated(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("((R U)10)15")
    title, moves = _expansion(window)
    assert title == "展開（300 步）"
    assert moves.endswith("…")
    assert moves[:-1].split() == ["R", "U"] * 100


def test_notation_switch_keeps_groups(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("(R U)2")
    _select(window.notation_combo, "mine")
    _select(window.notation_combo, "standard")
    assert window.scramble_edit.toPlainText() == "(R U)2"


def test_facelet_live_preview(make_window: Callable[..., MainWindow]) -> None:
    """顏色編輯：還沒填完只提示還差幾格；填滿合法狀態即預覽該狀態。

    facelet-editor 改寫：原本是 facelet 字串欄未滿 54 字時提示還差幾個字元。
    """
    window = make_window()
    model = CubeModel()
    model.apply_all(["F", "R"])
    text = model.facelets()
    partial = "...." + text[4:]  # U 面前 4 格沒填（中心格在第 5 格，不受影響）
    window.input_tabs.setCurrentIndex(1)
    window.facelet_editor.load(partial)
    assert "還差 4 格" in window.facelet_editor.check_label.text()
    assert window.facelet_editor.check_label.property("role") == "muted"
    window.facelet_editor.load(text)
    assert window.view.model.facelets() == text
    assert window.facelet_editor.check().kind == "ok"


def test_edit_scramble_clears_solution(solved_window: MainWindow) -> None:
    """求解後打亂再加一步：解法清空，3D 顯示新打亂的狀態。"""
    window = solved_window
    window.scramble_edit.setPlainText("R U F' D2 L B' U")
    assert window.solution is None
    assert window.player is None
    expected = CubeModel()
    expected.apply_all(["R", "U", "F'", "D2", "L", "B'", "U"])
    assert window.view.model.facelets() == expected.facelets()


def test_notation_switch_keeps_solution(solved_window: MainWindow, chinese_notation: str) -> None:
    """切換記號只改文字、狀態不變：解法與播放位置保留。"""
    window = solved_window
    window.next_button.click()
    sol = window.solution
    _select(window.notation_combo, chinese_notation)
    assert window.solution is sol
    assert window.player is not None and window.player.index == 1


# ── 解法面板與求解秒數（7.x） ────────────────────────────────────


@pytest.fixture
def themed(qapp: QApplication) -> Iterator[None]:
    """套用淺色主題（字級來自主題的 QSS）；測完還原，避免影響其他測試。"""
    palette, sheet = qapp.palette(), qapp.styleSheet()
    theme.apply(qapp, Qt.ColorScheme.Light)
    yield
    qapp.setStyleSheet(sheet)
    qapp.setPalette(palette)
    theme.reset_current()


@pytest.mark.usefixtures("themed")
def test_total_label(solved_window: MainWindow) -> None:
    """總步數欄顯示 N，字級大於摘要文字。"""
    window = solved_window
    assert window.solution is not None
    assert window.total_label.text() == str(window.solution.total_length)
    window.total_label.ensurePolished()
    window.summary_label.ensurePolished()
    assert window.total_label.font().pixelSize() > window.summary_label.font().pixelSize()


def test_click_step_jumps(solved_window: MainWindow) -> None:
    """點第 5 步：前 4 步已執行、第 5 步被標示、暫停。"""
    window = solved_window
    player = window.player
    assert player is not None
    buttons = window.step_buttons()
    buttons[4].click()
    assert player.index == 4
    assert not player.playing
    expected = player.model.facelets()
    assert window.view.model.facelets() == expected
    assert [b.isChecked() for b in buttons].index(True) == 4
    assert sum(b.isChecked() for b in buttons) == 1


def test_highlight_follows_playback(solved_window: MainWindow) -> None:
    window = solved_window
    window.next_button.click()
    window.next_button.click()
    buttons = window.step_buttons()
    assert [b.isChecked() for b in buttons].index(True) == 2
    window.end_button.click()
    assert not any(b.isChecked() for b in window.step_buttons())


def test_custom_step_covers_span(
    qtbot: QtBot, make_window: Callable[..., MainWindow], chinese_notation: str
) -> None:
    """自訂代號 `右上`（= R U）：點選跳到它的第一步；播放位置在範圍內時標示它。"""
    window = make_window()
    _select(window.notation_combo, chinese_notation)
    {b.property("mode"): b for b in window.display_buttons.buttons()}["custom"].click()
    _solve(qtbot, window, "U' R'", "optimal", strategy="kociemba")  # 解為 R U → 右上
    buttons = window.step_buttons()
    assert [b.text() for b in buttons] == ["右上"]
    window.next_button.click()
    assert buttons[0].isChecked()  # index 1 仍在 右上 的範圍內
    buttons[0].click()
    assert window.player is not None and window.player.index == 0


def test_copy_solution(solved_window: MainWindow) -> None:
    window = solved_window
    {b.property("mode"): b for b in window.display_buttons.buttons()}["standard"].click()
    window.copy_button.click()
    lines = QApplication.clipboard().text().splitlines()
    assert [line.split("：")[0] for line in lines] == ["Cross", "F2L", "OLL", "PLL"]
    assert window.solution is not None
    assert lines[1] == f"F2L：{window.solution.stages[1].moves_standard}"


def test_elapsed_seconds_while_solving(
    qtbot: QtBot, make_window: Callable[..., MainWindow], monkeypatch: pytest.MonkeyPatch
) -> None:
    """求解超過 1 秒時訊息含已經過的秒數；完成後計時停止。"""
    import time

    from cube_solver.gui import main_window

    def slow(self):  # noqa: ANN001, ANN202
        # 不呼叫真的求解：第一次求解會編譯 numba 並佔住 GIL，主執行緒的計時器就沒機會觸發
        time.sleep(1.5)
        return api.Solution(
            method="optimal",
            stages=[api.StageResult("整體最佳", "U' R'", "U' R'", 2)],
            total_length=2,
            optimal=True,
            scramble_standard="R U",
        )

    monkeypatch.setattr(main_window.SolveRequest, "run", slow)
    window = make_window()
    window.scramble_edit.setPlainText("R U")
    _select(window.method_combo, "optimal")
    window.solve()
    # 用 qtbot.wait 輪詢：計時器要靠事件迴圈觸發（waitUntil 在這裡等不到它）
    seen: list[str] = []
    for _ in range(50):
        qtbot.wait(100)
        seen.append(window.message_label.text())
        if "求解中… 1 秒" in seen[-1]:
            break
    assert "求解中… 1 秒" in seen, seen
    qtbot.waitUntil(lambda: not window.is_solving(), timeout=SOLVE_TIMEOUT_MS)
    assert not window.elapsed_timer.isActive()
    assert "求解中" not in window.message_label.text()
    assert window.solution is not None


# ── 視覺一致性（8.1） ────────────────────────────────────────────


def test_no_frames_or_separator_lines(make_window: Callable[..., MainWindow]) -> None:
    """主視窗與偏好設定視窗沒有群組外框，也沒有水平或垂直分隔線。"""
    window = make_window()
    for root in (window, window.preferences):
        assert root.findChildren(QGroupBox) == []
        lines = [
            f
            for f in root.findChildren(QFrame)
            if f.frameShape() in (QFrame.Shape.HLine, QFrame.Shape.VLine)
        ]
        assert lines == []


def test_one_primary_button_per_page(make_window: Callable[..., MainWindow]) -> None:
    """準備頁只有「下一步：求解」、求解頁只有「開始求解」是主要按鈕。"""
    window = make_window()

    def primaries(page: int) -> list[str]:
        return [
            b.text()
            for w in window.page_widgets(page)
            for b in [w, *w.findChildren(QAbstractButton)]
            if isinstance(b, QAbstractButton) and b.property("role") == "primary"
        ]

    assert primaries(PAGE_PREPARE) == ["下一步：求解"]
    assert primaries(PAGE_SOLVE) == ["開始求解"]
    shared = [b for b in window.findChildren(QAbstractButton) if b.property("role") == "primary"]
    assert len(shared) == 2  # 頁面以外（頂部列、3D 區、偏好設定）沒有主要按鈕


def test_styles_only_from_theme() -> None:
    """介面模組除 theme.py 外不寫顏色字面值或 QSS 顏色：樣式只來自主題定義。"""
    gui_dir = Path(main_window.__file__).parent
    offenders = []
    for path in gui_dir.glob("*.py"):
        if path.name == "theme.py":
            continue
        text = path.read_text(encoding="utf-8")
        # 色碼、字串裡的 QSS 顏色屬性、直接設定樣式表
        for pattern in (r"#[0-9a-fA-F]{6}\b", r"[\"'][^\"'\n]*\bcolor\s*:", r"setStyleSheet\("):
            offenders += [f"{path.name}: {m}" for m in re.findall(pattern, text)]
    assert offenders == []


# ── 版面層級（9.1：頂部只有導覽，頁面操作依順序放在左欄） ──────────


def _top(window: MainWindow, widget: QWidget) -> int:
    """元件在主視窗中的上緣位置。"""
    return widget.mapTo(window, QPoint(0, 0)).y()


def test_top_bar_only_navigation(make_window: Callable[..., MainWindow]) -> None:
    """頂部列只有步驟導覽，沒有輸入方式、求解設定或其他按鈕。"""
    window = make_window()
    buttons = window.top_bar.findChildren(QAbstractButton)
    assert buttons == window.page_switch.buttons
    for kind in (QComboBox, QLineEdit, QPlainTextEdit):
        assert window.top_bar.findChildren(kind) == []


def test_navigation_style_differs_from_options(make_window: Callable[..., MainWindow]) -> None:
    """導覽是 steptab、頁面選項是 segment；導覽標示 1、2 的順序。"""
    window = make_window()
    nav = window.page_switch.buttons
    assert {b.property("role") for b in nav} == {"steptab"}
    assert {b.property("role") for b in window.input_switch.buttons} == {"segment"}
    assert [b.property("step") for b in nav] == [1, 2]
    assert not nav[0].icon().isNull()


def test_prepare_page_order(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """準備頁左欄由上到下：輸入方式 → 打亂欄位 → 下一步：求解。"""
    window = make_window()
    _show(qtbot, window)
    side = window.side_stack.widget(PAGE_PREPARE)
    widgets = [window.input_switch, window.scramble_edit, window.next_page_button]
    assert all(side.isAncestorOf(w) for w in widgets)
    tops = [_top(window, w) for w in widgets]
    assert tops == sorted(tops) and len(set(tops)) == 3


def test_solve_page_order(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """求解頁左欄由上到下：解法 → 策略 → 限定轉法 → 開始求解 → 結果。"""
    window = make_window()
    _show(qtbot, window)
    window.set_page(PAGE_SOLVE)
    qtbot.wait(10)
    side = window.side_stack.widget(PAGE_SOLVE)
    widgets = [
        window.method_combo,
        window.strategy_combo,
        window.restrict_button,
        window.solve_button,
        window.message_label.parentWidget(),
    ]
    assert all(side.isAncestorOf(w) for w in widgets)
    tops = [_top(window, w) for w in widgets[:4]]
    assert tops == sorted(tops) and len(set(tops)) == 4
    assert _top(window, window.panel) > tops[-1]


def test_restrict_field_opens_panel(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """限定轉法的外觀是下拉選單，點了打開含六個面勾選的設定面板（不是選項清單）。"""
    window = make_window()
    _show(qtbot, window)
    window.set_page(PAGE_SOLVE)
    assert isinstance(window.restrict_button, QComboBox)
    window.restrict_button.showPopup()
    menu = window.restrict_button._menu
    qtbot.waitUntil(menu.isVisible)
    assert all(menu.isAncestorOf(c) for c in window.face_checks.values())
    menu.close()


# ══ resizable-panes：調整與收起左欄、摺疊求解設定 ══════════════════════


def _left(window: MainWindow) -> int:
    return window.splitter.sizes()[0]


def test_splitter_is_pane_splitter(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    assert isinstance(window.splitter, PaneSplitter)


def test_drag_divider_with_mouse(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """用滑鼠把分隔線往右拖 100px：左欄變寬約 100px，3D 變窄。"""
    window = make_window()
    _show(qtbot, window)
    left, right = window.splitter.sizes()
    handle = window.splitter.handle(1)
    start = handle.rect().center()
    qtbot.mousePress(handle, Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(handle, start + QPoint(100, 0))
    qtbot.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=start + QPoint(100, 0))
    new_left, new_right = window.splitter.sizes()
    assert abs(new_left - (left + 100)) <= 8
    assert new_right < right


def test_double_click_divider_resets(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    _show(qtbot, window)
    window.splitter.drag_handle(600)
    assert abs(_left(window) - 600) <= 8
    qtbot.mouseDClick(window.splitter.handle(1), Qt.MouseButton.LeftButton)
    assert _left(window) == DEFAULT_LEFT_WIDTH


def test_left_width_restored(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    _show(qtbot, window)
    window.splitter.drag_handle(560)
    width = _left(window)
    window.close()
    again = make_window()
    _show(qtbot, again)
    assert _left(again) == width


def test_toggle_left_panel_action(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """「檢視 → 顯示左欄」：可勾選、預設勾選、Ctrl+\\；收起後 3D 佔滿，再顯示回到原寬度。"""
    window = make_window()
    _show(qtbot, window)
    action = window.toggle_left_action
    # facelet-editor 改寫：原本用位置 actions()[3] 取「檢視」，新增「編輯」後改成依標題找
    view_menu = next(a.menu() for a in window.menuBar().actions() if a.text() == "檢視")
    view_items = [a.text() for a in view_menu.actions()]
    assert "顯示左欄" in view_items
    assert action.isCheckable() and action.isChecked()
    assert action.shortcut() == QKeySequence("Ctrl+\\")
    window.splitter.drag_handle(520)
    width = _left(window)
    action.trigger()
    assert _left(window) == 0
    assert not action.isChecked()
    action.trigger()
    assert _left(window) == width
    assert action.isChecked()


def test_drag_to_edge_collapses(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    _show(qtbot, window)
    window.splitter.drag_handle(0)
    assert _left(window) == 0
    assert not window.toggle_left_action.isChecked()


def test_selecting_page_shows_left_panel(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """左欄收起時點導覽的「準備方塊」：左欄重新顯示。"""
    window = make_window()
    _show(qtbot, window)
    window.set_page(PAGE_SOLVE)
    window.toggle_left_action.trigger()
    assert _left(window) == 0
    window.page_switch.buttons[PAGE_PREPARE].click()
    assert window.current_page() == PAGE_PREPARE
    assert _left(window) > 0


def test_collapsed_left_panel_restored(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """收起後關閉再開啟：仍收起、action 未勾選；再顯示回到收起前的寬度。"""
    window = make_window()
    _show(qtbot, window)
    window.splitter.drag_handle(500)
    width = _left(window)
    window.toggle_left_action.trigger()
    window.close()
    again = make_window()
    _show(qtbot, again)
    assert _left(again) == 0
    assert not again.toggle_left_action.isChecked()
    again.toggle_left_action.trigger()
    assert _left(again) == width


def test_collapse_solve_settings(make_window: Callable[..., MainWindow]) -> None:
    """摺疊後只剩摘要（解法・策略・限定轉法）；開始求解一律顯示；點摘要展開。"""
    window = make_window()
    _select(window.method_combo, "cfop")
    for face, check in window.face_checks.items():
        check.setChecked(face in "RU")
    assert not window.solve_bar.is_collapsed()
    assert window.summary_button.isHidden()
    window.settings_toggle.click()
    assert window.solve_bar.is_collapsed()
    assert window.method_combo.isHidden() or not window.method_combo.isVisibleTo(window)
    assert not window.summary_button.isHidden()
    text = window.summary_button.text()
    assert "CFOP" in text and "IDA*" in text and "<U,R>" in text
    assert window.solve_button.isVisibleTo(window.solve_bar)
    window.summary_button.click()
    assert not window.solve_bar.is_collapsed()
    assert window.summary_button.isHidden()


def test_summary_follows_settings(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.settings_toggle.click()
    _select(window.method_combo, "lbl")
    assert "LBL" in window.summary_button.text()


def test_collapse_moves_results_up(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    _show(qtbot, window)
    window.set_page(PAGE_SOLVE)
    qtbot.wait(10)
    before = _top(window, window.panel)
    window.settings_toggle.click()
    qtbot.wait(10)
    assert _top(window, window.panel) < before


def test_collapsed_settings_restored(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.settings_toggle.click()
    window.close()
    again = make_window()
    assert again.solve_bar.is_collapsed()
    assert not again.summary_button.isHidden()


# ══ facelet-editor：顏色編輯與主視窗 ══════════════════════════════════


def test_input_modes_are_scramble_and_editor(make_window: Callable[..., MainWindow]) -> None:
    """輸入方式為「打亂序列｜顏色編輯」；準備頁只剩一個文字輸入欄位。"""
    window = make_window()
    assert [b.text() for b in window.input_switch.buttons] == ["打亂序列", "顏色編輯"]
    page = window.side_stack.widget(PAGE_PREPARE)
    assert page.findChildren(QPlainTextEdit) == [window.scramble_edit]
    assert page.findChildren(QLineEdit) == []
    assert page.isAncestorOf(window.facelet_editor)


def test_editor_preview_shows_unfilled(make_window: Callable[..., MainWindow]) -> None:
    """編輯器把 F 面左上角填成紅色：3D 該格為紅色（R），其餘未填為「.」。"""
    window = make_window()
    window.input_tabs.setCurrentIndex(1)
    editor = window.facelet_editor
    editor.select_color(1)
    with editor.state.step():
        editor.state.set(18, "R")
    editor.refresh()
    shown = window.view.model.facelets()
    assert shown[18] == "R"
    assert shown == editor.state.text()
    assert shown.count(".") == 47


def test_solve_incomplete_editor_shows_reason(make_window: Callable[..., MainWindow]) -> None:
    """顏色編輯還有未填的格子時求解：說明原因，不求解。"""
    window = make_window()
    window.input_tabs.setCurrentIndex(1)
    window.solve()
    assert not window.is_solving()
    assert window.solution is None
    assert window.message_is_error
    assert "還差" in window.message_label.text()


def test_load_editor_from_scramble(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("R U")
    window.input_tabs.setCurrentIndex(1)
    window.facelet_editor.load_button.click()
    expected = CubeModel()
    expected.apply_all(["R", "U"])
    assert window.facelet_editor.state.text() == expected.facelets()


def test_load_editor_from_bad_scramble(make_window: Callable[..., MainWindow]) -> None:
    """打亂不合法：說明原因，編輯器不變。"""
    window = make_window()
    window.scramble_edit.setPlainText("R Q")
    before = window.facelet_editor.state.text()
    window.facelet_editor.load_button.click()
    assert window.facelet_editor.state.text() == before
    assert "Q" in window.facelet_editor.check_label.text()


def test_reset_cube_resets_editor(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.reset_cube_action.trigger()
    assert window.facelet_editor.state.facelets() == CubeModel().facelets()


def test_editor_recolors_with_scheme(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    _select(window.color_combo, "white-bottom")
    assert window.facelet_editor.swatches[0].text().startswith("黃")


def _edit_editor(window: MainWindow, cells: dict[int, str]) -> None:
    """在顏色編輯裡改幾格（算一步）。"""
    editor = window.facelet_editor
    with editor.state.step():
        for i, face in cells.items():
            editor.state.set(i, face)
    editor.refresh()


def test_editor_undo_redo_actions(make_window: Callable[..., MainWindow]) -> None:
    """「編輯 → 復原／重做」：標準快捷鍵；作用在顏色編輯的步驟上。"""
    window = make_window()
    assert window.undo_action.shortcut() == QKeySequence(QKeySequence.StandardKey.Undo)
    assert window.redo_action.shortcut() == QKeySequence(QKeySequence.StandardKey.Redo)
    window.input_tabs.setCurrentIndex(1)
    assert not window.undo_action.isEnabled()
    _edit_editor(window, {0: "R", 1: "R", 2: "R"})
    assert window.undo_action.isEnabled()
    window.undo_action.trigger()
    assert window.facelet_editor.state.text()[:3] == "..."
    assert window.redo_action.isEnabled()
    window.redo_action.trigger()
    assert window.facelet_editor.state.text()[:3] == "RRR"


def test_ctrl_z_in_scramble_is_text_undo(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """焦點在打亂欄位時按 Ctrl+Z：復原的是文字，顏色編輯不變。"""
    window = make_window()
    window.input_tabs.setCurrentIndex(1)
    _edit_editor(window, {0: "R"})
    window.input_tabs.setCurrentIndex(0)
    _show(qtbot, window)
    window.scramble_edit.setFocus()
    qtbot.keyClicks(window.scramble_edit, "R")
    qtbot.keyClick(window.scramble_edit, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert window.scramble_edit.toPlainText() == ""
    assert window.facelet_editor.state.get(0) == "R"


def test_copy_facelet(make_window: Callable[..., MainWindow]) -> None:
    """未填滿時不能複製；合法時複製出 URFDLB 字串。"""
    window = make_window()
    assert not window.copy_facelet_action.isEnabled()
    model = CubeModel()
    model.apply_all(["R", "U", "F'"])
    window.facelet_editor.load(model.facelets())
    assert window.copy_facelet_action.isEnabled()
    window.copy_facelet_action.trigger()
    assert QApplication.clipboard().text() == model.facelets()


def test_paste_facelet_any_symbols(make_window: Callable[..., MainWindow]) -> None:
    """貼上用 W／R／G／Y／O／B 表示的合法字串：切到顏色編輯，狀態相同。"""
    window = make_window()
    model = CubeModel()
    model.apply_all(["R", "U", "F'"])
    colored = model.facelets().translate(str.maketrans("URFDLB", "WRGYOB"))
    QApplication.clipboard().setText(colored)
    window.set_page(PAGE_SOLVE)
    window.paste_facelet_action.trigger()
    assert window.current_page() == PAGE_PREPARE
    assert window.input_mode() == "facelets"
    assert window.facelet_editor.state.text() == model.facelets()


def test_paste_invalid_facelet(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    before = window.facelet_editor.state.text()
    QApplication.clipboard().setText("U" * 54)
    window.paste_facelet_action.trigger()
    assert "中心" in window.facelet_editor.check_label.text()
    assert window.facelet_editor.state.text() == before


def test_prepare_page_fits_current_input(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """打亂序列模式不會被較高的顏色編輯撐開：各元件依設計的間距排列，下一步緊接在輸入之後。"""
    window = make_window()
    _show(qtbot, window)
    qtbot.wait(10)

    def bottom(w: QWidget) -> int:
        return _top(window, w) + w.height()

    gap_next = _top(window, window.next_page_button) - bottom(window.random_button)
    gap_edit = _top(window, window.scramble_edit) - bottom(window.input_switch)
    assert gap_next <= theme.SPACE_XL + theme.SPACE_SM
    assert gap_edit <= theme.SPACE_LG + 40  # 區塊間距 ＋ 區塊標題
    # 切到顏色編輯再切回來，結果一樣
    window.input_tabs.setCurrentIndex(1)
    qtbot.wait(10)
    window.input_tabs.setCurrentIndex(0)
    qtbot.wait(10)
    assert _top(window, window.next_page_button) - bottom(window.random_button) == gap_next


# ══ kociemba-default：最佳解的策略預設為 Kociemba ══════════════════════


def test_optimal_defaults_to_kociemba(
    qtbot: QtBot, make_window: Callable[..., MainWindow], monkeypatch: pytest.MonkeyPatch
) -> None:
    """開啟主視窗（解法為最佳解）時策略為 Kociemba，求解時傳入 strategy="kociemba"。"""
    window = make_window()
    assert window.method_combo.currentData() == "optimal"
    assert window.strategy_combo.currentData() == "kociemba"
    assert window.strategy() == "kociemba"
    calls: list[dict] = []
    original = api.solve

    def spy(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        calls.append(kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(api, "solve", spy)
    window.scramble_edit.setPlainText("R U F'")
    window.solve()
    qtbot.waitUntil(lambda: not window.is_solving(), timeout=SOLVE_TIMEOUT_MS)
    assert calls and calls[-1]["strategy"] == "kociemba"


def test_choosing_ida_is_kept(make_window: Callable[..., MainWindow]) -> None:
    """最佳解改選 IDA*，切到 CFOP 再切回最佳解：仍是 IDA*。"""
    window = make_window()
    _select(window.strategy_combo, "ida")
    _select(window.method_combo, "cfop")
    _select(window.method_combo, "optimal")
    assert window.strategy_combo.currentData() == "ida"


def _input_gap(window: MainWindow) -> int:
    """輸入框底部到「隨機打亂」按鈕頂端的距離（不含訊息行時應固定）。"""
    edit = window.scramble_edit
    button = window.random_button
    return button.mapTo(window, QPoint(0, 0)).y() - edit.mapTo(window, QPoint(0, edit.height())).y()


def test_input_spacing_stable_after_messages(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """訊息行出現又消失後，輸入區不得殘留多出的高度、把間距撐開。"""
    window = make_window()
    window.resize(1200, 900)
    window.show()
    qtbot.waitExposed(window)
    window.scramble_edit.setPlainText("R U")
    qtbot.wait(10)
    gap = _input_gap(window)

    window.scramble_edit.setPlainText("(R U R' U')50")  # 很長、會換行的展開預覽
    qtbot.wait(10)
    tabs = window.prepare.input_tabs
    page_layout = tabs.currentWidget().layout()
    assert tabs.height() <= page_layout.totalHeightForWidth(tabs.width()) + 1

    window.scramble_edit.setPlainText("R U Q Q Q Q Q Q Q Q Q Q Q Q Q Q Q Q Q Q Q Q")
    qtbot.wait(10)
    window.scramble_edit.setPlainText("R U")
    qtbot.wait(10)
    assert _input_gap(window) == gap


def test_expansion_direction_and_inverse(make_window: Callable[..., MainWindow]) -> None:
    window = make_window()
    window.scramble_edit.setPlainText("(R U)'")
    assert _expansion(window) == ("展開（2 步）", "R' U'")
    window.scramble_edit.setPlainText("(R U)-1")
    assert _expansion(window) == ("展開（2 步）", "U' R'")


# ══ prepare-ui-polish：打亂輸入區的版面、訊息可選取、對比、播放列 ══════════


def _rect_in(window: MainWindow, widget: QWidget) -> tuple[int, int, int, int]:
    """元件在主視窗座標中的 (左, 上, 右, 下)。"""
    top_left = widget.mapTo(window, QPoint(0, 0))
    return top_left.x(), top_left.y(), top_left.x() + widget.width(), top_left.y() + widget.height()


def _shown_window(qtbot: QtBot, make_window: Callable[..., MainWindow], width: int) -> MainWindow:
    window = make_window()
    window.resize(width, 760)
    _show(qtbot, window)
    window.scramble_edit.setPlainText("R U")
    qtbot.wait(10)
    return window


@pytest.mark.usefixtures("themed")
def test_error_keeps_input_width(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """出現錯誤訊息時，打亂欄位與錯誤訊息都維持沒有訊息時的寬度。"""
    window = _shown_window(qtbot, make_window, 1100)
    width = window.scramble_edit.width()
    window.scramble_edit.setPlainText("(R U")
    qtbot.wait(10)
    assert window.scramble_message.isVisible()
    assert window.scramble_edit.width() == width
    assert window.scramble_message.width() == width


@pytest.mark.usefixtures("themed")
def test_wrapped_expansion_does_not_overlap(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """換行的展開預覽排在打亂欄位下方，寬度和打亂欄位一樣。"""
    window = _shown_window(qtbot, make_window, 1100)
    window.splitter.setSizes([360, 740])  # 左欄窄一點，展開預覽一定會換行
    qtbot.wait(10)
    width = window.scramble_edit.width()
    window.scramble_edit.setPlainText("B2 R2 B2 D U F2 R2 F2 D L2 D' U2 L D' F L B2 F2 R F (U)6")
    qtbot.wait(10)
    expansion = window.scramble_expansion_moves
    assert expansion.isVisible()
    assert expansion.height() > expansion.fontMetrics().height() * 1.5  # 確實換行
    assert _rect_in(window, expansion)[1] >= _rect_in(window, window.scramble_edit)[3]
    assert window.scramble_edit.width() == width
    assert expansion.width() == width


@pytest.mark.usefixtures("themed")
def test_gap_stable_when_messages_switch(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """展開預覽與錯誤訊息互換時，「隨機打亂」到「下一步」的間距不變。"""
    window = _shown_window(qtbot, make_window, 1100)
    gaps = []
    for text in ["R U", "(R U)2", "R Q", "(R U", "R U"]:
        window.scramble_edit.setPlainText(text)
        qtbot.wait(10)
        gaps.append(
            _rect_in(window, window.next_page_button)[1] - _rect_in(window, window.random_button)[3]
        )
    assert len(set(gaps)) == 1, gaps


def _select_all_and_copy(qtbot: QtBot, label: QWidget) -> str:
    QApplication.clipboard().clear()
    qtbot.mouseClick(label, Qt.MouseButton.LeftButton, pos=QPoint(2, label.height() // 2))
    qtbot.keySequence(label, QKeySequence.StandardKey.SelectAll)
    qtbot.keySequence(label, QKeySequence.StandardKey.Copy)
    return QApplication.clipboard().text()


def test_copy_expansion(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """點選展開預覽後全選、複製，剪貼簿是完整的展開文字。"""
    window = _shown_window(qtbot, make_window, 1100)
    window.scramble_edit.setPlainText("(R U)2")
    qtbot.wait(10)
    assert _select_all_and_copy(qtbot, window.scramble_expansion_moves) == "R U R U"


def test_copy_error_message(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """點選錯誤訊息後全選、複製，剪貼簿是錯誤全文。"""
    window = _shown_window(qtbot, make_window, 1100)
    window.scramble_edit.setPlainText("R Q")
    qtbot.wait(10)
    copied = _select_all_and_copy(qtbot, window.scramble_message)
    assert copied == window.scramble_message.text()
    assert "Q" in copied


def test_messages_read_only_and_keys_inert(
    qtbot: QtBot, make_window: Callable[..., MainWindow]
) -> None:
    """訊息取得焦點後打字或按 ←：訊息與打亂欄位都不變。"""
    window = _shown_window(qtbot, make_window, 1100)
    for text, label in [
        ("(R U)2", window.scramble_expansion_moves),
        ("R Q", window.scramble_message),
    ]:
        window.scramble_edit.setPlainText(text)
        qtbot.wait(10)
        before = label.text()
        qtbot.mouseClick(label, Qt.MouseButton.LeftButton, pos=QPoint(2, label.height() // 2))
        assert label.hasFocus()
        qtbot.keyClicks(label, "abc")
        qtbot.keyClick(label, Qt.Key.Key_Left)
        assert label.text() == before
        assert window.scramble_edit.toPlainText() == text


@pytest.mark.usefixtures("qapp")
def test_expansion_contrast() -> None:
    """展開預覽的文字色在淺色與深色模式下，對左欄背景的對比都至少 4.5:1。"""

    def luminance(color: str) -> float:
        channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    def contrast(a: str, b: str) -> float:
        high, low = sorted([luminance(a), luminance(b)], reverse=True)
        return (high + 0.05) / (low + 0.05)

    page = PreparePage()  # 保留參照，否則標籤會隨頁面被回收
    roles = {
        page.scramble_expansion_title.property("role"),
        page.scramble_expansion_moves.property("role"),
    }
    for scheme_ in (Qt.ColorScheme.Light, Qt.ColorScheme.Dark):
        tokens = theme.tokens_for(scheme_)
        sheet = theme.stylesheet(tokens)
        for role in roles:
            match = re.search(rf'QLabel\[role="{role}"\] {{ color: (#[0-9a-fA-F]{{6}})', sheet)
            assert match, role
            for background in (tokens.canvas, tokens.sidebar):
                assert contrast(match.group(1), background) >= 4.5, (scheme_, role, background)


@pytest.mark.usefixtures("themed")
def test_playback_fits_min_width(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """右欄縮到最小寬度時，播放列的元件完整顯示、彼此不重疊。"""
    window = make_window()
    window.resize(1100, 760)
    _show(qtbot, window)
    _solve(qtbot, window, "R U F' D2 L B'", "cfop")
    window.splitter.setSizes([10_000, 0])  # 右欄不能收起，會停在最小寬度
    qtbot.wait(10)
    playback = window.playback
    window.step_label.setText("999 / 999")
    qtbot.wait(10)
    label = window.step_label
    assert label.width() >= label.fontMetrics().horizontalAdvance("999 / 999")
    speed_caption = next(w for w in playback.findChildren(QLabel) if w.text() == "速度")
    widgets = [
        playback.start_button,
        playback.prev_button,
        playback.play_button,
        playback.next_button,
        playback.end_button,
        label,
        speed_caption,
        playback.speed_slider,
        playback.speed_label,
    ]
    spans = [(w.mapTo(playback, QPoint(0, 0)).x(), w.width()) for w in widgets]
    for left, width in spans:
        assert left >= 0 and left + width <= playback.width()
    for (left_a, width_a), (left_b, _) in zip(spans, spans[1:], strict=False):
        assert left_a + width_a <= left_b


# ══ scramble-preview-copy：展開預覽的標題與轉法分開 ═══════════════════════


def test_click_selects_all_moves(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """在轉法那一行點一下（不拖曳），選取整段轉法。"""
    window = _shown_window(qtbot, make_window, 1100)
    window.scramble_edit.setPlainText("(R U)2")
    qtbot.wait(10)
    moves = window.scramble_expansion_moves
    qtbot.mouseClick(moves, Qt.MouseButton.LeftButton, pos=QPoint(2, moves.height() // 2))
    assert moves.selectedText() == "R U R U"


def test_drag_selects_part_of_moves(qtbot: QtBot, make_window: Callable[..., MainWindow]) -> None:
    """從第一個字拖曳到中間，只選取拖曳經過的部分。"""
    window = _shown_window(qtbot, make_window, 1100)
    window.scramble_edit.setPlainText("(R U)2")
    qtbot.wait(10)
    moves = window.scramble_expansion_moves
    y = moves.height() // 2
    middle = moves.fontMetrics().horizontalAdvance("R U")
    qtbot.mousePress(moves, Qt.MouseButton.LeftButton, pos=QPoint(1, y))
    qtbot.mouseMove(moves, QPoint(middle // 2, y))
    qtbot.mouseMove(moves, QPoint(middle, y))
    qtbot.mouseRelease(moves, Qt.MouseButton.LeftButton, pos=QPoint(middle, y))
    selected = moves.selectedText()
    assert selected, "拖曳應該選到文字"
    assert selected != "R U R U"
    assert "R U R U".startswith(selected)
