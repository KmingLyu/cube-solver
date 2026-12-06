"""facelet-editor：顏色編輯器的狀態、檢查與復原（純 Python）。"""

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from pytestqt.qtbot import QtBot

from cube_solver.colors import scheme
from cube_solver.gui.cube_model import SOLVED, CubeModel
from cube_solver.gui.facelet_editor import CENTER_INDICES, UNFILLED, EditorState, FaceletEditor

NAMES = {"U": "白", "R": "紅", "F": "綠", "D": "黃", "L": "橘", "B": "藍"}


def test_initial_only_centers() -> None:
    """一開始只有 6 個中心格有顏色，其餘 48 格未填。"""
    state = EditorState()
    text = state.text()
    assert [text[i] for i in CENTER_INDICES] == list("URFDLB")
    assert text.count(UNFILLED) == 48
    assert state.missing() == 48


def test_centers_locked() -> None:
    state = EditorState()
    assert not state.set(4, "R")
    assert state.text()[4] == "U"
    assert not state.clear(4)


def test_set_and_clear() -> None:
    state = EditorState()
    assert state.set(18, "R")
    assert state.text()[18] == "R"
    assert state.clear(18)
    assert state.text()[18] == UNFILLED


def test_counts() -> None:
    state = EditorState()
    state.set(0, "R")
    state.set(1, "R")
    assert state.counts()["R"] == 3  # 含 R 面中心
    assert state.counts()["U"] == 1


def test_load_and_cell_order() -> None:
    """載入後 F 面左上角（第 19 格）就是字串的第 19 個字元。"""
    model = CubeModel()
    model.apply_all(["R", "U"])
    state = EditorState()
    state.load(model.facelets())
    assert state.text() == model.facelets()
    assert state.get(18) == model.facelets()[18]


def test_load_rejects_wrong_centers() -> None:
    state = EditorState()
    with pytest.raises(ValueError):
        state.load("R" * 54)


def test_facelets_only_when_full() -> None:
    state = EditorState()
    assert state.facelets() is None
    state.load(SOLVED)
    assert state.facelets() == SOLVED


def test_check_incomplete() -> None:
    """還有未填的格子：提示還差幾格，不是錯誤。"""
    state = EditorState()
    state.set(0, "U")
    state.set(1, "U")
    check = state.check(NAMES)
    assert check.kind == "incomplete"
    assert not check.is_error
    assert "46" in check.message


def test_check_over() -> None:
    """某種顏色超過 9 格：錯誤並指出顏色（即使還沒填滿）。"""
    state = EditorState()
    cells = [i for i in range(54) if i not in CENTER_INDICES][:9]
    for i in cells:
        state.set(i, "R")
    check = state.check(NAMES)
    assert check.kind == "over"
    assert check.is_error
    assert "紅" in check.message


def test_check_invalid() -> None:
    """填滿、數量都對，但兩個角塊互換：沿用核心的訊息。"""
    text = list(SOLVED)
    # UFR 角（U9、R1、F3）與 UFL 角（U7、F1、L3）互換顏色：數量不變，但會產生奇偶問題或不存在的組合
    text[8], text[6] = text[6], text[8]
    text[9], text[18] = text[18], text[9]
    text[20], text[38] = text[38], text[20]
    state = EditorState()
    state.load("".join(text))
    check = state.check(NAMES)
    assert check.kind == "invalid"
    assert check.is_error
    assert check.message


def test_check_ok() -> None:
    model = CubeModel()
    model.apply_all(["R", "U", "F'"])
    state = EditorState()
    state.load(model.facelets())
    check = state.check(NAMES)
    assert check.kind == "ok"
    assert not check.is_error


def test_undo_redo_steps() -> None:
    """一步一步復原、重做；拖曳（多格）算一步；新的修改會清掉重做。"""
    state = EditorState()
    with state.step():
        state.set(0, "R")
    state.begin_step()
    for i in (1, 2, 3):
        state.set(i, "F")
    state.end_step()
    assert state.can_undo()
    assert state.undo()
    assert state.text()[1:4] == UNFILLED * 3
    assert state.text()[0] == "R"
    assert state.redo()
    assert state.text()[1:4] == "FFF"
    state.undo()
    with state.step():
        state.set(5, "B")
    assert not state.can_redo()
    state.undo()
    state.undo()
    assert state.text() == EditorState().text()
    assert not state.can_undo()


def test_step_without_change_is_not_recorded() -> None:
    state = EditorState()
    with state.step():
        state.set(4, "R")  # 中心格，不會變
    assert not state.can_undo()


# ── 編輯器元件（pytest-qt） ────────────────────────────────────────


@pytest.fixture
def editor(qtbot: QtBot) -> FaceletEditor:
    widget = FaceletEditor()
    widget.set_scheme(scheme.STANDARD)
    widget.resize(420, 600)
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitExposed(widget)
    return widget


def _at(editor: FaceletEditor, index: int) -> QPoint:
    return editor.net.cell_rect(index).center().toPoint()


def test_click_paints_selected_color(qtbot: QtBot, editor: FaceletEditor) -> None:
    editor.select_color(1)  # R 面的顏色
    qtbot.mouseClick(editor.net, Qt.MouseButton.LeftButton, pos=_at(editor, 18))
    assert editor.state.get(18) == "R"


def test_drag_paints_row_and_undoes_as_one_step(qtbot: QtBot, editor: FaceletEditor) -> None:
    editor.select_color(2)  # F 面的顏色
    qtbot.mousePress(editor.net, Qt.MouseButton.LeftButton, pos=_at(editor, 0))
    qtbot.mouseMove(editor.net, _at(editor, 1))
    qtbot.mouseMove(editor.net, _at(editor, 2))
    qtbot.mouseRelease(editor.net, Qt.MouseButton.LeftButton, pos=_at(editor, 2))
    assert editor.state.text()[:3] == "FFF"
    editor.undo()
    assert editor.state.text()[:3] == UNFILLED * 3


def test_right_click_clears(qtbot: QtBot, editor: FaceletEditor) -> None:
    editor.select_color(0)
    qtbot.mouseClick(editor.net, Qt.MouseButton.LeftButton, pos=_at(editor, 30))
    qtbot.mouseClick(editor.net, Qt.MouseButton.RightButton, pos=_at(editor, 30))
    assert editor.state.get(30) == UNFILLED


def test_center_cannot_be_painted(qtbot: QtBot, editor: FaceletEditor) -> None:
    editor.select_color(1)
    qtbot.mouseClick(editor.net, Qt.MouseButton.LeftButton, pos=_at(editor, 4))
    assert editor.state.get(4) == "U"


def test_number_key_selects_color(qtbot: QtBot, editor: FaceletEditor) -> None:
    editor.net.setFocus()
    qtbot.keyClick(editor.net, Qt.Key.Key_3)
    assert editor.current_face() == "F"
    assert editor.swatches[2].isChecked()


def test_reset_shows_full_counts(editor: FaceletEditor) -> None:
    editor.reset_button.click()
    assert editor.state.facelets() == SOLVED
    assert all("9/9" in b.text() for b in editor.swatches)
    assert editor.check().kind == "ok"


def test_clear_all_back_to_centers(qtbot: QtBot, editor: FaceletEditor) -> None:
    editor.reset_button.click()
    editor.clear_button.click()
    assert editor.state.text() == EditorState().text()


def test_check_label_styles(qtbot: QtBot, editor: FaceletEditor) -> None:
    """未填：提示樣式；超過 9 格：錯誤樣式並指出顏色。"""
    editor.select_color(1)
    qtbot.mouseClick(editor.net, Qt.MouseButton.LeftButton, pos=_at(editor, 0))
    assert editor.check_label.property("role") == "muted"
    assert "47" in editor.check_label.text()  # 48 格未填，填了 1 格
    cells = [i for i in range(54) if i not in CENTER_INDICES][1:9]
    for i in cells:
        qtbot.mouseClick(editor.net, Qt.MouseButton.LeftButton, pos=_at(editor, i))
    assert editor.check_label.property("role") == "error"
    assert "紅" in editor.check_label.text()


def test_recolor_with_scheme(editor: FaceletEditor) -> None:
    """切換到白底綠前：U 面中心顯示黃色；狀態不變。"""
    editor.select_color(1)
    with editor.state.step():
        editor.state.set(0, "R")
    before = editor.state.text()
    editor.set_scheme(scheme.load("white-bottom"))
    assert editor.net.cell_color(4) == QColor.fromRgbF(*scheme.RGBA["yellow"])
    assert editor.state.text() == before
    assert editor.swatches[0].text().startswith("黃")


def test_load_from_scramble_signal(qtbot: QtBot, editor: FaceletEditor) -> None:
    with qtbot.waitSignal(editor.loadFromScrambleRequested, timeout=1000):
        editor.load_button.click()
