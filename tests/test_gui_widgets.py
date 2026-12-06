"""desktop-ui：共用小元件（分段按鈕、流式排版、圖示）。"""

import pytest
from PySide6.QtCore import QEvent, QPointF, QSize, Qt
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QApplication, QLabel, QWidget
from pytestqt.qtbot import QtBot

from cube_solver.gui import icons
from cube_solver.gui.widgets import FlowLayout, PaneHandle, PaneSplitter, SegmentedControl

# ── 分段按鈕 ──────────────────────────────────────────────────────


def test_segmented_single_selection(qtbot: QtBot) -> None:
    """一次只選一段；預設選第一段。"""
    seg = SegmentedControl(["打亂序列", "Facelet"])
    qtbot.addWidget(seg)
    assert seg.currentIndex() == 0
    assert [b.isChecked() for b in seg.buttons] == [True, False]
    seg.buttons[1].click()
    assert seg.currentIndex() == 1
    assert [b.isChecked() for b in seg.buttons] == [False, True]


def test_segmented_signals(qtbot: QtBot) -> None:
    """程式設定與點選都發出 currentChanged；設成同一段不重複發出。"""
    seg = SegmentedControl(["A", "B", "C"])
    qtbot.addWidget(seg)
    seen: list[int] = []
    seg.currentChanged.connect(seen.append)
    seg.setCurrentIndex(2)
    seg.buttons[0].click()
    seg.setCurrentIndex(0)
    assert seen == [2, 0]


def test_segmented_role(qtbot: QtBot) -> None:
    """樣式由主題的 role 決定，不自己寫樣式。"""
    seg = SegmentedControl(["A", "B"])
    qtbot.addWidget(seg)
    assert seg.property("role") == "segmented"
    assert all(b.property("role") == "segment" for b in seg.buttons)


# ── 流式排版 ──────────────────────────────────────────────────────


def test_flow_layout_wraps(qtbot: QtBot) -> None:
    """寬度不夠時換到下一行；寬度足夠時排成一行。"""
    host = QWidget()
    qtbot.addWidget(host)
    flow = FlowLayout(host, spacing=4)
    labels = []
    for i in range(6):
        label = QLabel(f"R{i}")
        label.setFixedSize(40, 20)
        flow.addWidget(label)
        labels.append(label)
    flow.setGeometry(host.rect().adjusted(0, 0, 1000 - host.width(), 0))
    assert len({lb.y() for lb in labels}) == 1
    flow.setGeometry(host.rect().adjusted(0, 0, 100 - host.width(), 0))
    rows = sorted({lb.y() for lb in labels})
    assert len(rows) == 3  # 每行放 2 個（40 + 4 + 40 ≤ 100）
    assert flow.heightForWidth(100) == 3 * 20 + 2 * 4


# ── 圖示 ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", icons.NAMES)
def test_icon_files_exist(name: str) -> None:
    assert (icons.ICON_DIR / f"{name}.svg").is_file()


@pytest.mark.usefixtures("qapp")
def test_icon_has_1x_and_2x() -> None:
    """依顏色著色，1×、2× 都有 pixmap。"""
    icon = icons.icon("play", "#ff0000")
    assert not icon.isNull()
    one = icon.pixmap(QSize(20, 20), 1.0)
    two = icon.pixmap(QSize(20, 20), 2.0)
    assert one.width() == 20
    assert two.width() == 40
    center = one.toImage().pixelColor(10, 10)
    assert center.red() > 200 and center.green() < 50


@pytest.mark.usefixtures("qapp")
def test_unknown_icon() -> None:
    with pytest.raises(KeyError):
        icons.icon("nope", "#000000")


# ── 分隔線（resizable-panes） ──────────────────────────────────────


def _splitter(qtbot: QtBot) -> PaneSplitter:
    splitter = PaneSplitter(Qt.Orientation.Horizontal)
    for _ in range(2):
        w = QWidget()
        w.setMinimumWidth(50)
        splitter.addWidget(w)
    splitter.resize(600, 300)
    splitter.setSizes([300, 300])
    qtbot.addWidget(splitter)
    splitter.show()
    qtbot.waitExposed(splitter)
    return splitter


def test_pane_handle_width_and_cursor(qtbot: QtBot) -> None:
    """可抓範圍 8px，游標為左右調整。"""
    splitter = _splitter(qtbot)
    handle = splitter.handle(1)
    assert isinstance(handle, PaneHandle)
    assert splitter.handleWidth() == 8
    assert handle.cursor().shape() == Qt.CursorShape.SplitHCursor


def test_pane_handle_highlight_on_hover(qtbot: QtBot) -> None:
    """平常不畫線；滑鼠進入時 highlighted，離開後恢復。"""
    splitter = _splitter(qtbot)  # 留住參照，否則 splitter 與 handle 會被回收
    handle = splitter.handle(1)
    assert isinstance(handle, PaneHandle)
    assert not handle.highlighted
    QApplication.sendEvent(handle, QEnterEvent(QPointF(4, 10), QPointF(4, 10), QPointF(4, 10)))
    assert handle.highlighted
    QApplication.sendEvent(handle, QEvent(QEvent.Type.Leave))
    assert not handle.highlighted


def test_pane_handle_double_click(qtbot: QtBot) -> None:
    splitter = _splitter(qtbot)
    with qtbot.waitSignal(splitter.handleDoubleClicked, timeout=1000):
        qtbot.mouseDClick(splitter.handle(1), Qt.MouseButton.LeftButton)


def test_drag_handle(qtbot: QtBot) -> None:
    """drag_handle(x) 把分隔線移到 x，第一欄寬度跟著改變。"""
    splitter = _splitter(qtbot)
    splitter.drag_handle(200)
    assert abs(splitter.sizes()[0] - 200) <= 8
